"""Resolução determinística de localização (bairro, cidade, UF, CEP e coords) via Google Maps e CEP.

Substitui qualquer fallback hardcoded para "Centro" / "São Paulo" usando:
1. Parse resiliente de endereços brasileiros (incluindo `, Brasil`, `· CEP`, `Endereço:` e bairro por vírgula).
2. Extração de latitude/longitude embutidas em URLs do Google Maps (`!3d..!4d..`, `@lat,lng`, `q=lat,lng`).
3. Enriquecimento best-effort opcional via ViaCEP (quando há CEP) e Nominatim/OSM (quando há coordenadas).
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Optional

_PLACEHOLDERS_LOCAL = frozenset({"", "a definir", "cidade", "bairro", "sp", "n/a", "-"})
_UF_POR_ESTADO: dict[str, str] = {
    "acre": "AC", "alagoas": "AL", "amapa": "AP", "amazonas": "AM", "bahia": "BA",
    "ceara": "CE", "distrito federal": "DF", "espirito santo": "ES", "goias": "GO",
    "maranhao": "MA", "mato grosso": "MT", "mato grosso do sul": "MS", "minas gerais": "MG",
    "para": "PA", "paraiba": "PB", "parana": "PR", "pernambuco": "PE", "piaui": "PI",
    "rio de janeiro": "RJ", "rio grande do norte": "RN", "rio grande do sul": "RS",
    "rondonia": "RO", "roraima": "RR", "santa catarina": "SC", "sao paulo": "SP",
    "sergipe": "SE", "tocantins": "TO",
}

_RUA_PREFIXO_RE = re.compile(
    r"^(?:\d+[a-z]?\s+)?(?:(?:r|av|estr|tv|al|rod|pç|pc|pca)\.|(?:r|av|estr|tv|al|rod|rua|avenida|estrada|travessa|alameda|rodovia|viela|praca|praça|largo|passagem|condominio|condomínio)\s+)",
    re.IGNORECASE,
)
_PREFIXO_ARIA_RE = re.compile(r"^(?:endere[çc]o|address)\s*:\s*", re.IGNORECASE)
_PAIS_SUFIXO_RE = re.compile(r"(?:\s*,\s*(?:brasil|brazil))+\s*$", re.IGNORECASE)
_CEP_RE = re.compile(r"\b(\d{5})-?(\d{3})\b")
_CEP_SUFIXO_RE = re.compile(r"(?:\s*[,·|/-]\s*(?:CEP\s*)?\d{5}-?\d{3})+\s*$", re.IGNORECASE)
_CIDADE_UF_RE = re.compile(
    r"([A-Za-zÀ-ÿ0-9' .-]{2,50}?)\s*[-/,]\s*([A-Za-z]{2})\s*$"
)
_COORD_3D4D_RE = re.compile(r"!3d(-?\d{1,2}\.\d{3,})!4d(-?\d{1,3}\.\d{3,})")
_COORD_AT_RE = re.compile(r"@(-?\d{1,2}\.\d{3,}),(-?\d{1,3}\.\d{3,})")
_COORD_PAIR_RE = re.compile(r"^(-?\d{1,2}\.\d{3,})\s*,\s*(-?\d{1,3}\.\d{3,})$")
_USER_AGENT = "ProjetoSGS-LocalizacaoMaps/1.0 (https://github.com/enzonunezmachado/Projeto-SGS)"


@dataclass(frozen=True)
class LocalizacaoMaps:
    """Dados de localização estruturados extraídos de endereço, CEP ou coordenadas do Maps."""

    cidade: str = ""
    uf: str = ""
    bairro: str = ""
    endereco: str = ""
    cep: str = ""
    latitude: Optional[float] = None
    longitude: Optional[float] = None


def _limpar_ascii(texto: str) -> str:
    import unicodedata

    nfkd = unicodedata.normalize("NFKD", (texto or "").strip())
    return " ".join("".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower().split())


def eh_local_placeholder(valor: Optional[str]) -> bool:
    """Indica se um campo de cidade/bairro está vazio ou é apenas placeholder genérico."""
    return _limpar_ascii(valor or "") in _PLACEHOLDERS_LOCAL


def eh_bairro_padrao_suspeito(facts: Any) -> bool:
    """Detecta bairro vazio/placeholder ou 'Centro' herdado do antigo bug de importação da planilha.

    Um cliente realmente localizado no Centro (onde 'Centro' aparece em `endereco_completo`)
    retorna `False` e nunca é sobrescrito.
    """
    bairro_raw = (getattr(facts, "bairro", "") or "").strip()
    if eh_local_placeholder(bairro_raw):
        return True
    if _limpar_ascii(bairro_raw) == "centro":
        endereco_norm = _limpar_ascii(getattr(facts, "endereco_completo", "") or "")
        return "centro" not in endereco_norm
    return False


def eh_cidade_padrao_suspeita(facts: Any) -> bool:
    """Detecta cidade vazia/placeholder ou 'São Paulo' aplicado junto do antigo bug de 'Centro'."""
    cidade_raw = (getattr(facts, "cidade", "") or "").strip()
    if eh_local_placeholder(cidade_raw):
        return True
    if _limpar_ascii(cidade_raw) == "sao paulo" and eh_bairro_padrao_suspeito(facts):
        endereco_norm = _limpar_ascii(getattr(facts, "endereco_completo", "") or "")
        return "sao paulo" not in endereco_norm
    return False


def extrair_cep(texto: Optional[str]) -> str:
    """Extrai o primeiro CEP brasileiro válido e normaliza para `XXXXX-XXX`."""
    m = _CEP_RE.search(texto or "")
    return f"{m.group(1)}-{m.group(2)}" if m else ""


def _coords_validas(lat: float, lng: float) -> bool:
    return -90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0


def extrair_coordenadas_url_maps(url: Optional[str]) -> tuple[Optional[float], Optional[float]]:
    """Extrai `(latitude, longitude)` de links do Google Maps (`!3d..!4d..`, `@lat,lng`, `q=lat,lng`)."""
    limpa = (url or "").strip()
    if not limpa:
        return None, None

    # Prioriza !3d!4d (pino exato do estabelecimento) sobre @lat,lng (centro da câmera).
    for regex in (_COORD_3D4D_RE, _COORD_AT_RE):
        m = regex.search(limpa)
        if m:
            lat, lng = float(m.group(1)), float(m.group(2))
            if _coords_validas(lat, lng):
                return lat, lng

    parsed = urllib.parse.urlsplit(limpa)
    qs = urllib.parse.parse_qs(parsed.query)
    for chave in ("q", "query", "ll", "center", "destination"):
        for val in qs.get(chave) or []:
            m = _COORD_PAIR_RE.match(val.strip())
            if m:
                lat, lng = float(m.group(1)), float(m.group(2))
                if _coords_validas(lat, lng):
                    return lat, lng
    return None, None


def _eh_numero_ou_complemento(parte: str) -> bool:
    limpo = parte.strip()
    if not limpo:
        return True
    if re.match(r"^(?:s/?n|km\s*\d+|\d+[a-z]?)$", limpo, re.IGNORECASE):
        return True
    if re.match(r"^(?:ap|apt|apto|bl|bloco|cj|conj|lt|lote|qd|quadra|sala|sl|loja|lj|andar|fundos|casa|cep)\b", limpo, re.IGNORECASE):
        return True
    return False


def _limpar_endereco_base(texto: str) -> str:
    limpo = " ".join((texto or "").split()).strip()
    limpo = _PREFIXO_ARIA_RE.sub("", limpo).strip()
    limpo = _PAIS_SUFIXO_RE.sub("", limpo).strip(" ,-")
    return limpo


def extrair_localizacao_endereco(
    texto: str,
    *,
    bairro_raw: str = "",
    endereco_raw: str = "",
    uf_raw: str = "",
) -> LocalizacaoMaps:
    """Separa cidade, UF, bairro, CEP e endereço de strings reais do Sheets e do Google Maps."""
    uf = re.sub(r"[^A-Za-z]", "", uf_raw or "").upper()[:2]
    bairro = (bairro_raw or "").strip()
    endereco = _limpar_endereco_base(endereco_raw)
    bruto = _limpar_endereco_base(texto)
    cep = extrair_cep(bruto) or extrair_cep(endereco)
    cidade = ""

    alvo_parse = bruto or endereco
    if alvo_parse:
        sem_cep = _CEP_SUFIXO_RE.sub("", alvo_parse).strip(" ,-·")
        sem_cep = _PAIS_SUFIXO_RE.sub("", sem_cep).strip(" ,-·")
        m_cuf = _CIDADE_UF_RE.search(sem_cep)
        if m_cuf:
            if len(uf) != 2:
                uf = m_cuf.group(2).upper()
            parte_cidade = m_cuf.group(1).strip(" ,-")
            if "," in parte_cidade:
                cidade = parte_cidade.rsplit(",", 1)[-1].strip(" ,-")
                antes_com_virgula = parte_cidade.rsplit(",", 1)[0].strip(" ,-")
            else:
                cidade = parte_cidade
                antes_com_virgula = ""
            antes_cidade = sem_cep[: m_cuf.start()].strip(" ,-")
            if antes_com_virgula:
                antes_cidade = f"{antes_cidade}, {antes_com_virgula}".strip(" ,-")

            if not bairro and antes_cidade:
                cand_b = ""
                if " - " in antes_cidade:
                    ultimo_traco = antes_cidade.rsplit(" - ", 1)[-1].strip(" ,-")
                    if ultimo_traco and not _RUA_PREFIXO_RE.match(ultimo_traco) and not _eh_numero_ou_complemento(ultimo_traco):
                        cand_b = ultimo_traco
                if not cand_b and "," in antes_cidade:
                    partes = [p.strip(" ,-") for p in antes_cidade.split(",") if p.strip(" ,-")]
                    if len(partes) >= 2:
                        ultimo = partes[-1]
                        if not _RUA_PREFIXO_RE.match(ultimo) and not _eh_numero_ou_complemento(ultimo):
                            cand_b = ultimo
                if cand_b:
                    bairro = cand_b

        if bruto:
            if _RUA_PREFIXO_RE.match(bruto) or ("," in bruto and re.search(r"\d", bruto)) or bool(cep):
                if not endereco:
                    endereco = bruto
            elif not cidade:
                cidade = sem_cep

    return LocalizacaoMaps(
        cidade=cidade[:50],
        uf=uf if len(uf) == 2 else "",
        bairro=bairro[:50],
        endereco=endereco[:140],
        cep=cep,
    )


def _normalizar_uf_nome(state: str, iso_code: str = "") -> str:
    if iso_code:
        m = re.search(r"BR-([A-Z]{2})", iso_code.upper())
        if m:
            return m.group(1)
    limpo = (state or "").strip()
    if len(limpo) == 2 and limpo.isalpha():
        return limpo.upper()
    return _UF_POR_ESTADO.get(_limpar_ascii(limpo), "")


def consultar_endereco_por_cep(cep: str, *, timeout: float = 4.0) -> Optional[LocalizacaoMaps]:
    """Consulta oficial no ViaCEP (best-effort, zero dependência externa)."""
    digitos = re.sub(r"\D+", "", cep or "")
    if len(digitos) != 8:
        return None
    url = f"https://viacep.com.br/ws/{digitos}/json/"
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read(16_384).decode("utf-8", errors="replace"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("erro"):
        return None

    bairro = str(data.get("bairro") or "").strip()[:50]
    cidade = str(data.get("localidade") or "").strip()[:50]
    uf = str(data.get("uf") or "").strip().upper()[:2]
    logradouro = str(data.get("logradouro") or "").strip()
    cep_fmt = extrair_cep(str(data.get("cep") or digitos))
    partes = [p for p in (logradouro, f"{bairro}, {cidade} - {uf}" if bairro and cidade and uf else "") if p]
    endereco = " - ".join(partes)[:140]
    if not (bairro or cidade):
        return None
    return LocalizacaoMaps(cidade=cidade, uf=uf, bairro=bairro, endereco=endereco, cep=cep_fmt)


def consultar_endereco_por_coordenadas(
    lat: float,
    lng: float,
    *,
    timeout: float = 4.0,
) -> Optional[LocalizacaoMaps]:
    """Geocodificação reversa best-effort via OpenStreetMap Nominatim em pt-BR."""
    if not _coords_validas(lat, lng):
        return None
    params = urllib.parse.urlencode(
        {
            "format": "jsonv2",
            "lat": f"{lat:.7f}",
            "lon": f"{lng:.7f}",
            "zoom": "18",
            "addressdetails": "1",
            "accept-language": "pt-BR",
        }
    )
    url = f"https://nominatim.openstreetmap.org/reverse?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read(32_768).decode("utf-8", errors="replace"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None

    addr = data.get("address")
    if not isinstance(addr, dict):
        return None

    bairro = str(
        addr.get("suburb")
        or addr.get("neighbourhood")
        or addr.get("quarter")
        or addr.get("city_district")
        or ""
    ).strip()[:50]
    cidade = str(
        addr.get("city")
        or addr.get("town")
        or addr.get("municipality")
        or addr.get("village")
        or ""
    ).strip()[:50]
    uf = _normalizar_uf_nome(str(addr.get("state") or ""), str(addr.get("ISO3166-2-lvl4") or ""))
    cep = extrair_cep(str(addr.get("postcode") or ""))
    rua = str(addr.get("road") or "").strip()
    num = str(addr.get("house_number") or "").strip()
    logradouro = f"{rua}, {num}" if rua and num else rua
    sufixo_local = f"{cidade} - {uf}" if cidade and uf else cidade
    blocos = [b for b in (logradouro, f"{bairro}, {sufixo_local}" if bairro and sufixo_local else sufixo_local) if b]
    endereco = " - ".join(blocos)[:140]
    if not (bairro or cidade):
        return None
    return LocalizacaoMaps(
        cidade=cidade,
        uf=uf,
        bairro=bairro,
        endereco=endereco,
        cep=cep,
        latitude=lat,
        longitude=lng,
    )


def resolver_localizacao_maps(
    *,
    endereco: str = "",
    cidade: str = "",
    uf: str = "",
    bairro: str = "",
    cep: str = "",
    link_maps: str = "",
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    resolver_remoto: bool = True,
    cep_lookup: Optional[Callable[[str], Optional[LocalizacaoMaps]]] = None,
    coord_lookup: Optional[Callable[[float, float], Optional[LocalizacaoMaps]]] = None,
) -> LocalizacaoMaps:
    """Combina parse local + ViaCEP + Nominatim para obter bairro/cidade reais da região do Maps."""
    parsed = extrair_localizacao_endereco(endereco, bairro_raw=bairro, endereco_raw=endereco, uf_raw=uf)
    cid_out = (cidade or "").strip() if not eh_local_placeholder(cidade) else ""
    if not cid_out and not eh_local_placeholder(parsed.cidade):
        cid_out = parsed.cidade
    bai_out = (bairro or "").strip() if not eh_local_placeholder(bairro) else ""
    if not bai_out and not eh_local_placeholder(parsed.bairro):
        bai_out = parsed.bairro
    uf_out = (uf or "").strip().upper()[:2] if len((uf or "").strip()) == 2 else parsed.uf
    cep_out = extrair_cep(cep) or parsed.cep
    end_out = _limpar_endereco_base(endereco) or parsed.endereco

    lat_out, lng_out = latitude, longitude
    if (lat_out is None or lng_out is None) and link_maps:
        url_lat, url_lng = extrair_coordenadas_url_maps(link_maps)
        if url_lat is not None and url_lng is not None:
            lat_out, lng_out = url_lat, url_lng

    if resolver_remoto and (not bai_out or not cid_out or not uf_out):
        if cep_out:
            via = (cep_lookup or consultar_endereco_por_cep)(cep_out)
            if via:
                bai_out = bai_out or via.bairro
                cid_out = cid_out or via.cidade
                uf_out = uf_out or via.uf
                cep_out = cep_out or via.cep
                if not end_out and via.endereco:
                    end_out = via.endereco
        if (not bai_out or not cid_out) and lat_out is not None and lng_out is not None:
            geo = (coord_lookup or consultar_endereco_por_coordenadas)(lat_out, lng_out)
            if geo:
                bai_out = bai_out or geo.bairro
                cid_out = cid_out or geo.cidade
                uf_out = uf_out or geo.uf
                cep_out = cep_out or geo.cep
                if not end_out and geo.endereco:
                    end_out = geo.endereco

    return LocalizacaoMaps(
        cidade=cid_out[:50],
        uf=uf_out[:2],
        bairro=bai_out[:50],
        endereco=end_out[:140],
        cep=cep_out[:16],
        latitude=lat_out,
        longitude=lng_out,
    )


def montar_atualizacoes_localizacao_maps(
    facts: Any,
    *,
    endereco_maps: Optional[str] = None,
    url_maps: Optional[str] = None,
    resolver_remoto: bool = True,
    cep_lookup: Optional[Callable[[str], Optional[LocalizacaoMaps]]] = None,
    coord_lookup: Optional[Callable[[float, float], Optional[LocalizacaoMaps]]] = None,
) -> dict[str, Any]:
    """Calcula campos seguros a atualizar em `ClientFacts` sem sobrescrever bairro/cidade reais."""
    bairro_suspeito = eh_bairro_padrao_suspeito(facts)
    cidade_suspeita = eh_cidade_padrao_suspeita(facts)
    cep_atual = extrair_cep(getattr(facts, "cep", "") or getattr(facts, "endereco_completo", ""))
    end_atual = (getattr(facts, "endereco_completo", "") or "").strip()
    url_alvo = (url_maps or getattr(facts, "link_maps", "") or "").strip()
    lat_atual = getattr(facts, "latitude", None)
    lng_atual = getattr(facts, "longitude", None)

    loc = resolver_localizacao_maps(
        endereco=endereco_maps or end_atual,
        cidade="" if cidade_suspeita else (getattr(facts, "cidade", "") or ""),
        uf=getattr(facts, "uf", "") or "",
        bairro="" if bairro_suspeito else (getattr(facts, "bairro", "") or ""),
        cep=cep_atual,
        link_maps=url_alvo,
        latitude=lat_atual,
        longitude=lng_atual,
        resolver_remoto=resolver_remoto,
        cep_lookup=cep_lookup,
        coord_lookup=coord_lookup,
    )

    updates: dict[str, Any] = {}
    if loc.latitude is not None and lat_atual is None:
        updates["latitude"] = loc.latitude
    if loc.longitude is not None and lng_atual is None:
        updates["longitude"] = loc.longitude
    if loc.cep and not (getattr(facts, "cep", None) or "").strip():
        updates["cep"] = loc.cep

    if bairro_suspeito and loc.bairro and _limpar_ascii(loc.bairro) != _limpar_ascii(getattr(facts, "bairro", "")):
        updates["bairro"] = loc.bairro
    if cidade_suspeita and loc.cidade and _limpar_ascii(loc.cidade) != _limpar_ascii(getattr(facts, "cidade", "")):
        updates["cidade"] = loc.cidade
    if loc.uf and eh_local_placeholder(getattr(facts, "uf", "")):
        updates["uf"] = loc.uf

    if endereco_maps:
        end_maps_limpo = _limpar_endereco_base(endereco_maps)[:140]
        if end_maps_limpo and (eh_local_placeholder(end_atual) or (bairro_suspeito and len(end_maps_limpo) > len(end_atual))):
            updates["endereco_completo"] = end_maps_limpo
    elif eh_local_placeholder(end_atual) and loc.endereco:
        updates["endereco_completo"] = loc.endereco

    return updates

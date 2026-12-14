"""Parser resiliente de CSV do Google Sheets adaptado a planilhas reais de prospecção."""

from __future__ import annotations

import csv
import hashlib
import io
import re
import unicodedata
import urllib.parse
from dataclasses import asdict, dataclass, field
from typing import Any, Optional

MAX_CSV_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_LEADS_ROWS = 2000

_NICHOS_ALIASES: dict[str, tuple[str, ...]] = {
    "serralheria": ("serralheria", "serralheiro", "portao", "toldo", "cobertura", "metalurgica", "metalwork"),
    "vidracaria": ("vidracaria", "vidro", "box", "esquadria", "blindex"),
    "climatizacao": ("climatizacao", "ar condicionado", "ar-condicionado", "refrigeracao", "hvac"),
    "marcenaria": ("marcenaria", "marceneiro", "moveis", "planejados"),
    "marmoraria": ("marmoraria", "marmore", "granito", "quartzo", "pedra"),
    "estetica-automotiva": ("estetica", "automotiva", "polimento", "higienizacao", "lava", "detail"),
}

_RUA_PREFIXO_RE = re.compile(
    r"^(?:\d+[a-z]?\s+)?(?:(?:r|av|estr|tv|al|rod)\.|(?:r|av|estr|tv|al|rod|rua|avenida|estrada|travessa|alameda|rodovia|viela|praca|praça|largo)\s+)",
    re.IGNORECASE,
)
_CIDADE_UF_RE = re.compile(r"([A-Za-zÀ-ÿ0-9' .-]{2,45}?)\s*[-/,]\s*([A-Za-z]{2})(?:\s*,\s*\d{5}-?\d{3})?$")


@dataclass(frozen=True)
class SheetLead:
    """Linha normalizada da planilha de prospecção pronta para a Fila de Leads."""

    lead_source_id: str
    slug_sugerido: str
    nome: str
    nicho: str
    subnicho: str = ""
    planilha_id: str = ""
    lote_prospeccao: str = ""
    telefone_bruto: str = ""
    whatsapp_e164: Optional[str] = None
    link_maps: str = ""
    cidade: str = ""
    uf: str = "SP"
    bairro: str = ""
    endereco: str = ""
    nota_google: Optional[float] = None
    total_avaliacoes: Optional[int] = None
    tem_site: str = ""
    nome_dono: str = ""
    quem_atendeu: str = ""
    valor_proposta: str = ""
    link_previa: str = ""
    ultimo_contato: str = ""
    proximo_followup: str = ""
    alerta_followup: str = ""
    status_planilha: str = ""
    observacoes: str = ""
    url_whatsapp_planilha: str = ""
    extras: dict[str, str] = field(default_factory=dict)
    ja_salvo: bool = False
    slug_local: Optional[str] = None
    status_local: Optional[str] = None
    status_venda_local: Optional[str] = None
    whatsapp_abordagem_url: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def sem_acento(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", (texto or "").strip())
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


def gerar_slug_seguro(nome: str) -> str:
    limpo = re.sub(r"[^a-z0-9]+", "-", sem_acento(nome)).strip("-")
    limpo = re.sub(r"-{2,}", "-", limpo)[:58].strip("-")
    return limpo or "lead-cliente"


def normalizar_whatsapp_br(telefone: str) -> Optional[str]:
    digitos = re.sub(r"\D+", "", telefone or "").lstrip("0")
    if len(digitos) in (10, 11):
        digitos = "55" + digitos
    return digitos if re.match(r"^55\d{10,11}$", digitos) else None


def formatar_telefone_exibicao(whatsapp_e164: Optional[str], bruto: str) -> str:
    if whatsapp_e164 and len(whatsapp_e164) in (12, 13):
        ddd, num = whatsapp_e164[2:4], whatsapp_e164[4:]
        if len(num) in (8, 9):
            corte = 5 if len(num) == 9 else 4
            return f"({ddd}) {num[:corte]}-{num[corte:]}"
    limpo = (bruto or "").strip()
    return limpo[:20] if len(limpo) >= 8 else "(11) 99999-9999"


def mapear_nicho(valor: str) -> str:
    norm = sem_acento(valor)
    for nicho_id, chaves in _NICHOS_ALIASES.items():
        if norm and (norm == nicho_id or any(k in norm for k in chaves)):
            return nicho_id
    return "serralheria"


def montar_url_whatsapp_abordagem(nome: str, cidade: str, whatsapp_e164: Optional[str]) -> Optional[str]:
    """Monta link `wa.me` seguro de 1 clique para a 1ª abordagem comercial."""
    if not whatsapp_e164 or not re.match(r"^55\d{10,11}$", whatsapp_e164):
        return None
    local = f" em {cidade}" if cidade else ""
    msg = (
        f"Olá, tudo bem? Vi a ficha da {nome}{local} no Google Maps. "
        "Posso montar uma prévia gratuita de um site profissional pra vocês verem sem compromisso?"
    )
    return f"https://wa.me/{whatsapp_e164}?text={urllib.parse.quote(msg)}"


def _decodificar_csv(raw_bytes: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return raw_bytes.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace")


def _detectar_delimitador(amostra: str) -> str:
    primeira = next((ln for ln in amostra.splitlines() if ln.strip()), "")
    if primeira.count(";") > primeira.count(","):
        return ";"
    try:
        dialeto = csv.Sniffer().sniff(amostra[:4096], delimiters=",;\t")
        if dialeto.delimiter in (",", ";", "\t"):
            return dialeto.delimiter
    except csv.Error:
        pass
    return ","


def _norm_col(col: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", sem_acento(col)).strip()


_COLUNAS_IGNORADAS = frozenset({"link google maps"})

_CABECALHOS_LEADS_EXATOS: dict[str, str] = {
    "id": "planilha_id",
    "empresa": "nome",
    "status": "status",
    "lote de prospeccao": "lote_prospeccao",
    "link da previa": "link_previa",
    "proximo follow up": "proximo_followup",
    "alerta follow up": "alerta_followup",
    "ultimo contato": "ultimo_contato",
    "nome do dono": "nome_dono",
    "whatsapp do dono": "whatsapp_dono",
    "telefone maps": "telefone",
    "valor proposta r": "valor_proposta",
    "valor proposta": "valor_proposta",
    "observacoes": "observacoes",
    "quem atendeu": "quem_atendeu",
    "tem site": "tem_site",
    "nota google": "nota_google",
    "avaliacoes": "total_avaliacoes",
    "cidade bairro": "cidade_bairro",
    "nicho": "nicho",
    "subnicho": "subnicho",
    "url whatsapp": "url_whatsapp",
    "abrir whatsapp": "url_whatsapp_fallback",
    "url google maps": "url_maps",
}


def _classificar_colunas(headers: list[str]) -> dict[str, list[int]]:
    """Mapeia colunas exclusivamente pelo nome do cabeçalho (Linha 1), nunca por índice fixo."""
    grupos: dict[str, list[int]] = {
        "planilha_id": [],
        "nome": [],
        "nome_dono": [],
        "quem_atendeu": [],
        "valor_proposta": [],
        "lote_prospeccao": [],
        "nicho": [],
        "subnicho": [],
        "whatsapp_dono": [],
        "telefone": [],
        "url_whatsapp": [],
        "url_whatsapp_fallback": [],
        "url_maps": [],
        "url_maps_fallback": [],
        "link_previa": [],
        "cidade_bairro": [],
        "uf": [],
        "bairro": [],
        "endereco": [],
        "nota_google": [],
        "total_avaliacoes": [],
        "tem_site": [],
        "ultimo_contato": [],
        "proximo_followup": [],
        "alerta_followup": [],
        "status": [],
        "observacoes": [],
    }
    for idx, raw_col in enumerate(headers):
        norm = _norm_col(raw_col)
        if not norm or norm in _COLUNAS_IGNORADAS:
            continue
        chave_exata = _CABECALHOS_LEADS_EXATOS.get(norm)
        if chave_exata:
            grupos[chave_exata].append(idx)
            continue

        # Aliases flexíveis para CSVs genéricos / planilhas legadas (sempre por nome de cabeçalho)
        if "url" in norm and any(k in norm for k in ("whatsapp", "wpp", "zap")):
            grupos["url_whatsapp"].append(idx)
        elif "lote" in norm and ("prospec" in norm or norm == "lote"):
            grupos["lote_prospeccao"].append(idx)
        elif "dono" in norm and any(k in norm for k in ("whatsapp", "zap", "tel")):
            grupos["whatsapp_dono"].append(idx)
        elif "dono" in norm and "nome" in norm:
            grupos["nome_dono"].append(idx)
        elif "quem" in norm and "atendeu" in norm:
            grupos["quem_atendeu"].append(idx)
        elif "valor" in norm and "proposta" in norm:
            grupos["valor_proposta"].append(idx)
        elif "previa" in norm and ("link" in norm or "url" in norm):
            grupos["link_previa"].append(idx)
        elif "maps" in norm or "gmaps" in norm or norm in ("link", "url"):
            if "telefone" in norm or "fone" in norm:
                grupos["telefone"].append(idx)
            else:
                grupos["url_maps_fallback"].append(idx)
        elif "subnicho" in norm:
            grupos["subnicho"].append(idx)
        elif any(k in norm for k in ("nicho", "categoria", "segmento", "ramo", "atividade")):
            grupos["nicho"].append(idx)
        elif "ultimo" in norm and "contato" in norm:
            grupos["ultimo_contato"].append(idx)
        elif "proximo" in norm and "follow" in norm:
            grupos["proximo_followup"].append(idx)
        elif "alerta" in norm and "follow" in norm:
            grupos["alerta_followup"].append(idx)
        elif any(k in norm for k in ("whatsapp", "wpp", "zap", "telefone", "celular", "fone", "tel", "contato")):
            grupos["telefone"].append(idx)
        elif "nota" in norm:
            grupos["nota_google"].append(idx)
        elif "avaliac" in norm:
            grupos["total_avaliacoes"].append(idx)
        elif "tem site" in norm or norm == "site":
            grupos["tem_site"].append(idx)
        elif any(k in norm for k in ("status", "etapa", "situacao", "funil", "estagio")):
            grupos["status"].append(idx)
        elif any(k in norm for k in ("obs", "notas", "comentario", "detalhes")):
            grupos["observacoes"].append(idx)
        elif norm in ("uf", "estado"):
            grupos["uf"].append(idx)
        elif any(k in norm for k in ("endereco", "logradouro", "rua")):
            grupos["endereco"].append(idx)
        elif norm == "bairro" or "distrito" in norm:
            grupos["bairro"].append(idx)
        elif any(k in norm for k in ("cidade", "municipio", "regiao", "local")):
            grupos["cidade_bairro"].append(idx)
        elif any(k in norm for k in ("empresa", "negocio", "razao", "cliente", "estabelecimento", "oficina", "titulo", "loja", "nome")):
            grupos["nome"].append(idx)
    return grupos


def _primeiro_valor(row: list[str], indices: list[int]) -> str:
    for idx in indices:
        if idx < len(row) and row[idx].strip():
            return row[idx].strip()
    return ""


def _extrair_url_http_segura(row: list[str], indices: list[int], *, max_len: int = 1000) -> str:
    """Retorna primeira URL `http(s)://...` segura das colunas mapeadas, ignorando textos/rótulos."""
    for idx in indices:
        if idx < len(row):
            val = row[idx].strip()
            if val.startswith(("http://", "https://")) and not any(ch in val for ch in ("\r", "\n")):
                return val[:max_len]
    return ""


def _extrair_telefone_prioritario(row: list[str], grupos: dict[str, list[int]]) -> tuple[str, Optional[str]]:
    candidatos = grupos["whatsapp_dono"] + grupos["telefone"]
    primeiro_bruto = ""
    for idx in candidatos:
        if idx >= len(row):
            continue
        bruto = row[idx].strip()
        if not bruto:
            continue
        if not primeiro_bruto:
            primeiro_bruto = bruto
        wa = normalizar_whatsapp_br(bruto)
        if wa:
            return bruto, wa
    return primeiro_bruto, None


def _extrair_localizacao(
    cidade_bairro_raw: str,
    bairro_raw: str,
    endereco_raw: str,
    uf_raw: str,
) -> tuple[str, str, str, str]:
    """Separa cidade, UF, bairro e endereço mesmo quando a coluna `Cidade / Bairro` traz a rua."""
    uf = re.sub(r"[^A-Za-z]", "", uf_raw or "").upper()[:2]
    cidade, bairro, endereco = "", (bairro_raw or "").strip(), (endereco_raw or "").strip()
    cb = (cidade_bairro_raw or "").strip()

    if cb:
        m_cuf = _CIDADE_UF_RE.search(cb)
        if m_cuf:
            if len(uf) != 2:
                uf = m_cuf.group(2).upper()
            parte_cidade = m_cuf.group(1).strip(" ,-")
            cidade = parte_cidade.rsplit(",", 1)[-1].strip() if "," in parte_cidade else parte_cidade
            antes_cidade = cb[: m_cuf.start()].strip(" ,-")
            if not bairro and " - " in antes_cidade:
                cand_b = antes_cidade.rsplit(" - ", 1)[-1].strip()
                if cand_b and not _RUA_PREFIXO_RE.match(cand_b):
                    bairro = cand_b

        if _RUA_PREFIXO_RE.match(cb) or ("," in cb and re.search(r"\d", cb)):
            if not endereco:
                endereco = cb
        elif not cidade:
            cidade = cb

    return cidade[:50], (uf if len(uf) == 2 else "SP"), bairro[:50], endereco[:140]


def _parse_float(raw: str) -> Optional[float]:
    m = re.search(r"(\d(?:[.,]\d)?)", raw or "")
    if not m:
        return None
    val = float(m.group(1).replace(",", "."))
    return val if 1.0 <= val <= 5.0 else None


def _parse_int(raw: str) -> Optional[int]:
    digs = re.sub(r"\D+", "", raw or "")
    return int(digs) if digs else None


def _prioridade_lote(lote: str) -> int:
    norm = sem_acento(lote)
    if "atrasado" in norm or "retomar" in norm:
        return 0
    if "hoje" in norm:
        return 1
    if "amanha" in norm:
        return 2
    return 3


def extrair_lotes_disponiveis(leads: list[SheetLead]) -> list[str]:
    """Lista valores distintos de `Lote de Prospecção` ordenados por prioridade diária."""
    vistos: dict[str, str] = {}
    for lead in leads:
        lote = (lead.lote_prospeccao or "").strip()
        if not lote:
            continue
        chave = " ".join(sem_acento(lote).split())
        if chave not in vistos:
            vistos[chave] = lote
    return sorted(vistos.values(), key=_prioridade_lote)


def parsear_csv_leads(raw_bytes: bytes) -> tuple[list[SheetLead], list[str]]:
    """Converte bytes de CSV (`,` ou `;`, `utf-8-sig`) em lista resiliente de `SheetLead`."""
    if not raw_bytes or len(raw_bytes) > MAX_CSV_BYTES:
        return [], []
    texto = _decodificar_csv(raw_bytes)
    leitor = csv.reader(io.StringIO(texto), delimiter=_detectar_delimitador(texto))

    cabecalhos: list[str] = []
    for row in leitor:
        if any(cell.strip() for cell in row):
            cabecalhos = [cell.strip() for cell in row]
            break
    if not cabecalhos:
        return [], []

    grupos = _classificar_colunas(cabecalhos)
    indices_mapeados = {idx for idxs in grupos.values() for idx in idxs}
    leads: list[SheetLead] = []

    for row in leitor:
        if len(leads) >= MAX_LEADS_ROWS:
            break
        if not any(cell.strip() for cell in row):
            continue

        nome = _primeiro_valor(row, grupos["nome"])
        if len(nome) < 2:
            continue

        tel_bruto, wa_e164 = _extrair_telefone_prioritario(row, grupos)
        link_maps = _extrair_url_http_segura(row, grupos["url_maps"], max_len=1000) or _extrair_url_http_segura(
            row, grupos["url_maps_fallback"], max_len=1000
        )
        url_wpp_planilha = _extrair_url_http_segura(
            row, grupos["url_whatsapp"], max_len=4000
        ) or _extrair_url_http_segura(row, grupos["url_whatsapp_fallback"], max_len=4000)
        cidade, uf, bairro, endereco = _extrair_localizacao(
            _primeiro_valor(row, grupos["cidade_bairro"]),
            _primeiro_valor(row, grupos["bairro"]),
            _primeiro_valor(row, grupos["endereco"]),
            _primeiro_valor(row, grupos["uf"]),
        )
        nicho = mapear_nicho(_primeiro_valor(row, grupos["nicho"]))
        subnicho = _primeiro_valor(row, grupos["subnicho"])
        nota_google = _parse_float(_primeiro_valor(row, grupos["nota_google"]))
        total_av = _parse_int(_primeiro_valor(row, grupos["total_avaliacoes"]))

        extras: dict[str, str] = {}
        for idx, col_nome in enumerate(cabecalhos):
            if idx not in indices_mapeados and idx < len(row):
                v = row[idx].strip()
                if col_nome and v and _norm_col(col_nome) not in _COLUNAS_IGNORADAS:
                    extras[col_nome] = v

        chave_id = link_maps.lower() if link_maps else f"{sem_acento(nome)}|{wa_e164 or tel_bruto}|{sem_acento(cidade)}"
        lead_id = "sheet_" + hashlib.sha256(chave_id.encode("utf-8")).hexdigest()[:16]
        url_wpp_final = url_wpp_planilha or montar_url_whatsapp_abordagem(nome[:60], cidade, wa_e164)

        leads.append(
            SheetLead(
                lead_source_id=lead_id,
                slug_sugerido=gerar_slug_seguro(nome),
                nome=nome[:60],
                nicho=nicho,
                subnicho=subnicho[:60],
                planilha_id=_primeiro_valor(row, grupos["planilha_id"])[:40],
                lote_prospeccao=_primeiro_valor(row, grupos["lote_prospeccao"])[:100],
                telefone_bruto=tel_bruto[:30],
                whatsapp_e164=wa_e164,
                link_maps=link_maps,
                cidade=cidade,
                uf=uf,
                bairro=bairro,
                endereco=endereco,
                nota_google=nota_google,
                total_avaliacoes=total_av,
                tem_site=_primeiro_valor(row, grupos["tem_site"])[:30],
                nome_dono=_primeiro_valor(row, grupos["nome_dono"])[:60],
                quem_atendeu=_primeiro_valor(row, grupos["quem_atendeu"])[:60],
                valor_proposta=_primeiro_valor(row, grupos["valor_proposta"])[:40],
                link_previa=_primeiro_valor(row, grupos["link_previa"])[:240],
                ultimo_contato=_primeiro_valor(row, grupos["ultimo_contato"])[:40],
                proximo_followup=_primeiro_valor(row, grupos["proximo_followup"])[:40],
                alerta_followup=_primeiro_valor(row, grupos["alerta_followup"])[:40],
                status_planilha=_primeiro_valor(row, grupos["status"])[:40],
                observacoes=_primeiro_valor(row, grupos["observacoes"])[:400],
                url_whatsapp_planilha=url_wpp_planilha,
                extras=extras,
                whatsapp_abordagem_url=url_wpp_final,
            )
        )

    return leads, cabecalhos

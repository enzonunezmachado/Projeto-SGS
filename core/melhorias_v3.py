"""Helpers puros das melhorias de produção do Projeto-SGS (v3, cache e deploy).

Mantém lógica determinística sem dependências externas obrigatórias:
- Normalização de CNPJ e CEP
- Monograma SVG de fallback para empresas sem logo
- Query do Google Maps (override ou endereço + CEP)
- Cidades vizinhas reais para o qualificador de orçamento (#orcamento)
- Reforço de autoridade (`anos_experiencia`) no Hero e Barra de Confiança
- Sincronização de `cache/<slug>_copy.json` ao alterar nome/cidade/bairro
- Extração de URLs (preview + domínio principal) do Cloudflare Pages
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

_STOPWORDS_MONOGRAMA = frozenset(
    {
        "de",
        "da",
        "do",
        "dos",
        "das",
        "e",
        "em",
        "na",
        "no",
        "nas",
        "nos",
        "para",
        "com",
        "por",
        "a",
        "o",
        "as",
        "os",
        "geral",
        "gerais",
    }
)

_TERMOS_GENERICOS_MONOGRAMA = frozenset(
    {
        "serralheria",
        "metalurgica",
        "clinica",
        "consultorio",
        "oficina",
        "mecanica",
        "auto",
        "vidracaria",
        "marcenaria",
        "marmoraria",
        "calhas",
        "construtora",
        "engenharia",
        "eletrica",
        "hidraulica",
        "climatizacao",
        "dedetizadora",
        "desentupidora",
        "funilaria",
        "estetica",
        "barbearia",
        "salao",
        "atelier",
        "atelie",
        "estudio",
        "studio",
        "comercio",
        "servicos",
        "servico",
        "prestacao",
        "solucoes",
        "ltda",
        "me",
        "epp",
        "eireli",
        "sa",
    }
)

_CIDADES_VIZINHAS_BR: dict[str, tuple[str, ...]] = {
    "embu das artes": ("Taboão da Serra", "Itapecerica da Serra", "Cotia"),
    "taboao da serra": ("Embu das Artes", "São Paulo (Zona Sul)", "Itapecerica da Serra"),
    "itapecerica da serra": ("Embu das Artes", "Taboão da Serra", "Cotia"),
    "cotia": ("Embu das Artes", "Vargem Grande Paulista", "Barueri"),
    "sao paulo": ("Guarulhos", "Osasco", "Santo André"),
    "guarulhos": ("São Paulo", "Arujá", "Mairiporã"),
    "osasco": ("Barueri", "Carapicuíba", "São Paulo"),
    "barueri": ("Santana de Parnaíba", "Osasco", "Jandira"),
    "campinas": ("Valinhos", "Vinhedo", "Paulínia"),
    "santo andre": ("São Bernardo do Campo", "São Caetano do Sul", "Mauá"),
    "sao bernardo do campo": ("Santo André", "Diadema", "São Caetano do Sul"),
    "curitiba": ("São José dos Pinhais", "Colombo", "Pinhais"),
    "belo horizonte": ("Contagem", "Betim", "Nova Lima"),
    "rio de janeiro": ("Niterói", "Duque de Caxias", "Nova Iguaçu"),
    "porto alegre": ("Canoas", "Gravataí", "Cachoeirinha"),
    "sorocaba": ("Votorantim", "Itu", "Araçoiaba da Serra"),
    "jundiai": ("Várzea Paulista", "Campo Limpo Paulista", "Itupeva"),
    "santos": ("São Vicente", "Guarujá", "Praia Grande"),
    "ribeirao preto": ("Sertãozinho", "Cravinhos", "Jardinópolis"),
    "sao jose dos campos": ("Jacareí", "Taubaté", "Caçapava"),
}

_PAGES_DEV_URL_RE = re.compile(r"https://[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*\.pages\.dev\b")


def _normalizar_ascii(texto: str) -> str:
    decomposed = unicodedata.normalize("NFKD", texto or "")
    sem_acento = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", sem_acento).strip().lower()


def normalizar_cnpj(valor: Optional[str]) -> Optional[str]:
    """Normaliza CNPJ para XX.XXX.XXX/XXXX-XX quando contém 14 dígitos."""
    if valor is None:
        return None
    texto = str(valor).strip()
    if not texto:
        return None
    digitos = re.sub(r"\D+", "", texto)
    if len(digitos) == 14:
        return f"{digitos[:2]}.{digitos[2:5]}.{digitos[5:8]}/{digitos[8:12]}-{digitos[12:]}"
    return texto[:24]


def normalizar_cep(valor: Optional[str]) -> Optional[str]:
    """Normaliza CEP para XXXXX-XXX quando contém 8 dígitos."""
    if valor is None:
        return None
    texto = str(valor).strip()
    if not texto:
        return None
    digitos = re.sub(r"\D+", "", texto)
    if len(digitos) == 8:
        return f"{digitos[:5]}-{digitos[5:]}"
    return texto[:16]


def gerar_sigla_monograma(nome_empresa: str) -> str:
    """Extrai sigla/iniciais curtas (2 a 3 caracteres) para o monograma SVG de fallback."""
    bruto = (nome_empresa or "").strip()
    if not bruto:
        return "SG"

    tokens = [t for t in re.findall(r"[A-Za-zÀ-ÿ0-9]+", bruto) if t]
    significativos: list[str] = []
    for tok in tokens:
        chave = _normalizar_ascii(tok)
        if chave in _STOPWORDS_MONOGRAMA or chave in _TERMOS_GENERICOS_MONOGRAMA:
            continue
        significativos.append(tok)

    if not significativos:
        letras = "".join(ch for ch in bruto if ch.isalnum())
        return (letras[:2] or "SG").upper()

    if len(significativos) == 1:
        unico = significativos[0].upper()
        if len(unico) <= 3:
            return unico
        return unico[:2]

    primeiro = significativos[0].upper()
    if len(primeiro) <= 3 and significativos[0].isupper():
        return primeiro

    return (significativos[0][0] + significativos[1][0]).upper()


def montar_endereco_exibicao(facts: Any) -> str:
    """Inclui o CEP no endereço exibido caso esteja preenchido e ainda não conste no texto."""
    endereco = (getattr(facts, "endereco_completo", "") or "").strip()
    cep = normalizar_cep(getattr(facts, "cep", None))
    if not cep:
        return endereco
    cep_digitos = re.sub(r"\D+", "", cep)
    end_digitos = re.sub(r"\D+", "", endereco)
    if cep in endereco or (cep_digitos and cep_digitos in end_digitos):
        return endereco
    return f"{endereco} · CEP {cep}" if endereco else f"CEP {cep}"


def montar_query_mapa(facts: Any) -> str:
    """Resolve a query usada no Google Maps (override explícito ou empresa + endereço/CEP)."""
    override = (getattr(facts, "map_query_override", None) or "").strip()
    if override:
        return override
    nome = (getattr(facts, "nome_empresa", "") or "").strip()
    endereco = montar_endereco_exibicao(facts)
    if nome and endereco:
        return f"{nome}, {endereco}"
    return endereco or nome


def resolver_cidades_qualificador(facts: Any) -> list[str]:
    """Retorna lista ordenada de cidades rápidas (principal + vizinhas reais) para #orcamento."""
    cidade_principal = (getattr(facts, "cidade", "") or "").strip()
    extras = list(getattr(facts, "cidades_atendidas", None) or [])

    resultado: list[str] = []
    vistos: set[str] = set()

    def _adicionar(nome: str) -> None:
        limpo = (nome or "").strip()
        if not limpo:
            return
        chave = _normalizar_ascii(limpo)
        if chave in vistos:
            return
        vistos.add(chave)
        resultado.append(limpo)

    _adicionar(cidade_principal)
    for item in extras:
        _adicionar(str(item))

    if len(resultado) < 4 and cidade_principal:
        for vizinha in _CIDADES_VIZINHAS_BR.get(_normalizar_ascii(cidade_principal), ()):
            _adicionar(vizinha)
            if len(resultado) >= 4:
                break

    return resultado[:4]


def calcular_ano_fundacao(
    anos_experiencia: Optional[int],
    *,
    ano_atual: Optional[int] = None,
) -> Optional[int]:
    """Calcula o ano aproximado de fundação a partir de anos_experiencia."""
    if not anos_experiencia or int(anos_experiencia) <= 0:
        return None
    base = int(ano_atual) if ano_atual is not None else datetime.now().year
    ano = base - int(anos_experiencia)
    return ano if ano >= 1900 else None


def enriquecer_hero_com_experiencia(
    copy: Any,
    facts: Any,
    *,
    ano_atual: Optional[int] = None,
) -> Any:
    """Reforça autoridade de `anos_experiencia` no eyebrow e subtítulo do Hero."""
    anos = getattr(facts, "anos_experiencia", None)
    if not anos or int(anos) <= 0:
        return copy

    anos_int = int(anos)
    ano_fundacao = calcular_ano_fundacao(anos_int, ano_atual=ano_atual)
    cidade = (getattr(facts, "cidade", "") or "").strip()
    uf = (getattr(facts, "uf", "") or "").strip().upper()
    local = f"{cidade} - {uf}" if cidade and uf else cidade

    hero = getattr(copy, "hero", None)
    if hero is None:
        return copy

    eyebrow_atual = (getattr(hero, "eyebrow", "") or "").strip()
    sub_atual = (getattr(hero, "subheadline", "") or "").strip()

    eyebrow_novo = eyebrow_atual
    eyebrow_norm = _normalizar_ascii(eyebrow_atual)
    if str(anos_int) not in eyebrow_atual and "desde" not in eyebrow_norm:
        if ano_fundacao and local:
            candidato = f"Desde {ano_fundacao} em {local} · +{anos_int} anos de tradição"
            if len(candidato) > 88:
                candidato = f"Desde {ano_fundacao} em {cidade} · +{anos_int} anos"
            eyebrow_novo = candidato[:88]
        elif ano_fundacao:
            eyebrow_novo = f"Desde {ano_fundacao} · +{anos_int} anos de tradição"
        else:
            eyebrow_novo = f"+{anos_int} anos de experiência em {local}" if local else f"+{anos_int} anos de experiência"

    sub_novo = sub_atual
    sub_norm = _normalizar_ascii(sub_atual)
    if str(anos_int) not in sub_atual and "anos" not in sub_norm:
        prefixo = f"Há mais de {anos_int} anos entregando qualidade."
        if sub_atual:
            primeira_min = (
                sub_atual[0].lower() + sub_atual[1:]
                if len(sub_atual) > 1 and sub_atual[0].isupper() and not sub_atual[:2].isupper()
                else sub_atual
            )
            combinado = f"Há mais de {anos_int} anos entregando {primeira_min}"
            if len(combinado) <= 215:
                sub_novo = combinado
            else:
                sub_novo = f"{prefixo} {sub_atual}"[:215].rstrip(" ,;:-") + "."
        else:
            sub_novo = prefixo

    if eyebrow_novo == eyebrow_atual and sub_novo == sub_atual:
        return copy

    if hasattr(hero, "model_copy") and hasattr(copy, "model_copy"):
        novo_hero = hero.model_copy(update={"eyebrow": eyebrow_novo, "subheadline": sub_novo})
        return copy.model_copy(update={"hero": novo_hero})

    hero.eyebrow = eyebrow_novo
    hero.subheadline = sub_novo
    return copy


def _substituir_ci(texto: str, antigo: str, novo: str) -> str:
    if not texto or not antigo or not novo or antigo.strip().lower() == novo.strip().lower():
        return texto
    return re.sub(re.escape(antigo.strip()), lambda _m: novo.strip(), texto, flags=re.IGNORECASE)


def _gravar_json_atomico(caminho: Path, payload: dict[str, Any]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_suffix(caminho.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, caminho)


def sincronizar_cache_copy_ao_editar(
    slug: str,
    anterior: Any,
    novo: Any,
    *,
    base_dir: Path,
) -> bool:
    """Atualiza seo.title, seo.description e hero.eyebrow em cache/<slug>_copy.json ao editar nome/cidade/bairro."""
    if anterior is None or novo is None:
        return False

    nome_ant = (getattr(anterior, "nome_empresa", "") or "").strip()
    nome_nov = (getattr(novo, "nome_empresa", "") or "").strip()
    cid_ant = (getattr(anterior, "cidade", "") or "").strip()
    cid_nov = (getattr(novo, "cidade", "") or "").strip()
    bai_ant = (getattr(anterior, "bairro", "") or "").strip()
    bai_nov = (getattr(novo, "bairro", "") or "").strip()
    uf_nov = (getattr(novo, "uf", "") or "").strip().upper()

    mudou_nome = nome_ant.lower() != nome_nov.lower()
    mudou_cidade = cid_ant.lower() != cid_nov.lower()
    mudou_bairro = bai_ant.lower() != bai_nov.lower()
    if not (mudou_nome or mudou_cidade or mudou_bairro):
        return False

    cache_path = base_dir / "cache" / f"{slug}_copy.json"
    if not cache_path.is_file():
        return False

    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    if not isinstance(data, dict):
        return False

    pares: list[tuple[str, str]] = []
    if mudou_nome:
        pares.append((nome_ant, nome_nov))
    if mudou_cidade:
        pares.append((cid_ant, cid_nov))
    if mudou_bairro:
        pares.append((bai_ant, bai_nov))

    def _aplicar(texto: str) -> str:
        atual = texto
        for old_v, new_v in pares:
            atual = _substituir_ci(atual, old_v, new_v)
        return atual

    alterado = False
    seo = data.get("seo")
    if isinstance(seo, dict):
        title_ant = str(seo.get("title") or "")
        title_nov = _aplicar(title_ant)
        if mudou_nome and nome_nov and _normalizar_ascii(nome_nov) not in _normalizar_ascii(title_nov):
            sufixo = f" | {cid_nov} - {uf_nov}" if cid_nov and uf_nov else (f" | {cid_nov}" if cid_nov else "")
            title_nov = f"{nome_nov}{sufixo}"
        elif mudou_cidade and cid_nov and _normalizar_ascii(cid_nov) not in _normalizar_ascii(title_nov):
            base_t = title_nov.split("|")[0].strip() if "|" in title_nov else (nome_nov or title_nov)
            title_nov = f"{base_t} | {cid_nov}"
        if len(title_nov) < 25 and nome_nov and cid_nov:
            title_nov = f"{nome_nov} | Atendimento em {cid_nov}"
        title_nov = title_nov[:60].rstrip(" |-·")
        if title_nov != title_ant:
            seo["title"] = title_nov
            alterado = True

        desc_ant = str(seo.get("description") or "")
        desc_nov = _aplicar(desc_ant)
        if len(desc_nov) > 155:
            desc_nov = desc_nov[:154].rstrip(" ,;:-") + "."
        if desc_nov != desc_ant:
            seo["description"] = desc_nov
            alterado = True

    hero = data.get("hero")
    if isinstance(hero, dict):
        eyebrow_ant = str(hero.get("eyebrow") or "")
        eyebrow_nov = _aplicar(eyebrow_ant)
        if mudou_cidade and cid_nov and _normalizar_ascii(cid_nov) not in _normalizar_ascii(eyebrow_nov):
            eyebrow_nov = f"{nome_nov} em {cid_nov} - {uf_nov}" if uf_nov else f"{nome_nov} em {cid_nov}"
        if eyebrow_nov != eyebrow_ant:
            hero["eyebrow"] = eyebrow_nov[:88]
            alterado = True

    def _substituir_bairro_seguro(texto: str, antigo: str, novo: str) -> str:
        if not texto or not antigo or not novo or antigo.strip().lower() == novo.strip().lower():
            return texto
        return re.sub(rf"\b{re.escape(antigo.strip())}\b", lambda _m: novo.strip(), texto, flags=re.IGNORECASE)

    def _propagar_em_obj(obj: Any, antigo: str, novo: str) -> bool:
        mudou = False
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k in ("layout", "paleta_preferida", "icone", "slug", "seo", "hero"):
                    continue
                if isinstance(v, str):
                    nv = _substituir_bairro_seguro(v, antigo, novo)
                    if nv != v:
                        obj[k] = nv
                        mudou = True
                elif isinstance(v, (dict, list)):
                    mudou = _propagar_em_obj(v, antigo, novo) or mudou
        elif isinstance(obj, list):
            for idx, item in enumerate(obj):
                if isinstance(item, str):
                    nv = _substituir_bairro_seguro(item, antigo, novo)
                    if nv != item:
                        obj[idx] = nv
                        mudou = True
                elif isinstance(item, (dict, list)):
                    mudou = _propagar_em_obj(item, antigo, novo) or mudou
        return mudou

    if isinstance(hero, dict) and mudou_bairro and bai_ant and bai_nov:
        for campo_h, limite_h in (("headline", 80), ("subheadline", 215)):
            val_ant = str(hero.get(campo_h) or "")
            val_nov = _substituir_bairro_seguro(val_ant, bai_ant, bai_nov)
            if val_nov != val_ant:
                hero[campo_h] = val_nov[:limite_h]
                alterado = True
    if mudou_bairro and bai_ant and bai_nov:
        alterado = _propagar_em_obj(data, bai_ant, bai_nov) or alterado
    if mudou_cidade and cid_ant and cid_nov:
        alterado = _propagar_em_obj(data, cid_ant, cid_nov) or alterado

    if alterado:
        _gravar_json_atomico(cache_path, data)
    return alterado


def extrair_urls_deploy_cloudflare(
    saida: str,
    project_name: str,
    *,
    modo_subpasta: bool = False,
    slug: str = "",
) -> dict[str, str]:
    """Extrai preview_url (hash.projeto.pages.dev) e dominio_principal (projeto.pages.dev)."""
    dominio_principal = f"https://{project_name}.pages.dev"
    urls = _PAGES_DEV_URL_RE.findall(saida or "")
    preview_url = urls[-1].rstrip("/") if urls else dominio_principal

    if modo_subpasta and slug:
        deploy_url = f"{dominio_principal}/{slug}/"
        preview_final = f"{preview_url}/{slug}/"
    else:
        deploy_url = dominio_principal
        preview_final = preview_url

    return {
        "deploy_url": deploy_url,
        "preview_url": preview_final,
        "dominio_principal": dominio_principal,
    }

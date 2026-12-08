"""Direção de Arte IA + Memória Anti-Repetição por Cidade/Nicho (Motor v3 — Etapa 6).

Conecta o catálogo nomeado de 4 DNAs + 24 variantes à chamada única do Gemini
(mantendo 100% de cache e retrocompatibilidade) e impede que dois concorrentes
da mesma cidade e nicho recebam a mesma composição visual.
"""

from __future__ import annotations

import hashlib
import json
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from core.builder import BASE_DIR
from core.catalogo_v3 import (
    ORDEM_AVALIACOES_V3,
    ORDEM_GALERIAS_V3,
    ORDEM_HEADERS_V3,
    ORDEM_HEROES_V3,
    ORDEM_QUALIFICADORES_V3,
    ORDEM_RODAPES_V3,
    ORDEM_SERVICOS_V3,
    obter_avaliacoes_v3,
    obter_galeria_v3,
    obter_header_v3,
    obter_hero_v3,
    obter_qualificador_v3,
    obter_rodape_v3,
    obter_servicos_v3,
)
from core.compositor_v3 import (
    ORDENS_VALIDAS_V3,
    carregar_proibidos_v3,
    combinacao_eh_proibida,
    sortear_design_v3,
    validar_anti_frankenstein,
)
from core.dna import DNAS_V3, ORDEM_DNAS_V3
from core.schemas import ClientFacts
from core.schemas_v3 import BlocosV3, DNAId, DesignV3Config, DirecaoArteV3AI, OrdemSecoesV3

MEMORIA_REL_PATH = Path("config") / "memoria_composicoes_v3.json"
MAX_REGISTROS_MEMORIA = 250


def _normalizar_chave(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", (texto or "").strip())
    sem_acento = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return " ".join(sem_acento.lower().split())


def _caminho_memoria(base_dir: Path = BASE_DIR) -> Path:
    return Path(base_dir) / MEMORIA_REL_PATH


def carregar_memoria_v3(base_dir: Path = BASE_DIR) -> list[dict[str, Any]]:
    """Carrega histórico de composições v3 geradas por cidade/nicho."""
    path = _caminho_memoria(base_dir)
    if not path.is_file():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if isinstance(raw, dict) and isinstance(raw.get("registros"), list):
        return [r for r in raw["registros"] if isinstance(r, dict)]
    if isinstance(raw, list):
        return [r for r in raw if isinstance(r, dict)]
    return []


def _salvar_memoria_v3(registros: list[dict[str, Any]], base_dir: Path = BASE_DIR) -> None:
    path = _caminho_memoria(base_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    payload = {"versao": 1, "registros": registros[-MAX_REGISTROS_MEMORIA:]}
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def registrar_composicao_v3(
    facts: ClientFacts,
    design: DesignV3Config,
    *,
    base_dir: Path = BASE_DIR,
) -> dict[str, Any]:
    """Registra (ou atualiza por slug) a composição ativa na memória anti-repetição."""
    registros = carregar_memoria_v3(base_dir)
    registros = [r for r in registros if r.get("slug") != facts.slug]

    novo = {
        "slug": facts.slug,
        "nicho": _normalizar_chave(facts.nicho),
        "cidade": _normalizar_chave(facts.cidade),
        "uf": (facts.uf or "").strip().upper(),
        "dna": design.dna,
        "ordem": design.ordem,
        "header": obter_header_v3(design.blocos.header).id,
        "hero": obter_hero_v3(design.blocos.hero).id,
        "servicos": obter_servicos_v3(design.blocos.servicos).id,
        "galeria": obter_galeria_v3(design.blocos.galeria).id,
        "avaliacoes": obter_avaliacoes_v3(design.blocos.avaliacoes).id,
        "qualificador": obter_qualificador_v3(design.blocos.qualificador).id,
        "rodape": obter_rodape_v3(design.blocos.rodape).id,
        "seed": design.seed,
        "atualizado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    registros.append(novo)
    _salvar_memoria_v3(registros, base_dir=base_dir)
    return novo


def listar_composicoes_recentes(
    nicho: str,
    cidade: str,
    *,
    base_dir: Path = BASE_DIR,
    excluir_slug: Optional[str] = None,
    limite: int = 6,
) -> list[dict[str, Any]]:
    """Retorna composições recentes do mesmo nicho e cidade (mais novas primeiro)."""
    nicho_k = _normalizar_chave(nicho)
    cidade_k = _normalizar_chave(cidade)
    encontrados = [
        r
        for r in carregar_memoria_v3(base_dir)
        if r.get("nicho") == nicho_k
        and r.get("cidade") == cidade_k
        and (not excluir_slug or r.get("slug") != excluir_slug)
    ]
    encontrados.reverse()
    return encontrados[: max(1, limite)]


def montar_bloco_direcao_arte_prompt(
    facts: ClientFacts,
    *,
    qtd_fotos: int = 0,
    base_dir: Path = BASE_DIR,
) -> str:
    """Gera bloco compacto de direção de arte + anti-repetição para a chamada única do Gemini."""
    recentes = listar_composicoes_recentes(
        facts.nicho, facts.cidade, base_dir=base_dir, excluir_slug=facts.slug, limite=5
    )
    dnas_usados = [str(r.get("dna")) for r in recentes if r.get("dna")]
    heroes_usados = [str(r.get("hero")) for r in recentes if r.get("hero")]
    servicos_usados = [str(r.get("servicos")) for r in recentes if r.get("servicos")]

    linhas = [
        "## DIREÇÃO DE ARTE MODULAR (MOTOR V3 — CAMPO OPCIONAL direcao_arte_v3)",
        "Escolha uma composição harmônica usando EXCLUSIVAMENTE os IDs exatos do catálogo abaixo:",
        f"- dna: {', '.join(ORDEM_DNAS_V3)}",
        f"- header: {', '.join(ORDEM_HEADERS_V3)}",
        f"- hero: {', '.join(ORDEM_HEROES_V3)}",
        f"- servicos: {', '.join(ORDEM_SERVICOS_V3)}",
        f"- galeria: {', '.join(ORDEM_GALERIAS_V3)}",
        f"- avaliacoes: {', '.join(ORDEM_AVALIACOES_V3)}",
        f"- qualificador: {', '.join(ORDEM_QUALIFICADORES_V3)}",
        f"- rodape: {', '.join(ORDEM_RODAPES_V3)}",
        f"- ordem: {', '.join(ORDENS_VALIDAS_V3)} (A=clássica, B=prova social no topo, C=orçamento no topo)",
        f"- fotos disponíveis deste cliente: {qtd_fotos} (se < 4, evite hero_mosaico_obra).",
    ]
    if recentes:
        linhas.append(
            "## TRAVA ANTI-REPETIÇÃO (CONCORRENTES RECENTES NA MESMA CIDADE E NICHO)"
        )
        linhas.append(
            f"- DNAs já usados recentemente em {facts.cidade}/{facts.nicho}: {', '.join(dnas_usados) or 'nenhum'}."
        )
        linhas.append(
            f"- Heroes já usados recentemente: {', '.join(heroes_usados) or 'nenhum'}."
        )
        linhas.append(
            f"- Serviços já usados recentemente: {', '.join(servicos_usados) or 'nenhum'}."
        )
        linhas.append(
            "EVITE repetir o mesmo DNA e o mesmo Hero dos concorrentes acima para que cada empresa tenha visual próprio."
        )
    return "\n".join(linhas)


def _seed_deterministica_slug(slug: str) -> int:
    digest = hashlib.sha256(slug.encode("utf-8")).hexdigest()[:8]
    return (int(digest, 16) % 890_000) + 10_000


def _colide_com_concorrente(design: DesignV3Config, recentes: list[dict[str, Any]]) -> bool:
    if not recentes:
        return False
    dnas_recentes = {str(r.get("dna")) for r in recentes[:3] if r.get("dna")}
    pares_recentes = {
        (str(r.get("dna")), str(r.get("hero")))
        for r in recentes
        if r.get("dna") and r.get("hero")
    }
    hero_id = obter_hero_v3(design.blocos.hero).id
    if (design.dna, hero_id) in pares_recentes:
        return True
    if len(dnas_recentes) < len(ORDEM_DNAS_V3) and design.dna in dnas_recentes:
        return True
    return False


def resolver_design_inicial_v3(
    facts: ClientFacts,
    sugestao_ia: Optional[DirecaoArteV3AI] = None,
    *,
    hero_image_abs: Optional[Path] = None,
    qtd_fotos_galeria: int = 0,
    base_dir: Path = BASE_DIR,
    validar_midia_hero: bool = True,
) -> DesignV3Config:
    """Resolve a composição inicial v3 combinando sugestão da IA, anti-Frankenstein e anti-repetição."""
    proibidos = carregar_proibidos_v3(base_dir)
    recentes = listar_composicoes_recentes(
        facts.nicho, facts.cidade, base_dir=base_dir, excluir_slug=facts.slug, limite=6
    )
    seed_base = _seed_deterministica_slug(facts.slug)

    # 1. Tenta aproveitar integralmente a sugestão nomeada da IA se ela for válida e inédita
    if sugestao_ia is not None and sugestao_ia.dna in DNAS_V3:
        ordem_ia: OrdemSecoesV3 = (
            sugestao_ia.ordem if sugestao_ia.ordem in ORDENS_VALIDAS_V3 else "A"
        )
        candidato_ia = DesignV3Config(
            dna=sugestao_ia.dna,
            seed=seed_base,
            logo_modo="auto",
            blocos=BlocosV3(
                header=obter_header_v3(sugestao_ia.header).id,
                hero=obter_hero_v3(sugestao_ia.hero).id,
                servicos=obter_servicos_v3(sugestao_ia.servicos).id,
                galeria=obter_galeria_v3(sugestao_ia.galeria).id,
                avaliacoes=obter_avaliacoes_v3(sugestao_ia.avaliacoes).id,
                qualificador=obter_qualificador_v3(sugestao_ia.qualificador).id,
                rodape=obter_rodape_v3(sugestao_ia.rodape).id,
            ),
            ordem=ordem_ia,
        )
        ok_af, _ = validar_anti_frankenstein(
            candidato_ia,
            hero_image_abs=hero_image_abs,
            qtd_fotos_galeria=qtd_fotos_galeria,
            validar_midia_hero=validar_midia_hero,
        )
        if (
            ok_af
            and not combinacao_eh_proibida(candidato_ia, proibidos)
            and not _colide_com_concorrente(candidato_ia, recentes)
        ):
            return candidato_ia

    # 2. Caso ausente, inválida ou repetida de concorrente vizinho, sorteia DNA inédito na cidade/nicho
    dnas_usados = {str(r.get("dna")) for r in recentes[:3] if r.get("dna")}
    dnas_livres: list[DNAId] = [d for d in ORDEM_DNAS_V3 if d not in dnas_usados]
    dna_preferido: Optional[DNAId] = None
    if dnas_livres:
        dna_preferido = dnas_livres[seed_base % len(dnas_livres)]

    melhor: Optional[DesignV3Config] = None
    for tentativa in range(24):
        cand = sortear_design_v3(
            seed=seed_base + tentativa * 137,
            hero_image_abs=hero_image_abs,
            qtd_fotos_galeria=qtd_fotos_galeria,
            proibidos=proibidos,
            dna_forcado=dna_preferido if tentativa < 12 else None,
            validar_midia_hero=validar_midia_hero,
        )
        if melhor is None:
            melhor = cand
        if not _colide_com_concorrente(cand, recentes):
            return cand

    return melhor or DesignV3Config(dna=dna_preferido or "clean", seed=seed_base)

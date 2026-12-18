"""Utilitários puros de edição segura da copy estruturada no Estúdio Pós-Venda (Fase 4).

Permite carregar, editar e salvar `cache/<slug>_copy.json` localmente sem chamar
a API do Gemini, garantindo conformidade estrita com o schema Pydantic `SiteCopyAI`.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from core.ai_writer import carregar_copy_cache
from core.copy_sanitizer import VALID_ICONS, sanitizar_payload, validar_copy_completa
from core.schemas import ClientFacts, NicheConfig, SiteCopyAI


def carregar_ou_sintetizar_copy(
    slug: str,
    facts: ClientFacts,
    niche_config: NicheConfig,
    *,
    cache_dir: Path,
) -> tuple[SiteCopyAI, bool]:
    """Retorna `(SiteCopyAI, veio_do_cache)` usando o cache local ou síntese determinística."""
    existente = carregar_copy_cache(slug, cache_dir=cache_dir)
    if existente is not None:
        return existente, True

    payload_base, _ = sanitizar_payload({}, facts, niche_config)
    return validar_copy_completa(payload_base, niche_config), False


def _texto_limpo(val: Any) -> str:
    if val is None:
        return ""
    return " ".join(str(val).split()).strip()


def _aplicar_servicos_editados(
    payload: dict[str, Any],
    edicao: dict[str, Any],
    facts: ClientFacts,
) -> None:
    """Atualiza os cards de serviço na copy preservando ícones válidos e limites do schema."""
    cards_raw = edicao.get("servicos_cards")
    if isinstance(cards_raw, list) and cards_raw:
        existentes = payload.get("servicos") if isinstance(payload.get("servicos"), list) else []
        novos: list[dict[str, Any]] = []
        for idx, item in enumerate(cards_raw[:6]):
            if not isinstance(item, dict):
                continue
            titulo = _texto_limpo(item.get("titulo"))
            if not titulo:
                continue
            antigo = existentes[idx] if idx < len(existentes) and isinstance(existentes[idx], dict) else {}
            desc = _texto_limpo(item.get("descricao")) or _texto_limpo(antigo.get("descricao"))
            destaque = _texto_limpo(item.get("destaque_tecnico")) or _texto_limpo(antigo.get("destaque_tecnico"))
            icone = _texto_limpo(item.get("icone")) or _texto_limpo(antigo.get("icone")) or "wrench"
            if icone not in VALID_ICONS:
                icone = "wrench"
            novos.append(
                {
                    "titulo": titulo,
                    "descricao": desc
                    or f"Execução completa de {titulo.lower()} sob medida com material reforçado e instalação.",
                    "destaque_tecnico": destaque or "Sob medida com garantia",
                    "icone": icone,
                }
            )
        if len(novos) >= 3:
            payload["servicos"] = novos
            return

    if edicao.get("sincronizar_servicos_brutos") and facts.servicos_brutos:
        existentes = payload.get("servicos") if isinstance(payload.get("servicos"), list) else []
        novos = []
        for idx, nome in enumerate(facts.servicos_brutos[:6]):
            antigo = existentes[idx] if idx < len(existentes) and isinstance(existentes[idx], dict) else {}
            novos.append(
                {
                    "titulo": nome,
                    "descricao": _texto_limpo(antigo.get("descricao"))
                    or f"Execução completa de {nome.lower()} com material reforçado e instalação agendada.",
                    "destaque_tecnico": _texto_limpo(antigo.get("destaque_tecnico")) or "Medição e garantia técnica",
                    "icone": antigo.get("icone") if antigo.get("icone") in VALID_ICONS else "wrench",
                }
            )
        if len(novos) >= 3:
            payload["servicos"] = novos


def preparar_copy_estudio(
    slug: str,
    edicao: dict[str, Any],
    facts: ClientFacts,
    niche_config: NicheConfig,
    *,
    cache_dir: Path,
) -> tuple[SiteCopyAI, bool]:
    """Aplica edições de texto do Estúdio em memória sem gravar no cache em disco.

    Retorna `(SiteCopyAI, ajustado_por_limite)`.
    """
    atual, _ = carregar_ou_sintetizar_copy(slug, facts, niche_config, cache_dir=cache_dir)
    payload = atual.model_dump(mode="json")

    hero = payload.setdefault("hero", {})
    for chave_in, chave_hero in (
        ("eyebrow", "eyebrow"),
        ("headline", "headline"),
        ("subheadline", "subheadline"),
        ("cta_label", "cta_label"),
    ):
        if chave_in in edicao:
            val = _texto_limpo(edicao.get(chave_in))
            if val:
                hero[chave_hero] = val

    if "servicos_titulo" in edicao:
        val = _texto_limpo(edicao.get("servicos_titulo"))
        if val:
            payload["servicos_titulo"] = val

    _aplicar_servicos_editados(payload, edicao, facts)

    cta_final = payload.setdefault("cta_final", {})
    for chave_in, chave_cta in (
        ("cta_final_headline", "headline"),
        ("cta_final_subtext", "subtext"),
        ("cta_final_label", "cta_label"),
    ):
        if chave_in in edicao:
            val = _texto_limpo(edicao.get(chave_in))
            if val:
                cta_final[chave_cta] = val

    sanitizado, ajustado = sanitizar_payload(payload, facts, niche_config)
    copy_valida = validar_copy_completa(sanitizado, niche_config)
    return copy_valida, ajustado


def salvar_copy_estudio(
    slug: str,
    edicao: dict[str, Any],
    facts: ClientFacts,
    niche_config: NicheConfig,
    *,
    cache_dir: Path,
) -> tuple[SiteCopyAI, bool]:
    """Aplica edições de texto do Estúdio e grava atomicamente `cache/<slug>_copy.json`.

    Retorna `(SiteCopyAI, ajustado_por_limite)`.
    """
    copy_valida, ajustado = preparar_copy_estudio(
        slug, edicao, facts, niche_config, cache_dir=cache_dir
    )

    cache_dir.mkdir(parents=True, exist_ok=True)
    destino = cache_dir / f"{slug}_copy.json"
    tmp = destino.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(copy_valida.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    os.replace(tmp, destino)
    return copy_valida, ajustado


def resumir_copy_para_estudio(copy_obj: SiteCopyAI) -> dict[str, Any]:
    """Extrai o subconjunto seguro de textos exibidos na sub-aba Textos do Estúdio."""
    return {
        "eyebrow": copy_obj.hero.eyebrow,
        "headline": copy_obj.hero.headline,
        "subheadline": copy_obj.hero.subheadline,
        "cta_label": copy_obj.hero.cta_label,
        "servicos_titulo": copy_obj.servicos_titulo,
        "servicos_cards": [
            {
                "titulo": s.titulo,
                "descricao": s.descricao,
                "destaque_tecnico": s.destaque_tecnico,
                "icone": s.icone,
            }
            for s in copy_obj.servicos
        ],
        "cta_final_headline": copy_obj.cta_final.headline,
        "cta_final_subtext": copy_obj.cta_final.subtext,
        "cta_final_label": copy_obj.cta_final.cta_label,
    }

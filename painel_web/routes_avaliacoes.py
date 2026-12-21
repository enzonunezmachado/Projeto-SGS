"""API rápida para adicionar e remover avaliações reais do Google no cliente."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from core.localizacao_maps import montar_atualizacoes_localizacao_maps
from core.maps_media_utils import validar_url_maps
from core.maps_reviews import coletar_avaliacoes_google_maps, mesclar_avaliacoes_google
from core.melhorias_v3 import sincronizar_cache_copy_ao_editar
from core.schemas import GoogleReview
from core.workspace import WorkspaceError, carregar_cliente, salvar_cliente, validar_slug

router = APIRouter()
MAX_AVALIACOES_CLIENTE = 6


def _base_dir(request: Request) -> Path:
    return Path(request.app.state.base_dir)


def _carregar_ou_404(slug: str, base_dir: Path):
    try:
        slug_limpo = validar_slug(slug)
    except WorkspaceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    try:
        facts, meta = carregar_cliente(slug_limpo, base_dir=base_dir)
    except WorkspaceError as exc:
        raise HTTPException(status_code=404, detail=f"Cliente '{slug_limpo}' não encontrado.") from exc
    return slug_limpo, facts, meta


def _truncar_limpo(texto: str, limite: int) -> str:
    limpo = " ".join((texto or "").split())
    if len(limpo) <= limite:
        return limpo
    return limpo[: limite - 1].rstrip(" ,.;:") + "…"


@router.get("/api/clientes/{slug}/avaliacoes")
async def api_listar_avaliacoes(request: Request, slug: str) -> JSONResponse:
    slug_limpo, facts, _ = _carregar_ou_404(slug, _base_dir(request))
    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "slug": slug_limpo,
            "max": MAX_AVALIACOES_CLIENTE,
            "avaliacoes": [r.model_dump(mode="json") for r in facts.avaliacoes_reais],
        },
    )


@router.post("/api/clientes/{slug}/avaliacoes")
async def api_adicionar_avaliacao(request: Request, slug: str) -> JSONResponse:
    base_dir = _base_dir(request)
    slug_limpo, facts, meta = _carregar_ou_404(slug, base_dir)

    if len(facts.avaliacoes_reais) >= MAX_AVALIACOES_CLIENTE:
        return JSONResponse(
            status_code=400,
            content={
                "ok": False,
                "erro": f"Limite de {MAX_AVALIACOES_CLIENTE} avaliações atingido. Remova uma antes de adicionar.",
            },
        )

    try:
        raw: Any = await request.json()
    except Exception:
        raw = {}
    if not isinstance(raw, dict):
        raw = {}

    autor = _truncar_limpo(str(raw.get("autor") or ""), 60)
    texto = _truncar_limpo(str(raw.get("texto") or ""), 240)
    data_rel = _truncar_limpo(str(raw.get("data_relativa") or ""), 30) or None
    try:
        nota = int(raw.get("nota") if raw.get("nota") is not None else 5)
    except (TypeError, ValueError):
        nota = 5

    try:
        nova = GoogleReview(autor=autor, nota=nota, texto=texto, data_relativa=data_rel)
    except ValidationError:
        return JSONResponse(
            status_code=400,
            content={
                "ok": False,
                "erro": "Preencha o nome do cliente (mín. 2 letras), nota 4 ou 5 e o texto da avaliação (mín. 10 caracteres).",
            },
        )

    lista = [*facts.avaliacoes_reais, nova]
    facts_atualizado = facts.model_copy(update={"avaliacoes_reais": lista})
    salvar_cliente(slug_limpo, facts_atualizado, meta=meta, base_dir=base_dir)

    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "slug": slug_limpo,
            "avaliacoes": [r.model_dump(mode="json") for r in lista],
            "resumo": f"Avaliação de {nova.autor} adicionada ({len(lista)}/{MAX_AVALIACOES_CLIENTE}). Clique em 'Atualizar site' para publicar na prévia.",
        },
    )


@router.delete("/api/clientes/{slug}/avaliacoes/{indice}")
async def api_remover_avaliacao(request: Request, slug: str, indice: int) -> JSONResponse:
    base_dir = _base_dir(request)
    slug_limpo, facts, meta = _carregar_ou_404(slug, base_dir)

    if indice < 0 or indice >= len(facts.avaliacoes_reais):
        return JSONResponse(status_code=404, content={"ok": False, "erro": "Avaliação não encontrada."})

    removida = facts.avaliacoes_reais[indice]
    lista = [rev for i, rev in enumerate(facts.avaliacoes_reais) if i != indice]
    facts_atualizado = facts.model_copy(update={"avaliacoes_reais": lista})
    salvar_cliente(slug_limpo, facts_atualizado, meta=meta, base_dir=base_dir)

    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "slug": slug_limpo,
            "avaliacoes": [r.model_dump(mode="json") for r in lista],
            "resumo": f"Avaliação de {removida.autor} removida ({len(lista)}/{MAX_AVALIACOES_CLIENTE}).",
        },
    )


@router.post("/api/clientes/{slug}/avaliacoes/coletar-maps")
async def api_coletar_avaliacoes_maps(request: Request, slug: str) -> JSONResponse:
    """Coleta avaliações reais 4–5★ direto do link do Google Maps do cliente (em thread separada)."""
    base_dir = _base_dir(request)
    slug_limpo, facts, meta = _carregar_ou_404(slug, base_dir)

    try:
        raw: Any = await request.json()
    except Exception:
        raw = {}
    if not isinstance(raw, dict):
        raw = {}

    url_maps = str(raw.get("link_maps") or facts.link_maps or "").strip()
    substituir = bool(raw.get("substituir", False))

    if not url_maps:
        return JSONResponse(
            status_code=422,
            content={
                "ok": False,
                "erro": "Cole o link do Google Maps da empresa antes de buscar as avaliações.",
            },
        )
    try:
        url_validada = validar_url_maps(url_maps)
    except ValueError as exc:
        return JSONResponse(status_code=422, content={"ok": False, "erro": str(exc)})

    resultado = await asyncio.to_thread(
        coletar_avaliacoes_google_maps,
        url_validada,
        max_avaliacoes=MAX_AVALIACOES_CLIENTE,
    )

    dn = resultado.dados_negocio
    updates: dict[str, Any] = {}
    if url_validada != (facts.link_maps or ""):
        updates["link_maps"] = url_validada
    if dn and dn.nota_google is not None:
        updates["nota_google"] = dn.nota_google
    if dn and dn.total_avaliacoes is not None:
        updates["total_avaliacoes"] = dn.total_avaliacoes
    loc_updates = montar_atualizacoes_localizacao_maps(
        facts,
        endereco_maps=(dn.endereco if dn else None),
        url_maps=resultado.url_final or url_validada,
    )
    updates.update(loc_updates)

    if not resultado.ok or not dn or not dn.avaliacoes:
        if updates:
            try:
                facts_upd = facts.model_copy(update=updates)
                salvar_cliente(slug_limpo, facts_upd, meta=meta, base_dir=base_dir)
                if "cidade" in loc_updates or "bairro" in loc_updates:
                    sincronizar_cache_copy_ao_editar(slug_limpo, facts, facts_upd, base_dir=base_dir)
            except WorkspaceError:
                pass
        return JSONResponse(
            status_code=200,
            content={
                "ok": False,
                "slug": slug_limpo,
                "erro": resultado.erro or "Não foi possível coletar avaliações do Google Maps.",
                "avaliacoes": [r.model_dump(mode="json") for r in facts.avaliacoes_reais],
                "nota_google": updates.get("nota_google", facts.nota_google),
                "total_avaliacoes": updates.get("total_avaliacoes", facts.total_avaliacoes),
            },
        )

    lista_final, adicionadas = mesclar_avaliacoes_google(
        facts.avaliacoes_reais,
        dn.avaliacoes,
        substituir=substituir,
        limite=MAX_AVALIACOES_CLIENTE,
    )
    updates["avaliacoes_reais"] = lista_final
    facts_salvo, _ = salvar_cliente(
        slug_limpo,
        facts.model_copy(update=updates),
        meta=meta,
        base_dir=base_dir,
    )
    if "cidade" in loc_updates or "bairro" in loc_updates:
        sincronizar_cache_copy_ao_editar(slug_limpo, facts, facts_salvo, base_dir=base_dir)

    acao_txt = (
        f"{len(lista_final)} avaliação(ões) importada(s) direto do Google Maps"
        if substituir
        else (
            f"{adicionadas} nova(s) avaliação(ões) importada(s) do Google Maps ({len(lista_final)}/{MAX_AVALIACOES_CLIENTE})"
            if adicionadas > 0
            else f"Todas as {len(lista_final)} avaliações do Google Maps já estavam salvas"
        )
    )
    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "slug": slug_limpo,
            "importadas": adicionadas,
            "avaliacoes": [r.model_dump(mode="json") for r in facts_salvo.avaliacoes_reais],
            "nota_google": facts_salvo.nota_google,
            "total_avaliacoes": facts_salvo.total_avaliacoes,
            "resumo": f"{acao_txt}. Clique em 'Atualizar site' / 'Salvar e Atualizar Preview' para exibir na página.",
        },
    )

"""API rápida para adicionar e remover avaliações reais do Google no cliente."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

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

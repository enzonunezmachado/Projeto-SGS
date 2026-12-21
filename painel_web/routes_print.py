"""Rota de captura de print (viewport ou página inteira) do preview e do Estúdio."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from core.preview_screenshot import (
    PreviewPrintError,
    capturar_print_preview,
    montar_nome_arquivo_print,
    resolver_spec_print,
)
from core.workspace import WorkspaceError, carregar_cliente, resolver_caminhos_cliente, validar_slug
from painel_web.routes_estudio_rascunho import pasta_rascunho_estudio

router = APIRouter()


def _base_dir(request: Request) -> Path:
    return Path(request.app.state.base_dir)


@router.post("/api/clientes/{slug}/preview/print")
async def api_capturar_print_preview(request: Request, slug: str) -> Response:
    """Gera PNG da tela visível (`viewport`) ou página inteira (`full`) no formato selecionado."""
    base_dir = _base_dir(request)
    try:
        slug_limpo = validar_slug(slug)
    except WorkspaceError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    try:
        carregar_cliente(slug_limpo, base_dir=base_dir)
    except WorkspaceError:
        return JSONResponse(status_code=404, content={"ok": False, "erro": f"Cliente '{slug_limpo}' não encontrado."})

    try:
        body: Any = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"ok": False, "erro": "JSON inválido."})
    if not isinstance(body, dict):
        return JSONResponse(status_code=400, content={"ok": False, "erro": "Envie um objeto JSON."})

    viewport = str(body.get("viewport") or "mobile").strip().lower()
    modo = str(body.get("modo") or "viewport").strip().lower()
    origem = str(body.get("origem") or "oficial").strip().lower()
    scroll_y = body.get("scroll_y", 0)

    if origem not in ("oficial", "rascunho"):
        return JSONResponse(status_code=422, content={"ok": False, "erro": "Origem inválida. Use 'oficial' ou 'rascunho'."})

    try:
        spec = resolver_spec_print(viewport, modo, scroll_y=scroll_y)
    except PreviewPrintError as exc:
        return JSONResponse(status_code=422, content={"ok": False, "erro": str(exc)})

    paths = resolver_caminhos_cliente(slug_limpo, base_dir=base_dir)
    usou_rascunho = False
    pasta_alvo = paths.dist_dir
    if origem == "rascunho":
        cand_rasc = pasta_rascunho_estudio(slug_limpo, base_dir=base_dir)
        if (cand_rasc / "index.html").is_file():
            pasta_alvo = cand_rasc
            usou_rascunho = True

    if not (pasta_alvo / "index.html").is_file():
        return JSONResponse(
            status_code=404,
            content={"ok": False, "erro": "Site ainda não gerado. Gere o preview antes de tirar print."},
        )

    try:
        png_bytes = await asyncio.to_thread(
            capturar_print_preview,
            pasta_alvo,
            viewport=spec.viewport,
            modo=spec.modo,
            scroll_y=spec.scroll_y,
        )
    except PreviewPrintError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    nome_arquivo = montar_nome_arquivo_print(
        slug_limpo,
        spec.viewport,
        spec.modo,
        rascunho=usou_rascunho,
    )
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={
            "Content-Disposition": f'attachment; filename="{nome_arquivo}"',
            "X-SGS-Print-Filename": nome_arquivo,
            "Cache-Control": "no-store",
        },
    )

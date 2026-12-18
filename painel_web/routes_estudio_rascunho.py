"""Rotas de prévia em rascunho não-destrutiva do Estúdio (tempo real sem sobrescrever o site oficial).

Mantido em módulo próprio para manter `painel_web/routes_estudio.py` abaixo de 500 linhas.
Os rascunhos são gravados exclusivamente em `dist/_rascunho_estudio/<slug>/` e nunca alteram
`inputs/<slug>/dados.json`, `cache/<slug>_copy.json`, `meta.json` ou `dist/<slug>/`.
"""

from __future__ import annotations

import asyncio
import mimetypes
import shutil
import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import ValidationError

from core.builder import BuilderError, carregar_config_nicho
from core.builder_v3 import construir_site_v3
from core.estudio_copy import preparar_copy_estudio
from core.schemas import ClientFacts
from core.workspace import WorkspaceError, resolver_caminhos_cliente, validar_slug
from painel_web.routes_deploy import _resolver_arquivo_dist
from painel_web.routes_estudio import (
    _base_dir,
    _carregar_ou_404,
    _extrair_updates_contato,
    _formatar_css_kb,
    _montar_design_atualizado,
    _pasta_blocos,
    _pasta_nichos,
)

router = APIRouter()

RASCUNHO_SUBDIR = "_rascunho_estudio"


def pasta_rascunho_estudio(slug: str, *, base_dir: Path) -> Path:
    """Retorna o diretório isolado do rascunho do Estúdio para um slug validado."""
    slug_limpo = validar_slug(slug)
    raiz = (base_dir / "dist" / RASCUNHO_SUBDIR).resolve()
    alvo = (raiz / slug_limpo).resolve()
    if alvo.parent != raiz:
        raise WorkspaceError("Slug inválido para diretório de rascunho.")
    return alvo


def limpar_rascunho_estudio(slug: str, *, base_dir: Path) -> bool:
    """Remove o diretório de rascunho temporário de um cliente caso exista."""
    try:
        pasta = pasta_rascunho_estudio(slug, base_dir=base_dir)
    except WorkspaceError:
        return False
    if pasta.is_dir():
        shutil.rmtree(pasta, ignore_errors=True)
        return True
    return False


@router.post("/api/clientes/{slug}/estudio/previa-rascunho")
async def api_estudio_previa_rascunho(request: Request, slug: str) -> JSONResponse:
    """Compila uma prévia temporária do Estúdio em `dist/_rascunho_estudio/<slug>/` sem salvar no site oficial."""
    base_dir = _base_dir(request)
    slug_limpo, facts, meta = _carregar_ou_404(slug, base_dir)

    try:
        body: Any = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"ok": False, "erro": "JSON inválido."})
    if not isinstance(body, dict):
        return JSONResponse(status_code=400, content={"ok": False, "erro": "Envie um objeto JSON."})

    visual = body.get("visual") if isinstance(body.get("visual"), dict) else {}
    textos = body.get("textos") if isinstance(body.get("textos"), dict) else {}
    contato = body.get("contato") if isinstance(body.get("contato"), dict) else {}

    try:
        _, updates_visual = _montar_design_atualizado(facts, visual)
        updates_contato = _extrair_updates_contato(facts, contato)
        updates_all = {**updates_contato, **updates_visual}
        facts_rascunho = ClientFacts.model_validate({**facts.model_dump(mode="python"), **updates_all})
    except (ValueError, ValidationError) as exc:
        return JSONResponse(status_code=422, content={"ok": False, "erro": str(exc)})

    inicio = time.perf_counter()
    try:
        niche_config, niche_dir = carregar_config_nicho(facts_rascunho.nicho, _pasta_nichos(base_dir))
        copy_rascunho, ajustado = preparar_copy_estudio(
            slug_limpo, textos, facts_rascunho, niche_config, cache_dir=base_dir / "cache"
        )
        paths = resolver_caminhos_cliente(slug_limpo, base_dir=base_dir)
        rascunho_dir = pasta_rascunho_estudio(slug_limpo, base_dir=base_dir)
        client_dir = paths.inputs_dir if paths.inputs_dir.is_dir() else paths.entrada_dir

        def _rodar_build_rascunho():
            return construir_site_v3(
                facts_rascunho,
                niche_config,
                client_dir=client_dir,
                niche_dir=niche_dir,
                base_dir=base_dir,
                pasta_entrada=base_dir / "entrada",
                pasta_cache=base_dir / "cache",
                pasta_blocos=_pasta_blocos(base_dir),
                dist_dir=rascunho_dir,
                sem_ia=True,
                usar_rembg=False,
                copy_override=copy_rascunho,
                deploy_url_override=meta.deploy_url or "",
            )

        resultado = await asyncio.to_thread(_rodar_build_rascunho)
    except (BuilderError, WorkspaceError, ValueError) as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    duracao_ms = int((time.perf_counter() - inicio) * 1000)
    css_kb = _formatar_css_kb(resultado.css_bytes)
    aviso_limite = " (alguns textos ajustados ao limite)" if ajustado else ""
    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "slug": slug_limpo,
            "rascunho": True,
            "preset": resultado.preset_nome,
            "css_bytes": resultado.css_bytes,
            "css_kb": css_kb,
            "duracao_ms": duracao_ms,
            "preview_url": f"/preview-rascunho/{slug_limpo}/?v={int(time.time() * 1000)}",
            "resumo": f"Prévia em rascunho atualizada em {duracao_ms} ms ({css_kb}){aviso_limite}. O site oficial ainda não foi alterado.",
        },
    )


@router.delete("/api/clientes/{slug}/estudio/previa-rascunho")
async def api_estudio_descartar_rascunho(request: Request, slug: str) -> JSONResponse:
    """Descarta a pasta de rascunho temporário do Estúdio sem alterar o site salvo."""
    base_dir = _base_dir(request)
    try:
        slug_limpo = validar_slug(slug)
    except WorkspaceError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    removido = limpar_rascunho_estudio(slug_limpo, base_dir=base_dir)
    return JSONResponse(status_code=200, content={"ok": True, "slug": slug_limpo, "removido": removido})


@router.get("/preview-rascunho/{slug}")
async def servir_rascunho_raiz(request: Request, slug: str) -> FileResponse:
    return await servir_rascunho_arquivo(request, slug, "")


@router.get("/preview-rascunho/{slug}/{caminho:path}")
async def servir_rascunho_arquivo(request: Request, slug: str, caminho: str) -> FileResponse:
    """Serve arquivos do rascunho temporário do Estúdio com proteção contra path traversal."""
    base_dir = _base_dir(request)
    try:
        rascunho_dir = pasta_rascunho_estudio(slug, base_dir=base_dir)
    except WorkspaceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    alvo = _resolver_arquivo_dist(rascunho_dir, caminho)
    media_type, _ = mimetypes.guess_type(str(alvo))
    if alvo.suffix.lower() == ".html":
        media_type = "text/html; charset=utf-8"
    return FileResponse(
        path=alvo,
        media_type=media_type or "application/octet-stream",
        headers={"Cache-Control": "no-store"},
    )

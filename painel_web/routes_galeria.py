"""Rotas da Galeria de Teste: Matriz 3×4 de DNAs e Bancada de Logo (4 modos)."""

from __future__ import annotations

import mimetypes
import time
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from core.builder import BuilderError
from core.dna import DNAS_V3, ORDEM_DNAS_V3
from core.galeria_teste import (
    GALERIA_DIST_SUBDIR,
    GALERIA_LOGOS_DIST_SUBDIR,
    ORDEM_PERFIS_GALERIA,
    PERFIS_GALERIA,
    construir_bancada_logo,
    construir_matriz_dna,
    ler_estado_bancada_logo,
    ler_estado_matriz_galeria,
)
from core.logo_modes import ORDEM_MODOS_LOGO_V3, ROTULOS_MODOS_LOGO

router = APIRouter()


def _base_dir(request: Request) -> Path:
    return Path(request.app.state.base_dir)


def _servir_estatico_seguro(dist_dir: Path, caminho: str = "") -> FileResponse:
    dist_resolvido = dist_dir.resolve()
    if not dist_resolvido.is_dir():
        raise HTTPException(
            status_code=404,
            detail="Preview da Galeria de Teste ainda não gerado.",
        )

    rel = (caminho or "").strip().lstrip("/") or "index.html"
    if ".." in rel.split("/") or "\\" in rel:
        raise HTTPException(status_code=400, detail="Caminho de arquivo inválido.")

    alvo = (dist_resolvido / rel).resolve()
    try:
        dentro = alvo.is_relative_to(dist_resolvido)
    except AttributeError:
        dentro = str(alvo).startswith(str(dist_resolvido))
    if not dentro:
        raise HTTPException(status_code=400, detail="Acesso fora da pasta de preview bloqueado.")
    if not alvo.is_file():
        raise HTTPException(status_code=404, detail="Arquivo de preview não encontrado.")

    media_type, _ = mimetypes.guess_type(str(alvo))
    return FileResponse(
        path=alvo,
        media_type=media_type or "application/octet-stream",
        headers={"Cache-Control": "no-store"},
    )


def _validar_perfil_e_dna(perfil: str, dna: str) -> tuple[str, str]:
    p = (perfil or "").strip()
    d = (dna or "").strip()
    if p not in PERFIS_GALERIA:
        raise HTTPException(status_code=404, detail=f"Perfil de teste inválido: '{p}'.")
    if d not in DNAS_V3:
        raise HTTPException(status_code=404, detail=f"DNA inválido: '{d}'.")
    return p, d


@router.get("/galeria-teste", response_class=HTMLResponse)
async def pagina_galeria_teste(request: Request, dna_logo: str = "clean") -> HTMLResponse:
    base_dir = _base_dir(request)
    dna_bancada = dna_logo if dna_logo in DNAS_V3 else "clean"
    matriz = ler_estado_matriz_galeria(base_dir=base_dir)
    bancada = ler_estado_bancada_logo(base_dir=base_dir, dna_id=dna_bancada)

    total_prontos = sum(
        1 for p in ORDEM_PERFIS_GALERIA for d in ORDEM_DNAS_V3 if matriz[p][d].get("pronto")
    )
    bancada_prontos = sum(
        1 for p in ORDEM_PERFIS_GALERIA for m in ORDEM_MODOS_LOGO_V3 if bancada[p][m].get("pronto")
    )
    modos_info = [
        {"id": m, "titulo": ROTULOS_MODOS_LOGO[m]["titulo"], "descricao": ROTULOS_MODOS_LOGO[m]["descricao"]}
        for m in ORDEM_MODOS_LOGO_V3
    ]

    return request.app.state.templates.TemplateResponse(
        request,
        "galeria_teste.html",
        {
            "pagina_ativa": "galeria_teste",
            "perfis": [PERFIS_GALERIA[p] for p in ORDEM_PERFIS_GALERIA],
            "dnas": [DNAS_V3[d] for d in ORDEM_DNAS_V3],
            "modos_logo": modos_info,
            "matriz": matriz,
            "bancada_logo": bancada,
            "dna_bancada": dna_bancada,
            "total_prontos": total_prontos,
            "total_celulas": len(ORDEM_PERFIS_GALERIA) * len(ORDEM_DNAS_V3),
            "bancada_prontos": bancada_prontos,
        },
    )


@router.post("/api/galeria-teste/gerar")
async def api_gerar_galeria_teste(request: Request) -> JSONResponse:
    base_dir = _base_dir(request)
    perfis: Optional[list[str]] = None
    dnas: Optional[list[str]] = None
    recriar_fixtures = False

    try:
        raw: Any = await request.json()
        if isinstance(raw, dict):
            if isinstance(raw.get("perfil"), str) and raw["perfil"].strip():
                p = raw["perfil"].strip()
                if p not in PERFIS_GALERIA:
                    return JSONResponse(status_code=400, content={"ok": False, "erro": f"Perfil inválido: {p}"})
                perfis = [p]
            if isinstance(raw.get("dna"), str) and raw["dna"].strip():
                d = raw["dna"].strip()
                if d not in DNAS_V3:
                    return JSONResponse(status_code=400, content={"ok": False, "erro": f"DNA inválido: {d}"})
                dnas = [d]
            recriar_fixtures = bool(raw.get("recriar_fixtures", False))
    except Exception:
        pass

    inicio = time.perf_counter()
    try:
        celulas = construir_matriz_dna(
            base_dir=base_dir,
            force_fixtures=recriar_fixtures,
            perfis=perfis,
            dnas=dnas,
            usar_rembg=False,
        )
    except (BuilderError, ValueError, OSError) as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    duracao_ms = int((time.perf_counter() - inicio) * 1000)
    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "total": len(celulas),
            "duracao_ms": duracao_ms,
            "celulas": celulas,
            "resumo": f"{len(celulas)} preview(s) de DNA gerados em {duracao_ms} ms (0 tokens de IA).",
        },
    )


@router.post("/api/galeria-teste/gerar-logos")
async def api_gerar_bancada_logo(request: Request) -> JSONResponse:
    base_dir = _base_dir(request)
    dna_id = "clean"
    perfis: Optional[list[str]] = None
    modos: Optional[list[str]] = None
    recriar_fixtures = False

    try:
        raw: Any = await request.json()
        if isinstance(raw, dict):
            if isinstance(raw.get("dna"), str) and raw["dna"].strip() in DNAS_V3:
                dna_id = raw["dna"].strip()
            if isinstance(raw.get("perfil"), str) and raw["perfil"].strip():
                p = raw["perfil"].strip()
                if p not in PERFIS_GALERIA:
                    return JSONResponse(status_code=400, content={"ok": False, "erro": f"Perfil inválido: {p}"})
                perfis = [p]
            if isinstance(raw.get("modo"), str) and raw["modo"].strip():
                m = raw["modo"].strip()
                if m not in ORDEM_MODOS_LOGO_V3:
                    return JSONResponse(status_code=400, content={"ok": False, "erro": f"Modo inválido: {m}"})
                modos = [m]
            recriar_fixtures = bool(raw.get("recriar_fixtures", False))
    except Exception:
        pass

    inicio = time.perf_counter()
    try:
        celulas = construir_bancada_logo(
            base_dir=base_dir,
            dna_id=dna_id,
            force_fixtures=recriar_fixtures,
            perfis=perfis,
            modos=modos,
            usar_rembg=False,
        )
    except (BuilderError, ValueError, OSError) as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    duracao_ms = int((time.perf_counter() - inicio) * 1000)
    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "dna": dna_id,
            "total": len(celulas),
            "duracao_ms": duracao_ms,
            "celulas": celulas,
            "resumo": f"{len(celulas)} preview(s) da Bancada de Logo ({dna_id}) gerados em {duracao_ms} ms.",
        },
    )


@router.get("/galeria-teste/preview/{perfil}/{dna}/")
async def preview_galeria_index(request: Request, perfil: str, dna: str) -> FileResponse:
    p, d = _validar_perfil_e_dna(perfil, dna)
    return _servir_estatico_seguro(_base_dir(request) / "dist" / GALERIA_DIST_SUBDIR / p / d, "")


@router.get("/galeria-teste/preview/{perfil}/{dna}/{caminho:path}")
async def preview_galeria_asset(request: Request, perfil: str, dna: str, caminho: str) -> FileResponse:
    p, d = _validar_perfil_e_dna(perfil, dna)
    return _servir_estatico_seguro(_base_dir(request) / "dist" / GALERIA_DIST_SUBDIR / p / d, caminho)


@router.get("/galeria-teste/logo-preview/{dna}/{perfil}/{modo}/")
async def preview_logo_index(request: Request, dna: str, perfil: str, modo: str) -> FileResponse:
    p, d = _validar_perfil_e_dna(perfil, dna)
    if modo not in ORDEM_MODOS_LOGO_V3:
        raise HTTPException(status_code=404, detail=f"Modo de logo inválido: '{modo}'.")
    return _servir_estatico_seguro(_base_dir(request) / "dist" / GALERIA_LOGOS_DIST_SUBDIR / d / p / modo, "")


@router.get("/galeria-teste/logo-preview/{dna}/{perfil}/{modo}/{caminho:path}")
async def preview_logo_asset(request: Request, dna: str, perfil: str, modo: str, caminho: str) -> FileResponse:
    p, d = _validar_perfil_e_dna(perfil, dna)
    if modo not in ORDEM_MODOS_LOGO_V3:
        raise HTTPException(status_code=404, detail=f"Modo de logo inválido: '{modo}'.")
    return _servir_estatico_seguro(_base_dir(request) / "dist" / GALERIA_LOGOS_DIST_SUBDIR / d / p / modo, caminho)

"""Rotas da Galeria de Teste (Matriz 3 perfis × 4 DNAs = 12 telas, 0 tokens IA)."""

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
    ORDEM_PERFIS_GALERIA,
    PERFIS_GALERIA,
    construir_matriz_dna,
    ler_estado_matriz_galeria,
)

router = APIRouter()


def _base_dir(request: Request) -> Path:
    return Path(request.app.state.base_dir)


def _validar_perfil_e_dna(perfil: str, dna: str) -> tuple[str, str]:
    p = (perfil or "").strip()
    d = (dna or "").strip()
    if p not in PERFIS_GALERIA:
        raise HTTPException(status_code=404, detail=f"Perfil de teste inválido: '{p}'.")
    if d not in DNAS_V3:
        raise HTTPException(status_code=404, detail=f"DNA inválido: '{d}'.")
    return p, d


def _servir_arquivo_galeria(base_dir: Path, perfil: str, dna: str, caminho: str = "") -> FileResponse:
    p, d = _validar_perfil_e_dna(perfil, dna)
    dist_dir = (base_dir / "dist" / GALERIA_DIST_SUBDIR / p / d).resolve()
    if not dist_dir.is_dir():
        raise HTTPException(
            status_code=404,
            detail="Preview da Galeria de Teste ainda não gerado. Clique em 'Gerar / Atualizar 12 previews'.",
        )

    rel = (caminho or "").strip().lstrip("/")
    if not rel:
        rel = "index.html"
    if ".." in rel.split("/") or "\\" in rel:
        raise HTTPException(status_code=400, detail="Caminho de arquivo inválido.")

    alvo = (dist_dir / rel).resolve()
    try:
        dentro = alvo.is_relative_to(dist_dir)
    except AttributeError:
        dentro = str(alvo).startswith(str(dist_dir))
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


@router.get("/galeria-teste", response_class=HTMLResponse)
async def pagina_galeria_teste(request: Request) -> HTMLResponse:
    base_dir = _base_dir(request)
    matriz = ler_estado_matriz_galeria(base_dir=base_dir)
    total_prontos = sum(
        1
        for p in ORDEM_PERFIS_GALERIA
        for d in ORDEM_DNAS_V3
        if matriz[p][d].get("pronto")
    )
    return request.app.state.templates.TemplateResponse(
        request,
        "galeria_teste.html",
        {
            "pagina_ativa": "galeria_teste",
            "perfis": [PERFIS_GALERIA[p] for p in ORDEM_PERFIS_GALERIA],
            "dnas": [DNAS_V3[d] for d in ORDEM_DNAS_V3],
            "matriz": matriz,
            "total_prontos": total_prontos,
            "total_celulas": len(ORDEM_PERFIS_GALERIA) * len(ORDEM_DNAS_V3),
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
            "resumo": f"{len(celulas)} preview(s) da Galeria de Teste gerados em {duracao_ms} ms (0 tokens de IA).",
        },
    )


@router.get("/galeria-teste/preview/{perfil}/{dna}/")
async def preview_galeria_index(request: Request, perfil: str, dna: str) -> FileResponse:
    return _servir_arquivo_galeria(_base_dir(request), perfil, dna, "")


@router.get("/galeria-teste/preview/{perfil}/{dna}/{caminho:path}")
async def preview_galeria_asset(
    request: Request,
    perfil: str,
    dna: str,
    caminho: str,
) -> FileResponse:
    return _servir_arquivo_galeria(_base_dir(request), perfil, dna, caminho)

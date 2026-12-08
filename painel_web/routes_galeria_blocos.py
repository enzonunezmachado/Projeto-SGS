"""Rotas da Bancada de Blocos do Corpo (14 variantes — Etapa 4) na Galeria de Teste."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

from core.builder import BuilderError
from core.catalogo_v3 import METADADOS_CATEGORIAS_CORPO_V3
from core.dna import DNAS_V3
from core.galeria_blocos import GALERIA_BLOCOS_DIST_SUBDIR, construir_bancada_blocos
from core.galeria_teste import PERFIS_GALERIA
from painel_web.routes_galeria import _servir_estatico_seguro, _validar_perfil_e_dna

router = APIRouter()


def _base_dir(request: Request) -> Path:
    return Path(request.app.state.base_dir)


def _validar_bloco_params(
    dna: str, perfil: str, categoria: str, variante: str
) -> tuple[str, str, str, str]:
    p, d = _validar_perfil_e_dna(perfil, dna)
    cat = (categoria or "").strip()
    var = (variante or "").strip()
    if cat not in METADADOS_CATEGORIAS_CORPO_V3:
        raise HTTPException(status_code=404, detail=f"Categoria de bloco inválida: '{cat}'.")
    mapa = METADADOS_CATEGORIAS_CORPO_V3[cat]["mapa"]  # type: ignore[index]
    if var not in mapa:  # type: ignore[operator]
        raise HTTPException(status_code=404, detail=f"Variante inválida: '{cat}/{var}'.")
    return d, p, cat, var


@router.post("/api/galeria-teste/gerar-blocos")
async def api_gerar_bancada_blocos(request: Request) -> JSONResponse:
    base_dir = _base_dir(request)
    dna_id = "clean"
    perfil_id = "teste-texturizado"
    categoria: Optional[str] = None
    variante: Optional[str] = None
    recriar_fixtures = False

    try:
        raw: Any = await request.json()
        if isinstance(raw, dict):
            if isinstance(raw.get("dna"), str) and raw["dna"].strip() in DNAS_V3:
                dna_id = raw["dna"].strip()
            if isinstance(raw.get("perfil"), str) and raw["perfil"].strip() in PERFIS_GALERIA:
                perfil_id = raw["perfil"].strip()
            if isinstance(raw.get("categoria"), str) and raw["categoria"].strip():
                cat = raw["categoria"].strip()
                if cat not in METADADOS_CATEGORIAS_CORPO_V3:
                    return JSONResponse(status_code=400, content={"ok": False, "erro": f"Categoria inválida: {cat}"})
                categoria = cat
            if isinstance(raw.get("variante"), str) and raw["variante"].strip():
                var = raw["variante"].strip()
                if not categoria:
                    return JSONResponse(status_code=400, content={"ok": False, "erro": "Informe a categoria da variante."})
                mapa = METADADOS_CATEGORIAS_CORPO_V3[categoria]["mapa"]  # type: ignore[index]
                if var not in mapa:  # type: ignore[operator]
                    return JSONResponse(status_code=400, content={"ok": False, "erro": f"Variante inválida: {var}"})
                variante = var
            recriar_fixtures = bool(raw.get("recriar_fixtures", False))
    except Exception:
        pass

    inicio = time.perf_counter()
    try:
        celulas = construir_bancada_blocos(
            base_dir=base_dir,
            dna_id=dna_id,
            perfil_id=perfil_id,
            categoria=categoria,
            variante=variante,
            force_fixtures=recriar_fixtures,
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
            "perfil": perfil_id,
            "total": len(celulas),
            "duracao_ms": duracao_ms,
            "celulas": celulas,
            "resumo": f"{len(celulas)} bloco(s) de corpo ({dna_id} · {perfil_id}) gerados em {duracao_ms} ms.",
        },
    )


@router.get("/galeria-teste/blocos-preview/{dna}/{perfil}/{categoria}/{variante}/")
async def preview_bloco_index(
    request: Request, dna: str, perfil: str, categoria: str, variante: str
) -> FileResponse:
    d, p, cat, var = _validar_bloco_params(dna, perfil, categoria, variante)
    return _servir_estatico_seguro(
        _base_dir(request) / "dist" / GALERIA_BLOCOS_DIST_SUBDIR / d / p / cat / var, ""
    )


@router.get("/galeria-teste/blocos-preview/{dna}/{perfil}/{categoria}/{variante}/{caminho:path}")
async def preview_bloco_asset(
    request: Request, dna: str, perfil: str, categoria: str, variante: str, caminho: str
) -> FileResponse:
    d, p, cat, var = _validar_bloco_params(dna, perfil, categoria, variante)
    return _servir_estatico_seguro(
        _base_dir(request) / "dist" / GALERIA_BLOCOS_DIST_SUBDIR / d / p / cat / var, caminho
    )

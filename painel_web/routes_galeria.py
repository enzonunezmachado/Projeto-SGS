"""Rotas da Galeria de Teste: Matriz 3×4 de DNAs e Bancada de Logo (4 modos)."""

from __future__ import annotations

import mimetypes
import time
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from core.builder import BuilderError
from core.catalogo_v3 import (
    HEADERS_V3,
    HEROES_V3,
    METADADOS_CATEGORIAS_CORPO_V3,
    ORDEM_CATEGORIAS_CORPO_V3,
    ORDEM_HEADERS_V3,
    ORDEM_HEROES_V3,
)
from core.compositor_v3 import carregar_proibidos_v3
from core.dna import DNAS_V3, ORDEM_DNAS_V3
from core.galeria_blocos import ler_estado_bancada_blocos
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
from core.galeria_topo import (
    GALERIA_TOPO_DIST_SUBDIR,
    construir_bancada_topo,
    ler_estado_bancada_topo,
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
async def pagina_galeria_teste(
    request: Request,
    dna_logo: str = "clean",
    dna_topo: str = "clean",
    perfil_topo: str = "teste-ideal",
    dna_blocos: str = "clean",
    perfil_blocos: str = "teste-texturizado",
) -> HTMLResponse:
    base_dir = _base_dir(request)
    dna_bancada = dna_logo if dna_logo in DNAS_V3 else "clean"
    dna_topo_ok = dna_topo if dna_topo in DNAS_V3 else "clean"
    perfil_topo_ok = perfil_topo if perfil_topo in PERFIS_GALERIA else "teste-ideal"
    dna_blocos_ok = dna_blocos if dna_blocos in DNAS_V3 else "clean"
    perfil_blocos_ok = perfil_blocos if perfil_blocos in PERFIS_GALERIA else "teste-texturizado"

    matriz = ler_estado_matriz_galeria(base_dir=base_dir)
    bancada = ler_estado_bancada_logo(base_dir=base_dir, dna_id=dna_bancada)
    bancada_topo = ler_estado_bancada_topo(
        base_dir=base_dir, dna_id=dna_topo_ok, perfil_id=perfil_topo_ok
    )
    bancada_blocos = ler_estado_bancada_blocos(
        base_dir=base_dir, dna_id=dna_blocos_ok, perfil_id=perfil_blocos_ok
    )

    total_prontos = sum(
        1 for p in ORDEM_PERFIS_GALERIA for d in ORDEM_DNAS_V3 if matriz[p][d].get("pronto")
    )
    bancada_prontos = sum(
        1 for p in ORDEM_PERFIS_GALERIA for m in ORDEM_MODOS_LOGO_V3 if bancada[p][m].get("pronto")
    )
    topo_prontos = sum(
        1 for vid in ORDEM_HEADERS_V3 if bancada_topo["header"][vid].get("pronto")
    ) + sum(
        1 for vid in ORDEM_HEROES_V3 if bancada_topo["hero"][vid].get("pronto")
    )
    blocos_prontos = sum(
        1
        for cat in ORDEM_CATEGORIAS_CORPO_V3
        for vid in METADADOS_CATEGORIAS_CORPO_V3[cat]["ordem"]  # type: ignore[union-attr]
        if bancada_blocos[cat][vid].get("pronto")
    )
    categorias_corpo = [
        {
            "id": cat,
            "titulo": METADADOS_CATEGORIAS_CORPO_V3[cat]["titulo"],
            "ancora": METADADOS_CATEGORIAS_CORPO_V3[cat]["ancora"],
            "variantes": [
                METADADOS_CATEGORIAS_CORPO_V3[cat]["mapa"][vid]  # type: ignore[index]
                for vid in METADADOS_CATEGORIAS_CORPO_V3[cat]["ordem"]  # type: ignore[union-attr]
            ],
        }
        for cat in ORDEM_CATEGORIAS_CORPO_V3
    ]
    modos_info = [
        {"id": m, "titulo": ROTULOS_MODOS_LOGO[m]["titulo"], "descricao": ROTULOS_MODOS_LOGO[m]["descricao"]}
        for m in ORDEM_MODOS_LOGO_V3
    ]
    total_proibidos = len(carregar_proibidos_v3(base_dir))

    return request.app.state.templates.TemplateResponse(
        request,
        "galeria_teste.html",
        {
            "pagina_ativa": "galeria_teste",
            "perfis": [PERFIS_GALERIA[p] for p in ORDEM_PERFIS_GALERIA],
            "dnas": [DNAS_V3[d] for d in ORDEM_DNAS_V3],
            "modos_logo": modos_info,
            "headers_v3": [HEADERS_V3[h] for h in ORDEM_HEADERS_V3],
            "heroes_v3": [HEROES_V3[h] for h in ORDEM_HEROES_V3],
            "categorias_corpo": categorias_corpo,
            "matriz": matriz,
            "bancada_logo": bancada,
            "bancada_topo": bancada_topo,
            "bancada_blocos": bancada_blocos,
            "dna_bancada": dna_bancada,
            "dna_topo": dna_topo_ok,
            "perfil_topo": perfil_topo_ok,
            "dna_blocos": dna_blocos_ok,
            "perfil_blocos": perfil_blocos_ok,
            "total_prontos": total_prontos,
            "total_celulas": len(ORDEM_PERFIS_GALERIA) * len(ORDEM_DNAS_V3),
            "bancada_prontos": bancada_prontos,
            "topo_prontos": topo_prontos,
            "blocos_prontos": blocos_prontos,
            "total_proibidos": total_proibidos,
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


def _validar_topo_params(dna: str, perfil: str, tipo: str, variante: str) -> tuple[str, str, str, str]:
    p, d = _validar_perfil_e_dna(perfil, dna)
    t = (tipo or "").strip()
    v = (variante or "").strip()
    if t == "header" and v in HEADERS_V3:
        return d, p, t, v
    if t == "hero" and v in HEROES_V3:
        return d, p, t, v
    raise HTTPException(status_code=404, detail=f"Variante de topo inválida: '{t}/{v}'.")


@router.post("/api/galeria-teste/gerar-topo")
async def api_gerar_bancada_topo(request: Request) -> JSONResponse:
    base_dir = _base_dir(request)
    dna_id = "clean"
    perfil_id = "teste-ideal"
    tipo: Optional[str] = None
    variante: Optional[str] = None
    recriar_fixtures = False

    try:
        raw: Any = await request.json()
        if isinstance(raw, dict):
            if isinstance(raw.get("dna"), str) and raw["dna"].strip() in DNAS_V3:
                dna_id = raw["dna"].strip()
            if isinstance(raw.get("perfil"), str) and raw["perfil"].strip() in PERFIS_GALERIA:
                perfil_id = raw["perfil"].strip()
            if isinstance(raw.get("tipo"), str) and raw["tipo"].strip():
                t = raw["tipo"].strip()
                if t not in ("header", "hero"):
                    return JSONResponse(status_code=400, content={"ok": False, "erro": f"Tipo inválido: {t}"})
                tipo = t
            if isinstance(raw.get("variante"), str) and raw["variante"].strip():
                v = raw["variante"].strip()
                if (tipo == "header" and v not in HEADERS_V3) or (tipo == "hero" and v not in HEROES_V3):
                    return JSONResponse(status_code=400, content={"ok": False, "erro": f"Variante inválida: {v}"})
                variante = v
            recriar_fixtures = bool(raw.get("recriar_fixtures", False))
    except Exception:
        pass

    inicio = time.perf_counter()
    try:
        celulas = construir_bancada_topo(
            base_dir=base_dir,
            dna_id=dna_id,
            perfil_id=perfil_id,
            tipo=tipo,  # type: ignore[arg-type]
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
            "resumo": f"{len(celulas)} peça(s) de Topo ({dna_id} · {perfil_id}) geradas em {duracao_ms} ms.",
        },
    )


@router.get("/galeria-teste/topo-preview/{dna}/{perfil}/{tipo}/{variante}/")
async def preview_topo_index(
    request: Request, dna: str, perfil: str, tipo: str, variante: str
) -> FileResponse:
    d, p, t, v = _validar_topo_params(dna, perfil, tipo, variante)
    return _servir_estatico_seguro(
        _base_dir(request) / "dist" / GALERIA_TOPO_DIST_SUBDIR / d / p / t / v, ""
    )


@router.get("/galeria-teste/topo-preview/{dna}/{perfil}/{tipo}/{variante}/{caminho:path}")
async def preview_topo_asset(
    request: Request, dna: str, perfil: str, tipo: str, variante: str, caminho: str
) -> FileResponse:
    d, p, t, v = _validar_topo_params(dna, perfil, tipo, variante)
    return _servir_estatico_seguro(
        _base_dir(request) / "dist" / GALERIA_TOPO_DIST_SUBDIR / d / p / t / v, caminho
    )

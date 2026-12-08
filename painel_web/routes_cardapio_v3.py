"""Rotas da Etapa 5: Cardápio de 30 (Galeria + Cliente Real), Banimento e Cadeados v3."""

from __future__ import annotations

import random
import re
import time
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from core.ai_writer import carregar_copy_cache
from core.builder import BASE_DIR, BuilderError, carregar_config_nicho
from core.builder_v3 import construir_site_v3
from core.cardapio_v3 import (
    CARDAPIO_CLIENTES_SUBDIR,
    CARDAPIO_GALERIA_SUBDIR,
    CARDAPIO_TOTAL,
    CARDAPIO_TOTAL_PAGINAS,
    escolher_card_cliente,
    gerar_pagina_cardapio_cliente,
    gerar_pagina_cardapio_galeria,
)
from core.compositor_v3 import (
    banir_combinacao_v3,
    carregar_proibidos_v3,
    remover_proibido_v3,
    resumir_receita_v3,
    sortear_design_v3,
)
from core.galeria_teste import PERFIS_GALERIA
from core.schemas_v3 import TravaKeyV3
from core.workspace import (
    WorkspaceError,
    carregar_cliente,
    descobrir_midia_cliente,
    registrar_build,
    resolver_caminhos_cliente,
    salvar_cliente,
    sincronizar_para_entrada,
    validar_slug,
)
from painel_web.routes_galeria import _servir_estatico_seguro

router = APIRouter()

_TRAVAS_VALIDAS: frozenset[str] = frozenset(
    {"dna", "header", "hero", "servicos", "galeria", "avaliacoes", "qualificador", "rodape", "ordem"}
)
_RE_REGRA_ID = re.compile(r"^[a-f0-9]{6,32}$")


def _base_dir(request: Request) -> Path:
    return Path(request.app.state.base_dir)


def _validar_lote_e_card(base_seed: int, card_idx: int) -> tuple[int, int]:
    if base_seed < 1 or base_seed > 900_000_000:
        raise HTTPException(status_code=400, detail="Seed de lote inválida.")
    if card_idx < 1 or card_idx > CARDAPIO_TOTAL:
        raise HTTPException(status_code=404, detail="Índice de card inválido.")
    return base_seed, card_idx


def _parse_int(val: Any, default: int, minimo: int, maximo: int) -> int:
    try:
        n = int(val)
    except (TypeError, ValueError):
        return default
    return max(minimo, min(maximo, n))


@router.post("/api/galeria-teste/cardapio-30")
async def api_galeria_cardapio_30(request: Request) -> JSONResponse:
    base_dir = _base_dir(request)
    perfil = "teste-ideal"
    pagina = 1
    base_seed = 1001
    force = False

    try:
        raw: Any = await request.json()
        if isinstance(raw, dict):
            if isinstance(raw.get("perfil"), str) and raw["perfil"].strip():
                p = raw["perfil"].strip()
                if p not in PERFIS_GALERIA:
                    return JSONResponse(status_code=400, content={"ok": False, "erro": f"Perfil inválido: {p}"})
                perfil = p
            pagina = _parse_int(raw.get("pagina"), 1, 1, CARDAPIO_TOTAL_PAGINAS)
            base_seed = _parse_int(raw.get("base_seed"), 1001, 1, 900_000_000)
            force = bool(raw.get("force", False))
    except Exception:
        pass

    inicio = time.perf_counter()
    try:
        res = gerar_pagina_cardapio_galeria(
            perfil,
            pagina=pagina,
            base_seed=base_seed,
            base_dir=base_dir,
            force=force,
            usar_rembg=False,
        )
    except (BuilderError, ValueError, OSError) as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    duracao_ms = int((time.perf_counter() - inicio) * 1000)
    res["duracao_ms"] = duracao_ms
    res["resumo"] = (
        f"Página {res['pagina']}/{res['total_paginas']} (6 de 30 · lote #{base_seed}) "
        f"pronta em {duracao_ms} ms (0 tokens de IA)."
    )
    return JSONResponse(status_code=200, content=res)


@router.get("/galeria-teste/cardapio-30-preview/{perfil}/{base_seed}/{card_idx}/")
async def preview_galeria_cardapio_index(
    request: Request, perfil: str, base_seed: int, card_idx: int
) -> FileResponse:
    if perfil not in PERFIS_GALERIA:
        raise HTTPException(status_code=404, detail="Perfil inválido.")
    seed_ok, idx_ok = _validar_lote_e_card(base_seed, card_idx)
    pasta = _base_dir(request) / "dist" / CARDAPIO_GALERIA_SUBDIR / perfil / f"lote_{seed_ok}" / f"card_{idx_ok:02d}"
    return _servir_estatico_seguro(pasta, "")


@router.get("/galeria-teste/cardapio-30-preview/{perfil}/{base_seed}/{card_idx}/{caminho:path}")
async def preview_galeria_cardapio_asset(
    request: Request, perfil: str, base_seed: int, card_idx: int, caminho: str
) -> FileResponse:
    if perfil not in PERFIS_GALERIA:
        raise HTTPException(status_code=404, detail="Perfil inválido.")
    seed_ok, idx_ok = _validar_lote_e_card(base_seed, card_idx)
    pasta = _base_dir(request) / "dist" / CARDAPIO_GALERIA_SUBDIR / perfil / f"lote_{seed_ok}" / f"card_{idx_ok:02d}"
    return _servir_estatico_seguro(pasta, caminho)


@router.get("/api/galeria-teste/proibidos")
async def api_listar_proibidos(request: Request) -> JSONResponse:
    itens = carregar_proibidos_v3(_base_dir(request))
    return JSONResponse(status_code=200, content={"ok": True, "total": len(itens), "proibidos": itens})


@router.post("/api/galeria-teste/banir-combinacao")
async def api_banir_combinacao(request: Request) -> JSONResponse:
    base_dir = _base_dir(request)
    try:
        raw: Any = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"ok": False, "erro": "JSON inválido."})
    if not isinstance(raw, dict):
        return JSONResponse(status_code=400, content={"ok": False, "erro": "Corpo inválido."})

    regra_dict = raw.get("regra") if isinstance(raw.get("regra"), dict) else raw
    motivo = str(raw.get("motivo") or "").strip()
    try:
        registro = banir_combinacao_v3(regra_dict, base_dir=base_dir, motivo=motivo)
    except (ValueError, OSError) as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    total = len(carregar_proibidos_v3(base_dir))
    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "regra": registro,
            "total_proibidos": total,
            "resumo": f"Combinação banida ({registro['id']}). Total de regras ativas: {total}.",
        },
    )


@router.delete("/api/galeria-teste/proibidos/{regra_id}")
async def api_remover_proibido(request: Request, regra_id: str) -> JSONResponse:
    if not _RE_REGRA_ID.match(regra_id or ""):
        return JSONResponse(status_code=400, content={"ok": False, "erro": "ID de regra inválido."})
    base_dir = _base_dir(request)
    removido = remover_proibido_v3(regra_id, base_dir=base_dir)
    if not removido:
        return JSONResponse(status_code=404, content={"ok": False, "erro": "Regra não encontrada."})
    total = len(carregar_proibidos_v3(base_dir))
    return JSONResponse(status_code=200, content={"ok": True, "total_proibidos": total})


@router.get("/clientes/{slug}/cardapio-30", response_class=HTMLResponse)
async def pagina_cardapio_cliente(
    request: Request, slug: str, seed: int = 1001, pagina: int = 1
) -> HTMLResponse:
    base_dir = _base_dir(request)
    try:
        slug_limpo = validar_slug(slug)
    except WorkspaceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    try:
        facts, meta = carregar_cliente(slug_limpo, base_dir=base_dir)
    except WorkspaceError as exc:
        raise HTTPException(status_code=404, detail=f"Cliente '{slug_limpo}' não encontrado.") from exc

    tem_cache_copy = carregar_copy_cache(slug_limpo, base_dir / "cache") is not None
    base_seed_ok = _parse_int(seed, 1001, 1, 900_000_000)
    pag_ok = _parse_int(pagina, 1, 1, CARDAPIO_TOTAL_PAGINAS)

    return request.app.state.templates.TemplateResponse(
        request,
        "cardapio_30_cliente.html",
        {
            "facts": facts,
            "meta": meta,
            "tem_cache_copy": tem_cache_copy,
            "base_seed": base_seed_ok,
            "pagina_inicial": pag_ok,
            "total_paginas": CARDAPIO_TOTAL_PAGINAS,
            "total_cards": CARDAPIO_TOTAL,
            "pagina_ativa": "clientes",
        },
    )


@router.post("/api/clientes/{slug}/cardapio-30")
async def api_cliente_cardapio_30(request: Request, slug: str) -> JSONResponse:
    base_dir = _base_dir(request)
    try:
        slug_limpo = validar_slug(slug)
    except WorkspaceError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    pagina = 1
    base_seed = 1001
    force = False
    try:
        raw: Any = await request.json()
        if isinstance(raw, dict):
            pagina = _parse_int(raw.get("pagina"), 1, 1, CARDAPIO_TOTAL_PAGINAS)
            base_seed = _parse_int(raw.get("base_seed"), 1001, 1, 900_000_000)
            force = bool(raw.get("force", False))
    except Exception:
        pass

    inicio = time.perf_counter()
    try:
        res = gerar_pagina_cardapio_cliente(
            slug_limpo,
            pagina=pagina,
            base_seed=base_seed,
            base_dir=base_dir,
            force=force,
            usar_rembg=False,
        )
    except (WorkspaceError, BuilderError, ValueError, OSError) as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    duracao_ms = int((time.perf_counter() - inicio) * 1000)
    res["duracao_ms"] = duracao_ms
    res["resumo"] = (
        f"Página {res['pagina']}/{res['total_paginas']} pronta em {duracao_ms} ms "
        "(0 tokens de IA, textos do cache)."
    )
    return JSONResponse(status_code=200, content=res)


@router.get("/clientes/{slug}/cardapio-30-preview/{base_seed}/{card_idx}/")
async def preview_cliente_cardapio_index(
    request: Request, slug: str, base_seed: int, card_idx: int
) -> FileResponse:
    try:
        slug_limpo = validar_slug(slug)
    except WorkspaceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    seed_ok, idx_ok = _validar_lote_e_card(base_seed, card_idx)
    pasta = (
        _base_dir(request)
        / "dist"
        / CARDAPIO_CLIENTES_SUBDIR
        / slug_limpo
        / f"lote_{seed_ok}"
        / f"card_{idx_ok:02d}"
    )
    return _servir_estatico_seguro(pasta, "")


@router.get("/clientes/{slug}/cardapio-30-preview/{base_seed}/{card_idx}/{caminho:path}")
async def preview_cliente_cardapio_asset(
    request: Request, slug: str, base_seed: int, card_idx: int, caminho: str
) -> FileResponse:
    try:
        slug_limpo = validar_slug(slug)
    except WorkspaceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    seed_ok, idx_ok = _validar_lote_e_card(base_seed, card_idx)
    pasta = (
        _base_dir(request)
        / "dist"
        / CARDAPIO_CLIENTES_SUBDIR
        / slug_limpo
        / f"lote_{seed_ok}"
        / f"card_{idx_ok:02d}"
    )
    return _servir_estatico_seguro(pasta, caminho)


@router.post("/api/clientes/{slug}/cardapio-30/escolher")
async def api_escolher_card_cliente(request: Request, slug: str) -> JSONResponse:
    base_dir = _base_dir(request)
    try:
        slug_limpo = validar_slug(slug)
    except WorkspaceError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    try:
        raw: Any = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"ok": False, "erro": "JSON inválido."})
    if not isinstance(raw, dict):
        return JSONResponse(status_code=400, content={"ok": False, "erro": "Corpo inválido."})

    indice = _parse_int(raw.get("indice"), 0, 0, CARDAPIO_TOTAL + 1)
    base_seed = _parse_int(raw.get("base_seed"), 1001, 1, 900_000_000)

    try:
        res = escolher_card_cliente(
            slug_limpo,
            indice=indice,
            base_seed=base_seed,
            base_dir=base_dir,
            usar_rembg=False,
        )
    except (WorkspaceError, BuilderError, ValueError, OSError) as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    return JSONResponse(status_code=200, content=res)


@router.post("/api/clientes/{slug}/aleatorizar-v3")
async def api_aleatorizar_v3_cliente(request: Request, slug: str) -> JSONResponse:
    base_dir = _base_dir(request)
    try:
        slug_limpo = validar_slug(slug)
    except WorkspaceError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    try:
        facts, meta = carregar_cliente(slug_limpo, base_dir=base_dir)
    except WorkspaceError as exc:
        return JSONResponse(status_code=404, content={"ok": False, "erro": str(exc)})

    travas_limpas: list[TravaKeyV3] = []
    seed_val: Optional[int] = None
    try:
        raw: Any = await request.json()
        if isinstance(raw, dict):
            if isinstance(raw.get("travas"), list):
                travas_limpas = [
                    str(t).strip()  # type: ignore[misc]
                    for t in raw["travas"]
                    if str(t).strip() in _TRAVAS_VALIDAS
                ]
            if raw.get("seed") is not None and str(raw.get("seed")).strip():
                seed_val = _parse_int(raw.get("seed"), 1001, 1, 999_999_999)
    except Exception:
        pass

    if seed_val is None:
        seed_val = random.randint(10_000, 999_999)

    paths = resolver_caminhos_cliente(slug_limpo, base_dir=base_dir)
    _, fotos_inputs = descobrir_midia_cliente(paths.inputs_dir, avisar_truncamento=False)
    hero_abs: Optional[Path] = None
    for foto in fotos_inputs:
        if foto.stem.lower() == "hero":
            hero_abs = foto
            break
    if hero_abs is None and fotos_inputs:
        hero_abs = fotos_inputs[0]

    proibidos = carregar_proibidos_v3(base_dir)
    novo_design = sortear_design_v3(
        seed=seed_val,
        design_atual=facts.design_v3,
        travas=travas_limpas,
        hero_image_abs=hero_abs,
        qtd_fotos_galeria=len(fotos_inputs),
        proibidos=proibidos,
    )

    facts_atualizado = facts.model_copy(
        update={"motor_visual": "v3_modular", "design_v3": novo_design}
    )
    salvar_cliente(slug_limpo, facts_atualizado, meta=meta, base_dir=base_dir)
    sincronizar_para_entrada(slug_limpo, base_dir=base_dir)

    receita = resumir_receita_v3(novo_design)
    cached = carregar_copy_cache(slug_limpo, base_dir / "cache")
    if cached is None:
        return JSONResponse(
            status_code=200,
            content={
                "ok": True,
                "build_ok": False,
                "salvo_sem_build": True,
                "receita": receita,
                "resumo": (
                    f"Nova composição sorteada (DNA {receita['dna_nome']} · seed #{novo_design.seed}) "
                    "e salva no cliente. Gere com IA uma vez para compilar o preview."
                ),
            },
        )

    nichos_dir = (base_dir / "nichos") if (base_dir / "nichos").is_dir() else (BASE_DIR / "nichos")
    blocos_dir = (base_dir / "blocos") if (base_dir / "blocos").is_dir() else (BASE_DIR / "blocos")
    try:
        niche_config, niche_dir = carregar_config_nicho(facts_atualizado.nicho, nichos_dir)
        res = construir_site_v3(
            facts_atualizado,
            niche_config,
            client_dir=base_dir / "entrada" / slug_limpo,
            niche_dir=niche_dir,
            base_dir=BASE_DIR,
            pasta_entrada=base_dir / "entrada",
            pasta_cache=base_dir / "cache",
            pasta_blocos=blocos_dir,
            dist_dir=base_dir / "dist" / slug_limpo,
            sem_ia=True,
            usar_rembg=False,
            copy_override=cached,
        )
        registrar_build(slug_limpo, res.preset_nome, res.css_bytes, base_dir=base_dir)
    except (BuilderError, OSError, ValueError) as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    css_kb = f"{res.css_bytes / 1024:.1f} KB".replace(".", ",")
    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "build_ok": True,
            "salvo_sem_build": False,
            "css_bytes": res.css_bytes,
            "css_kb": css_kb,
            "receita": receita,
            "resumo": (
                f"Nova composição sorteada e compilada em {css_kb} (0 tokens): "
                f"{receita['dna_nome']} · {receita['blocos']['hero']['nome']} · "
                f"{receita['blocos']['servicos']['nome']}."
            ),
        },
    )

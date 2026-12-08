"""API do seletor visual de 4 modos de logo (1 clique) no editor do cliente."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from core.logo_modes import (
    ORDEM_MODOS_LOGO_V3,
    ROTULOS_MODOS_LOGO,
    analisar_bordas_logo_cielab,
)
from core.schemas_v3 import DesignV3Config, LogoModoV3
from core.workspace import (
    WorkspaceError,
    carregar_cliente,
    descobrir_midia_cliente,
    resolver_caminhos_cliente,
    salvar_cliente,
    validar_slug,
)

router = APIRouter()
MODOS_ACEITOS: tuple[LogoModoV3, ...] = ("auto", *ORDEM_MODOS_LOGO_V3)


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


def _modo_atual_cliente(facts) -> LogoModoV3:
    if facts.design_v3 is not None:
        return facts.design_v3.logo_modo
    if facts.forcar_wordmark:
        return "wordmark"
    if facts.manter_fundo_logo:
        return "selo"
    return "auto"


@router.get("/api/clientes/{slug}/logo-modos")
async def api_obter_logo_modos(request: Request, slug: str) -> JSONResponse:
    base_dir = _base_dir(request)
    slug_limpo, facts, _ = _carregar_ou_404(slug, base_dir)
    paths = resolver_caminhos_cliente(slug_limpo, base_dir=base_dir)
    logo_arq, _ = descobrir_midia_cliente(paths.inputs_dir, avisar_truncamento=False)

    analise = analisar_bordas_logo_cielab(logo_arq)
    modo_atual = _modo_atual_cliente(facts)
    modo_efetivo = (
        "wordmark"
        if (facts.forcar_wordmark or not analise.valida)
        else (analise.modo_recomendado if modo_atual == "auto" else modo_atual)
    )

    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "slug": slug_limpo,
            "nome_empresa": facts.nome_empresa,
            "logo_url": f"/api/clientes/{slug_limpo}/midia/{logo_arq.name}" if logo_arq else None,
            "logo_modo": modo_atual,
            "modo_efetivo": modo_efetivo,
            "analise": {
                "valida": analise.valida,
                "largura": analise.largura,
                "altura": analise.altura,
                "borda_transparente": analise.borda_transparente,
                "cor_borda_hex": analise.cor_borda_hex,
                "delta_e_medio": analise.delta_e_medio,
                "modo_recomendado": analise.modo_recomendado,
                "motivo": analise.motivo,
            },
            "modos": [
                {
                    "id": m,
                    "titulo": ROTULOS_MODOS_LOGO[m]["titulo"],
                    "descricao": ROTULOS_MODOS_LOGO[m]["descricao"],
                    "recomendado": m == analise.modo_recomendado,
                }
                for m in ORDEM_MODOS_LOGO_V3
            ],
        },
    )


@router.post("/api/clientes/{slug}/logo-modo")
async def api_salvar_logo_modo(request: Request, slug: str) -> JSONResponse:
    base_dir = _base_dir(request)
    slug_limpo, facts, meta = _carregar_ou_404(slug, base_dir)

    try:
        raw: Any = await request.json()
    except Exception:
        raw = {}

    modo = str((raw or {}).get("logo_modo") or "").strip().lower()
    if modo not in MODOS_ACEITOS:
        return JSONResponse(
            status_code=400,
            content={"ok": False, "erro": f"Modo de logo inválido '{modo}'. Use: {', '.join(MODOS_ACEITOS)}."},
        )

    design_atual = facts.design_v3 or DesignV3Config()
    novo_design = design_atual.model_copy(update={"logo_modo": modo})
    facts_atualizado = facts.model_copy(
        update={
            "motor_visual": "v3_modular",
            "design_v3": novo_design,
            "forcar_wordmark": modo == "wordmark",
            "manter_fundo_logo": modo in ("integrar_fundo", "selo"),
        }
    )
    salvar_cliente(slug_limpo, facts_atualizado, meta=meta, base_dir=base_dir)

    paths = resolver_caminhos_cliente(slug_limpo, base_dir=base_dir)
    logo_arq, _ = descobrir_midia_cliente(paths.inputs_dir, avisar_truncamento=False)
    analise = analisar_bordas_logo_cielab(logo_arq)
    modo_efetivo = (
        "wordmark"
        if not analise.valida
        else (analise.modo_recomendado if modo == "auto" else modo)
    )

    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "slug": slug_limpo,
            "logo_modo": modo,
            "modo_efetivo": modo_efetivo,
            "modo_recomendado": analise.modo_recomendado,
            "cor_borda_hex": analise.cor_borda_hex,
            "delta_e_medio": analise.delta_e_medio,
            "resumo": f"Modo de logo salvo: {ROTULOS_MODOS_LOGO.get(modo_efetivo, {}).get('titulo', modo_efetivo)} (layout mantido intacto).",
        },
    )

"""Rotas da Etapa 6: Preencher Formulário com IA (Texto Solto) e Camada custom/ por Cliente."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from core import intake_parser
from core.custom_overrides import carregar_custom_cliente, salvar_custom_cliente
from core.intake_parser import IntakeParserError
from core.workspace import WorkspaceError, carregar_cliente, validar_slug

router = APIRouter()

_MAX_TEXTO_SOLTO_CHARS = 12_000


def _base_dir(request: Request) -> Path:
    return Path(request.app.state.base_dir)


@router.post("/api/clientes/preencher-ia")
async def api_preencher_formulario_ia(request: Request) -> JSONResponse:
    """Extrai dados de texto solto via Flash-Lite e retorna JSON para preencher o formulário."""
    try:
        raw: Any = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"ok": False, "erro": "JSON inválido."})
    if not isinstance(raw, dict):
        return JSONResponse(status_code=400, content={"ok": False, "erro": "Corpo inválido."})

    texto_bruto = str(raw.get("texto_bruto") or "").strip()
    nicho = str(raw.get("nicho") or "serralheria").strip().lower() or "serralheria"

    if not texto_bruto:
        return JSONResponse(
            status_code=400,
            content={"ok": False, "erro": "Cole a ficha do Google Maps ou o texto do cliente antes de preencher."},
        )
    if len(texto_bruto) > _MAX_TEXTO_SOLTO_CHARS:
        texto_bruto = texto_bruto[:_MAX_TEXTO_SOLTO_CHARS]

    try:
        resultado = intake_parser.extrair_dados_brutos(texto_bruto, nicho=nicho)
    except IntakeParserError as exc:
        msg = str(exc)
        if "GEMINI_API_KEY" in msg:
            msg = (
                "Chave GEMINI_API_KEY não configurada no arquivo .env. "
                "Configure a chave para preencher automaticamente ou digite os campos abaixo."
            )
        return JSONResponse(status_code=400, content={"ok": False, "erro": msg})

    dados_dict = resultado.dados.model_dump(mode="json")
    slug_sugerido = ""
    if resultado.dados.nome_empresa:
        try:
            slug_sugerido = intake_parser.gerar_slug_seguro(
                resultado.dados.nome_empresa, fallback=resultado.dados.nicho or nicho
            )
        except WorkspaceError:
            slug_sugerido = ""

    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "dados": dados_dict,
            "slug_sugerido": slug_sugerido,
            "campos_faltantes": resultado.campos_faltantes,
            "observacoes": resultado.observacoes,
        },
    )


@router.get("/api/clientes/{slug}/custom")
async def api_obter_custom_cliente(request: Request, slug: str) -> JSONResponse:
    base_dir = _base_dir(request)
    try:
        slug_limpo = validar_slug(slug)
        carregar_cliente(slug_limpo, base_dir=base_dir)
    except WorkspaceError as exc:
        return JSONResponse(status_code=404, content={"ok": False, "erro": str(exc)})

    ov = carregar_custom_cliente(slug_limpo, base_dir=base_dir)
    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "slug": slug_limpo,
            "ativo": ov.ativo,
            "tem_css": ov.tem_css,
            "css_text": ov.css_text,
            "head_html": ov.head_html,
            "body_html": ov.body_html,
        },
    )


@router.post("/api/clientes/{slug}/custom")
async def api_salvar_custom_cliente(request: Request, slug: str) -> JSONResponse:
    base_dir = _base_dir(request)
    try:
        slug_limpo = validar_slug(slug)
        carregar_cliente(slug_limpo, base_dir=base_dir)
    except WorkspaceError as exc:
        return JSONResponse(status_code=404, content={"ok": False, "erro": str(exc)})

    try:
        raw: Any = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"ok": False, "erro": "JSON inválido."})
    if not isinstance(raw, dict):
        return JSONResponse(status_code=400, content={"ok": False, "erro": "Corpo inválido."})

    try:
        ov = salvar_custom_cliente(
            slug_limpo,
            css_text=str(raw.get("css_text") or ""),
            head_html=str(raw.get("head_html") or ""),
            body_html=str(raw.get("body_html") or ""),
            base_dir=base_dir,
        )
    except WorkspaceError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "slug": slug_limpo,
            "ativo": ov.ativo,
            "tem_css": ov.tem_css,
            "resumo": (
                f"Ajustes protegidos salvos em inputs/{slug_limpo}/custom/. "
                "Clique em 'Gerar rascunho (sem IA)' no topo para aplicar no site."
                if ov.ativo
                else f"Arquivos custom/ de '{slug_limpo}' limpos."
            ),
        },
    )

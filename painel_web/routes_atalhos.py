"""Rotas de atalhos de produtividade do Painel Web Local (V2 — MT 3.4)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from core.intake_parser import (
    _limpar_lista_strings,
    _limpar_texto_ou_none,
    _normalizar_hex,
    _normalizar_numero,
    _normalizar_uf,
    _validar_avaliacoes_reais,
    gerar_slug_seguro,
    normalizar_telefone_br,
)
from core.schemas import ClientFacts
from core.workspace import WorkspaceError, salvar_cliente, validar_slug
from painel_web.routes_clientes import _ler_corpo, _traduzir_erro_validacao

router = APIRouter()

_NICHO_RE = re.compile(r"^[a-z0-9_-]+$")
_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", flags=re.IGNORECASE)


def _base_dir(request: Request) -> Path:
    return Path(request.app.state.base_dir)


def _limpar_cercas_markdown(texto: str) -> str:
    bruto = (texto or "").strip()
    if not bruto:
        return ""
    if not bruto.startswith("{"):
        m = _FENCE_RE.search(bruto)
        if m:
            return m.group(1).strip()
    bruto = re.sub(r"^```(?:json)?\s*", "", bruto, flags=re.IGNORECASE)
    bruto = re.sub(r"\s*```$", "", bruto)
    return bruto.strip()


def _extrair_servicos(raw_servicos: Any) -> list[str]:
    if isinstance(raw_servicos, list):
        return _limpar_lista_strings(raw_servicos, max_items=12, max_len=80)
    if isinstance(raw_servicos, str):
        linhas = [ln.strip() for ln in raw_servicos.splitlines() if ln.strip()]
        return _limpar_lista_strings(linhas, max_items=12, max_len=80)
    return []


def _montar_payload_facts(
    raw_dados: dict[str, Any],
    slug_final: str,
    nicho_padrao: str,
) -> dict[str, Any]:
    wpp_1, exib_1 = normalizar_telefone_br(raw_dados.get("whatsapp_e164"))
    wpp_2, exib_2 = normalizar_telefone_br(raw_dados.get("telefone_exibicao"))
    whatsapp_final = wpp_1 or wpp_2 or (_limpar_texto_ou_none(raw_dados.get("whatsapp_e164")) or "")
    exib_final = _limpar_texto_ou_none(raw_dados.get("telefone_exibicao"), max_len=20)
    if exib_final and normalizar_telefone_br(exib_final)[0] is None:
        exib_final = None
    if exib_final is None:
        exib_final = exib_1 or exib_2 or ""

    nicho_json = _limpar_texto_ou_none(raw_dados.get("nicho"), max_len=40)
    nicho_final = (
        nicho_json.lower()
        if nicho_json and _NICHO_RE.match(nicho_json.lower())
        else nicho_padrao
    )

    raw_reviews = raw_dados.get("avaliacoes_reais")
    reviews_validas = _validar_avaliacoes_reais(raw_reviews if isinstance(raw_reviews, list) else [])

    forcar_wm_raw = raw_dados.get("forcar_wordmark")
    forcar_wm = forcar_wm_raw in (True, "true", "True", "1", "on")

    return {
        "slug": slug_final,
        "nicho": nicho_final,
        "nome_empresa": _limpar_texto_ou_none(raw_dados.get("nome_empresa"), max_len=60) or "",
        "whatsapp_e164": whatsapp_final,
        "telefone_exibicao": exib_final,
        "cidade": _limpar_texto_ou_none(raw_dados.get("cidade"), max_len=50) or "",
        "uf": _normalizar_uf(raw_dados.get("uf")) or "",
        "bairro": _limpar_texto_ou_none(raw_dados.get("bairro"), max_len=50) or "",
        "endereco_completo": _limpar_texto_ou_none(raw_dados.get("endereco_completo"), max_len=140) or "",
        "latitude": _normalizar_numero(raw_dados.get("latitude"), -90.0, 90.0),
        "longitude": _normalizar_numero(raw_dados.get("longitude"), -180.0, 180.0),
        "horario_funcionamento": _limpar_texto_ou_none(raw_dados.get("horario_funcionamento"), max_len=80) or "",
        "nota_google": _normalizar_numero(raw_dados.get("nota_google"), 1.0, 5.0),
        "total_avaliacoes": _normalizar_numero(raw_dados.get("total_avaliacoes"), 0, inteiro=True),
        "anos_experiencia": _normalizar_numero(raw_dados.get("anos_experiencia"), 1, 80, inteiro=True),
        "servicos_brutos": _extrair_servicos(raw_dados.get("servicos_brutos")),
        "observacoes_dono": _limpar_texto_ou_none(raw_dados.get("observacoes_dono"), max_len=400),
        "avaliacoes_reais": [rev.model_dump(mode="json") for rev in reviews_validas],
        "logo_arquivo": None,
        "fotos_arquivos": [],
        "forcar_wordmark": forcar_wm,
        "cor_primaria": _normalizar_hex(raw_dados.get("cor_primaria")),
        "cor_secundaria": _normalizar_hex(raw_dados.get("cor_secundaria")),
        "preset": _limpar_texto_ou_none(raw_dados.get("preset"), max_len=40),
        "motor_visual": "v3_modular",
    }


@router.post("/api/clientes/importar-json")
async def api_importar_json(request: Request) -> JSONResponse:
    base_dir = _base_dir(request)
    try:
        raw = await _ler_corpo(request)
    except Exception:
        return JSONResponse(status_code=400, content={"ok": False, "erro": "Requisição inválida."})

    nicho_req = _limpar_texto_ou_none(raw.get("nicho"), max_len=40)
    nicho_padrao = (nicho_req or "serralheria").lower()
    if not _NICHO_RE.match(nicho_padrao):
        return JSONResponse(status_code=400, content={"ok": False, "erro": "Nicho inválido."})

    slug_req = _limpar_texto_ou_none(raw.get("slug"), max_len=120)
    if slug_req is not None:
        try:
            slug_req = validar_slug(slug_req)
        except WorkspaceError as exc:
            return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    json_limpo = _limpar_cercas_markdown(str(raw.get("json_bruto") or ""))
    if not json_limpo:
        return JSONResponse(
            status_code=400,
            content={"ok": False, "erro": "Cole o JSON pronto do cliente antes de importar."},
        )

    try:
        parsed = json.loads(json_limpo)
    except json.JSONDecodeError as exc:
        return JSONResponse(
            status_code=400,
            content={
                "ok": False,
                "erro": f"JSON inválido (linha {exc.lineno}, coluna {exc.colno}). Confira aspas e vírgulas.",
            },
        )

    if not isinstance(parsed, dict):
        return JSONResponse(
            status_code=400,
            content={"ok": False, "erro": "O conteúdo colado deve ser um objeto JSON ({ ... })."},
        )

    raw_dados = (
        parsed["dados"]
        if isinstance(parsed.get("dados"), dict) and "nome_empresa" not in parsed
        else parsed
    )

    slug_json = _limpar_texto_ou_none(raw_dados.get("slug"), max_len=120)
    if slug_req is not None:
        slug_final = slug_req
    elif slug_json is not None:
        try:
            slug_final = validar_slug(slug_json)
        except WorkspaceError as exc:
            return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})
    else:
        nome_base = _limpar_texto_ou_none(raw_dados.get("nome_empresa"), max_len=60)
        slug_final = gerar_slug_seguro(nome_base, fallback=nicho_padrao)

    payload_facts = _montar_payload_facts(raw_dados, slug_final, nicho_padrao)
    try:
        facts_validos = ClientFacts.model_validate(payload_facts)
    except ValidationError as exc:
        erros = _traduzir_erro_validacao(exc)
        campos = ", ".join(dict.fromkeys(item["campo"] for item in erros))
        return JSONResponse(
            status_code=422,
            content={
                "ok": False,
                "erro": f"O JSON foi lido, mas faltam campos obrigatórios ou há valores inválidos ({campos}).",
                "erros": erros,
            },
        )

    try:
        facts_salvos, meta_salvo = salvar_cliente(
            slug_final,
            facts_validos,
            meta={
                "slug": slug_final,
                "nicho": facts_validos.nicho,
                "status": "rascunho",
                "preset": facts_validos.preset,
            },
            base_dir=base_dir,
        )
    except WorkspaceError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "slug": facts_salvos.slug,
            "status": meta_salvo.status,
            "redirect_url": f"/clientes/{facts_salvos.slug}",
        },
    )

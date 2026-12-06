"""Rotas do Mini-CRM de vendas e exclusão segura de clientes (V2 — MT 4.2)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from core.workspace import (
    ClientSummary,
    WorkspaceError,
    atualizar_venda,
    carregar_cliente,
    excluir_cliente,
    listar_clientes,
    validar_slug,
)

router = APIRouter()

STATUS_VENDA_OPCOES: list[tuple[str, str]] = [
    ("a_prospectar", "A prospectar"),
    ("enviado", "Enviado"),
    ("respondeu_bem", "Respondeu bem"),
    ("negociando", "Negociando"),
    ("vendido", "Vendido"),
    ("sem_resposta", "Sem resposta"),
]
STATUS_VENDA_ROTULOS: dict[str, str] = dict(STATUS_VENDA_OPCOES)


def _base_dir(request: Request) -> Path:
    return Path(request.app.state.base_dir)


def formatar_brl(valor: float) -> str:
    """Formata valor numérico em moeda brasileira (ex.: R$ 1.500,00)."""
    texto = f"{max(0.0, float(valor)):,.2f}"
    return "R$ " + texto.replace(",", "X").replace(".", ",").replace("X", ".")


def calcular_resumo_crm(clientes: list[ClientSummary]) -> dict[str, Any]:
    """Calcula contadores comerciais e faturamento fechado dos clientes."""
    enviados = sum(1 for c in clientes if c.status_venda == "enviado")
    respondeu_bem = sum(1 for c in clientes if c.status_venda == "respondeu_bem")
    vendidos = sum(1 for c in clientes if c.status_venda == "vendido")
    faturamento = sum(
        float(c.valor_venda or 0.0) for c in clientes if c.status_venda == "vendido"
    )
    return {
        "total": len(clientes),
        "enviado": enviados,
        "respondeu_bem": respondeu_bem,
        "vendido": vendidos,
        "faturamento_fechado": round(faturamento, 2),
        "faturamento_fechado_fmt": formatar_brl(faturamento),
    }


def _parse_valor_venda(bruto: Any) -> Optional[float]:
    if bruto is None or isinstance(bruto, bool):
        return None
    if isinstance(bruto, (int, float)):
        val = float(bruto)
    else:
        limpo = str(bruto).strip().replace("R$", "").replace(" ", "")
        if not limpo:
            return None
        if "," in limpo and "." in limpo:
            limpo = limpo.replace(".", "").replace(",", ".")
        elif "," in limpo:
            limpo = limpo.replace(",", ".")
        try:
            val = float(limpo)
        except ValueError as exc:
            raise ValueError("Informe um valor de venda numérico válido.") from exc
    if val < 0:
        raise ValueError("O valor da venda não pode ser negativo.")
    return round(val, 2)


@router.patch("/api/clientes/{slug}/venda")
async def api_atualizar_venda(request: Request, slug: str) -> JSONResponse:
    base_dir = _base_dir(request)
    try:
        slug_limpo = validar_slug(slug)
    except WorkspaceError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    try:
        carregar_cliente(slug_limpo, base_dir=base_dir)
    except WorkspaceError:
        return JSONResponse(
            status_code=404,
            content={"ok": False, "erro": f"Cliente '{slug_limpo}' não encontrado."},
        )

    try:
        raw = await request.json()
    except Exception:
        raw = {}
    if not isinstance(raw, dict):
        return JSONResponse(status_code=400, content={"ok": False, "erro": "Payload JSON inválido."})

    kwargs: dict[str, Any] = {}
    if "status_venda" in raw:
        status_novo = str(raw.get("status_venda") or "").strip()
        if status_novo not in STATUS_VENDA_ROTULOS:
            return JSONResponse(
                status_code=422,
                content={"ok": False, "erro": f"Etapa comercial inválida: '{status_novo}'."},
            )
        kwargs["status_venda"] = status_novo

    if "valor_venda" in raw:
        try:
            kwargs["valor_venda"] = _parse_valor_venda(raw.get("valor_venda"))
        except ValueError as exc:
            return JSONResponse(status_code=422, content={"ok": False, "erro": str(exc)})

    if "notas_comerciais" in raw:
        kwargs["notas_comerciais"] = raw.get("notas_comerciais")

    try:
        meta = atualizar_venda(slug_limpo, base_dir=base_dir, **kwargs)
    except WorkspaceError as exc:
        return JSONResponse(status_code=422, content={"ok": False, "erro": str(exc)})

    resumo = calcular_resumo_crm(listar_clientes(base_dir=base_dir))
    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "slug": meta.slug,
            "status_venda": meta.status_venda,
            "status_venda_rotulo": STATUS_VENDA_ROTULOS.get(meta.status_venda, meta.status_venda),
            "valor_venda": meta.valor_venda,
            "notas_comerciais": meta.notas_comerciais,
            "resumo_crm": resumo,
        },
    )


@router.delete("/api/clientes/{slug}")
async def api_excluir_cliente(request: Request, slug: str) -> JSONResponse:
    base_dir = _base_dir(request)
    try:
        slug_limpo = validar_slug(slug)
    except WorkspaceError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    try:
        removidos = excluir_cliente(slug_limpo, base_dir=base_dir)
    except WorkspaceError as exc:
        msg = str(exc)
        status = 404 if "não encontrado" in msg else 400
        return JSONResponse(status_code=status, content={"ok": False, "erro": msg})

    resumo = calcular_resumo_crm(listar_clientes(base_dir=base_dir))
    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "slug": slug_limpo,
            "removidos": removidos,
            "resumo_crm": resumo,
        },
    )

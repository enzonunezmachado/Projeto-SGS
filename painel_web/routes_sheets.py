"""Rotas REST da Fase 2: Sincronização Google Sheets, CSV offline e importação segura de leads."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, File, Request, UploadFile
from fastapi.responses import JSONResponse

from core.sheets_sync import (
    MAX_CSV_BYTES,
    SheetLead,
    carregar_config_sheets,
    carregar_leads_sincronizados,
    importar_lead_para_workspace,
    salvar_config_sheets,
    salvar_csv_offline,
    sem_acento,
)

router = APIRouter()


def _base_dir(request: Request) -> Path:
    return Path(request.app.state.base_dir)


def _norm_filtro(texto: str) -> str:
    return " ".join(sem_acento(texto).split())


def _filtrar_leads(
    leads: list[SheetLead],
    *,
    q: str = "",
    nicho: str = "",
    status: str = "",
    tem_site: str = "",
    lote: str = "",
) -> list[SheetLead]:
    termo = _norm_filtro(q)
    nicho_f = _norm_filtro(nicho)
    status_f = _norm_filtro(status)
    tem_site_f = _norm_filtro(tem_site)
    lote_f = _norm_filtro(lote)
    lote_exato = bool(lote_f) and any(_norm_filtro(item.lote_prospeccao) == lote_f for item in leads)

    filtrados: list[SheetLead] = []
    for lead in leads:
        if nicho_f and _norm_filtro(lead.nicho) != nicho_f:
            continue
        if tem_site_f and tem_site_f not in _norm_filtro(lead.tem_site):
            continue
        if lote_f:
            lote_lead = _norm_filtro(lead.lote_prospeccao)
            if not lote_lead:
                continue
            if lote_exato and lote_lead != lote_f:
                continue
            if not lote_exato and lote_f not in lote_lead:
                continue
        if status_f:
            st_alvo = _norm_filtro(lead.status_venda_local or lead.status_planilha)
            if status_f == "salvo" and not lead.ja_salvo:
                continue
            if status_f == "novo" and lead.ja_salvo:
                continue
            if status_f not in ("salvo", "novo") and status_f not in st_alvo:
                continue
        if termo:
            blob = _norm_filtro(
                " ".join(
                    [
                        lead.planilha_id,
                        lead.nome,
                        lead.nome_dono,
                        lead.quem_atendeu,
                        lead.lote_prospeccao,
                        lead.cidade,
                        lead.bairro,
                        lead.endereco,
                        lead.nicho,
                        lead.subnicho,
                        lead.telefone_bruto,
                        lead.tem_site,
                        lead.alerta_followup,
                        lead.proximo_followup,
                        lead.ultimo_contato,
                        lead.valor_proposta,
                        lead.status_planilha,
                        lead.observacoes,
                    ]
                )
            )
            if termo not in blob:
                continue
        filtrados.append(lead)
    return filtrados


@router.get("/api/sheets/config")
async def api_obter_config_sheets(request: Request) -> JSONResponse:
    """Retorna a URL de planilha configurada e se há cópia CSV offline salva."""
    cfg = carregar_config_sheets(base_dir=_base_dir(request))
    return JSONResponse({"ok": True, **cfg})


@router.post("/api/sheets/config")
async def api_salvar_config_sheets(request: Request) -> JSONResponse:
    """Valida e salva a URL do Google Sheets (ou limpa quando enviada vazia)."""
    try:
        payload: dict[str, Any] = await request.json()
    except Exception:
        return JSONResponse({"ok": False, "erro": "Corpo JSON inválido."}, status_code=400)

    if not isinstance(payload, dict):
        return JSONResponse({"ok": False, "erro": "Envie um objeto JSON."}, status_code=400)

    sheets_url = str(payload.get("sheets_url") or "").strip()
    try:
        cfg = salvar_config_sheets(sheets_url, base_dir=_base_dir(request))
    except ValueError as exc:
        return JSONResponse({"ok": False, "erro": str(exc)}, status_code=422)

    return JSONResponse({"ok": True, **cfg})


@router.get("/api/sheets/leads")
async def api_listar_leads_sheets(
    request: Request,
    q: str = "",
    nicho: str = "",
    status: str = "",
    tem_site: str = "",
    lote: str = "",
) -> JSONResponse:
    """Recarrega a planilha online (ou CSV offline) e cruza com os clientes locais."""
    res = carregar_leads_sincronizados(base_dir=_base_dir(request))
    leads_filtrados = _filtrar_leads(
        res.leads,
        q=q,
        nicho=nicho,
        status=status,
        tem_site=tem_site,
        lote=lote,
    )
    corpo = res.to_dict()
    corpo["leads"] = [lead.to_dict() for lead in leads_filtrados]
    corpo["total_filtrados"] = len(leads_filtrados)
    return JSONResponse(corpo)


@router.post("/api/sheets/upload")
async def api_upload_csv_offline(
    request: Request,
    arquivo: UploadFile = File(...),
) -> JSONResponse:
    """Recebe um `.csv` local como fallback offline e retorna a fila atualizada."""
    nome = (arquivo.filename or "").lower()
    if nome and not nome.endswith(".csv"):
        return JSONResponse({"ok": False, "erro": "Envie um arquivo com extensão .csv."}, status_code=400)

    raw = await arquivo.read(MAX_CSV_BYTES + 1)
    if len(raw) > MAX_CSV_BYTES:
        return JSONResponse({"ok": False, "erro": "Arquivo CSV excede o limite de 5 MB."}, status_code=413)

    try:
        salvar_csv_offline(raw, base_dir=_base_dir(request))
    except ValueError as exc:
        return JSONResponse({"ok": False, "erro": str(exc)}, status_code=400)

    res = carregar_leads_sincronizados(base_dir=_base_dir(request))
    return JSONResponse(res.to_dict())


@router.post("/api/sheets/importar")
async def api_importar_lead_sheets(request: Request) -> JSONResponse:
    """Importa um lead da fila para `inputs/<slug>/` sem nunca sobrescrever clientes salvos."""
    try:
        payload: dict[str, Any] = await request.json()
    except Exception:
        return JSONResponse({"ok": False, "erro": "Corpo JSON inválido."}, status_code=400)

    if not isinstance(payload, dict):
        return JSONResponse({"ok": False, "erro": "Envie um objeto JSON."}, status_code=400)

    lead_source_id = str(payload.get("lead_source_id") or "").strip()
    slug_alvo = str(payload.get("slug_sugerido") or "").strip()
    if not lead_source_id and not slug_alvo:
        return JSONResponse(
            {"ok": False, "erro": "Informe `lead_source_id` ou `slug_sugerido` do lead."},
            status_code=422,
        )

    base_dir = _base_dir(request)
    res = carregar_leads_sincronizados(base_dir=base_dir)
    lead_encontrado: Optional[SheetLead] = None
    for item in res.leads:
        if (lead_source_id and item.lead_source_id == lead_source_id) or (
            slug_alvo and item.slug_sugerido == slug_alvo
        ):
            lead_encontrado = item
            break

    if lead_encontrado is None:
        return JSONResponse({"ok": False, "erro": "Lead não encontrado na fila atual."}, status_code=404)

    slug, criado = importar_lead_para_workspace(lead_encontrado, base_dir=base_dir)
    return JSONResponse(
        {
            "ok": True,
            "slug": slug,
            "criado": criado,
            "ja_existia": not criado,
            "url_cliente": f"/clientes/{slug}",
        }
    )

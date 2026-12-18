"""Rotas HTML e API de clientes do Dashboard Web Local (V2 — MT 3.1)."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import ValidationError

from core import intake_parser
from core.compositor_v3 import resumir_receita_v3
from core.custom_overrides import carregar_custom_cliente
from core.dna import DNAS_V3
from core.fontes_v3 import listar_fontes_v3_para_painel
from core.intake_parser import IntakeParserError, normalizar_telefone_br
from core.melhorias_v3 import sincronizar_cache_copy_ao_editar
from core.schemas import ClientFacts
from core.schemas_v3 import DesignV3Config, mapear_preset_legado_para_dna
from core.workspace import (
    BASE_DIR,
    WorkspaceError,
    carregar_cliente,
    descobrir_midia_cliente,
    listar_clientes,
    resolver_caminhos_cliente,
    salvar_cliente,
    validar_slug,
)
from painel_web.routes_crm import (
    STATUS_VENDA_OPCOES,
    STATUS_VENDA_ROTULOS,
    calcular_resumo_crm,
)
from painel_web.routes_wizard import calcular_alerta_followup

router = APIRouter()

_STATUS_ROTULOS = {
    "rascunho": "Rascunho",
    "gerado": "Gerado",
    "publicado": "Publicado",
}

_CAMPOS_ROTULOS = {
    "slug": "Identificador (slug)",
    "nicho": "Nicho",
    "nome_empresa": "Nome da empresa",
    "whatsapp_e164": "WhatsApp (55 + DDD + número)",
    "telefone_exibicao": "Telefone para exibição",
    "cidade": "Cidade",
    "uf": "UF",
    "bairro": "Bairro",
    "endereco_completo": "Endereço completo",
    "latitude": "Latitude",
    "longitude": "Longitude",
    "horario_funcionamento": "Horário de funcionamento",
    "nota_google": "Nota no Google",
    "total_avaliacoes": "Total de avaliações",
    "anos_experiencia": "Anos de experiência",
    "servicos_brutos": "Serviços",
    "observacoes_dono": "Observações do proprietário",
    "cor_primaria": "Cor primária (#RRGGBB)",
    "cor_secundaria": "Cor secundária (#RRGGBB)",
    "preset": "Preset visual",
    "fonte_preset": "Fonte da escrita",
    "instagram_url": "Instagram", "facebook_url": "Facebook", "email_contato": "E-mail de contato",
    "cnpj": "CNPJ", "cep": "CEP", "map_query_override": "Busca no Google Maps", "cidades_atendidas": "Cidades atendidas",
}


def _base_dir(request: Request) -> Path:
    return Path(request.app.state.base_dir)


def _templates(request: Request):
    return request.app.state.templates


def _listar_nichos(base_dir: Path) -> list[dict[str, str]]:
    pasta_nichos = base_dir / "nichos"
    if not pasta_nichos.is_dir():
        pasta_nichos = BASE_DIR / "nichos"
    if not pasta_nichos.is_dir():
        return [{"slug": "serralheria", "nome_exibicao": "Serralheria"}]

    itens: list[dict[str, str]] = []
    for sub in sorted(pasta_nichos.iterdir(), key=lambda p: p.name.lower()):
        cfg_path = sub / "config.json"
        if not sub.is_dir() or not cfg_path.is_file():
            continue
        try:
            raw = json.loads(cfg_path.read_text(encoding="utf-8"))
            itens.append(
                {
                    "slug": str(raw.get("nicho") or sub.name),
                    "nome_exibicao": str(raw.get("nome_exibicao") or sub.name.title()),
                }
            )
        except (OSError, json.JSONDecodeError):
            itens.append({"slug": sub.name, "nome_exibicao": sub.name.title()})
    return itens or [{"slug": "serralheria", "nome_exibicao": "Serralheria"}]


def _formatar_css_kb(css_bytes: Optional[int]) -> str:
    if css_bytes is None:
        return "—"
    return f"{css_bytes / 1024:.1f} KB".replace(".", ",")


def _formatar_data_curta(iso_str: Optional[str]) -> str:
    if not iso_str:
        return "—"
    try:
        dt = datetime.fromisoformat(iso_str)
        return dt.strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return iso_str


def _traduzir_erro_validacao(exc: ValidationError) -> list[dict[str, str]]:
    erros: list[dict[str, str]] = []
    for err in exc.errors():
        loc = [str(parte) for parte in err.get("loc", ()) if isinstance(parte, (str, int))]
        campo = loc[0] if loc else "geral"
        rotulo = _CAMPOS_ROTULOS.get(campo, campo)
        tipo = err.get("type", "")
        msg = err.get("msg", "Valor inválido.")
        if "missing" in tipo or "none_required" in tipo or "string_type" in tipo:
            texto = f"Preencha o campo '{rotulo}'."
        elif "string_too_short" in tipo or "too_short" in tipo:
            texto = f"'{rotulo}' está muito curto ou vazio."
        elif "string_too_long" in tipo or "too_long" in tipo:
            texto = f"'{rotulo}' excedeu o limite permitido."
        elif "string_pattern_mismatch" in tipo:
            if campo == "whatsapp_e164":
                texto = "Informe um WhatsApp válido com DDD (ex.: (11) 99999-9999 ou 5511999999999)."
            elif campo in ("cor_primaria", "cor_secundaria"):
                texto = f"'{rotulo}' deve estar no formato hexadecimal #RRGGBB."
            elif campo == "uf":
                texto = "Informe a UF com 2 letras (ex.: SP)."
            else:
                texto = f"Formato inválido em '{rotulo}'."
        else:
            texto = f"Erro em '{rotulo}': {msg}"
        erros.append({"campo": campo, "mensagem": texto})
    return erros


def _limpar_opt_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    limpo = str(val).strip()
    return limpo or None


def _parse_opt_num(val: Any, *, inteiro: bool) -> Any:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, str):
        limpo = val.strip()
        if not limpo:
            return None
        try:
            return int(limpo) if inteiro else float(limpo.replace(",", "."))
        except ValueError:
            return val
    return val


def _normalizar_payload_edicao(
    slug: str,
    raw: dict[str, Any],
    existente: Optional[ClientFacts],
) -> dict[str, Any]:
    base = existente.model_dump(mode="json") if existente is not None else {}
    dados = dict(base)

    for campo in (
        "nicho", "nome_empresa", "telefone_exibicao", "cidade",
        "uf", "bairro", "endereco_completo", "horario_funcionamento",
    ):
        if campo in raw:
            dados[campo] = _limpar_opt_str(raw.get(campo)) or ""

    if "whatsapp_e164" in raw:
        bruto_wpp = _limpar_opt_str(raw.get("whatsapp_e164")) or ""
        wpp_norm, exib_norm = normalizar_telefone_br(bruto_wpp)
        dados["whatsapp_e164"] = wpp_norm if wpp_norm else bruto_wpp
        if not dados.get("telefone_exibicao") and exib_norm:
            dados["telefone_exibicao"] = exib_norm

    for campo in (
        "observacoes_dono", "cor_primaria", "cor_secundaria", "preset", "link_maps",
        "instagram_url", "facebook_url", "email_contato", "cnpj", "cep", "map_query_override",
    ):
        if campo in raw:
            dados[campo] = _limpar_opt_str(raw.get(campo))

    if "cidades_atendidas" in raw:
        bruto_cid = raw.get("cidades_atendidas")
        if isinstance(bruto_cid, list):
            dados["cidades_atendidas"] = [str(x).strip() for x in bruto_cid if str(x).strip()][:8]
        elif isinstance(bruto_cid, str):
            dados["cidades_atendidas"] = [x.strip() for x in bruto_cid.replace("\n", ",").split(",") if x.strip()][:8]

    for campo, eh_int in (
        ("latitude", False), ("longitude", False), ("nota_google", False),
        ("total_avaliacoes", True), ("anos_experiencia", True),
    ):
        if campo in raw:
            dados[campo] = _parse_opt_num(raw.get(campo), inteiro=eh_int)

    if "servicos_brutos" in raw:
        bruto_srv = raw.get("servicos_brutos")
        if isinstance(bruto_srv, list):
            dados["servicos_brutos"] = [str(s).strip() for s in bruto_srv if str(s).strip()]
        elif isinstance(bruto_srv, str):
            dados["servicos_brutos"] = [ln.strip() for ln in bruto_srv.splitlines() if ln.strip()]
        else:
            dados["servicos_brutos"] = []

    for campo_bool in ("forcar_wordmark", "manter_fundo_logo", "modo_demonstracao"):
        if campo_bool in raw:
            val_bool = raw.get(campo_bool)
            dados[campo_bool] = val_bool in (True, "true", "True", "1", "on")

    if "fonte_preset" in raw:
        fonte_val = (_limpar_opt_str(raw.get("fonte_preset")) or "auto").lower()
        design_atual = dados.get("design_v3")
        if isinstance(design_atual, dict):
            dados["design_v3"] = {**design_atual, "fonte_preset": fonte_val}
        elif fonte_val != "auto":
            dna_base = mapear_preset_legado_para_dna(dados.get("preset")) or "clean"
            dados["design_v3"] = {**DesignV3Config(dna=dna_base).model_dump(mode="json"), "fonte_preset": fonte_val}

    dados["motor_visual"] = "v3_modular"
    dados["slug"] = slug
    return dados


def _rotulo_dna_v3(valor: Optional[str]) -> str:
    dna_id = mapear_preset_legado_para_dna(valor)
    if dna_id and dna_id in DNAS_V3:
        return f"DNA {DNAS_V3[dna_id].nome}"
    return "Motor v3 (automático)"


async def _ler_corpo(request: Request) -> dict[str, Any]:
    ctype = (request.headers.get("content-type") or "").lower()
    if "application/json" in ctype:
        body = await request.json()
        return body if isinstance(body, dict) else {}
    form = await request.form()
    return dict(form)


@router.get("/", response_class=HTMLResponse)
async def dashboard(request: Request) -> HTMLResponse:
    base_dir = _base_dir(request)
    clientes_raw = listar_clientes(base_dir=base_dir)
    clientes = []
    for c in clientes_raw:
        precisa_followup, dias_envio = calcular_alerta_followup(c.status_venda, c.enviado_em)
        clientes.append(
            {
                "slug": c.slug,
                "nome_empresa": c.nome_empresa,
                "nicho": c.nicho,
                "status": c.status,
                "status_rotulo": _STATUS_ROTULOS.get(c.status, c.status.title()),
                "preset": c.preset or "v3",
                "preset_titulo": _rotulo_dna_v3(c.preset),
                "ultimo_build_fmt": _formatar_data_curta(c.ultimo_build_em),
                "css_kb_fmt": _formatar_css_kb(c.ultimo_build_css_bytes),
                "qtd_fotos": c.qtd_fotos,
                "tem_logo": c.tem_logo,
                "deploy_url": c.deploy_url,
                "status_venda": c.status_venda,
                "status_venda_rotulo": STATUS_VENDA_ROTULOS.get(c.status_venda, c.status_venda),
                "valor_venda": c.valor_venda,
                "valor_venda_input": f"{c.valor_venda:.2f}" if c.valor_venda is not None else "",
                "notas_comerciais": c.notas_comerciais or "",
                "precisa_followup": precisa_followup,
                "dias_desde_envio": dias_envio,
                "aviso_fotos_excedentes": c.aviso_fotos_excedentes,
            }
        )
    resumo_crm = calcular_resumo_crm(clientes_raw)
    contagem = {
        "total": len(clientes),
        "rascunho": sum(1 for c in clientes if c["status"] == "rascunho"),
        "gerado": sum(1 for c in clientes if c["status"] == "gerado"),
        "publicado": sum(1 for c in clientes if c["status"] == "publicado"),
        "followup_pendente": sum(1 for c in clientes if c["precisa_followup"]),
        **resumo_crm,
    }
    return _templates(request).TemplateResponse(
        request,
        "index.html",
        {
            "clientes": clientes,
            "contagem": contagem,
            "nichos": _listar_nichos(base_dir),
            "status_venda_opcoes": STATUS_VENDA_OPCOES,
            "pagina_ativa": "clientes",
        },
    )


@router.get("/novo", response_class=HTMLResponse)
async def pagina_novo(request: Request) -> HTMLResponse:
    base_dir = _base_dir(request)
    return _templates(request).TemplateResponse(
        request,
        "novo.html",
        {
            "nichos": _listar_nichos(base_dir),
            "pagina_ativa": "novo",
        },
    )


@router.get("/guia", response_class=HTMLResponse)
async def pagina_guia(request: Request) -> HTMLResponse:
    return _templates(request).TemplateResponse(
        request,
        "guia.html",
        {
            "pagina_ativa": "guia",
        },
    )


@router.post("/api/clientes/intake")
async def api_intake_cliente(request: Request) -> JSONResponse:
    base_dir = _base_dir(request)
    raw = await _ler_corpo(request)
    texto_bruto = str(raw.get("texto_bruto") or "").strip()
    nicho = str(raw.get("nicho") or "serralheria").strip().lower() or "serralheria"
    slug_raw = _limpar_opt_str(raw.get("slug"))

    if not texto_bruto:
        return JSONResponse(
            status_code=400,
            content={"ok": False, "erro": "Cole o texto do cliente antes de enviar."},
        )
    if slug_raw is not None:
        try:
            slug_raw = validar_slug(slug_raw)
        except WorkspaceError as exc:
            return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    try:
        criado = intake_parser.criar_rascunho_de_texto(
            texto_bruto,
            nicho=nicho,
            slug=slug_raw,
            base_dir=base_dir,
        )
    except IntakeParserError as exc:
        msg = str(exc)
        status = 422 if "faltam campos obrigatórios" in msg else 400
        if "GEMINI_API_KEY" in msg:
            msg = (
                "Chave GEMINI_API_KEY não configurada no arquivo .env. "
                "Configure a chave para extrair automaticamente ou use a aba 'Cadastro manual'."
            )
        return JSONResponse(status_code=status, content={"ok": False, "erro": msg})
    except WorkspaceError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "slug": criado.slug,
            "status": criado.meta.status,
            "campos_faltantes": criado.intake.campos_faltantes,
            "observacoes": criado.intake.observacoes,
            "redirect_url": f"/clientes/{criado.slug}",
        },
    )


@router.get("/clientes/{slug}", response_class=HTMLResponse)
async def pagina_cliente(request: Request, slug: str) -> HTMLResponse:
    base_dir = _base_dir(request)
    try:
        slug_limpo = validar_slug(slug)
    except WorkspaceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        facts, meta = carregar_cliente(slug_limpo, base_dir=base_dir)
    except WorkspaceError as exc:
        raise HTTPException(status_code=404, detail=f"Cliente '{slug_limpo}' não encontrado.") from exc

    paths = resolver_caminhos_cliente(slug_limpo, base_dir=base_dir)
    logo_arq, fotos = descobrir_midia_cliente(paths.inputs_dir, avisar_truncamento=False)
    resumo_v3 = resumir_receita_v3(facts.design_v3) if facts.design_v3 is not None else None
    custom_estado = carregar_custom_cliente(slug_limpo, base_dir=base_dir)
    modelo_raw = (request.query_params.get("modelo_escolhido") or "").strip()
    modelo_escolhido = modelo_raw if modelo_raw.isdigit() and 1 <= int(modelo_raw) <= 30 else None

    return _templates(request).TemplateResponse(
        request,
        "cliente.html",
        {
            "facts": facts,
            "meta": meta,
            "status_rotulo": _STATUS_ROTULOS.get(meta.status, meta.status.title()),
            "resumo_v3": resumo_v3,
            "custom_estado": custom_estado,
            "modelo_escolhido": modelo_escolhido,
            "nichos": _listar_nichos(base_dir),
            "fontes_v3": listar_fontes_v3_para_painel(),
            "fonte_preset_atual": facts.design_v3.fonte_preset if facts.design_v3 else "auto",
            "servicos_texto": "\n".join(facts.servicos_brutos),
            "cidades_atendidas_texto": ", ".join(facts.cidades_atendidas),
            "midia": {
                "tem_logo": logo_arq is not None,
                "logo_nome": logo_arq.name if logo_arq else None,
                "tem_hero": any(p.stem == "hero" for p in fotos),
                "qtd_fotos": max(len(fotos), len(facts.fotos_arquivos)),
                "aviso_fotos_excedentes": (
                    f"{max(len(fotos), len(facts.fotos_arquivos))} fotos registradas (a galeria do site usa até 12)."
                    if max(len(fotos), len(facts.fotos_arquivos)) > 12
                    else None
                ),
            },
            "build_info": {
                "criado_em": _formatar_data_curta(meta.criado_em),
                "atualizado_em": _formatar_data_curta(meta.atualizado_em),
                "ultimo_build_em": _formatar_data_curta(meta.ultimo_build_em),
                "css_kb": _formatar_css_kb(meta.ultimo_build_css_bytes),
                "tem_dist": paths.dist_index_path.is_file(),
            },
            "pagina_ativa": "clientes",
        },
    )


@router.post("/api/clientes/{slug}")
async def api_salvar_cliente(request: Request, slug: str) -> JSONResponse:
    base_dir = _base_dir(request)
    try:
        slug_limpo = validar_slug(slug)
    except WorkspaceError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    raw = await _ler_corpo(request)
    existente: Optional[ClientFacts] = None
    try:
        existente, _ = carregar_cliente(slug_limpo, base_dir=base_dir)
    except WorkspaceError:
        existente = None

    payload = _normalizar_payload_edicao(slug_limpo, raw, existente)
    try:
        facts_validos = ClientFacts.model_validate(payload)
    except ValidationError as exc:
        return JSONResponse(
            status_code=422,
            content={
                "ok": False,
                "erro": "Corrija os campos destacados antes de salvar.",
                "erros": _traduzir_erro_validacao(exc),
            },
        )

    try:
        facts_salvos, meta_salvo = salvar_cliente(slug_limpo, facts_validos, base_dir=base_dir)
    except WorkspaceError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    cache_sinc = sincronizar_cache_copy_ao_editar(slug_limpo, existente, facts_salvos, base_dir=base_dir)
    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "slug": facts_salvos.slug,
            "status": meta_salvo.status,
            "preset": meta_salvo.preset,
            "atualizado_em": meta_salvo.atualizado_em,
            "cache_copy_sincronizado": cache_sinc,
            "redirect_url": f"/clientes/{facts_salvos.slug}",
        },
    )

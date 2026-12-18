"""Rotas da Fase 4: Estúdio de Edição Pós-Venda (Controles Seguros + Preview ao Vivo)."""

from __future__ import annotations

import asyncio
import re
import time
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import ValidationError

from core.builder import BuilderError, carregar_config_nicho, construir_site
from core.dna import DNAS_V3, ORDEM_DNAS_V3
from core.estudio_copy import (
    carregar_ou_sintetizar_copy,
    resumir_copy_para_estudio,
    salvar_copy_estudio,
)
from core.fontes_v3 import (
    FONTES_PREVIEW_PAINEL_URL,
    FONTES_VALIDAS_V3,
    exportar_mapa_fontes_v3_js,
    listar_fontes_v3_para_painel,
)
from core.intake_parser import normalizar_telefone_br
from core.melhorias_v3 import sincronizar_cache_copy_ao_editar
from core.logo_modes import ROTULOS_MODOS_LOGO
from core.schemas import ClientFacts
from core.schemas_v3 import (
    DesignV3Config,
    SecoesVisiveisV3,
    mapear_preset_legado_para_dna,
)
from core.workspace import (
    BASE_DIR,
    WorkspaceError,
    carregar_cliente,
    registrar_build,
    resolver_caminhos_cliente,
    salvar_cliente,
    sincronizar_para_entrada,
    validar_slug,
)
from painel_web.routes_midia import (
    _estado_midia,
    _sincronizar_refs_dados,
    _validar_cliente_existente,
    _validar_nome_arquivo_seguro,
)
from painel_web.routes_wizard import montar_whatsapp_previa

router = APIRouter()

_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_PROJECT_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
_MODOS_LOGO_VALIDOS = ("auto", "recortar", "integrar_fundo", "selo", "wordmark")
_TAMANHOS_LOGO_VALIDOS = ("P", "M", "G")


def _base_dir(request: Request) -> Path:
    return Path(request.app.state.base_dir)


def _templates(request: Request):
    return request.app.state.templates


def _pasta_nichos(base_dir: Path) -> Path:
    return (base_dir / "nichos") if (base_dir / "nichos").is_dir() else (BASE_DIR / "nichos")


def _pasta_blocos(base_dir: Path) -> Path:
    return (base_dir / "blocos") if (base_dir / "blocos").is_dir() else (BASE_DIR / "blocos")


def _formatar_css_kb(css_bytes: Optional[int]) -> str:
    if css_bytes is None:
        return "—"
    return f"{css_bytes / 1024:.1f} KB".replace(".", ",")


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


def _parse_hex_opcional(valor: Any, nome_campo: str) -> Optional[str]:
    if valor is None:
        return None
    limpo = str(valor).strip().upper()
    if not limpo:
        return None
    if not _HEX_RE.match(limpo):
        raise ValueError(f"{nome_campo} deve estar no formato hexadecimal #RRGGBB.")
    return limpo


def _montar_design_atualizado(
    facts: ClientFacts,
    visual: dict[str, Any],
) -> tuple[DesignV3Config, dict[str, Any]]:
    """Valida controles visuais seguros e retorna `(DesignV3Config, updates_facts)`."""
    atual = facts.design_v3 or DesignV3Config(
        dna=mapear_preset_legado_para_dna(facts.preset) or "clean",
    )
    updates_design: dict[str, Any] = {}
    updates_facts: dict[str, Any] = {"motor_visual": "v3_modular"}

    if "dna" in visual:
        raw_dna = str(visual.get("dna") or "").strip().lower()
        dna_mapeado = mapear_preset_legado_para_dna(raw_dna)
        if dna_mapeado is None:
            raise ValueError(f"Preset/DNA visual inválido: '{raw_dna}'.")
        updates_design["dna"] = dna_mapeado
        updates_facts["preset"] = dna_mapeado

    if "fonte_preset" in visual:
        fonte_raw = str(visual.get("fonte_preset") or "auto").strip().lower() or "auto"
        if fonte_raw not in FONTES_VALIDAS_V3:
            raise ValueError(f"Tipografia/fonte inválida: '{fonte_raw}'.")
        updates_design["fonte_preset"] = fonte_raw

    if "logo_modo" in visual:
        modo = str(visual.get("logo_modo") or "auto").strip().lower()
        if modo == "limpo":
            modo = "recortar"
        elif modo == "adesivo":
            modo = "selo"
        if modo not in _MODOS_LOGO_VALIDOS:
            raise ValueError(f"Modo da logo inválido: '{modo}'.")
        updates_design["logo_modo"] = modo
        updates_facts["forcar_wordmark"] = modo == "wordmark"

    if "tamanho_logo" in visual:
        tam = str(visual.get("tamanho_logo") or "M").strip().upper()
        if tam not in _TAMANHOS_LOGO_VALIDOS:
            raise ValueError("Tamanho da logo deve ser P, M ou G.")
        updates_design["tamanho_logo"] = tam

    if "cor_primaria" in visual:
        updates_facts["cor_primaria"] = _parse_hex_opcional(visual.get("cor_primaria"), "Cor primária")

    if "cor_secundaria" in visual:
        updates_facts["cor_secundaria"] = _parse_hex_opcional(visual.get("cor_secundaria"), "Cor de destaque")

    if "cor_header_override" in visual:
        updates_design["cor_header_override"] = _parse_hex_opcional(
            visual.get("cor_header_override"), "Cor do cabeçalho"
        )

    sec_raw = visual.get("secoes_visiveis")
    if isinstance(sec_raw, dict):
        sec_atual = atual.secoes_visiveis
        updates_design["secoes_visiveis"] = SecoesVisiveisV3(
            galeria=bool(sec_raw.get("galeria", sec_atual.galeria)),
            qualificador_orcamento=bool(
                sec_raw.get("qualificador_orcamento", sec_atual.qualificador_orcamento)
            ),
            mapa=bool(sec_raw.get("mapa", sec_atual.mapa)),
            avaliacoes=bool(sec_raw.get("avaliacoes", sec_atual.avaliacoes)),
        )

    novo_design = atual.model_copy(update=updates_design)
    updates_facts["design_v3"] = novo_design
    return novo_design, updates_facts


def _extrair_updates_contato(facts: ClientFacts, contato: dict[str, Any]) -> dict[str, Any]:
    """Extrai e normaliza edições de contato/negócio da sub-aba Textos."""
    updates: dict[str, Any] = {}
    for campo in ("nome_empresa", "cidade", "uf", "bairro", "endereco_completo", "horario_funcionamento"):
        if campo in contato:
            val = str(contato.get(campo) or "").strip()
            if val:
                updates[campo] = val.upper() if campo == "uf" else val

    for campo_opt in ("observacoes_dono", "instagram_url", "facebook_url", "email_contato", "cnpj"):
        if campo_opt in contato:
            val_opt = str(contato.get(campo_opt) or "").strip()
            updates[campo_opt] = val_opt or None

    if "anos_experiencia" in contato:
        raw_anos = str(contato.get("anos_experiencia") or "").strip()
        if not raw_anos:
            updates["anos_experiencia"] = None
        else:
            if not raw_anos.isdigit():
                raise ValueError("Anos de experiência deve ser um número inteiro (ex.: 15).")
            updates["anos_experiencia"] = int(raw_anos)

    if "whatsapp" in contato or "whatsapp_e164" in contato:
        bruto = str(contato.get("whatsapp_e164") or contato.get("whatsapp") or "").strip()
        if bruto:
            e164, exib = normalizar_telefone_br(bruto)
            if not e164:
                raise ValueError("WhatsApp inválido. Informe DDD + número (ex.: (11) 99999-9999).")
            updates["whatsapp_e164"] = e164
            if not str(contato.get("telefone_exibicao") or "").strip():
                updates["telefone_exibicao"] = exib

    if "telefone_exibicao" in contato:
        tel = str(contato.get("telefone_exibicao") or "").strip()
        if tel:
            updates["telefone_exibicao"] = tel

    if "servicos_brutos" in contato:
        raw_srv = contato.get("servicos_brutos")
        if isinstance(raw_srv, str):
            lista = [ln.strip() for ln in raw_srv.splitlines() if ln.strip()]
        elif isinstance(raw_srv, list):
            lista = [str(x).strip() for x in raw_srv if str(x).strip()]
        else:
            lista = []
        if lista:
            updates["servicos_brutos"] = lista[:12]

    if "modo_demonstracao" in contato:
        updates["modo_demonstracao"] = bool(contato.get("modo_demonstracao"))

    return updates


@router.get("/clientes/{slug}/estudio", response_class=HTMLResponse)
async def pagina_estudio(request: Request, slug: str) -> HTMLResponse:
    """Renderiza o Estúdio de Edição Pós-Venda em 2 colunas (Controles Seguros + Preview ao Vivo)."""
    base_dir = _base_dir(request)
    slug_limpo, facts, meta = _carregar_ou_404(slug, base_dir)
    paths = resolver_caminhos_cliente(slug_limpo, base_dir=base_dir)
    niche_config, _ = carregar_config_nicho(facts.nicho, _pasta_nichos(base_dir))
    copy_obj, veio_cache = carregar_ou_sintetizar_copy(
        slug_limpo, facts, niche_config, cache_dir=base_dir / "cache"
    )

    design = facts.design_v3 or DesignV3Config(
        dna=mapear_preset_legado_para_dna(meta.preset or facts.preset) or "clean",
    )
    midia = _estado_midia(slug_limpo, paths.inputs_dir)
    dnas_lista = [
        {"id": chave, "nome": DNAS_V3[chave].nome, "resumo": DNAS_V3[chave].subtitulo}
        for chave in ORDEM_DNAS_V3
    ]
    modos_logo = [
        {"id": "auto", "titulo": "Automático", "descricao": "Detecta o melhor acabamento da logo."},
        *[
            {"id": k, "titulo": v["titulo"], "descricao": v["descricao"]}
            for k, v in ROTULOS_MODOS_LOGO.items()
        ],
    ]
    cf_project = meta.cloudflare_project_name or slug_limpo
    wpp_url, wpp_msg = montar_whatsapp_previa(facts.nome_empresa, facts.whatsapp_e164, meta.deploy_url)

    return _templates(request).TemplateResponse(
        request,
        "estudio.html",
        {
            "facts": facts,
            "meta": meta,
            "design": design,
            "copy_resumo": resumir_copy_para_estudio(copy_obj),
            "copy_veio_cache": veio_cache,
            "midia": midia,
            "dnas": dnas_lista,
            "fontes_v3": listar_fontes_v3_para_painel(),
            "fontes_preview_url": FONTES_PREVIEW_PAINEL_URL,
            "fontes_mapa": exportar_mapa_fontes_v3_js(),
            "modos_logo": modos_logo,
            "tem_dist": paths.dist_index_path.is_file(),
            "css_kb": _formatar_css_kb(meta.ultimo_build_css_bytes),
            "cf_project_name": cf_project,
            "whatsapp_previa_url": wpp_url,
            "whatsapp_previa_msg": wpp_msg,
            "pagina_ativa": "clientes",
        },
    )


@router.post("/api/clientes/{slug}/estudio/salvar-e-gerar")
async def api_estudio_salvar_e_gerar(request: Request, slug: str) -> JSONResponse:
    """Salva controles seguros + textos e recompila o site SEM chamar Gemini."""
    base_dir = _base_dir(request)
    slug_limpo, facts, meta = _carregar_ou_404(slug, base_dir)

    try:
        body: Any = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"ok": False, "erro": "JSON inválido."})
    if not isinstance(body, dict):
        return JSONResponse(status_code=400, content={"ok": False, "erro": "Envie um objeto JSON."})

    visual = body.get("visual") if isinstance(body.get("visual"), dict) else {}
    textos = body.get("textos") if isinstance(body.get("textos"), dict) else {}
    contato = body.get("contato") if isinstance(body.get("contato"), dict) else {}
    cf_project_raw = body.get("cloudflare_project_name")

    try:
        _, updates_visual = _montar_design_atualizado(facts, visual)
        updates_contato = _extrair_updates_contato(facts, contato)
        updates_all = {**updates_contato, **updates_visual}
        facts_novo = ClientFacts.model_validate({**facts.model_dump(mode="python"), **updates_all})
    except (ValueError, ValidationError) as exc:
        return JSONResponse(status_code=422, content={"ok": False, "erro": str(exc)})

    meta_novo = meta
    if cf_project_raw is not None:
        cf_limpo = str(cf_project_raw).strip().lower()
        if cf_limpo:
            if not _PROJECT_NAME_RE.match(cf_limpo):
                return JSONResponse(
                    status_code=422,
                    content={"ok": False, "erro": "Nome do projeto Cloudflare inválido (use letras minúsculas, números e hífens)."},
                )
            meta_novo = meta.model_copy(update={"cloudflare_project_name": cf_limpo})

    inicio = time.perf_counter()
    try:
        niche_config, _ = carregar_config_nicho(facts_novo.nicho, _pasta_nichos(base_dir))
        facts_salvo, meta_salvo = salvar_cliente(slug_limpo, facts_novo, meta=meta_novo, base_dir=base_dir)
        sincronizar_cache_copy_ao_editar(slug_limpo, facts, facts_salvo, base_dir=base_dir)
        copy_salva, ajustado = salvar_copy_estudio(
            slug_limpo, textos, facts_salvo, niche_config, cache_dir=base_dir / "cache"
        )

        def _rodar_build_sem_ia():
            sincronizar_para_entrada(slug_limpo, base_dir=base_dir)
            return construir_site(
                slug_limpo,
                sem_ia=True,
                base_dir=base_dir,
                entrada_dir=base_dir / "entrada",
                cache_dir=base_dir / "cache",
                dist_root=base_dir / "dist",
                nichos_dir=_pasta_nichos(base_dir),
                blocos_dir=_pasta_blocos(base_dir),
            )

        resultado = await asyncio.to_thread(_rodar_build_sem_ia)
        meta_final = registrar_build(slug_limpo, resultado.preset_nome, resultado.css_bytes, base_dir=base_dir)
        from painel_web.routes_estudio_rascunho import limpar_rascunho_estudio

        limpar_rascunho_estudio(slug_limpo, base_dir=base_dir)
    except (BuilderError, WorkspaceError, ValueError) as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    duracao_ms = int((time.perf_counter() - inicio) * 1000)
    css_kb = _formatar_css_kb(resultado.css_bytes)
    wpp_url, wpp_msg = montar_whatsapp_previa(
        facts_salvo.nome_empresa, facts_salvo.whatsapp_e164, meta_final.deploy_url
    )
    aviso_limite = " (alguns textos foram ajustados ao limite de leitura)" if ajustado else ""
    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "slug": slug_limpo,
            "status": meta_final.status,
            "preset": resultado.preset_nome,
            "css_bytes": resultado.css_bytes,
            "css_kb": css_kb,
            "duracao_ms": duracao_ms,
            "preview_url": f"/preview/{slug_limpo}/?v={int(time.time() * 1000)}",
            "cloudflare_project_name": meta_final.cloudflare_project_name or slug_limpo,
            "deploy_url": meta_final.deploy_url or "",
            "whatsapp_previa_url": wpp_url,
            "whatsapp_previa_msg": wpp_msg,
            "copy": resumir_copy_para_estudio(copy_salva),
            "resumo": f"Preview atualizado em {duracao_ms} ms sem usar IA ({css_kb}){aviso_limite}.",
        },
    )


@router.post("/api/clientes/{slug}/midia/reordenar")
async def api_reordenar_galeria(request: Request, slug: str) -> JSONResponse:
    """Reordena fotos `galeria_*` de um cliente de forma atômica e segura dentro de `inputs/<slug>/`."""
    base_dir = _base_dir(request)
    pasta = _validar_cliente_existente(slug, base_dir)
    slug_limpo = validar_slug(slug)

    try:
        body: Any = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"ok": False, "erro": "JSON inválido."})
    ordem_raw = body.get("ordem") if isinstance(body, dict) else None
    if not isinstance(ordem_raw, list) or not ordem_raw:
        return JSONResponse(status_code=422, content={"ok": False, "erro": "Envie a lista 'ordem' com os nomes das fotos."})

    # Valida nomes seguros e existentes
    alvos: list[Path] = []
    vistos: set[str] = set()
    for nome_item in ordem_raw:
        nome = str(nome_item or "").strip()
        if not nome or nome in vistos:
            continue
        alvo = _validar_nome_arquivo_seguro(nome, pasta)
        if not alvo.stem.startswith("galeria_") or not alvo.is_file():
            return JSONResponse(
                status_code=400,
                content={"ok": False, "erro": f"Foto de galeria inválida ou inexistente: '{nome}'."},
            )
        vistos.add(nome)
        alvos.append(alvo)

    # Inclui eventuais fotos de galeria não mencionadas ao final para nunca perder arquivos
    restantes = sorted(
        (p for p in pasta.iterdir() if p.is_file() and p.stem.startswith("galeria_") and p.name not in vistos),
        key=lambda p: p.name.lower(),
    )
    sequencia_final = alvos + restantes

    # Renomeação em 2 passos via nomes temporários (evita sobrescrita entre galeria_01 e galeria_02)
    temporarios: list[tuple[Path, str]] = []
    for idx, orig in enumerate(sequencia_final, start=1):
        ext = orig.suffix.lower()
        tmp = pasta / f"_reord_tmp_{idx:02d}{ext}"
        orig.rename(tmp)
        temporarios.append((tmp, ext))

    for idx, (tmp, ext) in enumerate(temporarios, start=1):
        destino = pasta / f"galeria_{idx:02d}{ext}"
        tmp.rename(destino)

    _sincronizar_refs_dados(slug_limpo, pasta, base_dir)
    return JSONResponse(status_code=200, content=_estado_midia(slug_limpo, pasta))

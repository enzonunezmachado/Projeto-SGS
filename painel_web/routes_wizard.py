"""Rotas da Fase 3: Coletor Google Maps HD sob demanda, Checklist Anti-Erro e WhatsApp 1 clique."""

from __future__ import annotations

import asyncio
import mimetypes
import re
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

from core.maps_media_utils import (
    DEFAULT_MAX_FOTOS,
    MAX_FOTOS_COLETA,
    analisar_foto_local,
    classificar_orientacao,
    finalizar_fotos_selecionadas,
    marcar_melhor_hero,
    validar_url_maps,
)
from core.localizacao_maps import (
    eh_bairro_padrao_suspeito,
    eh_cidade_padrao_suspeita,
    montar_atualizacoes_localizacao_maps,
)
from core.maps_photos import coletar_midia_e_dados_maps
from core.maps_reviews import mesclar_avaliacoes_google
from core.melhorias_v3 import sincronizar_cache_copy_ao_editar
from core.workspace import (
    MAX_FOTOS_GALERIA,
    WorkspaceError,
    carregar_cliente,
    descobrir_midia_cliente,
    resolver_caminhos_cliente,
    salvar_cliente,
    validar_slug,
)

router = APIRouter()

_RAW_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
_RAW_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$")
_PLACEHOLDER_CIDADES = {"", "a definir", "cidade", "sp", "n/a", "-"}


def _base_dir(request: Request) -> Path:
    return Path(request.app.state.base_dir)


def _carregar_cliente_ou_erro(slug: str, base_dir: Path):
    try:
        slug_limpo = validar_slug(slug)
    except WorkspaceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    try:
        facts, meta = carregar_cliente(slug_limpo, base_dir=base_dir)
    except WorkspaceError as exc:
        raise HTTPException(status_code=404, detail=f"Cliente '{slug_limpo}' não encontrado.") from exc
    return slug_limpo, facts, meta


def _pasta_raw_maps(slug: str, base_dir: Path) -> Path:
    paths = resolver_caminhos_cliente(slug, base_dir=base_dir)
    return paths.inputs_dir / "raw_photos"


def _validar_arquivo_raw(raw_dir: Path, filename: str) -> Path:
    if (
        not filename
        or "/" in filename
        or "\\" in filename
        or ".." in filename
        or Path(filename).name != filename
        or not _RAW_NAME_RE.match(filename)
    ):
        raise HTTPException(status_code=400, detail="Nome de arquivo inválido.")
    if Path(filename).suffix.lower() not in _RAW_EXTS:
        raise HTTPException(status_code=400, detail="Extensão de imagem não permitida.")
    base_res = raw_dir.resolve()
    alvo = (base_res / filename).resolve()
    if alvo.parent != base_res:
        raise HTTPException(status_code=400, detail="Caminho fora da pasta de fotos brutas.")
    return alvo


def calcular_alerta_followup(status_venda: str, enviado_em: Optional[str]) -> tuple[bool, Optional[int]]:
    """Retorna `(precisa_followup, dias_desde_envio)` quando prévia foi enviada há >= 2 dias."""
    if status_venda != "enviado" or not enviado_em:
        return False, None
    try:
        dt = datetime.fromisoformat(enviado_em)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dias = max(0, int((datetime.now(timezone.utc) - dt).total_seconds() // 86400))
        return dias >= 2, dias
    except ValueError:
        return False, None


def montar_whatsapp_previa(
    nome_empresa: str,
    whatsapp_e164: Optional[str],
    deploy_url: Optional[str],
) -> tuple[Optional[str], str]:
    """Monta mensagem comercial pronta e link `wa.me` de 1 clique para envio da prévia."""
    link = (deploy_url or "").strip()
    if link and link.startswith(("https://", "http://")):
        mensagem = (
            f"Olá! Montei a prévia do site profissional da {nome_empresa} pra vocês avaliarem no celular:\n"
            f"{link}\n\n"
            "Se quiser ajustar alguma foto, texto ou serviço, me avisa que eu altero na hora."
        )
    else:
        mensagem = (
            f"Olá! Acabei de preparar a prévia do site profissional da {nome_empresa}. "
            "Posso te mandar o link aqui pra você ver no celular?"
        )
    wpp = re.sub(r"\D+", "", whatsapp_e164 or "")
    if not re.match(r"^55\d{10,11}$", wpp):
        return None, mensagem
    return f"https://wa.me/{wpp}?text={urllib.parse.quote(mensagem)}", mensagem


def _listar_raw_photos(slug: str, raw_dir: Path) -> list[dict[str, Any]]:
    if not raw_dir.is_dir():
        return []
    fotos = []
    for arq in sorted(raw_dir.iterdir(), key=lambda p: p.name.lower()):
        if not arq.is_file() or arq.suffix.lower() not in _RAW_EXTS:
            continue
        info = analisar_foto_local(arq, rel_prefix="raw_photos")
        if info is not None:
            fotos.append(info)
    marcadas, _ = marcar_melhor_hero(fotos)
    return [
        {
            "filename": f.filename,
            "width": f.width,
            "height": f.height,
            "orientation": f.orientation,
            "suggested_hero": f.sugerida_hero,
            "size_bytes": (raw_dir / f.filename).stat().st_size if (raw_dir / f.filename).is_file() else 0,
            "url": f"/api/clientes/{slug}/maps-fotos/{f.filename}",
        }
        for f in marcadas
    ]


def _orientacao_imagem(caminho: Optional[Path]) -> Optional[str]:
    if caminho is None or not caminho.is_file():
        return None
    try:
        from PIL import Image, ImageOps

        with Image.open(caminho) as img:
            w, h = ImageOps.exif_transpose(img).size
        return classificar_orientacao(w, h)
    except Exception:
        return None


def _sincronizar_fotos_facts(slug: str, base_dir: Path) -> None:
    facts, meta = carregar_cliente(slug, base_dir=base_dir)
    paths = resolver_caminhos_cliente(slug, base_dir=base_dir)
    logo_arq, fotos = descobrir_midia_cliente(paths.inputs_dir, avisar_truncamento=False)
    facts_upd = facts.model_copy(
        update={
            "logo_arquivo": logo_arq.name if logo_arq else None,
            "fotos_arquivos": [f"fotos/{f.name}" for f in fotos],
        }
    )
    salvar_cliente(slug, facts_upd, meta=meta, base_dir=base_dir)


@router.get("/api/clientes/{slug}/maps-fotos")
async def api_listar_maps_fotos(request: Request, slug: str) -> JSONResponse:
    """Lista fotos HD já coletadas do Google Maps em `inputs/<slug>/raw_photos/`."""
    base_dir = _base_dir(request)
    slug_limpo, facts, _ = _carregar_cliente_ou_erro(slug, base_dir)
    raw_dir = _pasta_raw_maps(slug_limpo, base_dir)
    fotos = _listar_raw_photos(slug_limpo, raw_dir)
    hero_sugerido = next((f["filename"] for f in fotos if f["suggested_hero"]), fotos[0]["filename"] if fotos else None)
    return JSONResponse(
        {
            "ok": True,
            "slug": slug_limpo,
            "link_maps": facts.link_maps or "",
            "total": len(fotos),
            "hero_sugerido": hero_sugerido,
            "fotos": fotos,
        }
    )


@router.get("/api/clientes/{slug}/maps-fotos/{filename}")
async def api_servir_maps_foto(request: Request, slug: str, filename: str) -> FileResponse:
    """Serve miniatura segura de `inputs/<slug>/raw_photos/`."""
    base_dir = _base_dir(request)
    slug_limpo, _, _ = _carregar_cliente_ou_erro(slug, base_dir)
    raw_dir = _pasta_raw_maps(slug_limpo, base_dir)
    alvo = _validar_arquivo_raw(raw_dir, filename)
    if not alvo.is_file():
        raise HTTPException(status_code=404, detail="Foto bruta não encontrada.")
    mtype, _ = mimetypes.guess_type(str(alvo))
    return FileResponse(path=alvo, media_type=mtype or "image/jpeg")


@router.post("/api/clientes/{slug}/maps-fotos/coletar")
async def api_coletar_maps_fotos(request: Request, slug: str) -> JSONResponse:
    """Executa o coletor HD do Google Maps sob demanda (nunca bloqueia o fluxo se falhar)."""
    base_dir = _base_dir(request)
    slug_limpo, facts, meta = _carregar_cliente_ou_erro(slug, base_dir)

    url_maps = (facts.link_maps or "").strip()
    max_fotos = DEFAULT_MAX_FOTOS
    try:
        body = await request.json()
        if isinstance(body, dict):
            if body.get("link_maps"):
                url_maps = str(body["link_maps"]).strip()
            if body.get("max_fotos"):
                max_fotos = max(1, min(MAX_FOTOS_COLETA, int(body["max_fotos"])))
    except Exception:
        pass

    if not url_maps:
        return JSONResponse(
            {"ok": False, "erro": "Cole o link do Google Maps do cliente antes de buscar fotos."},
            status_code=422,
        )
    try:
        url_maps = validar_url_maps(url_maps)
    except ValueError as exc:
        return JSONResponse({"ok": False, "erro": str(exc)}, status_code=422)

    raw_dir = _pasta_raw_maps(slug_limpo, base_dir)
    resultado = await asyncio.to_thread(
        coletar_midia_e_dados_maps,
        url_maps,
        raw_dir,
        max_fotos=max_fotos,
    )

    # Atualiza link_maps e preenche dados faltantes sem sobrescrever edições do operador
    updates: dict[str, Any] = {}
    if url_maps != (facts.link_maps or ""):
        updates["link_maps"] = url_maps
    dn = resultado.dados_negocio
    avaliacoes_novas = 0
    total_av_salvas = len(facts.avaliacoes_reais)
    if dn:
        if facts.nota_google is None and dn.nota_google is not None:
            updates["nota_google"] = dn.nota_google
        if facts.total_avaliacoes is None and dn.total_avaliacoes is not None:
            updates["total_avaliacoes"] = dn.total_avaliacoes
        if dn.avaliacoes:
            mescladas, avaliacoes_novas = mesclar_avaliacoes_google(
                facts.avaliacoes_reais, dn.avaliacoes, substituir=False
            )
            if avaliacoes_novas > 0:
                updates["avaliacoes_reais"] = mescladas
                total_av_salvas = len(mescladas)
    loc_updates = montar_atualizacoes_localizacao_maps(
        facts,
        endereco_maps=(dn.endereco if dn else None),
        url_maps=resultado.url_final or url_maps,
    )
    updates.update(loc_updates)
    if updates:
        try:
            facts_novo = facts.model_copy(update=updates)
            salvar_cliente(slug_limpo, facts_novo, meta=meta, base_dir=base_dir)
            if "cidade" in loc_updates or "bairro" in loc_updates:
                sincronizar_cache_copy_ao_editar(slug_limpo, facts, facts_novo, base_dir=base_dir)
        except WorkspaceError:
            pass

    fotos = _listar_raw_photos(slug_limpo, raw_dir)
    hero_sugerido = next((f["filename"] for f in fotos if f["suggested_hero"]), fotos[0]["filename"] if fotos else None)
    return JSONResponse(
        {
            "ok": resultado.ok,
            "slug": slug_limpo,
            "erro": resultado.erro,
            "avisos": resultado.avisos,
            "total": len(fotos),
            "hero_sugerido": hero_sugerido,
            "fotos": fotos,
            "avaliacoes_coletadas": avaliacoes_novas,
            "total_avaliacoes_salvas": total_av_salvas,
            "dados_preenchidos": sorted(updates.keys()),
        },
        status_code=200,
    )


@router.post("/api/clientes/{slug}/maps-fotos/aplicar")
async def api_aplicar_maps_fotos(request: Request, slug: str) -> JSONResponse:
    """Converte as fotos selecionadas do Maps para `.webp` otimizado na pasta do cliente."""
    base_dir = _base_dir(request)
    slug_limpo, _, _ = _carregar_cliente_ou_erro(slug, base_dir)

    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"ok": False, "erro": "Corpo JSON inválido."}, status_code=400)
    if not isinstance(body, dict):
        return JSONResponse({"ok": False, "erro": "Envie um objeto JSON."}, status_code=400)

    hero_filename = str(body.get("hero") or "").strip() or None
    galeria_raw = body.get("galeria")
    galeria_list = [str(x).strip() for x in galeria_raw if str(x).strip()] if isinstance(galeria_raw, list) else []

    if not hero_filename and not galeria_list:
        return JSONResponse(
            {"ok": False, "erro": "Selecione ao menos 1 foto de capa ou galeria para aplicar."},
            status_code=422,
        )

    unicas_sel = list(dict.fromkeys(([hero_filename] if hero_filename else []) + galeria_list))
    if len(unicas_sel) > MAX_FOTOS_GALERIA:
        return JSONResponse(
            {
                "ok": False,
                "erro": f"Selecione no máximo {MAX_FOTOS_GALERIA} fotos no total (incluindo a Capa).",
            },
            status_code=422,
        )

    raw_dir = _pasta_raw_maps(slug_limpo, base_dir)
    for nome in unicas_sel:
        _validar_arquivo_raw(raw_dir, nome)

    paths = resolver_caminhos_cliente(slug_limpo, base_dir=base_dir)
    # Limpa galeria anterior somente quando usuário aplica nova seleção de galeria
    if galeria_list:
        for antigo in list(paths.inputs_dir.iterdir()):
            if antigo.is_file() and antigo.stem.startswith("galeria_"):
                antigo.unlink(missing_ok=True)

    max_gal = MAX_FOTOS_GALERIA - 1 if hero_filename else MAX_FOTOS_GALERIA
    fin = finalizar_fotos_selecionadas(
        raw_dir,
        paths.inputs_dir,
        hero_filename=hero_filename,
        gallery_filenames=galeria_list,
        max_galeria=max(1, max_gal),
    )
    _sincronizar_fotos_facts(slug_limpo, base_dir)

    return JSONResponse(
        {
            "ok": bool(fin.hero_arquivo or fin.galeria_arquivos),
            "slug": slug_limpo,
            "hero_arquivo": fin.hero_arquivo,
            "galeria_arquivos": fin.galeria_arquivos,
            "descartadas": fin.descartadas,
            "resumo": (
                f"Fotos otimizadas em .webp aplicadas: "
                f"{'capa OK' if fin.hero_arquivo else 'sem capa'} · {len(fin.galeria_arquivos)} na galeria."
            ),
        }
    )


@router.get("/api/clientes/{slug}/checklist")
async def api_checklist_cliente(request: Request, slug: str) -> JSONResponse:
    """Retorna o Checklist Anti-Erro pré-envio e links prontos de WhatsApp para a Etapa 4."""
    base_dir = _base_dir(request)
    slug_limpo, facts, meta = _carregar_cliente_ou_erro(slug, base_dir)
    paths = resolver_caminhos_cliente(slug_limpo, base_dir=base_dir)
    logo_arq, fotos = descobrir_midia_cliente(paths.inputs_dir, avisar_truncamento=False)

    hero_arq = next((f for f in fotos if f.stem == "hero"), None)
    galeria_arqs = [f for f in fotos if f.stem.startswith("galeria_")]
    hero_orient = _orientacao_imagem(hero_arq)

    wpp_ok = bool(re.match(r"^55\d{10,11}$", re.sub(r"\D+", "", facts.whatsapp_e164 or "")))
    cidade_ok = not eh_cidade_padrao_suspeita(facts)
    bairro_ok = not eh_bairro_padrao_suspeito(facts)
    logo_ok = logo_arq is not None or bool(facts.forcar_wordmark) or (
        facts.design_v3 is not None and facts.design_v3.logo_modo == "wordmark"
    )
    servicos_ok = len(facts.servicos_brutos or []) >= 2
    tem_dist = paths.dist_index_path.is_file()
    tem_deploy = bool(meta.deploy_url and meta.deploy_url.startswith(("https://", "http://")))

    itens = [
        {
            "id": "whatsapp",
            "ok": wpp_ok,
            "nivel": "ok" if wpp_ok else "erro",
            "titulo": "WhatsApp de destino válido",
            "detalhe": facts.telefone_exibicao if wpp_ok else "Revise o DDD + número na Etapa 1.",
            "etapa": 1,
        },
        {
            "id": "localizacao",
            "ok": cidade_ok and bairro_ok,
            "nivel": "ok" if (cidade_ok and bairro_ok) else "aviso",
            "titulo": "Cidade e bairro preenchidos",
            "detalhe": f"{facts.bairro}, {facts.cidade} - {facts.uf}" if (cidade_ok and bairro_ok) else "Preencha cidade/bairro reais na Etapa 1 para o SEO local.",
            "etapa": 1,
        },
        {
            "id": "capa",
            "ok": hero_arq is not None and hero_orient != "vertical",
            "nivel": "ok" if (hero_arq is not None and hero_orient != "vertical") else "aviso",
            "titulo": "Foto de Capa (Hero) horizontal",
            "detalhe": (
                "Capa vertical detectada — prefira uma foto horizontal para não cortar no topo."
                if hero_orient == "vertical"
                else (f"Capa pronta ({hero_arq.name})." if hero_arq else "Sem capa escolhida (usará fallback ou 1ª foto).")
            ),
            "etapa": 1,
        },
        {
            "id": "galeria",
            "ok": len(galeria_arqs) >= 2,
            "nivel": "ok" if len(galeria_arqs) >= 2 else "aviso",
            "titulo": "Fotos reais na galeria",
            "detalhe": f"{len(galeria_arqs)} foto(s) pronta(s)." if galeria_arqs else "Adicione 2+ fotos na Etapa 1 para aumentar conversão.",
            "etapa": 1,
        },
        {
            "id": "logo",
            "ok": logo_ok,
            "nivel": "ok" if logo_ok else "aviso",
            "titulo": "Logo ou Wordmark definido",
            "detalhe": (
                f"Logo carregada ({logo_arq.name})."
                if logo_arq
                else ("Modo Wordmark ativo." if logo_ok else "Envie uma logo ou ative Wordmark na Etapa 2.")
            ),
            "etapa": 2,
        },
        {
            "id": "servicos",
            "ok": servicos_ok,
            "nivel": "ok" if servicos_ok else "aviso",
            "titulo": "Lista de serviços revisada",
            "detalhe": f"{len(facts.servicos_brutos)} serviço(s) cadastrado(s)." if servicos_ok else "Cadastre ao menos 2 serviços reais na Etapa 3.",
            "etapa": 3,
        },
    ]

    wpp_previa_url, msg_previa = montar_whatsapp_previa(facts.nome_empresa, facts.whatsapp_e164, meta.deploy_url)
    precisa_followup, dias_envio = calcular_alerta_followup(meta.status_venda, meta.enviado_em)
    total_ok = sum(1 for item in itens if item["ok"])

    return JSONResponse(
        {
            "ok": True,
            "slug": slug_limpo,
            "pronto_para_enviar": all(item["nivel"] != "erro" for item in itens) and tem_dist,
            "resumo": f"{total_ok}/{len(itens)} itens prontos",
            "tem_dist": tem_dist,
            "tem_deploy": tem_deploy,
            "deploy_url": meta.deploy_url or "",
            "cloudflare_project_name": meta.cloudflare_project_name or slug_limpo,
            "status_venda": meta.status_venda,
            "precisa_followup": precisa_followup,
            "dias_desde_envio": dias_envio,
            "whatsapp_previa_url": wpp_previa_url,
            "mensagem_previa": msg_previa,
            "itens": itens,
        }
    )

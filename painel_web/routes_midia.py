"""Rotas de gestão de mídia (logo/galeria) e disparo de build no painel web (V2 — MT 3.2)."""

from __future__ import annotations

import asyncio
import hashlib
import mimetypes
import re
import shutil
import time
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse

from core.builder import BuilderError, construir_site
from core.image_processor import LOGO_MIN_HEIGHT, LOGO_MIN_WIDTH
from core.localizacao_maps import (
    eh_bairro_padrao_suspeito,
    eh_cidade_padrao_suspeita,
    montar_atualizacoes_localizacao_maps,
)
from core.melhorias_v3 import sincronizar_cache_copy_ao_editar
from core.schemas_v3 import mapear_preset_legado_para_dna
from core.workspace import (
    BASE_DIR,
    MAX_FOTOS_GALERIA,
    WorkspaceError,
    carregar_cliente,
    descobrir_midia_cliente,
    registrar_build,
    resolver_caminhos_cliente,
    salvar_cliente,
    sincronizar_para_entrada,
    validar_slug,
)

router = APIRouter()

EXTS_MIDIA_PERMITIDAS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_TAMANHO_ARQUIVO_BYTES = 10 * 1024 * 1024  # 10 MB
_BASENAME_SEGURO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_GALERIA_NUM_RE = re.compile(r"^galeria_(\d+)$")


def _base_dir(request: Request) -> Path:
    return Path(request.app.state.base_dir)


def _validar_cliente_existente(slug: str, base_dir: Path) -> Path:
    try:
        slug_limpo = validar_slug(slug)
    except WorkspaceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        carregar_cliente(slug_limpo, base_dir=base_dir)
    except WorkspaceError as exc:
        raise HTTPException(status_code=404, detail=f"Cliente '{slug_limpo}' não encontrado.") from exc

    paths = resolver_caminhos_cliente(slug_limpo, base_dir=base_dir)
    paths.inputs_dir.mkdir(parents=True, exist_ok=True)
    return paths.inputs_dir


def _validar_nome_arquivo_seguro(nome_arquivo: str, pasta_cliente: Path) -> Path:
    if (
        not nome_arquivo
        or "/" in nome_arquivo
        or "\\" in nome_arquivo
        or ".." in nome_arquivo
        or Path(nome_arquivo).name != nome_arquivo
        or not _BASENAME_SEGURO_RE.match(nome_arquivo)
    ):
        raise HTTPException(status_code=400, detail="Nome de arquivo inválido.")

    ext = Path(nome_arquivo).suffix.lower()
    if ext not in EXTS_MIDIA_PERMITIDAS:
        raise HTTPException(
            status_code=400,
            detail="Extensão não permitida. Use apenas .jpg, .jpeg, .png ou .webp.",
        )

    pasta_resolvida = pasta_cliente.resolve()
    alvo = (pasta_resolvida / nome_arquivo).resolve()
    if alvo.parent != pasta_resolvida:
        raise HTTPException(status_code=400, detail="Caminho fora da pasta do cliente.")
    return alvo


def _serializar_item_midia(slug: str, arquivo: Path) -> dict[str, Any]:
    return {
        "nome": arquivo.name,
        "url": f"/api/clientes/{slug}/midia/{arquivo.name}",
        "tamanho_bytes": arquivo.stat().st_size,
    }


def _sha256_arquivo(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def _estado_midia(slug: str, pasta_cliente: Path) -> dict[str, Any]:
    logo_arq, fotos = descobrir_midia_cliente(pasta_cliente, avisar_truncamento=False)
    logo_ok = logo_arq if (logo_arq and logo_arq.suffix.lower() in EXTS_MIDIA_PERMITIDAS) else None
    galeria = [f for f in fotos if f.stem.startswith("galeria_") and f.suffix.lower() in EXTS_MIDIA_PERMITIDAS]
    hero = next((f for f in fotos if f.stem == "hero" and f.suffix.lower() in EXTS_MIDIA_PERMITIDAS), None)
    hero_origem_nome: Optional[str] = None
    if hero is not None and hero.is_file():
        hero_hash = _sha256_arquivo(hero)
        for item in galeria:
            if _sha256_arquivo(item) == hero_hash:
                hero_origem_nome = item.name
                break
    fotos_json = []
    for f in galeria:
        info = _serializar_item_midia(slug, f)
        info["eh_capa"] = f.name == hero_origem_nome
        fotos_json.append(info)
    return {
        "ok": True,
        "slug": slug,
        "logo": _serializar_item_midia(slug, logo_ok) if logo_ok else None,
        "hero": _serializar_item_midia(slug, hero) if hero else None,
        "hero_origem_nome": hero_origem_nome,
        "fotos": fotos_json,
        "total": len(galeria),
        "total_com_hero": len(fotos),
        "limite": MAX_FOTOS_GALERIA,
    }


def _sincronizar_refs_dados(slug: str, pasta_cliente: Path, base_dir: Path) -> None:
    facts, meta = carregar_cliente(slug, base_dir=base_dir)
    logo_arq, fotos = descobrir_midia_cliente(pasta_cliente, avisar_truncamento=False)
    facts_atualizado = facts.model_copy(
        update={
            "logo_arquivo": logo_arq.name if logo_arq else None,
            "fotos_arquivos": [f"fotos/{f.name}" for f in fotos],
        }
    )
    salvar_cliente(slug, facts_atualizado, meta=meta, base_dir=base_dir)


async def _ler_imagem_validada(arquivo: UploadFile) -> tuple[str, bytes]:
    nome_orig = arquivo.filename or ""
    ext = Path(nome_orig).suffix.lower()
    if ext not in EXTS_MIDIA_PERMITIDAS:
        raise HTTPException(
            status_code=400,
            detail=f"Arquivo '{nome_orig or 'sem nome'}' com extensão inválida. Aceitos: .jpg, .jpeg, .png, .webp.",
        )

    conteudo = await arquivo.read(MAX_TAMANHO_ARQUIVO_BYTES + 1)
    if not conteudo:
        raise HTTPException(status_code=400, detail=f"Arquivo '{nome_orig}' está vazio.")
    if len(conteudo) > MAX_TAMANHO_ARQUIVO_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"Arquivo '{nome_orig}' excede o limite de 10 MB.",
        )
    return ext, conteudo


def _proximo_indice_galeria(pasta_cliente: Path) -> int:
    maior = 0
    for item in pasta_cliente.iterdir():
        if not item.is_file():
            continue
        m = _GALERIA_NUM_RE.match(item.stem)
        if m:
            maior = max(maior, int(m.group(1)))
    return maior + 1


@router.get("/api/clientes/{slug}/midia")
async def api_listar_midia(request: Request, slug: str) -> JSONResponse:
    base_dir = _base_dir(request)
    pasta = _validar_cliente_existente(slug, base_dir)
    return JSONResponse(status_code=200, content=_estado_midia(validar_slug(slug), pasta))


@router.get("/api/clientes/{slug}/midia/{nome_arquivo}")
async def api_servir_midia(request: Request, slug: str, nome_arquivo: str) -> FileResponse:
    base_dir = _base_dir(request)
    pasta = _validar_cliente_existente(slug, base_dir)
    alvo = _validar_nome_arquivo_seguro(nome_arquivo, pasta)
    if not alvo.is_file():
        raise HTTPException(status_code=404, detail="Arquivo de imagem não encontrado.")
    media_type, _ = mimetypes.guess_type(str(alvo))
    return FileResponse(path=alvo, media_type=media_type or "application/octet-stream")


def _verificar_aviso_logo(destino: Path) -> Optional[str]:
    try:
        from PIL import Image, ImageOps

        with Image.open(destino) as img:
            corrigida = ImageOps.exif_transpose(img)
            w, h = corrigida.size
        if w < LOGO_MIN_WIDTH or h < LOGO_MIN_HEIGHT:
            return (
                f"Logo enviada tem {w}x{h}px (mínimo recomendado: {LOGO_MIN_WIDTH}x{LOGO_MIN_HEIGHT}px). "
                "Logos muito pequenas usam o nome em texto (wordmark)."
            )
    except Exception:
        return None
    return None


@router.post("/api/clientes/{slug}/midia/logo")
async def api_upload_logo(
    request: Request,
    slug: str,
    arquivo: UploadFile = File(...),
) -> JSONResponse:
    base_dir = _base_dir(request)
    pasta = _validar_cliente_existente(slug, base_dir)
    slug_limpo = validar_slug(slug)
    ext, conteudo = await _ler_imagem_validada(arquivo)

    for antigo in list(pasta.iterdir()):
        if antigo.is_file() and antigo.stem == "logo":
            antigo.unlink(missing_ok=True)

    destino = pasta / f"logo{ext}"
    destino.write_bytes(conteudo)
    _sincronizar_refs_dados(slug_limpo, pasta, base_dir)
    estado = _estado_midia(slug_limpo, pasta)
    aviso = _verificar_aviso_logo(destino)
    if aviso:
        estado["aviso"] = aviso
    return JSONResponse(status_code=200, content=estado)


@router.post("/api/clientes/{slug}/midia/fotos")
async def api_upload_fotos(
    request: Request,
    slug: str,
    arquivos: list[UploadFile] = File(...),
) -> JSONResponse:
    base_dir = _base_dir(request)
    pasta = _validar_cliente_existente(slug, base_dir)
    slug_limpo = validar_slug(slug)

    if not arquivos:
        raise HTTPException(status_code=400, detail="Selecione ao menos uma imagem para enviar.")

    _, fotos_atuais = descobrir_midia_cliente(pasta, avisar_truncamento=False)
    vagas = MAX_FOTOS_GALERIA - len(fotos_atuais)
    if len(arquivos) > vagas:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Limite máximo de {MAX_FOTOS_GALERIA} fotos atingido "
                f"({len(fotos_atuais)} já cadastrada(s); você enviou {len(arquivos)})."
            ),
        )

    lote_validado: list[tuple[str, bytes]] = []
    for arq in arquivos:
        lote_validado.append(await _ler_imagem_validada(arq))

    idx = _proximo_indice_galeria(pasta)
    for ext, conteudo in lote_validado:
        destino = pasta / f"galeria_{idx:02d}{ext}"
        destino.write_bytes(conteudo)
        idx += 1

    _sincronizar_refs_dados(slug_limpo, pasta, base_dir)
    return JSONResponse(status_code=200, content=_estado_midia(slug_limpo, pasta))


@router.delete("/api/clientes/{slug}/midia/{nome_arquivo}")
async def api_remover_midia(request: Request, slug: str, nome_arquivo: str) -> JSONResponse:
    base_dir = _base_dir(request)
    pasta = _validar_cliente_existente(slug, base_dir)
    slug_limpo = validar_slug(slug)
    alvo = _validar_nome_arquivo_seguro(nome_arquivo, pasta)

    if alvo.stem != "logo" and alvo.stem != "hero" and not alvo.stem.startswith("galeria_"):
        raise HTTPException(status_code=400, detail="Apenas arquivos de logo, hero ou galeria podem ser removidos.")
    if not alvo.is_file():
        raise HTTPException(status_code=404, detail="Imagem não encontrada.")

    alvo.unlink()
    _sincronizar_refs_dados(slug_limpo, pasta, base_dir)
    return JSONResponse(status_code=200, content=_estado_midia(slug_limpo, pasta))


@router.post("/api/clientes/{slug}/midia/hero/{nome_arquivo}")
async def api_definir_capa_hero(request: Request, slug: str, nome_arquivo: str) -> JSONResponse:
    base_dir = _base_dir(request)
    pasta = _validar_cliente_existente(slug, base_dir)
    slug_limpo = validar_slug(slug)
    alvo = _validar_nome_arquivo_seguro(nome_arquivo, pasta)

    if not alvo.stem.startswith("galeria_"):
        raise HTTPException(
            status_code=400,
            detail="Escolha uma foto da galeria para definir como capa do Hero.",
        )
    if not alvo.is_file():
        raise HTTPException(status_code=404, detail="Foto não encontrada na galeria.")

    for antigo in list(pasta.iterdir()):
        if antigo.is_file() and antigo.stem == "hero":
            antigo.unlink(missing_ok=True)

    _, fotos_restantes = descobrir_midia_cliente(pasta, avisar_truncamento=False)
    destino_hero = pasta / f"hero{alvo.suffix.lower()}"
    if len(fotos_restantes) >= MAX_FOTOS_GALERIA:
        shutil.move(str(alvo), str(destino_hero))
    else:
        shutil.copy2(alvo, destino_hero)

    _sincronizar_refs_dados(slug_limpo, pasta, base_dir)
    return JSONResponse(status_code=200, content=_estado_midia(slug_limpo, pasta))


@router.post("/api/clientes/{slug}/gerar")
async def api_gerar_site(request: Request, slug: str) -> JSONResponse:
    base_dir = _base_dir(request)
    _validar_cliente_existente(slug, base_dir)
    slug_limpo = validar_slug(slug)

    usar_ia = False
    dna_override: Optional[str] = None
    try:
        raw = await request.json()
        if isinstance(raw, dict):
            usar_ia = bool(raw.get("usar_ia", False))
            raw_dna = raw.get("dna") or raw.get("preset")
            if isinstance(raw_dna, str) and raw_dna.strip():
                dna_override = mapear_preset_legado_para_dna(raw_dna)
                if dna_override is None:
                    return JSONResponse(
                        status_code=400,
                        content={"ok": False, "erro": f"DNA visual inválido '{raw_dna.strip()}'."},
                    )
    except Exception:
        pass

    inicio = time.perf_counter()
    try:
        facts_atual, meta_atual = carregar_cliente(slug_limpo, base_dir=base_dir)
        if (
            (eh_bairro_padrao_suspeito(facts_atual) or eh_cidade_padrao_suspeita(facts_atual))
            and (facts_atual.cep or facts_atual.link_maps or facts_atual.latitude is not None)
        ):
            loc_upd = await asyncio.to_thread(montar_atualizacoes_localizacao_maps, facts_atual)
            if loc_upd:
                facts_novo = facts_atual.model_copy(update=loc_upd)
                salvar_cliente(slug_limpo, facts_novo, meta=meta_atual, base_dir=base_dir)
                if "cidade" in loc_upd or "bairro" in loc_upd:
                    sincronizar_cache_copy_ao_editar(slug_limpo, facts_atual, facts_novo, base_dir=base_dir)
        sincronizar_para_entrada(slug_limpo, base_dir=base_dir)
        resultado = construir_site(
            slug_limpo,
            sem_ia=not usar_ia,
            dna_override=dna_override,
            base_dir=BASE_DIR,
            entrada_dir=base_dir / "entrada",
            cache_dir=base_dir / "cache",
            dist_root=base_dir / "dist",
            nichos_dir=(base_dir / "nichos") if (base_dir / "nichos").is_dir() else (BASE_DIR / "nichos"),
            blocos_dir=(base_dir / "blocos") if (base_dir / "blocos").is_dir() else (BASE_DIR / "blocos"),
        )
        meta = registrar_build(slug_limpo, resultado.preset_nome, resultado.css_bytes, base_dir=base_dir)
    except (BuilderError, WorkspaceError) as exc:
        msg = str(exc)
        if "GEMINI_API_KEY" in msg:
            msg = (
                "Chave GEMINI_API_KEY não configurada no arquivo .env. "
                "Configure a chave para gerar com IA ou use 'Gerar rascunho (sem IA)' se já houver cache."
            )
        return JSONResponse(status_code=400, content={"ok": False, "erro": msg})

    duracao_ms = int((time.perf_counter() - inicio) * 1000)
    css_kb = f"{resultado.css_bytes / 1024:.1f} KB".replace(".", ",")
    assets_obj = getattr(resultado, "assets", None)
    theme_obj = getattr(resultado, "theme", None)
    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "slug": resultado.slug,
            "status": meta.status,
            "preset": resultado.preset_nome,
            "header_style": resultado.header_style,
            "css_bytes": resultado.css_bytes,
            "css_kb": css_kb,
            "ctas_count": resultado.ctas_count,
            "cache_hit": resultado.cache_hit,
            "duracao_ms": duracao_ms,
            "usar_wordmark": getattr(assets_obj, "usar_wordmark", False),
            "logo_origem": getattr(assets_obj, "logo_origem", None),
            "tema_origem": getattr(theme_obj, "origem", None),
            "tema_brand": getattr(theme_obj, "brand", None),
            "hero_origem": getattr(assets_obj, "hero_origem", None),
            "fotos_galeria": len(getattr(assets_obj, "galeria_rel_paths", []) or []),
            "resumo": f"Site gerado em {duracao_ms} ms com preset '{resultado.preset_nome}' ({css_kb}).",
        },
    )

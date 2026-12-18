"""Rotas de preview responsivo, exportação ZIP e deploy Cloudflare Pages (V2 — MT 3.3)."""

from __future__ import annotations

import asyncio
import io
import mimetypes
import os
import re
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response

from core.custom_overrides import montar_hub_previas_subpasta
from core.dna import DNAS_V3
from core.melhorias_v3 import extrair_urls_deploy_cloudflare
from core.schemas_v3 import mapear_preset_legado_para_dna
from core.workspace import (
    WorkspaceError,
    carregar_cliente,
    registrar_deploy,
    resolver_caminhos_cliente,
    validar_slug,
)

router = APIRouter()

_PROJECT_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
_PAGES_DEV_URL_RE = re.compile(r"https://[a-zA-Z0-9.-]+\.pages\.dev(?:/[^\s\"'<>)]*)?")


def _base_dir(request: Request) -> Path:
    return Path(request.app.state.base_dir)


def _templates(request: Request):
    return request.app.state.templates


def _formatar_css_kb(css_bytes: Optional[int]) -> str:
    if css_bytes is None:
        return "—"
    return f"{css_bytes / 1024:.1f} KB".replace(".", ",")


def _resolver_arquivo_dist(dist_dir: Path, caminho: str) -> Path:
    bruto = (caminho or "").strip()
    if "\\" in bruto or "\x00" in bruto:
        raise HTTPException(status_code=400, detail="Caminho inválido.")

    rel = bruto.lstrip("/")
    partes = [p for p in rel.split("/") if p]
    if any(p in (".", "..") for p in partes):
        raise HTTPException(status_code=400, detail="Caminho inválido (travessia bloqueada).")

    if not dist_dir.is_dir() or not (dist_dir / "index.html").is_file():
        raise HTTPException(
            status_code=404,
            detail="Site ainda não gerado para este cliente. Gere o build primeiro.",
        )

    dist_resolvida = dist_dir.resolve()
    alvo = (dist_resolvida / (rel or "index.html")).resolve()
    if not alvo.is_relative_to(dist_resolvida):
        raise HTTPException(status_code=400, detail="Caminho fora do diretório do site.")
    if alvo.is_dir():
        alvo = (alvo / "index.html").resolve()
        if not alvo.is_relative_to(dist_resolvida):
            raise HTTPException(status_code=400, detail="Caminho fora do diretório do site.")
    if not alvo.is_file():
        raise HTTPException(status_code=404, detail="Arquivo não encontrado no site gerado.")
    return alvo


_PROJETO_NAO_ENCONTRADO_TOKENS = (
    "project not found",
    "not found",
    "does not exist",
    "doesn't exist",
    "8000007",
    "couldn't find",
    "could not find",
    "no pages project",
    "create a new project",
)

_AUTH_TOKENS = (
    "login",
    "logged in",
    "not logged",
    "not authenticated",
    "authentication",
    "auth",
    "token",
    "api token",
    "oauth",
    "unauthorized",
    "credentials",
    "autentic",
)


def _evitar_ps1_windows(caminho: Optional[str]) -> Optional[str]:
    """Evita .ps1 no Windows/PowerShell para não esbarrar em ExecutionPolicy."""
    if not caminho:
        return None
    if caminho.lower().endswith(".ps1"):
        candidato_cmd = Path(caminho).with_suffix(".cmd")
        if candidato_cmd.is_file():
            return str(candidato_cmd)
        return None
    return caminho


def _localizar_prefixo_wrangler(*, is_windows: Optional[bool] = None) -> Optional[list[str]]:
    eh_win = (os.name == "nt") if is_windows is None else bool(is_windows)
    candidatos_wrangler = ("wrangler.cmd", "wrangler") if eh_win else ("wrangler",)
    for nome in candidatos_wrangler:
        achado = _evitar_ps1_windows(shutil.which(nome)) if eh_win else shutil.which(nome)
        if achado:
            return [achado]

    candidatos_npx = ("npx.cmd", "npx") if eh_win else ("npx",)
    for nome in candidatos_npx:
        achado = _evitar_ps1_windows(shutil.which(nome)) if eh_win else shutil.which(nome)
        if achado:
            return [achado, "--yes", "wrangler"] if eh_win else [achado, "wrangler"]
    return None


def _montar_env_wrangler() -> dict[str, str]:
    env = dict(os.environ)
    env["CI"] = "1"
    env["WRANGLER_SEND_METRICS"] = "false"
    env["NO_COLOR"] = "1"
    env["FORCE_COLOR"] = "0"
    return env


def _comando_deploy_wrangler(prefixo: list[str], dist_dir: Path, project_name: str) -> list[str]:
    return [
        *prefixo,
        "pages",
        "deploy",
        str(dist_dir),
        "--commit-dirty=true",
        "--project-name",
        project_name,
    ]


def _comando_criar_projeto_wrangler(prefixo: list[str], project_name: str) -> list[str]:
    return [
        *prefixo,
        "pages",
        "project",
        "create",
        project_name,
        "--production-branch",
        "main",
        "--force",
    ]


def _localizar_comando_wrangler(dist_dir: Path, project_name: str) -> Optional[list[str]]:
    prefixo = _localizar_prefixo_wrangler()
    if prefixo is None:
        return None
    return _comando_deploy_wrangler(prefixo, dist_dir, project_name)


def _executar_wrangler(
    cmd: list[str],
    cwd: Path,
    *,
    timeout: int = 90,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        shell=False,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=_montar_env_wrangler(),
        timeout=timeout,
    )


def _resumir_saida(texto: str, limite: int = 800) -> str:
    linhas = [ln.strip() for ln in texto.splitlines() if ln.strip()]
    junto = "\n".join(linhas[-10:])
    return junto[-limite:] if len(junto) > limite else junto


@router.get("/clientes/{slug}/preview", response_class=HTMLResponse)
async def pagina_preview(request: Request, slug: str) -> HTMLResponse:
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
    dna_key = (facts.design_v3.dna if facts.design_v3 else None) or mapear_preset_legado_para_dna(
        meta.preset or facts.preset
    )
    preset_titulo = f"DNA {DNAS_V3[dna_key].nome}" if dna_key and dna_key in DNAS_V3 else "Motor v3"
    return _templates(request).TemplateResponse(
        request,
        "preview.html",
        {
            "facts": facts,
            "meta": meta,
            "tem_dist": paths.dist_index_path.is_file(),
            "preset_titulo": preset_titulo,
            "css_kb": _formatar_css_kb(meta.ultimo_build_css_bytes),
            "pagina_ativa": "clientes",
        },
    )


@router.get("/preview/{slug}")
async def servir_preview_raiz(request: Request, slug: str) -> FileResponse:
    return await servir_preview_arquivo(request, slug, "")


@router.get("/preview/{slug}/{caminho:path}")
async def servir_preview_arquivo(request: Request, slug: str, caminho: str) -> FileResponse:
    base_dir = _base_dir(request)
    try:
        slug_limpo = validar_slug(slug)
    except WorkspaceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    paths = resolver_caminhos_cliente(slug_limpo, base_dir=base_dir)
    alvo = _resolver_arquivo_dist(paths.dist_dir, caminho)
    media_type, _ = mimetypes.guess_type(str(alvo))
    if alvo.suffix.lower() == ".html":
        media_type = "text/html; charset=utf-8"
    return FileResponse(path=alvo, media_type=media_type or "application/octet-stream")


@router.get("/api/clientes/{slug}/exportar-zip")
async def api_exportar_zip(request: Request, slug: str) -> Response:
    base_dir = _base_dir(request)
    try:
        slug_limpo = validar_slug(slug)
    except WorkspaceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        carregar_cliente(slug_limpo, base_dir=base_dir)
    except WorkspaceError as exc:
        raise HTTPException(status_code=404, detail=f"Cliente '{slug_limpo}' não encontrado.") from exc

    paths = resolver_caminhos_cliente(slug_limpo, base_dir=base_dir)
    if not paths.dist_index_path.is_file():
        return JSONResponse(
            status_code=404,
            content={"ok": False, "erro": "Site ainda não gerado. Gere o build antes de baixar o ZIP."},
        )

    dist_resolvida = paths.dist_dir.resolve()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arq in sorted(dist_resolvida.rglob("*")):
            if not arq.is_file():
                continue
            arq_res = arq.resolve()
            if not arq_res.is_relative_to(dist_resolvida):
                continue
            rel_posix = arq_res.relative_to(dist_resolvida).as_posix()
            zf.write(arq_res, arcname=rel_posix)

    return Response(
        content=buffer.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{slug_limpo}-site.zip"'},
    )


@router.post("/api/clientes/{slug}/deploy")
async def api_deploy_cloudflare(request: Request, slug: str) -> JSONResponse:
    base_dir = _base_dir(request)
    try:
        slug_limpo = validar_slug(slug)
    except WorkspaceError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    try:
        carregar_cliente(slug_limpo, base_dir=base_dir)
    except WorkspaceError:
        return JSONResponse(status_code=404, content={"ok": False, "erro": f"Cliente '{slug_limpo}' não encontrado."})

    paths = resolver_caminhos_cliente(slug_limpo, base_dir=base_dir)
    if not paths.dist_index_path.is_file():
        return JSONResponse(
            status_code=400,
            content={"ok": False, "erro": "Site ainda não gerado. Gere o build antes de publicar."},
        )

    project_name = slug_limpo
    modo_subpasta = False
    try:
        body = await request.json()
        if isinstance(body, dict):
            if body.get("project_name") is not None:
                cand = str(body.get("project_name")).strip().lower()
                if cand:
                    project_name = cand
            modo_subpasta = bool(body.get("modo_subpasta", False))
    except Exception:
        pass

    if not _PROJECT_NAME_RE.match(project_name):
        return JSONResponse(
            status_code=400,
            content={
                "ok": False,
                "erro": "Nome do projeto Cloudflare inválido. Use apenas letras minúsculas, números e hífens.",
            },
        )

    pasta_deploy = paths.dist_dir
    if modo_subpasta:
        try:
            hub_root, _ = montar_hub_previas_subpasta(slug_limpo, base_dir=base_dir)
            pasta_deploy = hub_root
        except WorkspaceError as exc:
            return JSONResponse(status_code=400, content={"ok": False, "erro": str(exc)})

    prefixo = _localizar_prefixo_wrangler()
    if prefixo is None:
        return JSONResponse(
            status_code=400,
            content={
                "ok": False,
                "erro": (
                    "CLI 'wrangler' não encontrada no ambiente. Instale o Wrangler ('npm i -g wrangler') "
                    "ou use o botão 'Baixar ZIP' para subir manualmente no Cloudflare Pages."
                ),
            },
        )

    cmd_deploy = _comando_deploy_wrangler(prefixo, pasta_deploy, project_name)
    logs_blocos: list[str] = []

    try:
        proc = await asyncio.to_thread(_executar_wrangler, cmd_deploy, base_dir, timeout=90)
        saida_tentativa_1 = "\n".join(part for part in (proc.stdout, proc.stderr) if part)
        if saida_tentativa_1:
            logs_blocos.append(saida_tentativa_1)

        if proc.returncode != 0 and any(tok in saida_tentativa_1.lower() for tok in _PROJETO_NAO_ENCONTRADO_TOKENS):
            cmd_create = _comando_criar_projeto_wrangler(prefixo, project_name)
            proc_create = await asyncio.to_thread(_executar_wrangler, cmd_create, base_dir, timeout=45)
            saida_create = "\n".join(part for part in (proc_create.stdout, proc_create.stderr) if part)
            if saida_create:
                logs_blocos.append(saida_create)
            proc = await asyncio.to_thread(_executar_wrangler, cmd_deploy, base_dir, timeout=90)
            saida_tentativa_2 = "\n".join(part for part in (proc.stdout, proc.stderr) if part)
            if saida_tentativa_2:
                logs_blocos.append(saida_tentativa_2)
    except subprocess.TimeoutExpired:
        return JSONResponse(
            status_code=504,
            content={
                "ok": False,
                "erro": "Tempo limite excedido (90s) ao executar o deploy no Cloudflare Pages. Verifique sua autenticação do Wrangler.",
            },
        )
    except OSError as exc:
        return JSONResponse(
            status_code=400,
            content={"ok": False, "erro": f"Falha ao iniciar o Wrangler: {exc}"},
        )

    saida_completa = "\n".join(logs_blocos)
    saida_resumo = _resumir_saida(saida_completa)

    if proc.returncode != 0:
        lower = saida_completa.lower()
        if any(tok in lower for tok in _AUTH_TOKENS):
            msg = (
                "Falha de autenticação no Cloudflare Wrangler. Execute 'wrangler login' no terminal "
                "ou configure CLOUDFLARE_API_TOKEN."
            )
        else:
            msg = f"Falha ao publicar no Cloudflare Pages (código {proc.returncode})."
        return JSONResponse(status_code=400, content={"ok": False, "erro": msg, "saida": saida_resumo})

    urls = extrair_urls_deploy_cloudflare(
        saida_completa,
        project_name,
        modo_subpasta=modo_subpasta,
        slug=slug_limpo,
    )
    meta = registrar_deploy(
        slug_limpo,
        urls["deploy_url"],
        cloudflare_project_name=project_name,
        base_dir=base_dir,
    )

    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "slug": slug_limpo,
            "status": meta.status,
            "project_name": project_name,
            "modo_subpasta": modo_subpasta,
            "deploy_url": meta.deploy_url,
            "preview_url": urls["preview_url"],
            "dominio_principal": urls["dominio_principal"],
            "saida": saida_resumo,
        },
    )

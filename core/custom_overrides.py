"""Camada protegida de customização por cliente (`custom/`) e hub de prévias em subpasta.

Garante que ajustes sob medida de clientes pagantes (`inputs/<slug>/custom/custom.css`,
`head_extra.html`, `body_extra.html`) sobrevivam a qualquer recompilação do Motor v3 sem
tocar nos templates base, além de preparar `dist/_previas_hub/<slug>/` para deploy em
subpasta única no Cloudflare Pages com caminhos 100% relativos.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from core.workspace import BASE_DIR, WorkspaceError, resolver_caminhos_cliente, validar_slug

CUSTOM_FILES_ALLOWLIST: tuple[str, ...] = ("custom.css", "head_extra.html", "body_extra.html")
MAX_CUSTOM_BYTES = 64 * 1024
PREVIAS_HUB_SUBDIR = "_previas_hub"


@dataclass(frozen=True)
class CustomOverrides:
    """Conteúdo carregado da pasta protegida `custom/` de um cliente."""

    css_text: str = ""
    head_html: str = ""
    body_html: str = ""
    origem_dir: Optional[Path] = None

    @property
    def tem_css(self) -> bool:
        return bool(self.css_text.strip())

    @property
    def ativo(self) -> bool:
        return bool(self.css_text.strip() or self.head_html.strip() or self.body_html.strip())


def _resolver_pasta_custom(slug: str, base_dir: Path = BASE_DIR) -> Path:
    paths = resolver_caminhos_cliente(slug, base_dir=base_dir)
    pasta = (paths.inputs_dir / "custom").resolve()
    if not pasta.is_relative_to(paths.inputs_dir.resolve()):
        raise WorkspaceError("Caminho inválido para pasta custom/.")
    return pasta


def _ler_arquivo_seguro(pasta: Path, nome: str) -> str:
    if nome not in CUSTOM_FILES_ALLOWLIST:
        return ""
    pasta_res = pasta.resolve()
    alvo = (pasta_res / nome).resolve()
    if not alvo.is_relative_to(pasta_res) or not alvo.is_file():
        return ""
    if alvo.stat().st_size > MAX_CUSTOM_BYTES:
        return alvo.read_bytes()[:MAX_CUSTOM_BYTES].decode("utf-8", errors="ignore")
    return alvo.read_text(encoding="utf-8", errors="replace")


def carregar_custom_cliente(
    slug: str,
    *,
    base_dir: Path = BASE_DIR,
    client_dir: Optional[Path] = None,
) -> CustomOverrides:
    """Carrega `custom.css`, `head_extra.html` e `body_extra.html` de `inputs/<slug>/custom/`."""
    candidatas: list[Path] = []
    try:
        candidatas.append(_resolver_pasta_custom(slug, base_dir=base_dir))
    except WorkspaceError:
        pass
    if client_dir is not None:
        candidatas.append((Path(client_dir) / "custom").resolve())

    for pasta in candidatas:
        if pasta.is_dir():
            css_txt = _ler_arquivo_seguro(pasta, "custom.css")
            head_txt = _ler_arquivo_seguro(pasta, "head_extra.html")
            body_txt = _ler_arquivo_seguro(pasta, "body_extra.html")
            if css_txt.strip() or head_txt.strip() or body_txt.strip():
                return CustomOverrides(
                    css_text=css_txt,
                    head_html=head_txt,
                    body_html=body_txt,
                    origem_dir=pasta,
                )
    return CustomOverrides()


def salvar_custom_cliente(
    slug: str,
    *,
    css_text: str = "",
    head_html: str = "",
    body_html: str = "",
    base_dir: Path = BASE_DIR,
) -> CustomOverrides:
    """Persiste atomicamente os arquivos protegidos em `inputs/<slug>/custom/`."""
    pasta = _resolver_pasta_custom(slug, base_dir=base_dir)
    pasta.mkdir(parents=True, exist_ok=True)

    mapa = {
        "custom.css": css_text or "",
        "head_extra.html": head_html or "",
        "body_extra.html": body_html or "",
    }
    pasta_res = pasta.resolve()
    for nome, conteudo in mapa.items():
        bruto = conteudo.encode("utf-8")
        if len(bruto) > MAX_CUSTOM_BYTES:
            raise WorkspaceError(f"Arquivo '{nome}' excede o limite de 64 KB.")
        alvo = (pasta_res / nome).resolve()
        if not alvo.is_relative_to(pasta_res):
            raise WorkspaceError("Tentativa de escrita fora da pasta custom/.")
        if conteudo.strip():
            tmp = alvo.with_suffix(alvo.suffix + ".tmp")
            tmp.write_text(conteudo.rstrip() + "\n", encoding="utf-8")
            tmp.replace(alvo)
        elif alvo.is_file():
            alvo.unlink()

    return carregar_custom_cliente(slug, base_dir=base_dir)


def aplicar_custom_css_no_dist(overrides: CustomOverrides, dist_dir: Path) -> bool:
    """Grava `dist/<slug>/custom.css` quando houver CSS sob medida; remove se vazio."""
    destino = dist_dir / "custom.css"
    if overrides.tem_css:
        dist_dir.mkdir(parents=True, exist_ok=True)
        destino.write_text(overrides.css_text.rstrip() + "\n", encoding="utf-8")
        return True
    if destino.is_file():
        destino.unlink()
    return False


def montar_hub_previas_subpasta(slug: str, *, base_dir: Path = BASE_DIR) -> tuple[Path, Path]:
    """Copia `dist/<slug>/` para `dist/_previas_hub/<slug>/` para deploy em subpasta única.

    Retorna `(hub_root, destino_cliente)`. Todos os caminhos permanecem relativos para
    funcionar em `https://<projeto-previas>.pages.dev/<slug>/`.
    """
    slug_limpo = validar_slug(slug)
    paths = resolver_caminhos_cliente(slug_limpo, base_dir=base_dir)
    if not paths.dist_index_path.is_file():
        raise WorkspaceError("Site ainda não gerado. Gere o build antes de montar a subpasta de prévia.")

    hub_root = (Path(base_dir) / "dist" / PREVIAS_HUB_SUBDIR).resolve()
    hub_root.mkdir(parents=True, exist_ok=True)

    destino = (hub_root / slug_limpo).resolve()
    if not destino.is_relative_to(hub_root):
        raise WorkspaceError("Destino de subpasta inválido.")

    if destino.exists():
        shutil.rmtree(destino)
    shutil.copytree(paths.dist_dir.resolve(), destino)

    # Garante robots.txt bloqueando indexação do hub de prévias comerciais
    robots_path = hub_root / "robots.txt"
    if not robots_path.is_file():
        robots_path.write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")

    # Página raiz neutra para evitar 404 na raiz do projeto de prévias
    raiz_html = hub_root / "index.html"
    if not raiz_html.is_file():
        raiz_html.write_text(
            "<!doctype html><html lang=\"pt-BR\"><head><meta charset=\"UTF-8\">"
            "<meta name=\"robots\" content=\"noindex, nofollow\">"
            "<title>Prévias</title></head><body>"
            "<p style=\"font-family:sans-serif;padding:24px;\">Use o link direto enviado para visualizar sua prévia.</p>"
            "</body></html>\n",
            encoding="utf-8",
        )

    return hub_root, destino

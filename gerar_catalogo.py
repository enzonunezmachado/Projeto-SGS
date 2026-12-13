"""Gera `preview_combinador.html`: Combinador Visual Real de Templates SGS v3.

Usa o pipeline real de estilo do projeto (temas/nichos, DNAs, variáveis CSS `:root`,
Google Fonts e Tailwind CLI v4 compilado cobrindo todos os 15 blocos) em um arquivo
único autossuficiente pronto para abrir direto no Chrome com dois cliques.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from core.builder_utils import BuilderError, compilar_tailwind
from core.catalogo_v3 import (
    HEADERS_V3,
    HEROES_V3,
    ORDEM_HEADERS_V3,
    ORDEM_HEROES_V3,
    ORDEM_RODAPES_V3,
    ORDEM_SERVICOS_V3,
    RODAPES_V3,
    SERVICOS_V3,
)
from core.combinador_preview_dados import (
    PERFIS_COMBINADOR,
    montar_contexto_nicho_combinador,
)
from core.combinador_preview_html import montar_html_combinador

BASE_DIR = Path(__file__).resolve().parent
SAIDA_PADRAO = BASE_DIR / "preview_combinador.html"

CATEGORIAS_SPEC = (
    ("header", "Headers", ORDEM_HEADERS_V3, HEADERS_V3),
    ("hero", "Heroes", ORDEM_HEROES_V3, HEROES_V3),
    ("servicos", "Seções de Serviços", ORDEM_SERVICOS_V3, SERVICOS_V3),
    ("footer", "Footers", ORDEM_RODAPES_V3, RODAPES_V3),
)


def _compilar_css_todos_os_blocos(
    base_dir: Path,
    *,
    tailwind_bin: Optional[str] = None,
    css_compiler: Optional[Callable[..., int]] = None,
) -> str:
    """Compila `blocos/v3/tokens_v3.css` cobrindo TODOS os blocos em `blocos/v3/`."""
    tokens_path = base_dir / "blocos" / "v3" / "tokens_v3.css"
    if not tokens_path.is_file():
        raise FileNotFoundError(f"Arquivo de tokens v3 não encontrado: {tokens_path}")

    compilador = css_compiler or compilar_tailwind
    with tempfile.TemporaryDirectory() as tmp:
        out_css = Path(tmp) / "combinador_v3.css"
        compilador(
            tokens_path,
            out_css,
            base_dir=base_dir,
            tailwind_bin=tailwind_bin,
            content_html_path=None,
        )
        return out_css.read_text(encoding="utf-8")


def _formatar_css_vars(theme_css_vars: dict[str, str]) -> str:
    return "".join(f"{chave}:{valor};" for chave, valor in theme_css_vars.items())


def gerar_preview_combinador(
    *,
    base_dir: Path = BASE_DIR,
    output_path: Optional[Path] = None,
    tailwind_bin: Optional[str] = None,
    css_compiler: Optional[Callable[..., int]] = None,
) -> Path:
    """Monta e grava `preview_combinador.html` com CSS real compilado e 15 blocos v3."""
    blocos_dir = base_dir / "blocos"
    destino = output_path or (base_dir / "preview_combinador.html")

    compiled_css = _compilar_css_todos_os_blocos(
        base_dir,
        tailwind_bin=tailwind_bin,
        css_compiler=css_compiler,
    )

    env = Environment(
        loader=FileSystemLoader(str(blocos_dir)),
        autoescape=select_autoescape(["html"]),
    )

    categorias_json: list[dict[str, Any]] = []
    for chave, titulo, ordem_ids, mapa_specs in CATEGORIAS_SPEC:
        categorias_json.append(
            {
                "chave": chave,
                "titulo": titulo,
                "itens": [
                    {
                        "id": bloco_id,
                        "nome": mapa_specs[bloco_id].nome,
                        "template": mapa_specs[bloco_id].template,
                    }
                    for bloco_id in ordem_ids
                ],
            }
        )

    perfis_json: list[dict[str, Any]] = []
    for spec in PERFIS_COMBINADOR:
        ctx, dna, _niche_cfg, theme_css_vars = montar_contexto_nicho_combinador(
            spec, base_dir=base_dir
        )
        blocos_renderizados: dict[str, dict[str, str]] = {}
        for chave, _titulo, ordem_ids, mapa_specs in CATEGORIAS_SPEC:
            mapa_html: dict[str, str] = {}
            for bloco_id in ordem_ids:
                tpl = env.get_template(mapa_specs[bloco_id].template)
                mapa_html[bloco_id] = tpl.render(**ctx)
            blocos_renderizados[chave] = mapa_html

        perfis_json.append(
            {
                "id": spec.id,
                "rotulo": spec.rotulo,
                "nicho": spec.nicho,
                "dna_id": dna.id,
                "google_fonts_url": dna.google_fonts_url,
                "css_vars": _formatar_css_vars(theme_css_vars),
                "blocos": blocos_renderizados,
            }
        )

    html_final = montar_html_combinador(
        compiled_css=compiled_css,
        catalogo_payload={
            "categorias": categorias_json,
            "perfis": perfis_json,
        },
    )
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(html_final, encoding="utf-8")
    return destino


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Gera preview_combinador.html com o pipeline real de estilo do SGS v3."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=SAIDA_PADRAO,
        help="Caminho do arquivo HTML gerado (padrão: preview_combinador.html na raiz).",
    )
    parser.add_argument(
        "--tailwind-bin",
        type=str,
        default=None,
        help="Caminho opcional do binário Tailwind CLI.",
    )
    args = parser.parse_args(argv)

    try:
        saida = gerar_preview_combinador(
            base_dir=BASE_DIR,
            output_path=args.output,
            tailwind_bin=args.tailwind_bin,
        )
    except (BuilderError, FileNotFoundError, RuntimeError) as exc:
        print(f"[ERRO] Não foi possível gerar o Combinador Visual: {exc}", file=sys.stderr)
        return 1

    tamanho_kb = saida.stat().st_size / 1024
    print(f"[OK] Combinador Visual Real gerado em: {saida} ({tamanho_kb:.1f} KB)")
    print("Abra o arquivo direto no Chrome com dois cliques para avaliar os 15 blocos.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

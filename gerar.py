"""CLI principal do operador para gerar sites estáticos em `dist/<slug>/`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from core.builder import BuildResult, BuilderError, construir_site
from core.presets import PRESETS_CURADOS
from core.workspace import (
    MAX_FOTOS_GALERIA,
    WorkspaceError,
    registrar_build,
    sincronizar_para_entrada,
)


def _criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gerar.py",
        description="Fábrica Modular de Sites Comerciais — gera site estático em dist/<slug>/",
    )
    parser.add_argument(
        "--cliente",
        required=True,
        help="Slug da pasta do cliente em entrada/<slug>/ (ex.: exemplo-serralheria)",
    )
    parser.add_argument(
        "--nicho",
        default=None,
        help="Sobrescreve o nicho informado em dados.json (opcional)",
    )

    modo_ia = parser.add_mutually_exclusive_group()
    modo_ia.add_argument(
        "--sem-ia",
        action="store_true",
        help="Usa exclusivamente cache/<slug>_copy.json sem chamar a API do Gemini",
    )
    modo_ia.add_argument(
        "--forcar-ia",
        action="store_true",
        help="Ignora cache/<slug>_copy.json e gera nova copy na API do Gemini",
    )

    parser.add_argument(
        "--paleta-nicho",
        action="store_true",
        help="Ignora cor extraída da logo e força a paleta pré-aprovada do nicho",
    )
    parser.add_argument(
        "--sem-rembg",
        action="store_true",
        help="Desativa remoção de fundo via rembg (usa apenas Pillow ou Wordmark)",
    )
    parser.add_argument(
        "--preset",
        default=None,
        choices=sorted(PRESETS_CURADOS.keys()),
        help="Força um preset visual curado (ex.: industrial_forte, editorial_claro, tecnico_direto)",
    )
    return parser


def _imprimir_resumo(res: BuildResult) -> None:
    if res.cache_hit:
        origem_copy = "Cache local (0 chamadas à API)"
    else:
        ajuste = " [com truncamento limpo]" if res.ajustado_por_truncamento else ""
        origem_copy = f"API Gemini ({res.modelo_usado}){ajuste}"

    logo_info = "Wordmark" if res.assets.usar_wordmark else f"Logo ({res.assets.logo_origem})"
    css_kb = res.css_bytes / 1024.0

    print(f"\n[OK] Site gerado com sucesso: {res.nome_empresa} ({res.slug})")
    print(
        f"  Nicho / Layout : {res.nicho} | preset={res.preset_nome} (header={res.header_style}) "
        f"| {res.hero_template} + {res.services_template}"
    )
    print(f"  Copy IA        : {origem_copy}")
    print(
        f"  Mídia          : {logo_info} | Hero: {res.assets.hero_origem} | "
        f"Galeria: {len(res.assets.galeria_rel_paths)} foto(s)"
    )
    print(
        f"  Tema (WCAG AA) : {res.theme.brand} sobre {res.theme.surface} "
        f"(origem={res.theme.origem}, contraste={res.theme.contraste_botao}:1)"
    )
    print(
        f"  Saída          : {res.dist_dir} "
        f"(styles.css = {css_kb:.1f} KB | CTAs = {res.ctas_count}/3)"
    )
    print("\nPara visualizar no navegador:")
    print(f"  python -m http.server -d dist/{res.slug} 8080\n")


def _sincronizar_inputs_planos(slug: str, base_dir: Path = BASE_DIR) -> None:
    """Se existir `inputs/<slug>/dados.json`, sincroniza para `entrada/<slug>/`."""
    sincronizar_para_entrada(slug, base_dir=base_dir)


def main(argv: Optional[list[str]] = None) -> int:
    parser = _criar_parser()
    args = parser.parse_args(argv)

    try:
        _sincronizar_inputs_planos(args.cliente)
        resultado = construir_site(
            args.cliente,
            nicho_override=args.nicho,
            sem_ia=args.sem_ia,
            forcar_ia=args.forcar_ia,
            forcar_paleta_nicho=args.paleta_nicho,
            usar_rembg=not args.sem_rembg,
            preset_override=args.preset,
        )
    except (BuilderError, WorkspaceError) as exc:
        print(f"\n[ERRO] {exc}", file=sys.stderr)
        return 1

    if (BASE_DIR / "inputs" / resultado.slug / "dados.json").is_file():
        registrar_build(
            resultado.slug,
            resultado.preset_nome,
            resultado.css_bytes,
            base_dir=BASE_DIR,
        )

    _imprimir_resumo(resultado)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""CLI principal do operador para gerar sites estáticos em `dist/<slug>/`."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from core.builder import BuildResult, BuilderError, construir_site
from core.presets import PRESETS_CURADOS

MAX_FOTOS_GALERIA = 12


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
    origem = base_dir / "inputs" / slug
    dados_origem = origem / "dados.json"
    if not dados_origem.is_file():
        return

    destino = base_dir / "entrada" / slug
    fotos_dest = destino / "fotos"
    destino.mkdir(parents=True, exist_ok=True)
    if fotos_dest.exists():
        shutil.rmtree(fotos_dest)
    fotos_dest.mkdir(parents=True, exist_ok=True)

    dados = json.loads(dados_origem.read_text(encoding="utf-8"))
    dados["slug"] = slug

    exts = {".png", ".jpg", ".jpeg", ".webp", ".svg"}
    logo_arq = next((p for p in sorted(origem.iterdir()) if p.is_file() and p.stem == "logo" and p.suffix.lower() in exts), None)
    if logo_arq:
        shutil.copy2(logo_arq, destino / logo_arq.name)
        dados["logo_arquivo"] = logo_arq.name
    else:
        dados["logo_arquivo"] = None

    candidatas: list[Path] = []
    hero_arq = next((p for p in sorted(origem.iterdir()) if p.is_file() and p.stem == "hero" and p.suffix.lower() in exts), None)
    if hero_arq:
        candidatas.append(hero_arq)

    galeria_arqs = sorted(
        p for p in origem.iterdir()
        if p.is_file() and p.stem.startswith("galeria_") and p.suffix.lower() in exts
    )
    candidatas.extend(galeria_arqs)

    if len(candidatas) > MAX_FOTOS_GALERIA:
        print(
            f"[AVISO] {len(candidatas)} fotos encontradas em {origem}; "
            f"usando as {MAX_FOTOS_GALERIA} primeiras."
        )

    fotos_lista: list[str] = []
    for arq in candidatas[:MAX_FOTOS_GALERIA]:
        shutil.copy2(arq, fotos_dest / arq.name)
        fotos_lista.append(f"fotos/{arq.name}")

    dados["fotos_arquivos"] = fotos_lista
    (destino / "dados.json").write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def main(argv: Optional[list[str]] = None) -> int:
    parser = _criar_parser()
    args = parser.parse_args(argv)
    _sincronizar_inputs_planos(args.cliente)

    try:
        resultado = construir_site(
            args.cliente,
            nicho_override=args.nicho,
            sem_ia=args.sem_ia,
            forcar_ia=args.forcar_ia,
            forcar_paleta_nicho=args.paleta_nicho,
            usar_rembg=not args.sem_rembg,
            preset_override=args.preset,
        )
    except BuilderError as exc:
        print(f"\n[ERRO] {exc}", file=sys.stderr)
        return 1

    _imprimir_resumo(resultado)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

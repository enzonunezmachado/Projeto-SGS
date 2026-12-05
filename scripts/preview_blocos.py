"""Gera previews estáticos incrementais dos blocos (M6, M7, M8 e M9) com Tailwind CLI."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from PIL import Image, ImageDraw

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from core.color_engine import resolver_tema_cores
from core.image_processor import ProcessedAssets
from core.schemas import ClientFacts, NicheConfig
from scripts.demo_data import criar_copy_demo  # noqa: F401 (re-export p/ testes)

BLOCOS_DIR = BASE_DIR / "blocos"


def montar_json_ld(facts: ClientFacts, niche: NicheConfig) -> str:
    """Constrói JSON-LD determinístico LocalBusiness a partir de ClientFacts."""
    payload: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": niche.schema_org_type,
        "name": facts.nome_empresa,
        "telephone": f"+{facts.whatsapp_e164}",
        "address": {
            "@type": "PostalAddress",
            "streetAddress": facts.endereco_completo,
            "addressLocality": facts.cidade,
            "addressRegion": facts.uf,
            "addressCountry": "BR",
        },
        "openingHours": facts.horario_funcionamento,
    }
    if facts.latitude is not None and facts.longitude is not None:
        payload["geo"] = {
            "@type": "GeoCoordinates",
            "latitude": facts.latitude,
            "longitude": facts.longitude,
        }
    if facts.nota_google is not None and facts.total_avaliacoes:
        payload["aggregateRating"] = {
            "@type": "AggregateRating",
            "ratingValue": facts.nota_google,
            "reviewCount": facts.total_avaliacoes,
        }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _localizar_tailwind_cli() -> str:
    local_bin = BASE_DIR / ("tailwindcss.exe" if sys.platform.startswith("win") else "tailwindcss")
    if local_bin.is_file():
        return str(local_bin)
    encontrado = shutil.which("tailwindcss")
    if encontrado:
        return encontrado
    raise RuntimeError("Tailwind Standalone CLI não encontrado (execute pip install -r requirements.txt).")


def compilar_tailwind(output_css: Path) -> None:
    """Compila `blocos/tokens.css` via Tailwind Standalone CLI com `--minify`."""
    cli = _localizar_tailwind_cli()
    output_css.parent.mkdir(parents=True, exist_ok=True)
    cmd = [cli, "-i", str(BLOCOS_DIR / "tokens.css"), "-o", str(output_css), "--minify"]
    proc = subprocess.run(cmd, cwd=BASE_DIR, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Erro ao compilar Tailwind CLI: {proc.stderr or proc.stdout}")


def _gerar_imagem_demo_hero(destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (1400, 900), (24, 34, 48))
    draw = ImageDraw.Draw(img)
    for x in range(0, 1400, 70):
        draw.line([(x, 0), (x, 900)], fill=(38, 52, 72), width=2)
    for y in range(0, 900, 70):
        draw.line([(0, y), (1400, y)], fill=(38, 52, 72), width=2)
    draw.rectangle([160, 180, 1240, 720], outline=(194, 65, 12), width=6)
    for bar_x in range(210, 1200, 48):
        draw.line([(bar_x, 190), (bar_x, 710)], fill=(148, 163, 184), width=6)
    img.save(destino, format="WEBP", quality=85)


def _gerar_galeria_demo(assets_dir: Path) -> list[str]:
    assets_dir.mkdir(parents=True, exist_ok=True)
    specs = [
        ("obra_01.webp", (1200, 800), (30, 41, 59), (217, 93, 22)),
        ("obra_02.webp", (700, 1050), (39, 39, 42), (245, 158, 11)),
        ("obra_03.webp", (900, 900), (15, 39, 68), (56, 189, 248)),
    ]
    rels: list[str] = []
    for nome, tamanho, bg, accent in specs:
        img = Image.new("RGB", tamanho, bg)
        draw = ImageDraw.Draw(img)
        w, h = tamanho
        draw.rectangle([w // 8, h // 6, w - w // 8, h - h // 6], outline=accent, width=8)
        for i in range(1, 5):
            x = (w * i) // 5
            draw.line([(x, h // 6), (x, h - h // 6)], fill=(148, 163, 184), width=4)
        img.save(assets_dir / nome, format="WEBP", quality=84)
        rels.append(f"assets/{nome}")
    return rels


def _carregar_base() -> tuple[ClientFacts, NicheConfig, Any, str, Environment]:
    facts = ClientFacts.model_validate(
        json.loads((BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8"))
    )
    niche = NicheConfig.model_validate(
        json.loads((BASE_DIR / "nichos" / "serralheria" / "config.json").read_text(encoding="utf-8"))
    )
    copy = criar_copy_demo()
    json_ld_str = montar_json_ld(facts, niche)
    env = Environment(loader=FileSystemLoader(str(BLOCOS_DIR)), autoescape=select_autoescape(["html"]))
    return facts, niche, copy, json_ld_str, env


def gerar_previews_m6(output_dir: Path = BASE_DIR / "dist" / "_preview_m6") -> Path:
    facts, niche, copy, json_ld_str, env = _carregar_base()
    output_dir.mkdir(parents=True, exist_ok=True)
    compilar_tailwind(output_dir / "styles.css")
    _gerar_imagem_demo_hero(output_dir / "assets" / "hero.webp")

    template = env.get_template("preview_p1.html")
    for hero_name, paleta_key, hero_img in [
        ("hero_split", "aco_laranja", "assets/hero.webp"),
        ("hero_dark", "grafite_amarelo", "assets/hero.webp"),
        ("hero_central", "naval_cobre", None),
    ]:
        tema = resolver_tema_cores(niche, paleta_preferida=paleta_key)
        assets = ProcessedAssets(True, None, "wordmark", None, hero_img, "fallback_nicho" if hero_img else "nenhuma", [])
        html = template.render(
            facts=facts, niche=niche, copy=copy, assets=assets, theme=tema,
            theme_css_vars=tema.to_css_vars(), json_ld_str=json_ld_str,
            css_href="styles.css", hero_template=f"{hero_name}.html",
        )
        (output_dir / f"{hero_name}.html").write_text(html, encoding="utf-8")

    (output_dir / "index.html").write_text(
        '<!doctype html><html lang="pt-BR"><head><meta charset="UTF-8"><link rel="stylesheet" href="styles.css"></head>'
        '<body class="p-8 space-y-2"><h1 class="text-xl font-bold">Preview M6</h1>'
        '<a class="block underline" href="hero_split.html">Hero Split</a>'
        '<a class="block underline" href="hero_dark.html">Hero Dark</a>'
        '<a class="block underline" href="hero_central.html">Hero Central</a></body></html>',
        encoding="utf-8",
    )
    return output_dir


def gerar_previews_m7(output_dir: Path = BASE_DIR / "dist" / "_preview_m7") -> Path:
    facts, niche, copy, json_ld_str, env = _carregar_base()
    output_dir.mkdir(parents=True, exist_ok=True)
    compilar_tailwind(output_dir / "styles.css")
    _gerar_imagem_demo_hero(output_dir / "assets" / "hero.webp")
    galeria_rels = _gerar_galeria_demo(output_dir / "assets")

    template = env.get_template("preview_p2.html")
    for arq, hero_tpl, srv_tpl, paleta_key, galeria in [
        ("variante_grid.html", "hero_split.html", "services_grid.html", "aco_laranja", galeria_rels),
        ("variante_editorial.html", "hero_dark.html", "services_cards_photo.html", "grafite_amarelo", galeria_rels),
        ("sem_fotos.html", "hero_central.html", "services_grid.html", "naval_cobre", []),
    ]:
        tema = resolver_tema_cores(niche, paleta_preferida=paleta_key)
        hero_rel = "assets/hero.webp" if hero_tpl != "hero_central.html" else None
        assets = ProcessedAssets(True, None, "wordmark", None, hero_rel, "fallback_nicho" if hero_rel else "nenhuma", galeria)
        html = template.render(
            facts=facts, niche=niche, copy=copy, assets=assets, theme=tema,
            theme_css_vars=tema.to_css_vars(), json_ld_str=json_ld_str,
            css_href="styles.css", hero_template=hero_tpl, services_template=srv_tpl,
        )
        (output_dir / arq).write_text(html, encoding="utf-8")

    (output_dir / "index.html").write_text(
        '<!doctype html><html lang="pt-BR"><head><meta charset="UTF-8"><link rel="stylesheet" href="styles.css"></head>'
        '<body class="p-8 space-y-2"><h1 class="text-xl font-bold">Preview M7</h1>'
        '<a class="block underline" href="variante_grid.html">Grid + Galeria</a>'
        '<a class="block underline" href="variante_editorial.html">Editorial + Hero Dark</a>'
        '<a class="block underline" href="sem_fotos.html">Sem Fotos</a></body></html>',
        encoding="utf-8",
    )
    return output_dir


def gerar_previews_m8(output_dir: Path = BASE_DIR / "dist" / "_preview_m8") -> Path:
    facts, niche, copy, json_ld_str, env = _carregar_base()
    output_dir.mkdir(parents=True, exist_ok=True)
    compilar_tailwind(output_dir / "styles.css")
    _gerar_imagem_demo_hero(output_dir / "assets" / "hero.webp")
    galeria_rels = _gerar_galeria_demo(output_dir / "assets")
    tema = resolver_tema_cores(niche, paleta_preferida="aco_laranja")
    assets = ProcessedAssets(True, None, "wordmark", None, "assets/hero.webp", "fallback_nicho", galeria_rels)
    html = env.get_template("preview_p3.html").render(
        facts=facts, niche=niche, copy=copy, assets=assets, theme=tema,
        theme_css_vars=tema.to_css_vars(), json_ld_str=json_ld_str,
        css_href="styles.css", hero_template="hero_split.html", services_template="services_grid.html",
    )
    (output_dir / "index.html").write_text(html, encoding="utf-8")
    return output_dir


def gerar_previews_m9(output_dir: Path = BASE_DIR / "dist" / "_preview_m9") -> Path:
    """Renderiza a página 100% completa (Microfase 9) com 3 CTAs, Reviews, FAQ e Mapa."""
    facts, niche, copy, json_ld_str, env = _carregar_base()
    output_dir.mkdir(parents=True, exist_ok=True)
    compilar_tailwind(output_dir / "styles.css")
    _gerar_imagem_demo_hero(output_dir / "assets" / "hero.webp")
    galeria_rels = _gerar_galeria_demo(output_dir / "assets")

    tema = resolver_tema_cores(niche, paleta_preferida="aco_laranja")
    assets = ProcessedAssets(True, None, "wordmark", None, "assets/hero.webp", "fallback_nicho", galeria_rels)
    html = env.get_template("site_completo.html").render(
        facts=facts, niche=niche, copy=copy, assets=assets, theme=tema,
        theme_css_vars=tema.to_css_vars(), json_ld_str=json_ld_str,
        css_href="styles.css", hero_template="hero_split.html", services_template="services_grid.html",
    )
    (output_dir / "index.html").write_text(html, encoding="utf-8")
    return output_dir


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gera previews estáticos dos blocos.")
    parser.add_argument("--fase", choices=["m6", "m7", "m8", "m9"], default="m9")
    args = parser.parse_args()

    dispatch = {"m6": gerar_previews_m6, "m7": gerar_previews_m7, "m8": gerar_previews_m8, "m9": gerar_previews_m9}
    destino = dispatch[args.fase]()
    print(f"Previews ({args.fase.upper()}) gerados em: {destino}")
    print(f"Para abrir no navegador: python -m http.server -d {destino} 8080")

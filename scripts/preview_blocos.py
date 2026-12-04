"""Gera preview estático das 3 variações de Hero (Microfase 6) com Tailwind CLI."""

from __future__ import annotations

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
from core.schemas import ClientFacts, NicheConfig, SiteCopyAI

BLOCOS_DIR = BASE_DIR / "blocos"
OUTPUT_DIR = BASE_DIR / "dist" / "_preview_m6"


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
        "geo": {
            "@type": "GeoCoordinates",
            "latitude": facts.latitude,
            "longitude": facts.longitude,
        },
        "openingHours": facts.horario_funcionamento,
    }
    if facts.nota_google is not None and facts.total_avaliacoes:
        payload["aggregateRating"] = {
            "@type": "AggregateRating",
            "ratingValue": facts.nota_google,
            "reviewCount": facts.total_avaliacoes,
        }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def criar_copy_demo() -> SiteCopyAI:
    """Copy fictícia validada em SiteCopyAI para inspeção visual sem gastar API."""
    return SiteCopyAI.model_validate(
        {
            "layout": {
                "hero_variant": "hero_split",
                "services_variant": "services_grid",
                "paleta_preferida": "aco_laranja",
            },
            "seo": {
                "title": "Serralheria Horizonte | Portões e Toldos em Campinas",
                "description": (
                    "Fabricação própria de portões automáticos, toldos e coberturas "
                    "sob medida em Campinas. Organize seu pedido em 1 minuto."
                ),
            },
            "hero": {
                "eyebrow": "Serralheria e Toldos em Campinas",
                "headline": "Portões e Coberturas Sob Medida",
                "subheadline": (
                    "Fabricação própria em aço galvanizado e instalação agendada. "
                    "Organize seu pedido em 1 minuto e receba orientação técnica."
                ),
                "cta_label": "Simular Orçamento Grátis",
            },
            "barra_confianca": [
                {"valor": "4.9 ★", "rotulo": "Avaliação no Google", "icone": "award"},
                {"valor": "12 anos", "rotulo": "De Oficina Própria", "icone": "shield-check"},
                {"valor": "Sob Medida", "rotulo": "Medição Técnica Local", "icone": "ruler"},
            ],
            "servicos_titulo": "Serviços com Fabricação Própria",
            "servicos": [
                {
                    "titulo": "Portão Basculante Automático",
                    "descricao": "Estrutura reforçada com contrapeso balanceado e motor rápido para garagens residenciais.",
                    "destaque_tecnico": "Aço galvanizado + pintura",
                    "icone": "lock",
                },
                {
                    "titulo": "Toldos em Policarbonato",
                    "descricao": "Proteção contra sol e chuva para corredores, janelas e fachadas com vedação completa.",
                    "destaque_tecnico": "Proteção UV + calha alumínio",
                    "icone": "sun",
                },
                {
                    "titulo": "Coberturas para Garagem",
                    "descricao": "Projetos estruturais calculados para cobrir vagas e áreas gourmet sem colunas no meio.",
                    "destaque_tecnico": "Solda MIG + garantia estrutural",
                    "icone": "home",
                },
            ],
            "como_trabalhamos": [
                {
                    "titulo": "1. Pedido Organizado",
                    "descricao": "Você informa serviço, porte e bairro em 3 cliques sem perder tempo.",
                },
                {
                    "titulo": "2. Visita Técnica",
                    "descricao": "Vamos até o local tirar medidas exatas e indicar o melhor material.",
                },
                {
                    "titulo": "3. Instalação Garantida",
                    "descricao": "Fabricamos na oficina própria e instalamos com acabamento limpo.",
                },
            ],
            "qualificador": {
                "titulo": "Monte seu Pedido em 1 Minuto",
                "subtitulo": "Nosso atendimento já recebe seu pedido organizado para responder com agilidade.",
                "etapa1_pergunta": "Qual serviço você precisa hoje?",
                "etapa1_opcoes": [
                    "Portão Basculante",
                    "Portão Deslizante",
                    "Toldo Policarbonato",
                    "Cobertura Metálica",
                ],
                "etapa1_opcao_indeciso": "Não sei qual modelo é melhor",
                "etapa2_pergunta": "Qual é a largura ou porte aproximado?",
                "etapa2_opcoes": ["Até 3 metros", "De 3m a 6 metros", "Acima de 6 metros"],
                "etapa2_opcao_indeciso": "Não sei a medida exata",
                "etapa3_pergunta": "Em qual bairro ou cidade será a obra?",
                "cta_label": "Enviar Pedido no WhatsApp",
            },
            "faq": [
                {
                    "pergunta": "Vocês fazem visita técnica para tirar as medidas?",
                    "resposta": "Sim. Após o pré-orçamento organizado pelo WhatsApp, agendamos a medição exata no local antes da fabricação.",
                },
                {
                    "pergunta": "Qual o prazo médio de entrega e instalação?",
                    "resposta": "Portões e coberturas padrão levam de 10 a 18 dias úteis após aprovação, variando conforme acabamento e automação.",
                },
                {
                    "pergunta": "O portão já acompanha motor e controles?",
                    "resposta": "Podemos entregar completo com automatizador dimensionado para o peso do portão e controles codificados.",
                },
                {
                    "pergunta": "Como funciona a garantia dos serviços?",
                    "resposta": "Oferecemos garantia estrutural de solda e pintura, além da garantia de fábrica para motores instalados por nossa equipe.",
                },
            ],
            "cta_final": {
                "headline": "Pronto para Orçar com Quem Entende?",
                "subtext": "Fale direto com a oficina pelo WhatsApp e agende sua avaliação técnica em Campinas.",
                "cta_label": "Falar com a Oficina",
            },
        }
    )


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
    """Gera imagem arquitetônica sintética limpa caso não haja foto fallback real."""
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


def gerar_previews_m6(output_dir: Path = OUTPUT_DIR) -> Path:
    """Renderiza as 3 variantes de Hero + CSS compilado para inspeção visual."""
    facts = ClientFacts.model_validate(
        json.loads((BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8"))
    )
    niche = NicheConfig.model_validate(
        json.loads((BASE_DIR / "nichos" / "serralheria" / "config.json").read_text(encoding="utf-8"))
    )
    copy = criar_copy_demo()
    json_ld_str = montar_json_ld(facts, niche)

    output_dir.mkdir(parents=True, exist_ok=True)
    compilar_tailwind(output_dir / "styles.css")
    _gerar_imagem_demo_hero(output_dir / "assets" / "hero.webp")

    env = Environment(
        loader=FileSystemLoader(str(BLOCOS_DIR)),
        autoescape=select_autoescape(["html"]),
    )
    template = env.get_template("preview_p1.html")

    variantes = [
        ("hero_split", "aco_laranja", "assets/hero.webp"),
        ("hero_dark", "grafite_amarelo", "assets/hero.webp"),
        ("hero_central", "naval_cobre", None),
    ]
    for hero_name, paleta_key, hero_img in variantes:
        tema = resolver_tema_cores(niche, paleta_preferida=paleta_key)
        assets = ProcessedAssets(
            usar_wordmark=True,
            logo_rel_path=None,
            logo_origem="wordmark",
            logo_caminho_absoluto=None,
            hero_rel_path=hero_img,
            hero_origem="fallback_nicho" if hero_img else "nenhuma",
            galeria_rel_paths=[],
        )
        html = template.render(
            facts=facts,
            niche=niche,
            copy=copy,
            assets=assets,
            theme=tema,
            theme_css_vars=tema.to_css_vars(),
            json_ld_str=json_ld_str,
            css_href="styles.css",
            hero_template=f"{hero_name}.html",
        )
        (output_dir / f"{hero_name}.html").write_text(html, encoding="utf-8")

    indice = """<!doctype html>
<html lang="pt-BR"><head><meta charset="UTF-8" /><meta name="viewport" content="width=device-width,initial-scale=1.0" />
<title>Preview Microfase 6 — 3 Variantes de Hero</title><link rel="stylesheet" href="styles.css" /></head>
<body class="p-8 max-w-2xl mx-auto">
  <h1 class="font-display text-2xl font-bold mb-4">Preview Microfase 6 — Blocos Parte 1</h1>
  <p class="text-sm text-slate-600 mb-6">Abra cada variante em 1440px e em 390px (F12 → Mobile):</p>
  <ul class="space-y-3">
    <li><a class="underline font-semibold text-orange-700" href="hero_split.html">1. Hero Split (Paleta Aço & Laranja)</a></li>
    <li><a class="underline font-semibold text-amber-700" href="hero_dark.html">2. Hero Dark (Paleta Grafite & Amarelo)</a></li>
    <li><a class="underline font-semibold text-blue-800" href="hero_central.html">3. Hero Central sem foto (Paleta Azul Naval)</a></li>
  </ul>
</body></html>"""
    (output_dir / "index.html").write_text(indice, encoding="utf-8")
    return output_dir


def _gerar_galeria_demo(assets_dir: Path) -> list[str]:
    """Cria 3 fotos sintéticas (horizontal, vertical e quadrada) para testar aspect-[4/3]."""
    assets_dir.mkdir(parents=True, exist_ok=True)
    specs = [
        ("obra_01.webp", (1200, 800), (30, 41, 59), (217, 93, 22)),
        ("obra_02.webp", (700, 1050), (39, 39, 42), (245, 158, 11)),  # vertical proposital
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


def gerar_previews_m7(output_dir: Path = BASE_DIR / "dist" / "_preview_m7") -> Path:
    """Renderiza blocos Parte 2 (trust_bar, services, process, gallery) com Tailwind CLI."""
    facts = ClientFacts.model_validate(
        json.loads((BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8"))
    )
    niche = NicheConfig.model_validate(
        json.loads((BASE_DIR / "nichos" / "serralheria" / "config.json").read_text(encoding="utf-8"))
    )
    copy = criar_copy_demo()
    json_ld_str = montar_json_ld(facts, niche)

    output_dir.mkdir(parents=True, exist_ok=True)
    compilar_tailwind(output_dir / "styles.css")
    _gerar_imagem_demo_hero(output_dir / "assets" / "hero.webp")
    galeria_rels = _gerar_galeria_demo(output_dir / "assets")

    env = Environment(
        loader=FileSystemLoader(str(BLOCOS_DIR)),
        autoescape=select_autoescape(["html"]),
    )
    template = env.get_template("preview_p2.html")

    cenarios = [
        ("variante_grid.html", "hero_split.html", "services_grid.html", "aco_laranja", galeria_rels),
        ("variante_editorial.html", "hero_dark.html", "services_cards_photo.html", "grafite_amarelo", galeria_rels),
        ("sem_fotos.html", "hero_central.html", "services_grid.html", "naval_cobre", []),
    ]
    for arq, hero_tpl, srv_tpl, paleta_key, galeria in cenarios:
        tema = resolver_tema_cores(niche, paleta_preferida=paleta_key)
        assets = ProcessedAssets(
            usar_wordmark=True,
            logo_rel_path=None,
            logo_origem="wordmark",
            logo_caminho_absoluto=None,
            hero_rel_path="assets/hero.webp" if hero_tpl != "hero_central.html" else None,
            hero_origem="fallback_nicho" if hero_tpl != "hero_central.html" else "nenhuma",
            galeria_rel_paths=galeria,
        )
        html = template.render(
            facts=facts,
            niche=niche,
            copy=copy,
            assets=assets,
            theme=tema,
            theme_css_vars=tema.to_css_vars(),
            json_ld_str=json_ld_str,
            css_href="styles.css",
            hero_template=hero_tpl,
            services_template=srv_tpl,
        )
        (output_dir / arq).write_text(html, encoding="utf-8")

    indice = """<!doctype html>
<html lang="pt-BR"><head><meta charset="UTF-8" /><meta name="viewport" content="width=device-width,initial-scale=1.0" />
<title>Preview Microfase 7 — Credibilidade, Serviços, Processo e Galeria</title><link rel="stylesheet" href="styles.css" /></head>
<body class="p-8 max-w-2xl mx-auto">
  <h1 class="font-display text-2xl font-bold mb-4">Preview Microfase 7 — Blocos Parte 2</h1>
  <p class="text-sm text-slate-600 mb-6">Confira em 1440px e em 390px (F12 → Mobile):</p>
  <ul class="space-y-3">
    <li><a class="underline font-semibold text-orange-700" href="variante_grid.html">1. Services Grid + Galeria 4:3 (Paleta Aço & Laranja)</a></li>
    <li><a class="underline font-semibold text-amber-700" href="variante_editorial.html">2. Services Editorial c/ Foto + Hero Dark (Paleta Grafite & Amarelo)</a></li>
    <li><a class="underline font-semibold text-blue-800" href="sem_fotos.html">3. Sem Fotos (Galeria ocultada automaticamente — Paleta Naval)</a></li>
  </ul>
</body></html>"""
    (output_dir / "index.html").write_text(indice, encoding="utf-8")
    return output_dir


def gerar_previews_m8(output_dir: Path = BASE_DIR / "dist" / "_preview_m8") -> Path:
    """Renderiza página até o Qualificador Inteligente (Microfase 8) com Tailwind CLI."""
    facts = ClientFacts.model_validate(
        json.loads((BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8"))
    )
    niche = NicheConfig.model_validate(
        json.loads((BASE_DIR / "nichos" / "serralheria" / "config.json").read_text(encoding="utf-8"))
    )
    copy = criar_copy_demo()
    json_ld_str = montar_json_ld(facts, niche)

    output_dir.mkdir(parents=True, exist_ok=True)
    compilar_tailwind(output_dir / "styles.css")
    _gerar_imagem_demo_hero(output_dir / "assets" / "hero.webp")
    galeria_rels = _gerar_galeria_demo(output_dir / "assets")

    env = Environment(
        loader=FileSystemLoader(str(BLOCOS_DIR)),
        autoescape=select_autoescape(["html"]),
    )
    template = env.get_template("preview_p3.html")
    tema = resolver_tema_cores(niche, paleta_preferida="aco_laranja")
    assets = ProcessedAssets(
        usar_wordmark=True,
        logo_rel_path=None,
        logo_origem="wordmark",
        logo_caminho_absoluto=None,
        hero_rel_path="assets/hero.webp",
        hero_origem="fallback_nicho",
        galeria_rel_paths=galeria_rels,
    )
    html = template.render(
        facts=facts,
        niche=niche,
        copy=copy,
        assets=assets,
        theme=tema,
        theme_css_vars=tema.to_css_vars(),
        json_ld_str=json_ld_str,
        css_href="styles.css",
        hero_template="hero_split.html",
        services_template="services_grid.html",
    )
    (output_dir / "index.html").write_text(html, encoding="utf-8")
    return output_dir


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Gera previews estáticos dos blocos.")
    parser.add_argument("--fase", choices=["m6", "m7", "m8"], default="m8")
    args = parser.parse_args()

    if args.fase == "m6":
        destino = gerar_previews_m6()
    elif args.fase == "m7":
        destino = gerar_previews_m7()
    else:
        destino = gerar_previews_m8()
    print(f"Previews ({args.fase.upper()}) gerados em: {destino}")
    print(f"Para abrir no navegador: python -m http.server -d {destino} 8080")

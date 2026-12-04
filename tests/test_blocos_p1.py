"""Testes automatizados dos blocos Parte 1 (Microfase 6)."""

import json
import re
import tempfile
import unittest
from pathlib import Path
from typing import get_args

from jinja2 import Environment, FileSystemLoader, select_autoescape

from core.color_engine import resolver_tema_cores
from core.image_processor import ProcessedAssets
from core.schemas import ClientFacts, IconName, NicheConfig
from scripts.preview_blocos import criar_copy_demo, gerar_previews_m6, montar_json_ld

BASE_DIR = Path(__file__).resolve().parent.parent
BLOCOS_DIR = BASE_DIR / "blocos"


class TestBlocosParte1(unittest.TestCase):
    def setUp(self) -> None:
        self.facts = ClientFacts.model_validate(
            json.loads((BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8"))
        )
        self.niche = NicheConfig.model_validate(
            json.loads((BASE_DIR / "nichos" / "serralheria" / "config.json").read_text(encoding="utf-8"))
        )
        self.copy = criar_copy_demo()
        self.env = Environment(
            loader=FileSystemLoader(str(BLOCOS_DIR)),
            autoescape=select_autoescape(["html"]),
        )

    def test_arquivos_existem_e_respeitam_limite_500_linhas(self) -> None:
        obrigatorios = [
            "tokens.css",
            "icons.html",
            "base.html",
            "header.html",
            "hero_split.html",
            "hero_dark.html",
            "hero_central.html",
            "preview_p1.html",
        ]
        for nome in obrigatorios:
            caminho = BLOCOS_DIR / nome
            self.assertTrue(caminho.is_file(), f"Arquivo ausente: blocos/{nome}")
            linhas = len(caminho.read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"blocos/{nome} ultrapassou 500 linhas ({linhas}).")

    def test_tres_variantes_hero_renderizam_sem_cdn_e_com_cta_unico(self) -> None:
        template = self.env.get_template("preview_p1.html")
        json_ld = montar_json_ld(self.facts, self.niche)

        cenarios = [
            ("hero_split.html", "aco_laranja", True, None, "assets/hero.webp"),
            ("hero_split.html", "aco_laranja", False, "assets/logo.webp", None),
            ("hero_dark.html", "grafite_amarelo", True, None, "assets/hero.webp"),
            ("hero_central.html", "naval_cobre", True, None, None),
        ]

        for hero_tpl, paleta, usar_wordmark, logo_rel, hero_rel in cenarios:
            tema = resolver_tema_cores(self.niche, paleta_preferida=paleta)
            assets = ProcessedAssets(
                usar_wordmark=usar_wordmark,
                logo_rel_path=logo_rel,
                logo_origem="wordmark" if usar_wordmark else "pillow_branco",
                logo_caminho_absoluto=None,
                hero_rel_path=hero_rel,
                hero_origem="cliente" if hero_rel else "nenhuma",
                galeria_rel_paths=[],
            )
            html = template.render(
                facts=self.facts,
                niche=self.niche,
                copy=self.copy,
                assets=assets,
                theme=tema,
                theme_css_vars=tema.to_css_vars(),
                json_ld_str=json_ld,
                css_href="styles.css",
                hero_template=hero_tpl,
            )

            # Zero Play CDN
            self.assertNotIn("cdn.tailwindcss.com", html)
            # Exatamente 1 CTA (Hero -> #orcamento)
            ctas = re.findall(r'data-cta="[^"]+"', html)
            self.assertEqual(ctas, ['data-cta="hero"'], f"CTAs inesperados em {hero_tpl}: {ctas}")
            self.assertIn('href="#orcamento"', html)
            # 3 links de âncora do header
            self.assertIn('href="#servicos"', html)
            self.assertIn('href="#obras"', html)
            self.assertIn('href="#duvidas"', html)
            # Logo ou Wordmark presente
            if logo_rel:
                self.assertIn(f'src="{logo_rel}"', html)
            else:
                self.assertIn(self.facts.nome_empresa, html)

            # JSON-LD válido e determinístico
            match = re.search(
                r'<script type="application/ld\+json">(.*?)</script>', html, flags=re.S
            )
            self.assertIsNotNone(match)
            ld = json.loads(match.group(1))
            self.assertEqual(ld["@type"], "HomeAndConstructionBusiness")
            self.assertEqual(ld["telephone"], f"+{self.facts.whatsapp_e164}")
            self.assertEqual(ld["aggregateRating"]["ratingValue"], self.facts.nota_google)

    def test_todos_os_12_icones_whitelist_renderizam_svg(self) -> None:
        tpl = self.env.from_string(
            '{% from "icons.html" import render_icon %}{{ render_icon(nome) }}'
        )
        for icone in get_args(IconName):
            rendered = tpl.render(nome=icone)
            self.assertIn("<svg", rendered, f"Ícone '{icone}' não gerou SVG.")
            self.assertIn("</svg>", rendered)

    def test_preview_compila_tailwind_cli_minificado(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            destino = gerar_previews_m6(Path(tmp))
            css_path = destino / "styles.css"
            self.assertTrue(css_path.is_file(), "styles.css não foi gerado.")
            tamanho = css_path.stat().st_size
            self.assertGreater(tamanho, 1000, "styles.css parece vazio.")
            self.assertLess(tamanho, 35_000, f"styles.css muito grande ({tamanho} bytes).")
            for pagina in ("index.html", "hero_split.html", "hero_dark.html", "hero_central.html"):
                self.assertTrue((destino / pagina).is_file())


if __name__ == "__main__":
    unittest.main()

"""Testes automatizados dos blocos Parte 3 e da página completa (Microfase 9)."""

import json
import re
import tempfile
import unittest
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from core.color_engine import resolver_tema_cores
from core.image_processor import ProcessedAssets
from core.schemas import ClientFacts, NicheConfig
from scripts.demo_data import criar_copy_demo
from scripts.preview_blocos import gerar_previews_m9, montar_json_ld

BASE_DIR = Path(__file__).resolve().parent.parent
BLOCOS_DIR = BASE_DIR / "blocos"


class TestBlocosParte3(unittest.TestCase):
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

    def test_templates_parte3_existem_e_respeitam_500_linhas(self) -> None:
        for nome in ("reviews.html", "faq.html", "location_footer.html", "site_completo.html"):
            caminho = BLOCOS_DIR / nome
            self.assertTrue(caminho.is_file(), f"Arquivo ausente: blocos/{nome}")
            linhas = len(caminho.read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"blocos/{nome} excedeu 500 linhas ({linhas}).")

    def test_reviews_renderiza_reais_e_oculta_quando_vazio(self) -> None:
        tpl = self.env.get_template("reviews.html")
        html_com = tpl.render(facts=self.facts)
        self.assertIn(self.facts.avaliacoes_reais[0].autor, html_com)
        self.assertIn("4.9 / 5,0", html_com)

        sem_reviews = self.facts.model_copy(update={"avaliacoes_reais": []})
        self.assertEqual(tpl.render(facts=sem_reviews).strip(), "")

    def test_faq_usa_details_nativo_sem_javascript(self) -> None:
        html = self.env.get_template("faq.html").render(facts=self.facts, copy=self.copy)
        self.assertNotIn("<script", html.lower())
        self.assertEqual(html.count("<details"), len(self.copy.faq))
        self.assertEqual(html.count("<summary"), len(self.copy.faq))
        for item in self.copy.faq:
            self.assertIn(item.pergunta, html)
            self.assertIn(item.resposta, html)

    def test_location_footer_mapa_embed_gratuito_e_cta_final(self) -> None:
        html = self.env.get_template("location_footer.html").render(facts=self.facts, copy=self.copy)
        self.assertIn("https://maps.google.com/maps?q=", html)
        self.assertIn("t=&z=15&ie=UTF8&iwloc=&output=embed", html)
        self.assertIn('loading="lazy"', html)
        self.assertNotIn("AIza", html)
        self.assertIn("Abrir rotas no Google Maps", html)
        self.assertIn(self.facts.endereco_completo, html)
        self.assertIn(self.facts.horario_funcionamento, html)
        self.assertIn(f"https://wa.me/{self.facts.whatsapp_e164}?text=", html)
        self.assertEqual(re.findall(r'data-cta="[^"]+"', html), ['data-cta="footer"'])

    def test_site_completo_tem_exatamente_3_ctas_e_compila_tailwind(self) -> None:
        tema = resolver_tema_cores(self.niche, paleta_preferida="aco_laranja")
        assets = ProcessedAssets(
            usar_wordmark=True,
            logo_rel_path=None,
            logo_origem="wordmark",
            logo_caminho_absoluto=None,
            hero_rel_path="assets/hero.webp",
            hero_origem="fallback_nicho",
            galeria_rel_paths=["assets/obra_01.webp"],
        )
        html = self.env.get_template("site_completo.html").render(
            facts=self.facts,
            niche=self.niche,
            copy=self.copy,
            assets=assets,
            theme=tema,
            theme_css_vars=tema.to_css_vars(),
            json_ld_str=montar_json_ld(self.facts, self.niche),
            css_href="styles.css",
            hero_template="hero_split.html",
            services_template="services_grid.html",
        )
        ctas = re.findall(r'data-cta="[^"]+"', html)
        self.assertEqual(
            ctas,
            ['data-cta="hero"', 'data-cta="qualifier"', 'data-cta="footer"', 'data-cta="floating"'],
        )
        self.assertNotIn("cdn.tailwindcss.com", html)

        with tempfile.TemporaryDirectory() as tmp:
            destino = gerar_previews_m9(Path(tmp))
            self.assertTrue((destino / "index.html").is_file())
            css = destino / "styles.css"
            self.assertTrue(css.is_file())
            self.assertLess(css.stat().st_size, 35_000)


if __name__ == "__main__":
    unittest.main()

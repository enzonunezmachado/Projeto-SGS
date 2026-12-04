"""Testes automatizados dos blocos Parte 2 (Microfase 7)."""

import json
import re
import tempfile
import unittest
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from core.color_engine import resolver_tema_cores
from core.image_processor import ProcessedAssets
from core.schemas import ClientFacts, NicheConfig
from scripts.preview_blocos import criar_copy_demo, gerar_previews_m7, montar_json_ld

BASE_DIR = Path(__file__).resolve().parent.parent
BLOCOS_DIR = BASE_DIR / "blocos"


class TestBlocosParte2(unittest.TestCase):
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

    def test_templates_parte2_existem_e_respeitam_500_linhas(self) -> None:
        arquivos = [
            "trust_bar.html",
            "services_grid.html",
            "services_cards_photo.html",
            "process.html",
            "gallery.html",
            "preview_p2.html",
        ]
        for nome in arquivos:
            caminho = BLOCOS_DIR / nome
            self.assertTrue(caminho.is_file(), f"Arquivo ausente: blocos/{nome}")
            linhas = len(caminho.read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"blocos/{nome} excedeu 500 linhas ({linhas}).")

    def test_galeria_oculta_quando_sem_fotos_e_usa_aspect_4_3_com_fotos(self) -> None:
        tpl_gallery = self.env.get_template("gallery.html")

        assets_vazio = ProcessedAssets(
            usar_wordmark=True,
            logo_rel_path=None,
            logo_origem="wordmark",
            logo_caminho_absoluto=None,
            hero_rel_path=None,
            hero_origem="nenhuma",
            galeria_rel_paths=[],
        )
        html_vazio = tpl_gallery.render(facts=self.facts, assets=assets_vazio).strip()
        self.assertEqual(html_vazio, "", "gallery.html deveria renderizar vazio sem fotos.")

        assets_com_fotos = ProcessedAssets(
            usar_wordmark=True,
            logo_rel_path=None,
            logo_origem="wordmark",
            logo_caminho_absoluto=None,
            hero_rel_path=None,
            hero_origem="nenhuma",
            galeria_rel_paths=["assets/obra_01.webp", "assets/obra_02.webp"],
        )
        html_fotos = tpl_gallery.render(facts=self.facts, assets=assets_com_fotos)
        self.assertIn('id="obras"', html_fotos)
        self.assertIn("aspect-[4/3]", html_fotos)
        self.assertIn("object-cover", html_fotos)
        self.assertIn("assets/obra_01.webp", html_fotos)
        self.assertIn("assets/obra_02.webp", html_fotos)

    def test_variantes_servicos_trust_processo_sem_ctas_extras(self) -> None:
        template = self.env.get_template("preview_p2.html")
        json_ld = montar_json_ld(self.facts, self.niche)
        tema = resolver_tema_cores(self.niche, paleta_preferida="aco_laranja")

        for srv_tpl in ("services_grid.html", "services_cards_photo.html"):
            assets = ProcessedAssets(
                usar_wordmark=True,
                logo_rel_path=None,
                logo_origem="wordmark",
                logo_caminho_absoluto=None,
                hero_rel_path="assets/hero.webp",
                hero_origem="fallback_nicho",
                galeria_rel_paths=["assets/obra_01.webp"],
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
                hero_template="hero_split.html",
                services_template=srv_tpl,
            )
            self.assertNotIn("cdn.tailwindcss.com", html)
            ctas = re.findall(r'data-cta="[^"]+"', html)
            self.assertEqual(ctas, ['data-cta="hero"'])
            self.assertIn('id="servicos"', html)
            self.assertIn('id="obras"', html)
            for metric in self.copy.barra_confianca:
                self.assertIn(metric.valor, html)
            for srv in self.copy.servicos:
                self.assertIn(srv.titulo, html)
                self.assertIn(srv.destaque_tecnico, html)
            for passo in self.copy.como_trabalhamos:
                self.assertIn(passo.titulo, html)

    def test_preview_m7_compila_css_e_emite_classes_dinamicas(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            destino = gerar_previews_m7(Path(tmp))
            css = (destino / "styles.css").read_text(encoding="utf-8")
            self.assertLess(len(css.encode("utf-8")), 35_000)
            self.assertIn("aspect-", css)
            for arq in ("index.html", "variante_grid.html", "variante_editorial.html", "sem_fotos.html"):
                self.assertTrue((destino / arq).is_file())


if __name__ == "__main__":
    unittest.main()

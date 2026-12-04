"""Testes automatizados do Qualificador Inteligente (Microfase 8)."""

import json
import re
import tempfile
import unittest
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from core.color_engine import resolver_tema_cores
from core.image_processor import ProcessedAssets
from core.schemas import ClientFacts, NicheConfig
from scripts.preview_blocos import criar_copy_demo, gerar_previews_m8, montar_json_ld

BASE_DIR = Path(__file__).resolve().parent.parent
BLOCOS_DIR = BASE_DIR / "blocos"


class TestQualifier(unittest.TestCase):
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

    def test_qualifier_respeita_limite_500_linhas(self) -> None:
        caminho = BLOCOS_DIR / "qualifier.html"
        self.assertTrue(caminho.is_file())
        linhas = len(caminho.read_text(encoding="utf-8").splitlines())
        self.assertLessEqual(linhas, 500, f"qualifier.html excedeu 500 linhas ({linhas}).")

    def test_renderiza_etapas_opcoes_indecisao_e_config_json(self) -> None:
        html = self.env.get_template("qualifier.html").render(
            facts=self.facts,
            copy=self.copy,
        )

        # Opções normais + opções obrigatórias de indecisão
        for opt in self.copy.qualificador.etapa1_opcoes:
            self.assertIn(opt, html)
        for opt in self.copy.qualificador.etapa2_opcoes:
            self.assertIn(opt, html)
        self.assertIn(self.copy.qualificador.etapa1_opcao_indeciso, html)
        self.assertIn(self.copy.qualificador.etapa2_opcao_indeciso, html)
        self.assertEqual(html.count('data-q-indeciso="true"'), 2)

        # Diagnóstico e formato da mensagem no JS
        self.assertIn("Precisa de orientação técnica", html)
        self.assertIn("Pedido já definido", html)
        self.assertIn("encodeURIComponent", html)
        self.assertIn("https://wa.me/", html)

        # Config JSON serializada com segurança
        match = re.search(
            r'<script type="application/json" id="qualificador-config-data">(.*?)</script>',
            html,
            flags=re.S,
        )
        self.assertIsNotNone(match)
        cfg = json.loads(match.group(1))
        self.assertEqual(cfg["nomeEmpresa"], self.facts.nome_empresa)
        self.assertEqual(cfg["whatsappE164"], self.facts.whatsapp_e164)
        self.assertEqual(cfg["cidade"], self.facts.cidade)

    def test_pagina_m8_tem_exatamente_2_ctas_hero_e_qualifier(self) -> None:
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
        html = self.env.get_template("preview_p3.html").render(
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
        self.assertEqual(ctas, ['data-cta="hero"', 'data-cta="qualifier"'])
        self.assertNotIn("cdn.tailwindcss.com", html)

    def test_preview_m8_compila_tailwind_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            destino = gerar_previews_m8(Path(tmp))
            self.assertTrue((destino / "index.html").is_file())
            css_path = destino / "styles.css"
            self.assertTrue(css_path.is_file())
            self.assertLess(css_path.stat().st_size, 35_000)


if __name__ == "__main__":
    unittest.main()

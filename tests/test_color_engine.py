"""Testes unitários do motor de cores e contraste WCAG AA (Microfase 4)."""

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from core.color_engine import (
    CONTRASTE_MINIMO_WCAG_AA,
    SEPARACAO_MINIMA_SUPERFICIE,
    extrair_cor_dominante_logo,
    garantir_contraste_wcag,
    razao_contraste,
    resolver_tema_cores,
)
from core.schemas import NicheConfig

BASE_DIR = Path(__file__).resolve().parent.parent
NICHE_CONFIG_PATH = BASE_DIR / "nichos" / "serralheria" / "config.json"


def _carregar_niche_config() -> NicheConfig:
    raw = json.loads(NICHE_CONFIG_PATH.read_text(encoding="utf-8"))
    return NicheConfig.model_validate(raw)


class TestColorEngine(unittest.TestCase):
    def test_cores_criticas_atingem_wcag_aa_e_visibilidade(self) -> None:
        cores_criticas = [
            "#FFFF00",
            "#EEEEEE",
            "#00FFCC",
            "#111111",
            "#FF00FF",
            "#00FF00",
            "#CCCCCC",
            "#FFD700",
        ]
        surface = "#F8FAFC"

        for cor in cores_criticas:
            brand, brand_ink, contraste = garantir_contraste_wcag(cor, surface)
            self.assertIn(brand_ink, ("#FFFFFF", "#111827"))
            self.assertGreaterEqual(
                contraste,
                CONTRASTE_MINIMO_WCAG_AA,
                f"Cor '{cor}' -> '{brand}' falhou WCAG AA ({contraste}:1).",
            )
            self.assertGreaterEqual(
                razao_contraste(brand, brand_ink),
                CONTRASTE_MINIMO_WCAG_AA,
            )
            self.assertGreaterEqual(
                razao_contraste(brand, surface),
                SEPARACAO_MINIMA_SUPERFICIE,
                f"Cor '{cor}' -> '{brand}' ficou invisível contra surface.",
            )

    def test_extrai_cor_de_logo_com_fundo_branco_e_transparencia(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            logo_path = Path(tmp) / "logo_azul.png"
            img = Image.new("RGBA", (240, 120), (255, 255, 255, 0))
            draw = ImageDraw.Draw(img)
            # Fundo branco parcial + elemento azul da marca
            draw.rectangle([0, 0, 240, 40], fill=(255, 255, 255, 255))
            draw.rectangle([40, 45, 200, 105], fill=(24, 90, 180, 255))
            img.save(logo_path)

            extraida = extrair_cor_dominante_logo(logo_path)
            self.assertIsNotNone(extraida)

            cfg = _carregar_niche_config()
            tema = resolver_tema_cores(cfg, paleta_preferida="aco_laranja", logo_path=logo_path)
            self.assertEqual(tema.origem, "logo")
            self.assertGreaterEqual(tema.contraste_botao, CONTRASTE_MINIMO_WCAG_AA)
            self.assertGreaterEqual(razao_contraste(tema.brand_hover, tema.brand_ink), CONTRASTE_MINIMO_WCAG_AA)
            # Regra 60-30-10: neutros continuam vindo da paleta do nicho
            self.assertEqual(tema.surface, "#F8FAFC")
            self.assertEqual(tema.ink, "#0F172A")

    def test_logo_preto_e_branco_cai_no_fallback_da_paleta(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            logo_pb = Path(tmp) / "logo_pb.png"
            img = Image.new("RGBA", (200, 100), (255, 255, 255, 255))
            draw = ImageDraw.Draw(img)
            draw.rectangle([20, 20, 180, 80], fill=(20, 20, 20, 255))
            img.save(logo_pb)

            self.assertIsNone(extrair_cor_dominante_logo(logo_pb))

            cfg = _carregar_niche_config()
            tema = resolver_tema_cores(cfg, paleta_preferida="grafite_amarelo", logo_path=logo_pb)
            self.assertEqual(tema.origem, "paleta_nicho")
            self.assertEqual(tema.paleta_base, "grafite_amarelo")
            self.assertEqual(tema.brand, "#F59E0B")
            self.assertEqual(tema.brand_ink, "#111827")

    def test_fallback_sem_logo_e_paleta_desconhecida(self) -> None:
        cfg = _carregar_niche_config()
        tema = resolver_tema_cores(cfg, paleta_preferida="chave_inexistente", logo_path=None)

        self.assertEqual(tema.origem, "paleta_nicho")
        self.assertEqual(tema.paleta_base, cfg.paleta_padrao)
        self.assertEqual(tema.brand, "#C2410C")
        self.assertEqual(tema.brand_ink, "#FFFFFF")

        css_vars = tema.to_css_vars()
        self.assertEqual(css_vars["--brand"], "#C2410C")
        self.assertEqual(css_vars["--brand-ink"], "#FFFFFF")
        self.assertIn("--brand-hover", css_vars)

    def test_forcar_paleta_nicho_ignora_logo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            logo_verde = Path(tmp) / "logo_verde.png"
            img = Image.new("RGBA", (120, 120), (16, 150, 72, 255))
            img.save(logo_verde)

            cfg = _carregar_niche_config()
            tema = resolver_tema_cores(
                cfg,
                paleta_preferida="naval_cobre",
                logo_path=logo_verde,
                forcar_paleta_nicho=True,
            )
            self.assertEqual(tema.origem, "paleta_nicho")
            self.assertEqual(tema.brand, "#0F4C81")


if __name__ == "__main__":
    unittest.main()

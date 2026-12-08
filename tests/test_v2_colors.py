"""Testes automatizados da V2 — MT 1.1: Paleta dupla e extração pré-rembg."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from PIL import Image, ImageDraw
from pydantic import ValidationError

from core.builder import construir_site
from core.color_engine import (
    CONTRASTE_MINIMO_BRAND_DEEP,
    CONTRASTE_MINIMO_WCAG_AA,
    extrair_dupla_cores_logo,
    razao_contraste,
    resolver_tema_cores,
)
from core.schemas import ClientFacts, NicheConfig
from scripts.demo_data import criar_copy_demo

BASE_DIR = Path(__file__).resolve().parent.parent


class _FakeModels:
    def __init__(self, payload_json: str) -> None:
        self._payload_json = payload_json

    def generate_content(self, **kwargs):
        return SimpleNamespace(text=self._payload_json)


class _FakeAIClient:
    def __init__(self, payload_json: str) -> None:
        self.models = _FakeModels(payload_json)


def _carregar_niche() -> NicheConfig:
    raw = json.loads((BASE_DIR / "nichos" / "serralheria" / "config.json").read_text(encoding="utf-8"))
    return NicheConfig.model_validate(raw)


class TestV2Colors(unittest.TestCase):
    def test_override_manual_prioriza_cores_e_cumpre_wcag(self) -> None:
        niche = _carregar_niche()
        with tempfile.TemporaryDirectory() as tmp:
            logo_verde = Path(tmp) / "logo_verde.png"
            Image.new("RGB", (120, 120), (16, 150, 72)).save(logo_verde)

            tema = resolver_tema_cores(
                niche,
                paleta_preferida="aco_laranja",
                logo_path=logo_verde,
                logo_original_path=logo_verde,
                cor_primaria_manual="#323359",
                cor_secundaria_manual="#D39B4B",
            )

        self.assertEqual(tema.origem, "manual")
        self.assertEqual(tema.brand, "#323359")
        self.assertEqual(tema.brand_ink, "#FFFFFF")
        self.assertEqual(tema.accent, "#D39B4B")
        self.assertEqual(tema.accent_ink, "#111827")
        self.assertGreaterEqual(tema.contraste_botao, CONTRASTE_MINIMO_WCAG_AA)
        self.assertGreaterEqual(tema.contraste_accent, CONTRASTE_MINIMO_WCAG_AA)
        self.assertGreaterEqual(razao_contraste(tema.brand_deep, "#FFFFFF"), CONTRASTE_MINIMO_BRAND_DEEP)

        css_vars = tema.to_css_vars()
        self.assertEqual(css_vars["--brand"], "#323359")
        self.assertEqual(css_vars["--accent"], "#D39B4B")
        self.assertEqual(css_vars["--brand-deep"], tema.brand_deep)
        self.assertEqual(css_vars["--accent-ink"], "#111827")

    def test_extracao_dupla_usa_logo_original_pre_rembg(self) -> None:
        niche = _carregar_niche()
        with tempfile.TemporaryDirectory() as tmp:
            orig = Path(tmp) / "logo_original.png"
            cut = Path(tmp) / "logo_pos_rembg.png"

            # Logo original: fundo roxo (#323359) com emblema dourado (#D39B4B)
            img_orig = Image.new("RGBA", (240, 160), (50, 51, 89, 255))
            draw_orig = ImageDraw.Draw(img_orig)
            draw_orig.rectangle([75, 45, 165, 115], fill=(211, 155, 75, 255))
            img_orig.save(orig)

            # Simula rembg apagando o fundo roxo: sobra apenas o miolo dourado
            img_cut = Image.new("RGBA", (240, 160), (0, 0, 0, 0))
            draw_cut = ImageDraw.Draw(img_cut)
            draw_cut.rectangle([75, 45, 165, 115], fill=(211, 155, 75, 255))
            img_cut.save(cut)

            prim, sec = extrair_dupla_cores_logo(orig)
            self.assertIsNotNone(prim)
            self.assertIsNotNone(sec)

            tema = resolver_tema_cores(
                niche,
                paleta_preferida="aco_laranja",
                logo_path=cut,
                logo_original_path=orig,
            )
            self.assertEqual(tema.origem, "logo")
            # Primária roxa (canal B maior que R), secundária dourada (canal R maior que B)
            r_b = int(tema.brand[1:3], 16)
            b_b = int(tema.brand[5:7], 16)
            r_a = int(tema.accent[1:3], 16)
            b_a = int(tema.accent[5:7], 16)
            self.assertGreater(b_b, r_b)
            self.assertGreater(r_a, b_a)
            self.assertGreaterEqual(tema.contraste_botao, CONTRASTE_MINIMO_WCAG_AA)
            self.assertGreaterEqual(tema.contraste_accent, CONTRASTE_MINIMO_WCAG_AA)

    def test_templates_escuros_nao_usam_azul_chumbado_0b1120(self) -> None:
        for rel in (
            "blocos/v3/tokens_v3.css",
            "blocos/v3/rodapes/rodape_mapa_dividido.html",
            "blocos/v3/heroes/hero_tela_cheia.html",
        ):
            texto = (BASE_DIR / rel).read_text(encoding="utf-8")
            self.assertNotIn("#0B1120", texto, f"{rel} ainda contém #0B1120 chumbado.")
            self.assertNotIn("rgba(11, 17, 32", texto, f"{rel} ainda contém rgba(11, 17, 32).")
        tokens_txt = (BASE_DIR / "blocos" / "v3" / "tokens_v3.css").read_text(encoding="utf-8")
        self.assertIn("var(--brand-deep)", tokens_txt)
        self.assertIn("var(--accent)", tokens_txt)

    def test_dados_serralheria_gl_e_validacao_cores_schemas(self) -> None:
        gl_raw = json.loads((BASE_DIR / "inputs" / "serralheria-gl" / "dados.json").read_text(encoding="utf-8"))
        facts = ClientFacts.model_validate(gl_raw)
        self.assertEqual(facts.cor_primaria, "#323359")
        self.assertEqual(facts.cor_secundaria, "#D39B4B")

        norm = ClientFacts.model_validate(
            dict(gl_raw, cor_primaria=" #323359 ", cor_secundaria="")
        )
        self.assertEqual(norm.cor_primaria, "#323359")
        self.assertIsNone(norm.cor_secundaria)

        with self.assertRaises(ValidationError):
            ClientFacts.model_validate(dict(gl_raw, cor_primaria="roxo"))

    def test_builder_injeta_variaveis_duplas_e_arquivos_abaixo_500_linhas(self) -> None:
        for rel in (
            "core/schemas.py",
            "core/color_engine.py",
            "core/builder.py",
            "core/builder_v3.py",
            "blocos/v3/tokens_v3.css",
            "blocos/v3/base_v3.html",
            "tests/test_v2_colors.py",
        ):
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} excedeu 500 linhas ({linhas}).")

        dados_gl = json.loads((BASE_DIR / "inputs" / "serralheria-gl" / "dados.json").read_text(encoding="utf-8"))
        copy_json = json.dumps(criar_copy_demo().model_dump(mode="json"), ensure_ascii=False)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entrada_dir = root / "entrada"
            cliente_dir = entrada_dir / "serralheria-gl"
            cliente_dir.mkdir(parents=True)
            (cliente_dir / "dados.json").write_text(json.dumps(dados_gl, ensure_ascii=False), encoding="utf-8")

            res = construir_site(
                "serralheria-gl",
                usar_rembg=False,
                base_dir=BASE_DIR,
                entrada_dir=entrada_dir,
                nichos_dir=BASE_DIR / "nichos",
                cache_dir=root / "cache",
                dist_root=root / "dist",
                blocos_dir=BASE_DIR / "blocos",
                ai_client=_FakeAIClient(copy_json),
            )
            html = res.index_path.read_text(encoding="utf-8")
            self.assertEqual(res.theme.origem, "manual")
            self.assertGreaterEqual(res.theme.contraste_botao, CONTRASTE_MINIMO_WCAG_AA)
            self.assertIn(f"--brand: {res.theme.brand};", html)
            self.assertIn(f"--accent: {res.theme.accent};", html)
            self.assertIn(f"--brand-deep: {res.theme.brand_deep};", html)
            self.assertNotIn("#0B1120", html)


if __name__ == "__main__":
    unittest.main()

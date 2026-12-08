"""Testes da Etapa 1 do Motor v3: 4 DNAs, contraste WCAG AA, higiene de tokens e Galeria 3x4."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from core.builder import BASE_DIR, localizar_tailwind_cli
from core.color_engine import CONTRASTE_MINIMO_WCAG_AA, ResolvedTheme, razao_contraste
from core.dna import (
    DNAS_V3,
    ORDEM_DNAS_V3,
    montar_css_vars_v3,
    obter_dna,
    preparar_fontes_dna,
    resolver_tema_dna,
    verificar_contraste_dna,
)
from core.galeria_teste import (
    ORDEM_PERFIS_GALERIA,
    PERFIS_GALERIA,
    construir_celula_galeria,
    construir_matriz_dna,
    garantir_fixtures_galeria,
)
from core.schemas import ClientFacts
from core.schemas_v3 import DesignV3Config
from painel_web.app import criar_app

CSS_LIMITE_BYTES = 30 * 1024


def _fake_css_compiler(_tokens: Path, out_css: Path, **_kwargs) -> int:
    conteudo = "/* stub css */\nbody{background:var(--surface);color:var(--ink);}\n"
    out_css.write_text(conteudo, encoding="utf-8")
    return out_css.stat().st_size


def _tailwind_disponivel() -> bool:
    try:
        localizar_tailwind_cli(BASE_DIR)
        return True
    except Exception:
        return False


class TestMotorV3Etapa1(unittest.TestCase):
    """Valida DNAs, adaptação de cores light/dark, templates v3 e Galeria de Teste."""

    def test_retrocompatibilidade_client_facts(self) -> None:
        facts = ClientFacts(
            slug="oficina-legada",
            nicho="serralheria",
            nome_empresa="Oficina Legada",
            whatsapp_e164="5511999998888",
            telefone_exibicao="(11) 99999-8888",
            cidade="São Paulo",
            uf="SP",
            bairro="Centro",
            endereco_completo="Rua Teste, 100 - Centro, São Paulo - SP",
            horario_funcionamento="Seg a Sex 08h às 18h",
            servicos_brutos=["Portões automáticos"],
        )
        self.assertEqual(facts.motor_visual, "v3_modular")
        self.assertIsNone(facts.design_v3)

        # JSON legado com motor_visual="v2_preset" é migrado automaticamente para Motor v3
        migrado = ClientFacts.model_validate({**facts.model_dump(mode="json"), "motor_visual": "v2_preset"})
        self.assertEqual(migrado.motor_visual, "v3_modular")

        v3_facts = facts.model_copy(
            update={"motor_visual": "v3_modular", "design_v3": DesignV3Config(dna="editorial", seed=42)}
        )
        self.assertEqual(v3_facts.motor_visual, "v3_modular")
        self.assertIsNotNone(v3_facts.design_v3)
        self.assertEqual(v3_facts.design_v3.dna, "editorial")

    def test_quatro_dnas_tem_identidades_distintas(self) -> None:
        self.assertEqual(ORDEM_DNAS_V3, ("industrial", "editorial", "clean", "grade_tecnica"))
        surfaces = {DNAS_V3[d].surface for d in ORDEM_DNAS_V3}
        fontes_display = {DNAS_V3[d].font_display for d in ORDEM_DNAS_V3}
        radii = {DNAS_V3[d].radius_card for d in ORDEM_DNAS_V3}
        self.assertEqual(len(surfaces), 4)
        self.assertEqual(len(fontes_display), 4)
        self.assertEqual(len(radii), 4)
        self.assertEqual(DNAS_V3["industrial"].esquema, "dark")
        self.assertEqual(DNAS_V3["editorial"].esquema, "light")
        self.assertEqual(DNAS_V3["clean"].radius_btn, "9999px")
        self.assertEqual(DNAS_V3["grade_tecnica"].radius_card, "0px")

    def test_contraste_wcag_aa_em_todos_dnas_e_cores_extremas(self) -> None:
        cores_teste = ["#1E293B", "#27272A", "#C2410C", "#78350F", "#FACC15", "#0F4C81", "#065F46"]
        for brand_orig in cores_teste:
            base = ResolvedTheme(
                origem="manual",
                paleta_base="teste",
                brand=brand_orig,
                brand_ink="#FFFFFF",
                brand_hover=brand_orig,
                brand_deep="#111827",
                accent="#D97706",
                accent_ink="#111827",
                surface="#F8FAFC",
                surface_alt="#FFFFFF",
                ink="#0F172A",
                muted="#475569",
                border="#E2E8F0",
                contraste_botao=5.0,
                contraste_accent=5.0,
            )
            for dna_id in ORDEM_DNAS_V3:
                dna = obter_dna(dna_id)
                tema = resolver_tema_dna(base, dna)
                metricas = verificar_contraste_dna(tema, dna)
                self.assertGreaterEqual(
                    metricas["brand_ink_sobre_brand"],
                    CONTRASTE_MINIMO_WCAG_AA,
                    f"Botão falhou WCAG AA em dna={dna_id} para cor={brand_orig}: {tema.brand}/{tema.brand_ink}",
                )
                self.assertGreaterEqual(
                    metricas["brand_sobre_surface"],
                    CONTRASTE_MINIMO_WCAG_AA,
                    f"Brand sobre surface falhou em dna={dna_id} para cor={brand_orig}: {tema.brand}/{tema.surface}",
                )
                self.assertGreaterEqual(
                    metricas["ink_sobre_surface"],
                    CONTRASTE_MINIMO_WCAG_AA,
                    f"Texto ink sobre surface falhou em dna={dna_id}",
                )
                self.assertGreaterEqual(
                    razao_contraste(tema.accent, tema.accent_ink),
                    CONTRASTE_MINIMO_WCAG_AA,
                    f"Accent falhou WCAG AA em dna={dna_id}",
                )
                css_vars = montar_css_vars_v3(tema, dna)
                for chave in ("--surface", "--surface-alt", "--ink", "--brand", "--radius-card", "--radius-btn", "--font-display"):
                    self.assertIn(chave, css_vars)

    def test_fontes_woff2_locais_e_fallback_limpo(self) -> None:
        dna = obter_dna("editorial")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fonts_src = root / "fonts_src"
            dist_assets = root / "dist" / "assets"

            css_vazio, fallback = preparar_fontes_dna(dna, fonts_src, dist_assets)
            self.assertEqual(css_vazio, "")
            self.assertEqual(fallback, dna.google_fonts_url)

            pasta_dna = fonts_src / dna.id
            pasta_dna.mkdir(parents=True, exist_ok=True)
            (pasta_dna / "playfair-600-latin.woff2").write_bytes(b"wOF2fakefontbytes")
            (pasta_dna / "manifest.json").write_text(
                json.dumps(
                    [
                        {
                            "family": "Playfair Display",
                            "weight": "600",
                            "subset": "latin",
                            "file": "playfair-600-latin.woff2",
                            "unicode_range": "U+0000-00FF",
                        }
                    ]
                ),
                encoding="utf-8",
            )

            css_local, fallback_local = preparar_fontes_dna(dna, fonts_src, dist_assets)
            self.assertIsNone(fallback_local)
            self.assertIn("@font-face", css_local)
            self.assertIn('assets/fonts/playfair-600-latin.woff2', css_local)
            self.assertTrue((dist_assets / "fonts" / "playfair-600-latin.woff2").is_file())

    def test_higiene_templates_v3_sem_cores_ou_fontes_fixas(self) -> None:
        pasta_v3 = BASE_DIR / "blocos" / "v3"
        htmls = sorted(pasta_v3.glob("*.html"))
        self.assertGreaterEqual(len(htmls), 10)
        proibidos = [
            re.compile(r"#[0-9A-Fa-f]{6}\b"),
            re.compile(r"\bbg-white\b"),
            re.compile(r"\btext-white\b"),
            re.compile(r"\btext-slate-\d+\b"),
            re.compile(r"\btext-red-\d+\b"),
            re.compile(r"\bborder-l-4\b"),
            re.compile(r"\bborder-l-2\b"),
            re.compile(r"\bfont-sans\b"),
        ]
        for arq in htmls:
            texto = arq.read_text(encoding="utf-8")
            for padrao in proibidos:
                self.assertIsNone(
                    padrao.search(texto),
                    f"Template {arq.name} contém padrão visual chumbado proibido: {padrao.pattern}",
                )

    def test_matriz_3x4_galeria_teste_deterministica(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            pastas = garantir_fixtures_galeria(base_dir=workspace, force=True)
            self.assertEqual(set(pastas.keys()), set(ORDEM_PERFIS_GALERIA))
            self.assertTrue((pastas["teste-ideal"] / "logo.png").is_file())
            self.assertEqual(len(list((pastas["teste-texturizado"] / "fotos").glob("*.jpg"))), 12)
            self.assertFalse((pastas["teste-pobre"] / "logo.png").exists())

            usar_real = _tailwind_disponivel()
            comp = None if usar_real else _fake_css_compiler
            celulas = construir_matriz_dna(base_dir=workspace, usar_rembg=False, css_compiler=comp)
            self.assertEqual(len(celulas), 12)

            for cel in celulas:
                self.assertTrue(cel["ok"])
                self.assertGreaterEqual(cel["contraste_botao"], CONTRASTE_MINIMO_WCAG_AA)
                self.assertGreaterEqual(cel["contraste_surface"], CONTRASTE_MINIMO_WCAG_AA)
                self.assertLessEqual(cel["ctas_count"], 4)
                if usar_real:
                    self.assertLess(cel["css_bytes"], CSS_LIMITE_BYTES)
                if cel["perfil"] == "teste-pobre":
                    self.assertTrue(cel["usar_wordmark"])

    def test_rotas_painel_galeria_teste_e_seguranca(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            app = criar_app(base_dir=workspace)
            client = TestClient(app)

            resp = client.get("/galeria-teste")
            self.assertEqual(resp.status_code, 200)
            self.assertIn("Galeria de Teste", resp.text)
            for p_id in ORDEM_PERFIS_GALERIA:
                self.assertIn(PERFIS_GALERIA[p_id].titulo, resp.text)

            construir_celula_galeria(
                "teste-ideal",
                "industrial",
                base_dir=workspace,
                usar_rembg=False,
                css_compiler=_fake_css_compiler,
            )
            prev = client.get("/galeria-teste/preview/teste-ideal/industrial/")
            self.assertEqual(prev.status_code, 200)
            self.assertIn('data-dna="industrial"', prev.text)

            traversal = client.get("/galeria-teste/preview/teste-ideal/industrial/..%2F..%2Fdados.json")
            self.assertIn(traversal.status_code, (400, 404))

            invalido = client.get("/galeria-teste/preview/nao-existe/industrial/")
            self.assertEqual(invalido.status_code, 404)


if __name__ == "__main__":
    unittest.main()

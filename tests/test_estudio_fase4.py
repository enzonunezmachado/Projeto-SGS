"""Testes unitários da Fase 4: Estúdio de Edição Pós-Venda (Controles Seguros + Preview ao Vivo)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from core.color_engine import CONTRASTE_MINIMO_WCAG_AA, razao_contraste
from core.workspace import carregar_cliente, registrar_deploy, salvar_cliente
from painel_web.app import criar_app

BASE_DIR = Path(__file__).resolve().parent.parent
MAX_CSS_BYTES = 30_720


def _dados_base(slug: str = "oficina-fase4", nome: str = "Oficina Estúdio 4") -> dict:
    raw = json.loads(
        (BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8")
    )
    raw["slug"] = slug
    raw["nome_empresa"] = nome
    return raw


class TestEstudioFase4(unittest.TestCase):
    """Valida a tela do Estúdio, controles seguros sem IA, WCAG AA no header, seções e fotos."""

    def test_pagina_estudio_renderiza_3_subabas_preview_e_projeto_cf_travado(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-est", _dados_base("oficina-est", "Oficina Estúdio"), base_dir=root)
            registrar_deploy(
                "oficina-est",
                "https://oficina-est-prod.pages.dev",
                cloudflare_project_name="oficina-est-prod",
                base_dir=root,
            )
            client = TestClient(criar_app(base_dir=root))

            # Links diretos na Home e no Wizard
            r_home = client.get("/")
            self.assertEqual(r_home.status_code, 200)
            self.assertIn("/clientes/oficina-est/estudio", r_home.text)

            r_wiz = client.get("/clientes/oficina-est")
            self.assertEqual(r_wiz.status_code, 200)
            self.assertIn("/clientes/oficina-est/estudio", r_wiz.text)

            # Página do Estúdio com 2 colunas, 3 sub-abas e projeto travado
            resp = client.get("/clientes/oficina-est/estudio")
            self.assertEqual(resp.status_code, 200)
            for marcador in (
                'data-est-tab="visual"',
                'data-est-tab="textos"',
                'data-est-tab="fotos"',
                'id="est-cor-header-hex"',
                'name="est_tamanho_logo"',
                'id="est-sec-galeria"',
                'id="est-sec-qualificador"',
                'id="est-sec-mapa"',
                'id="est-sec-avaliacoes"',
                'id="est-preview-frame"',
                "Celular (390px)",
                "Computador (100%)",
                "Salvar e Atualizar Preview",
                "Publicar Alterações",
                'value="oficina-est-prod"',
                "/static/estudio.css",
                "/static/estudio.js",
            ):
                self.assertIn(marcador, resp.text)

    def test_salvar_e_gerar_sem_ia_aplica_header_wcag_tamanho_logo_secoes_e_textos(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("serralheria-est", _dados_base("serralheria-est", "Serralheria Base"), base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            # 1) Header escuro manual + Logo G + todas as 4 seções desligadas + texto customizado (0 chamadas IA)
            payload_off = {
                "cloudflare_project_name": "serralheria-est-fixo",
                "visual": {
                    "dna": "industrial",
                    "logo_modo": "wordmark",
                    "tamanho_logo": "G",
                    "cor_primaria": "#1E3A8A",
                    "cor_secundaria": "#F59E0B",
                    "cor_header_override": "#0B132B",
                    "secoes_visiveis": {
                        "galeria": False,
                        "qualificador_orcamento": False,
                        "mapa": False,
                        "avaliacoes": False,
                    },
                },
                "textos": {
                    "headline": "Portões Reforçados em Embu",
                    "subheadline": "Fabricação própria de portões, grades e estruturas sob medida com garantia real de oficina.",
                    "cta_label": "Pedir Orçamento Agora",
                    "servicos_titulo": "Serviços de Serralheria Local",
                    "cta_final_headline": "Fale Direto com o Serralheiro",
                    "cta_final_subtext": "Atendimento técnico rápido em Embu e região com medição exata no local.",
                },
                "contato": {
                    "nome_empresa": "Serralheria Estúdio Pro",
                    "modo_demonstracao": False,
                },
            }

            r1 = client.post("/api/clientes/serralheria-est/estudio/salvar-e-gerar", json=payload_off)
            self.assertEqual(r1.status_code, 200, r1.text)
            body1 = r1.json()
            self.assertTrue(body1["ok"])
            self.assertEqual(body1["cloudflare_project_name"], "serralheria-est-fixo")
            self.assertLess(body1["css_bytes"], MAX_CSS_BYTES)
            self.assertTrue(body1["preview_url"].startswith("/preview/serralheria-est/"))

            html1 = (root / "dist" / "serralheria-est" / "index.html").read_text(encoding="utf-8")
            self.assertIn("--header-bg: #0B132B;", html1)
            self.assertIn("--header-ink: #FFFFFF;", html1)
            self.assertGreaterEqual(razao_contraste("#0B132B", "#FFFFFF"), CONTRASTE_MINIMO_WCAG_AA)
            self.assertIn('data-logo-tamanho="G"', html1)
            self.assertIn("Portões Reforçados em Embu", html1)
            self.assertIn("Serralheria Estúdio Pro", html1)
            self.assertNotIn('id="galeria"', html1)
            self.assertNotIn('id="orcamento"', html1)
            self.assertNotIn("data-map-lazy", html1)

            facts_salvo, meta_salvo = carregar_cliente("serralheria-est", base_dir=root)
            self.assertEqual(facts_salvo.nome_empresa, "Serralheria Estúdio Pro")
            self.assertEqual(facts_salvo.cor_primaria, "#1E3A8A")
            self.assertEqual(facts_salvo.design_v3.tamanho_logo, "G")
            self.assertEqual(facts_salvo.design_v3.cor_header_override, "#0B132B")
            self.assertFalse(facts_salvo.design_v3.secoes_visiveis.mapa)
            self.assertEqual(meta_salvo.cloudflare_project_name, "serralheria-est-fixo")

            # 2) Header claro manual + Logo P + reativa seções -> contraste escuro WCAG AA automático
            payload_on = {
                "visual": {
                    "dna": "clean",
                    "logo_modo": "wordmark",
                    "tamanho_logo": "P",
                    "cor_header_override": "#F8FAFC",
                    "secoes_visiveis": {
                        "galeria": True,
                        "qualificador_orcamento": True,
                        "mapa": True,
                        "avaliacoes": True,
                    },
                },
            }
            r2 = client.post("/api/clientes/serralheria-est/estudio/salvar-e-gerar", json=payload_on)
            self.assertEqual(r2.status_code, 200, r2.text)
            html2 = (root / "dist" / "serralheria-est" / "index.html").read_text(encoding="utf-8")
            self.assertIn("--header-bg: #F8FAFC;", html2)
            self.assertIn("--header-ink: #0F172A;", html2)
            self.assertGreaterEqual(razao_contraste("#F8FAFC", "#0F172A"), CONTRASTE_MINIMO_WCAG_AA)
            self.assertIn('data-logo-tamanho="P"', html2)
            self.assertIn('id="orcamento"', html2)
            self.assertIn("data-map-lazy", html2)

    def test_reordenar_galeria_atomico_e_bloqueio_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-ord", _dados_base("oficina-ord", "Oficina Ordem"), base_dir=root)
            pasta = root / "inputs" / "oficina-ord"

            Image.new("RGB", (600, 400), (220, 40, 40)).save(pasta / "galeria_01.jpg")
            Image.new("RGB", (600, 400), (40, 220, 40)).save(pasta / "galeria_02.jpg")
            Image.new("RGB", (600, 400), (40, 40, 220)).save(pasta / "galeria_03.jpg")
            b1 = (pasta / "galeria_01.jpg").read_bytes()
            b2 = (pasta / "galeria_02.jpg").read_bytes()
            b3 = (pasta / "galeria_03.jpg").read_bytes()

            client = TestClient(criar_app(base_dir=root))

            # Travessia bloqueada
            r_bad = client.post(
                "/api/clientes/oficina-ord/midia/reordenar",
                json={"ordem": ["../dados.json"]},
            )
            self.assertEqual(r_bad.status_code, 400)

            # Reordena: 03 -> 01, 01 -> 02, 02 -> 03
            r_ok = client.post(
                "/api/clientes/oficina-ord/midia/reordenar",
                json={"ordem": ["galeria_03.jpg", "galeria_01.jpg", "galeria_02.jpg"]},
            )
            self.assertEqual(r_ok.status_code, 200)
            self.assertEqual((pasta / "galeria_01.jpg").read_bytes(), b3)
            self.assertEqual((pasta / "galeria_02.jpg").read_bytes(), b1)
            self.assertEqual((pasta / "galeria_03.jpg").read_bytes(), b2)

    def test_validacao_cores_e_projeto_cloudflare_invalidos(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-val", _dados_base("oficina-val", "Oficina Val"), base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            r_cor = client.post(
                "/api/clientes/oficina-val/estudio/salvar-e-gerar",
                json={"visual": {"cor_header_override": "azul-escuro"}},
            )
            self.assertEqual(r_cor.status_code, 422)

            r_cf = client.post(
                "/api/clientes/oficina-val/estudio/salvar-e-gerar",
                json={"cloudflare_project_name": "Projeto Inválido!"},
            )
            self.assertEqual(r_cf.status_code, 422)

    def test_arquivos_fase4_abaixo_de_500_linhas_e_sem_innerhtml(self) -> None:
        arquivos = (
            "core/schemas_v3.py",
            "core/builder_v3.py",
            "core/estudio_copy.py",
            "painel_web/app.py",
            "painel_web/routes_estudio.py",
            "painel_web/templates/estudio.html",
            "painel_web/static/estudio.css",
            "painel_web/static/estudio.js",
            "painel_web/static/estudio_midia.js",
            "tests/test_estudio_fase4.py",
        )
        for rel in arquivos:
            txt = (BASE_DIR / rel).read_text(encoding="utf-8")
            linhas = len(txt.splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")
            if rel.endswith(".js"):
                for proibido in ("innerHTML", "outerHTML", "document.write"):
                    self.assertNotIn(proibido, txt, f"{rel} contém '{proibido}'.")
            if rel.endswith(".py") and not rel.startswith("tests/"):
                self.assertNotIn("shell=True", txt, f"{rel} contém 'shell=True'.")


if __name__ == "__main__":
    unittest.main()

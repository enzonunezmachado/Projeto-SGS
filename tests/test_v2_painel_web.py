"""Testes automatizados da V2 — MT 3.1: Dashboard Web Local em FastAPI."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from core.intake_parser import IntakeDados, IntakeParserError, IntakeResult
from core.workspace import carregar_cliente, registrar_build, registrar_deploy, salvar_cliente
from painel_web.app import criar_app

BASE_DIR = Path(__file__).resolve().parent.parent


def _dados_exemplo(slug: str = "alpha-serralheria", nome: str = "Alpha Serralheria") -> dict:
    raw = json.loads(
        (BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8")
    )
    raw["slug"] = slug
    raw["nome_empresa"] = nome
    return raw


class TestV2PainelWeb(unittest.TestCase):
    def test_dashboard_lista_clientes_e_estado_vazio_em_workspace_temporario(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = criar_app(base_dir=root)
            client = TestClient(app)

            resp_vazio = client.get("/")
            self.assertEqual(resp_vazio.status_code, 200)
            self.assertIn("Nenhum cliente cadastrado", resp_vazio.text)

            salvar_cliente("oficina-rascunho", _dados_exemplo("oficina-rascunho", "Oficina Rascunho"), base_dir=root)
            salvar_cliente("oficina-alpha", _dados_exemplo("oficina-alpha", "Oficina Alpha"), base_dir=root)
            registrar_build("oficina-alpha", "industrial_forte", 27_950, base_dir=root)
            salvar_cliente("oficina-pub", _dados_exemplo("oficina-pub", "Oficina Publicada"), base_dir=root)
            registrar_build("oficina-pub", "editorial_claro", 26_100, base_dir=root)
            registrar_deploy("oficina-pub", "https://oficina-pub.pages.dev", base_dir=root)

            resp = client.get("/")
            self.assertEqual(resp.status_code, 200)
            self.assertIn("Oficina Alpha", resp.text)
            self.assertIn("oficina-alpha", resp.text)
            self.assertIn("DNA Industrial", resp.text)
            self.assertIn("27,3 KB", resp.text)
            self.assertIn("Gerado", resp.text)
            self.assertIn("/clientes/oficina-alpha/preview", resp.text)
            self.assertNotIn("/clientes/oficina-rascunho/preview", resp.text)
            self.assertIn("/clientes/oficina-pub/preview", resp.text)
            self.assertIn("https://oficina-pub.pages.dev", resp.text)
            self.assertIn("Abrir site", resp.text)

    def test_api_intake_com_mock_cria_rascunho_e_trata_falta_de_chave(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = TestClient(criar_app(base_dir=root))

            intake_mock = IntakeResult(
                dados=IntakeDados(
                    nome_empresa="Serralheria Nova Era",
                    nicho="serralheria",
                    whatsapp_e164="5511988887766",
                    telefone_exibicao="(11) 98888-7766",
                    cidade="Guarulhos",
                    uf="SP",
                    bairro="Centro",
                    endereco_completo="Rua XV de Novembro, 200 - Centro, Guarulhos - SP",
                    horario_funcionamento="Seg a Sex: 8h às 18h",
                    servicos_brutos=["Portão basculante", "Cobertura metálica"],
                ),
                campos_faltantes=["nota_google", "anos_experiencia"],
                observacoes=["Texto sem avaliações listadas."],
            )

            with patch("core.intake_parser.extrair_dados_brutos", return_value=intake_mock):
                resp = client.post(
                    "/api/clientes/intake",
                    json={
                        "texto_bruto": "Serralheria Nova Era - Guarulhos SP (11) 98888-7766",
                        "nicho": "serralheria",
                    },
                )

            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertTrue(body["ok"])
            self.assertEqual(body["slug"], "serralheria-nova-era")
            self.assertEqual(body["status"], "rascunho")
            self.assertEqual(body["campos_faltantes"], ["nota_google", "anos_experiencia"])
            self.assertEqual(body["observacoes"], ["Texto sem avaliações listadas."])

            facts, meta = carregar_cliente("serralheria-nova-era", base_dir=root)
            self.assertEqual(facts.nome_empresa, "Serralheria Nova Era")
            self.assertEqual(meta.status, "rascunho")

            # Sem GEMINI_API_KEY -> retorna erro amigável (400), nunca 500
            with patch(
                "core.intake_parser.extrair_dados_brutos",
                side_effect=IntakeParserError("GEMINI_API_KEY não configurada no .env."),
            ):
                resp_sem_chave = client.post(
                    "/api/clientes/intake",
                    json={"texto_bruto": "Teste sem chave", "nicho": "serralheria"},
                )
            self.assertEqual(resp_sem_chave.status_code, 400)
            self.assertIn("GEMINI_API_KEY", resp_sem_chave.json()["erro"])

    def test_pagina_cliente_200_404_e_bloqueio_path_traversal_400(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dados_beta = _dados_exemplo("beta-serralheria", "Beta Serralheria")
            dados_beta["cor_primaria"] = "#323359"
            dados_beta["cor_secundaria"] = "#D39B4B"
            salvar_cliente("beta-serralheria", dados_beta, base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            resp_ok = client.get("/clientes/beta-serralheria")
            self.assertEqual(resp_ok.status_code, 200)
            self.assertIn("Beta Serralheria", resp_ok.text)
            self.assertIn("painel-compositor-v3", resp_ok.text)
            self.assertNotIn("preset-grid", resp_ok.text)
            self.assertIn('name="cor_primaria" type="text" value="#323359"', resp_ok.text)
            self.assertIn('name="cor_secundaria" type="text" value="#D39B4B"', resp_ok.text)

            resp_404 = client.get("/clientes/cliente-que-nao-existe")
            self.assertEqual(resp_404.status_code, 404)

            for slug_ruim in ("SLUG_MAIUSCULO", "a..b", "slug_invalido"):
                resp_bad = client.get(f"/clientes/{slug_ruim}")
                self.assertEqual(resp_bad.status_code, 400)

            resp_trav_get = client.get("/clientes/..%2Fsegredo")
            self.assertIn(resp_trav_get.status_code, (400, 404))

    def test_post_salvar_cliente_atualiza_dados_meta_e_valida_campos(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dados = _dados_exemplo("oficina-beta", "Oficina Beta")
            salvar_cliente("oficina-beta", dados, base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            # Erro de validação campo a campo (WhatsApp inválido)
            resp_invalido = client.post(
                "/api/clientes/oficina-beta",
                json={"whatsapp_e164": "123", "nome_empresa": "Oficina Beta"},
            )
            self.assertEqual(resp_invalido.status_code, 422)
            body_err = resp_invalido.json()
            self.assertFalse(body_err["ok"])
            self.assertTrue(any(e["campo"] == "whatsapp_e164" for e in body_err["erros"]))

            # Atualização válida troca preset e cores preservando avaliacoes_reais
            resp_ok = client.post(
                "/api/clientes/oficina-beta",
                json={
                    "nome_empresa": "Oficina Beta Atualizada",
                    "preset": "tecnico_direto",
                    "cor_primaria": "#323359",
                    "cor_secundaria": "#D39B4B",
                    "servicos_brutos": "Portão basculante\nCobertura metálica",
                },
            )
            self.assertEqual(resp_ok.status_code, 200)
            self.assertTrue(resp_ok.json()["ok"])
            self.assertEqual(resp_ok.json()["preset"], "tecnico_direto")

            facts_lido, meta_lido = carregar_cliente("oficina-beta", base_dir=root)
            self.assertEqual(facts_lido.nome_empresa, "Oficina Beta Atualizada")
            self.assertEqual(facts_lido.preset, "tecnico_direto")
            self.assertEqual(facts_lido.cor_primaria, "#323359")
            self.assertEqual(facts_lido.cor_secundaria, "#D39B4B")
            self.assertEqual(facts_lido.servicos_brutos, ["Portão basculante", "Cobertura metálica"])
            self.assertEqual(len(facts_lido.avaliacoes_reais), 3)
            self.assertEqual(meta_lido.preset, "tecnico_direto")

            # Salvar outro campo sem enviar ou mexer nas cores preserva cor_primaria/cor_secundaria
            resp_parcial = client.post(
                "/api/clientes/oficina-beta",
                json={"nome_empresa": "Oficina Beta Final"},
            )
            self.assertEqual(resp_parcial.status_code, 200)
            facts_pos, _ = carregar_cliente("oficina-beta", base_dir=root)
            self.assertEqual(facts_pos.cor_primaria, "#323359")
            self.assertEqual(facts_pos.cor_secundaria, "#D39B4B")

            # Bloqueio de path traversal / slug inválido na API de salvamento e intake
            resp_trav = client.post("/api/clientes/a..b", json={"nome_empresa": "X"})
            self.assertEqual(resp_trav.status_code, 400)
            resp_intake_trav = client.post(
                "/api/clientes/intake",
                json={"texto_bruto": "Teste", "nicho": "serralheria", "slug": "../segredo"},
            )
            self.assertEqual(resp_intake_trav.status_code, 400)

    def test_cabecalho_estilizado_sem_galeria_teste_e_rota_guia(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = TestClient(criar_app(base_dir=root))

            resp_home = client.get("/")
            self.assertEqual(resp_home.status_code, 200)
            self.assertIn("brand-emblem", resp_home.text)
            self.assertIn("brand-wordmark", resp_home.text)
            self.assertIn('href="/guia"', resp_home.text)
            self.assertNotIn('href="/galeria-teste"', resp_home.text)

            resp_guia = client.get("/guia")
            self.assertEqual(resp_guia.status_code, 200)
            self.assertIn("Como criar um preview para o cliente", resp_guia.text)
            self.assertIn("Cardápio de 30 Previews", resp_guia.text)
            self.assertIn("Publicar no Cloudflare Pages", resp_guia.text)

            resp_fav = client.get("/static/sgs-favicon.svg")
            self.assertEqual(resp_fav.status_code, 200)
            self.assertIn("<svg", resp_fav.text)

    def test_arquivos_mt31_abaixo_de_500_linhas(self) -> None:
        for rel in (
            "ABRIR_PAINEL.bat",
            "painel_web/__init__.py",
            "painel_web/app.py",
            "painel_web/routes_clientes.py",
            "painel_web/static/painel.css",
            "painel_web/static/painel_mobile.css",
            "painel_web/static/guia.css",
            "painel_web/templates/base.html",
            "painel_web/templates/index.html",
            "painel_web/templates/novo.html",
            "painel_web/templates/cliente.html",
            "painel_web/templates/guia.html",
            "tests/test_v2_painel_web.py",
        ):
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


if __name__ == "__main__":
    unittest.main()

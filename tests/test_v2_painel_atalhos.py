"""Testes automatizados da V2 — MT 3.4: Atalhos de Velocidade no Painel Web."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from core.workspace import carregar_cliente
from painel_web.app import criar_app

BASE_DIR = Path(__file__).resolve().parent.parent


def _payload_json_valido(**extras) -> dict:
    base = {
        "nicho": "serralheria",
        "nome_empresa": "Serralheria Rápida",
        "whatsapp_e164": "(11) 98888-7777",
        "telefone_exibicao": "(11) 98888-7777",
        "cidade": "São Paulo",
        "uf": "sp",
        "bairro": "Mooca",
        "endereco_completo": "Rua da Mooca, 500 - Mooca, São Paulo - SP",
        "horario_funcionamento": "Seg a Sex: 8h às 18h",
        "servicos_brutos": ["Portão automático", "Grade de proteção"],
        "observacoes_dono": "N/A",
        "nota_google": "Não informado",
        "anos_experiencia": "",
    }
    base.update(extras)
    return base


class TestV2PainelAtalhos(unittest.TestCase):
    def test_importar_json_valido_cria_rascunho_e_sanitiza_lixo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = TestClient(criar_app(base_dir=root))

            resp = client.post(
                "/api/clientes/importar-json",
                json={
                    "nicho": "serralheria",
                    "json_bruto": json.dumps(_payload_json_valido(), ensure_ascii=False),
                },
            )
            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertTrue(body["ok"])
            self.assertEqual(body["slug"], "serralheria-rapida")
            self.assertEqual(body["status"], "rascunho")
            self.assertEqual(body["redirect_url"], "/clientes/serralheria-rapida")

            facts, meta = carregar_cliente("serralheria-rapida", base_dir=root)
            self.assertEqual(facts.whatsapp_e164, "5511988887777")
            self.assertEqual(facts.uf, "SP")
            self.assertIsNone(facts.observacoes_dono)
            self.assertIsNone(facts.nota_google)
            self.assertIsNone(facts.anos_experiencia)
            self.assertEqual(meta.status, "rascunho")

    def test_importar_json_com_cerca_markdown_funciona(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = TestClient(criar_app(base_dir=root))

            bloco_md = "Aqui está o resultado:\n```json\n" + json.dumps(
                _payload_json_valido(nome_empresa="Vidraçaria Central"),
                ensure_ascii=False,
            ) + "\n```"

            resp = client.post(
                "/api/clientes/importar-json",
                json={"nicho": "vidracaria", "json_bruto": bloco_md},
            )
            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertEqual(body["slug"], "vidracaria-central")
            self.assertTrue((root / "inputs" / "vidracaria-central" / "dados.json").is_file())
            self.assertTrue((root / "inputs" / "vidracaria-central" / "meta.json").is_file())

    def test_importar_json_malformado_e_faltante_retornam_erro_amigavel(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = TestClient(criar_app(base_dir=root))

            resp_quebrado = client.post(
                "/api/clientes/importar-json",
                json={"nicho": "serralheria", "json_bruto": "{nome_empresa: 'sem aspas'}"},
            )
            self.assertEqual(resp_quebrado.status_code, 400)
            self.assertFalse(resp_quebrado.json()["ok"])
            self.assertIn("json inválido", resp_quebrado.json()["erro"].lower())

            resp_faltando = client.post(
                "/api/clientes/importar-json",
                json={"nicho": "serralheria", "json_bruto": json.dumps({"nome_empresa": "Só Nome"})},
            )
            self.assertEqual(resp_faltando.status_code, 422)
            self.assertFalse(resp_faltando.json()["ok"])
            self.assertTrue(len(resp_faltando.json()["erros"]) >= 1)

    def test_importar_json_bloqueia_slug_invalido_e_path_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = TestClient(criar_app(base_dir=root))
            bruto = json.dumps(_payload_json_valido(), ensure_ascii=False)

            for slug_ruim in ("../segredo", "Slug_Invalido", "../../etc/passwd"):
                resp = client.post(
                    "/api/clientes/importar-json",
                    json={"nicho": "serralheria", "slug": slug_ruim, "json_bruto": bruto},
                )
                self.assertEqual(resp.status_code, 400)

            bruto_slug_ruim = json.dumps(_payload_json_valido(slug="../fora"), ensure_ascii=False)
            resp_json_slug = client.post(
                "/api/clientes/importar-json",
                json={"nicho": "serralheria", "json_bruto": bruto_slug_ruim},
            )
            self.assertEqual(resp_json_slug.status_code, 400)

    def test_paginas_novo_e_cliente_exibem_atalhos_e_arquivos_abaixo_de_500_linhas(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = TestClient(criar_app(base_dir=root))

            resp_novo = client.get("/novo")
            self.assertEqual(resp_novo.status_code, 200)
            self.assertIn("Copiar prompt + modelo JSON", resp_novo.text)
            self.assertIn("Criar rascunho pelo JSON", resp_novo.text)

            resp_imp = client.post(
                "/api/clientes/importar-json",
                json={"nicho": "serralheria", "json_bruto": json.dumps(_payload_json_valido(), ensure_ascii=False)},
            )
            self.assertEqual(resp_imp.status_code, 200)
            resp_cli = client.get(resp_imp.json()["redirect_url"])
            self.assertEqual(resp_cli.status_code, 200)
            self.assertIn("Ao apertar Ctrl+V, enviar para:", resp_cli.text)
            self.assertIn("Arraste, clique ou aperte Ctrl+V", resp_cli.text)

        for rel in (
            "painel_web/app.py",
            "painel_web/routes_clientes.py",
            "painel_web/routes_atalhos.py",
            "painel_web/templates/novo.html",
            "painel_web/templates/cliente.html",
            "painel_web/static/novo_json.js",
            "painel_web/static/midia.js",
            "painel_web/static/painel.css",
            "tests/test_v2_painel_atalhos.py",
        ):
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


if __name__ == "__main__":
    unittest.main()

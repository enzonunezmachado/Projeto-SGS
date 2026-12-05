"""Testes automatizados da V2 — MT 3.2: Gestão de Mídia e Build pelo Painel Web."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from core.builder import BuilderError
from core.workspace import carregar_cliente, salvar_cliente
from painel_web.app import criar_app

BASE_DIR = Path(__file__).resolve().parent.parent


def _dados_exemplo(slug: str = "alpha-serralheria", nome: str = "Alpha Serralheria") -> dict:
    raw = json.loads(
        (BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8")
    )
    raw["slug"] = slug
    raw["nome_empresa"] = nome
    return raw


class TestV2PainelMidia(unittest.TestCase):
    def test_upload_logo_valido_substituicao_e_extensao_invalida(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-logo", _dados_exemplo("oficina-logo", "Oficina Logo"), base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            resp_bad = client.post(
                "/api/clientes/oficina-logo/midia/logo",
                files={"arquivo": ("malware.exe", b"MZ123", "application/octet-stream")},
            )
            self.assertEqual(resp_bad.status_code, 400)

            resp_png = client.post(
                "/api/clientes/oficina-logo/midia/logo",
                files={"arquivo": ("minha-logo.png", b"\x89PNG\r\n\x1a\nfakepng", "image/png")},
            )
            self.assertEqual(resp_png.status_code, 200)
            body_png = resp_png.json()
            self.assertEqual(body_png["logo"]["nome"], "logo.png")
            self.assertTrue((root / "inputs" / "oficina-logo" / "logo.png").is_file())

            # Substituir por outra extensão apaga a anterior
            resp_jpg = client.post(
                "/api/clientes/oficina-logo/midia/logo",
                files={"arquivo": ("nova.jpg", b"\xff\xd8\xff\xe0fakejpg", "image/jpeg")},
            )
            self.assertEqual(resp_jpg.status_code, 200)
            self.assertEqual(resp_jpg.json()["logo"]["nome"], "logo.jpg")
            self.assertFalse((root / "inputs" / "oficina-logo" / "logo.png").exists())
            self.assertTrue((root / "inputs" / "oficina-logo" / "logo.jpg").is_file())

    def test_upload_listagem_miniatura_exclusao_e_bloqueio_path_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-fotos", _dados_exemplo("oficina-fotos", "Oficina Fotos"), base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            payload_1 = b"\xff\xd8\xff\xe0foto1"
            payload_2 = b"\x89PNG\r\n\x1a\nfoto2"
            resp_up = client.post(
                "/api/clientes/oficina-fotos/midia/fotos",
                files=[
                    ("arquivos", ("obra_a.jpg", payload_1, "image/jpeg")),
                    ("arquivos", ("obra_b.png", payload_2, "image/png")),
                ],
            )
            self.assertEqual(resp_up.status_code, 200)
            dados_up = resp_up.json()
            self.assertEqual(dados_up["total"], 2)
            self.assertEqual(dados_up["limite"], 12)
            self.assertEqual([f["nome"] for f in dados_up["fotos"]], ["galeria_01.jpg", "galeria_02.png"])

            # Listagem GET
            resp_lista = client.get("/api/clientes/oficina-fotos/midia")
            self.assertEqual(resp_lista.status_code, 200)
            self.assertEqual(resp_lista.json()["total"], 2)

            # Servir miniatura
            resp_img = client.get("/api/clientes/oficina-fotos/midia/galeria_01.jpg")
            self.assertEqual(resp_img.status_code, 200)
            self.assertEqual(resp_img.content, payload_1)

            # Path traversal e arquivos não permitidos
            for alvo_ruim in ("dados.json", "..%2Fdados.json", "..dados.json", "shell.txt"):
                resp_get_bad = client.get(f"/api/clientes/oficina-fotos/midia/{alvo_ruim}")
                self.assertIn(resp_get_bad.status_code, (400, 404))
                resp_del_bad = client.delete(f"/api/clientes/oficina-fotos/midia/{alvo_ruim}")
                self.assertIn(resp_del_bad.status_code, (400, 404))
            self.assertTrue((root / "inputs" / "oficina-fotos" / "dados.json").is_file())

            # Excluir foto existente
            resp_del = client.delete("/api/clientes/oficina-fotos/midia/galeria_01.jpg")
            self.assertEqual(resp_del.status_code, 200)
            self.assertEqual([f["nome"] for f in resp_del.json()["fotos"]], ["galeria_02.png"])

            facts, _ = carregar_cliente("oficina-fotos", base_dir=root)
            self.assertEqual(facts.fotos_arquivos, ["fotos/galeria_02.png"])

    def test_limite_de_12_fotos_no_upload(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-lote", _dados_exemplo("oficina-lote", "Oficina Lote"), base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            lote_12 = [("arquivos", (f"f{i}.webp", b"RIFFxxxxWEBP", "image/webp")) for i in range(1, 13)]
            resp_12 = client.post("/api/clientes/oficina-lote/midia/fotos", files=lote_12)
            self.assertEqual(resp_12.status_code, 200)
            self.assertEqual(resp_12.json()["total"], 12)

            resp_13 = client.post(
                "/api/clientes/oficina-lote/midia/fotos",
                files=[("arquivos", ("extra.jpg", b"\xff\xd8\xffextra", "image/jpeg"))],
            )
            self.assertEqual(resp_13.status_code, 400)
            self.assertIn("12", resp_13.json()["detail"])

    def test_endpoint_gerar_site_com_mock_e_erro_sem_api_key(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-build", _dados_exemplo("oficina-build", "Oficina Build"), base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            fake_res = SimpleNamespace(
                slug="oficina-build",
                preset_nome="industrial_forte",
                header_style="escuro",
                css_bytes=27_450,
                ctas_count=3,
                cache_hit=True,
            )
            with patch("painel_web.routes_midia.construir_site", return_value=fake_res) as mock_build:
                resp_ok = client.post(
                    "/api/clientes/oficina-build/gerar",
                    json={"usar_ia": False, "preset": "industrial_forte"},
                )

            self.assertEqual(resp_ok.status_code, 200)
            body = resp_ok.json()
            self.assertTrue(body["ok"])
            self.assertEqual(body["status"], "gerado")
            self.assertEqual(body["preset"], "industrial_forte")
            self.assertEqual(body["css_bytes"], 27_450)
            self.assertTrue(mock_build.called)
            self.assertTrue(mock_build.call_args.kwargs["sem_ia"])

            _, meta = carregar_cliente("oficina-build", base_dir=root)
            self.assertEqual(meta.status, "gerado")
            self.assertEqual(meta.ultimo_build_css_bytes, 27_450)

            with patch(
                "painel_web.routes_midia.construir_site",
                side_effect=BuilderError("GEMINI_API_KEY não configurada no .env."),
            ):
                resp_sem_chave = client.post(
                    "/api/clientes/oficina-build/gerar",
                    json={"usar_ia": True},
                )
            self.assertEqual(resp_sem_chave.status_code, 400)
            self.assertIn("GEMINI_API_KEY", resp_sem_chave.json()["erro"])

    def test_arquivos_mt32_abaixo_de_500_linhas(self) -> None:
        for rel in (
            "painel_web/app.py",
            "painel_web/routes_midia.py",
            "painel_web/static/midia.js",
            "painel_web/static/painel.css",
            "painel_web/templates/cliente.html",
            "tests/test_v2_painel_midia.py",
        ):
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


if __name__ == "__main__":
    unittest.main()

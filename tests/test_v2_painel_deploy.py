"""Testes automatizados da V2 — MT 3.3: Preview 390px/1440px, Exportação ZIP e Deploy."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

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


def _criar_dist_exemplo(root: Path, slug: str) -> Path:
    dist_dir = root / "dist" / slug
    (dist_dir / "assets").mkdir(parents=True, exist_ok=True)
    (dist_dir / "index.html").write_text("<!doctype html><html><body><h1>Site OK</h1></body></html>", encoding="utf-8")
    (dist_dir / "styles.css").write_text("body{margin:0;}", encoding="utf-8")
    (dist_dir / "assets" / "obra_01.webp").write_bytes(b"RIFFxxxxWEBP")
    return dist_dir


class TestV2PainelDeploy(unittest.TestCase):
    def test_preview_serve_index_assets_retorna_404_sem_dist_e_bloqueia_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-prev", _dados_exemplo("oficina-prev", "Oficina Preview"), base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            # Sem dist ainda -> tela avisa (200) e rota de arquivos retorna 404
            resp_tela_sem_dist = client.get("/clientes/oficina-prev/preview")
            self.assertEqual(resp_tela_sem_dist.status_code, 200)
            self.assertIn("ainda não foi gerado", resp_tela_sem_dist.text)
            self.assertEqual(client.get("/preview/oficina-prev/").status_code, 404)

            _criar_dist_exemplo(root, "oficina-prev")

            resp_tela = client.get("/clientes/oficina-prev/preview")
            self.assertEqual(resp_tela.status_code, 200)
            self.assertIn("Celular (390px)", resp_tela.text)
            self.assertIn("Desktop (1440px)", resp_tela.text)
            self.assertIn("/preview/oficina-prev/", resp_tela.text)

            resp_idx = client.get("/preview/oficina-prev/")
            self.assertEqual(resp_idx.status_code, 200)
            self.assertIn("Site OK", resp_idx.text)
            self.assertEqual(client.get("/preview/oficina-prev").status_code, 200)
            self.assertEqual(client.get("/preview/oficina-prev/styles.css").text, "body{margin:0;}")
            self.assertEqual(client.get("/preview/oficina-prev/assets/obra_01.webp").content, b"RIFFxxxxWEBP")

            # Path traversal e slug inválido bloqueados
            self.assertEqual(client.get("/preview/SLUG_RUIM/").status_code, 400)
            for alvo_ruim in ("..%2F..%2Finputs%2Foficina-prev%2Fdados.json", "..%5Cdados.json"):
                resp_bad = client.get(f"/preview/oficina-prev/{alvo_ruim}")
                self.assertIn(resp_bad.status_code, (400, 404))
                self.assertNotIn("Oficina Preview", resp_bad.text)

    def test_exportar_zip_retorna_zip_valido_e_404_sem_build(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-zip", _dados_exemplo("oficina-zip", "Oficina ZIP"), base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            resp_404 = client.get("/api/clientes/oficina-zip/exportar-zip")
            self.assertEqual(resp_404.status_code, 404)

            _criar_dist_exemplo(root, "oficina-zip")
            resp_zip = client.get("/api/clientes/oficina-zip/exportar-zip")
            self.assertEqual(resp_zip.status_code, 200)
            self.assertEqual(resp_zip.headers["content-type"], "application/zip")
            self.assertIn("oficina-zip-site.zip", resp_zip.headers.get("content-disposition", ""))

            with zipfile.ZipFile(io.BytesIO(resp_zip.content), mode="r") as zf:
                nomes = set(zf.namelist())
                self.assertIn("index.html", nomes)
                self.assertIn("styles.css", nomes)
                self.assertIn("assets/obra_01.webp", nomes)

    def test_deploy_cloudflare_sucesso_atualiza_meta_e_trata_erros(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-dep", _dados_exemplo("oficina-dep", "Oficina Deploy"), base_dir=root)
            _criar_dist_exemplo(root, "oficina-dep")
            client = TestClient(criar_app(base_dir=root))

            # Sem wrangler nem npx no PATH
            with patch("painel_web.routes_deploy.shutil.which", return_value=None):
                resp_sem_cli = client.post("/api/clientes/oficina-dep/deploy", json={"project_name": "oficina-dep"})
            self.assertEqual(resp_sem_cli.status_code, 400)
            self.assertIn("wrangler", resp_sem_cli.json()["erro"].lower())

            # Falha de autenticação no wrangler
            with (
                patch("painel_web.routes_deploy.shutil.which", return_value="/usr/bin/wrangler"),
                patch(
                    "painel_web.routes_deploy.subprocess.run",
                    return_value=SimpleNamespace(returncode=1, stdout="", stderr="Error: Not logged in"),
                ),
            ):
                resp_auth = client.post("/api/clientes/oficina-dep/deploy", json={"project_name": "oficina-dep"})
            self.assertEqual(resp_auth.status_code, 400)
            self.assertIn("autenticação", resp_auth.json()["erro"].lower())

            # Sucesso extrai URL .pages.dev e persiste status="publicado" em meta.json
            with (
                patch("painel_web.routes_deploy.shutil.which", return_value="/usr/bin/wrangler"),
                patch(
                    "painel_web.routes_deploy.subprocess.run",
                    return_value=SimpleNamespace(
                        returncode=0,
                        stdout="Deployment complete! Take a peek over at https://meu-projeto-gl.pages.dev\n",
                        stderr="",
                    ),
                ) as mock_run,
            ):
                resp_ok = client.post(
                    "/api/clientes/oficina-dep/deploy",
                    json={"project_name": "meu-projeto-gl"},
                )

            self.assertEqual(resp_ok.status_code, 200)
            body = resp_ok.json()
            self.assertTrue(body["ok"])
            self.assertEqual(body["status"], "publicado")
            self.assertEqual(body["deploy_url"], "https://meu-projeto-gl.pages.dev")
            self.assertFalse(mock_run.call_args.kwargs["shell"])
            self.assertEqual(mock_run.call_args.args[0][-2:], ["--project-name", "meu-projeto-gl"])

            _, meta = carregar_cliente("oficina-dep", base_dir=root)
            self.assertEqual(meta.status, "publicado")
            self.assertEqual(meta.deploy_url, "https://meu-projeto-gl.pages.dev")

    def test_arquivos_mt33_abaixo_de_500_linhas(self) -> None:
        for rel in (
            "core/workspace.py",
            "painel_web/app.py",
            "painel_web/routes_deploy.py",
            "painel_web/templates/cliente.html",
            "painel_web/templates/preview.html",
            "painel_web/static/preview.css",
            "painel_web/static/preview.js",
            "tests/test_v2_painel_deploy.py",
        ):
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


if __name__ == "__main__":
    unittest.main()

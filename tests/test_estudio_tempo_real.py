"""Testes do Estúdio em tempo real (prévia em rascunho não-destrutiva + fontes v3)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

try:
    import fastapi  # noqa: F401
    import jinja2  # noqa: F401
    import pydantic  # noqa: F401

    TEM_STACK_WEB = True
except ModuleNotFoundError:
    TEM_STACK_WEB = False


class TestEstudioTempoRealPuro(unittest.TestCase):
    """Validações puras de contratos, CSS de fontes e guardrails de 500 linhas."""

    def test_tokens_v3_define_default_font_family_e_aplica_font_body_no_body(self) -> None:
        css = (BASE_DIR / "blocos" / "v3" / "tokens_v3.css").read_text(encoding="utf-8")
        self.assertIn("--default-font-family: var(--font-body);", css)
        self.assertIn("font-family: var(--font-body);", css)
        self.assertIn("h4,", css)

    def test_template_e_scripts_estudio_tempo_real_e_limites(self) -> None:
        estudio_html = (BASE_DIR / "painel_web" / "templates" / "estudio.html").read_text(encoding="utf-8")
        for marcador in (
            'id="est-draft-bar"',
            'id="est-draft-status"',
            'data-est-modo-preview="rascunho"',
            'data-est-modo-preview="oficial"',
            'id="btn-est-descartar"',
            'id="est-fontes-mapa"',
            "/static/estudio_live.js",
            "Salvar e Substituir Site",
            "Salvar e Atualizar Preview",
            'id="est-cnpj"',
            'id="est-anos-exp"',
        ):
            self.assertIn(marcador, estudio_html)

        arquivos = (
            "blocos/v3/tokens_v3.css",
            "core/dna.py",
            "core/fontes_v3.py",
            "core/estudio_copy.py",
            "painel_web/app.py",
            "painel_web/routes_estudio.py",
            "painel_web/routes_estudio_rascunho.py",
            "painel_web/templates/estudio.html",
            "painel_web/static/estudio.css",
            "painel_web/static/estudio.js",
            "painel_web/static/estudio_live.js",
        )
        for rel in arquivos:
            txt = (BASE_DIR / rel).read_text(encoding="utf-8")
            linhas = len(txt.splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")
            if rel.endswith(".js"):
                for proibido in ("innerHTML", "outerHTML", "document.write"):
                    self.assertNotIn(proibido, txt, f"{rel} contém '{proibido}'.")
            if rel.endswith(".py"):
                self.assertNotIn("shell=True", txt, f"{rel} contém 'shell=True'.")


@unittest.skipUnless(TEM_STACK_WEB, "FastAPI/Pydantic/Jinja2 não instalados neste container.")
class TestEstudioTempoRealIntegracao(unittest.TestCase):
    """Valida prévia em rascunho não-destrutiva, descarte, fontes v3 e substituição explícita."""

    def _dados_base(self, slug: str, nome: str) -> dict:
        raw = json.loads(
            (BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8")
        )
        raw["slug"] = slug
        raw["nome_empresa"] = nome
        return raw

    def test_exportar_mapa_fontes_v3_js_cobre_todos_os_presets_e_dnas(self) -> None:
        from core.dna import DNAS_V3
        from core.fontes_v3 import FONTES_V3, exportar_mapa_fontes_v3_js

        mapa = exportar_mapa_fontes_v3_js()
        self.assertEqual(set(mapa["presets"].keys()), set(FONTES_V3.keys()))
        self.assertEqual(set(mapa["dnas"].keys()), set(DNAS_V3.keys()))
        for item in mapa["presets"].values():
            self.assertTrue(item["display"])
            self.assertTrue(item["body"])
            self.assertTrue(item["google_fonts_url"].startswith("https://fonts.googleapis.com/"))

    def test_previa_rascunho_nao_sobrescreve_site_oficial_e_descarte_limpa(self) -> None:
        from fastapi.testclient import TestClient

        from core.workspace import carregar_cliente, salvar_cliente
        from painel_web.app import criar_app

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("ale-rascunho", self._dados_base("ale-rascunho", "Alê Serralheria"), base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            # Simula um site oficial já customizado (ex.: ajustes manuais via IA)
            dist_oficial = root / "dist" / "ale-rascunho"
            dist_oficial.mkdir(parents=True, exist_ok=True)
            html_oficial_sentinela = "<!doctype html><html><body><h1>SITE OFICIAL CUSTOMIZADO IA</h1></body></html>"
            (dist_oficial / "index.html").write_text(html_oficial_sentinela, encoding="utf-8")

            dados_antes = (root / "inputs" / "ale-rascunho" / "dados.json").read_text(encoding="utf-8")

            # 1) Testa fonte "impacto_urbano" e nova headline em modo RASCUNHO (sem salvar)
            resp_draft = client.post(
                "/api/clientes/ale-rascunho/estudio/previa-rascunho",
                json={
                    "visual": {"dna": "industrial", "fonte_preset": "impacto_urbano"},
                    "textos": {"headline": "Teste de Fonte em Tempo Real"},
                },
            )
            self.assertEqual(resp_draft.status_code, 200, resp_draft.text)
            body_draft = resp_draft.json()
            self.assertTrue(body_draft["ok"])
            self.assertTrue(body_draft["rascunho"])
            self.assertTrue(body_draft["preview_url"].startswith("/preview-rascunho/ale-rascunho/"))

            # Site oficial e dados.json permanecem 100% intactos!
            self.assertEqual((dist_oficial / "index.html").read_text(encoding="utf-8"), html_oficial_sentinela)
            self.assertEqual((root / "inputs" / "ale-rascunho" / "dados.json").read_text(encoding="utf-8"), dados_antes)
            self.assertFalse((root / "cache" / "ale-rascunho_copy.json").exists())

            # Prévia de rascunho serve a nova fonte e headline
            resp_html = client.get("/preview-rascunho/ale-rascunho/")
            self.assertEqual(resp_html.status_code, 200)
            self.assertIn('data-fonte="impacto_urbano"', resp_html.text)
            self.assertIn("Oswald", resp_html.text)
            self.assertIn("--default-font-family:", resp_html.text)
            self.assertIn("Teste de Fonte em Tempo Real", resp_html.text)

            # Path traversal bloqueado na rota de rascunho
            resp_bad = client.get("/preview-rascunho/ale-rascunho/..%2F..%2Finputs%2Fale-rascunho%2Fdados.json")
            self.assertIn(resp_bad.status_code, (400, 404))

            # 2) Descartar remove o rascunho e mantém o site oficial intacto
            resp_del = client.delete("/api/clientes/ale-rascunho/estudio/previa-rascunho")
            self.assertEqual(resp_del.status_code, 200)
            self.assertTrue(resp_del.json()["removido"])
            self.assertEqual(client.get("/preview-rascunho/ale-rascunho/").status_code, 404)
            self.assertEqual((dist_oficial / "index.html").read_text(encoding="utf-8"), html_oficial_sentinela)

            # 3) Salvar e Substituir Site aplica oficialmente e atualiza dist + dados.json
            resp_save = client.post(
                "/api/clientes/ale-rascunho/estudio/salvar-e-gerar",
                json={
                    "visual": {"dna": "editorial", "fonte_preset": "elegante_luxo"},
                    "contato": {"cnpj": "01.198.961/0001-15", "anos_experiencia": "34"},
                },
            )
            self.assertEqual(resp_save.status_code, 200, resp_save.text)
            html_final = (dist_oficial / "index.html").read_text(encoding="utf-8")
            self.assertIn('data-fonte="elegante_luxo"', html_final)
            self.assertIn("Cormorant Garamond", html_final)
            self.assertIn("01.198.961/0001-15", html_final)
            facts_final, _ = carregar_cliente("ale-rascunho", base_dir=root)
            self.assertEqual(facts_final.design_v3.fonte_preset, "elegante_luxo")
            self.assertEqual(facts_final.cnpj, "01.198.961/0001-15")
            self.assertEqual(facts_final.anos_experiencia, 34)


if __name__ == "__main__":
    unittest.main()

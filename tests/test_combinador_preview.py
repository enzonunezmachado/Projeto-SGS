"""Testes do Combinador Visual Real (`gerar_catalogo.py` -> `preview_combinador.html`)."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from core.combinador_preview_html import montar_html_combinador

BASE_DIR = Path(__file__).resolve().parent.parent


class TestCombinadorPreviewPuro(unittest.TestCase):
    """Testes unitários puros (stdlib) da casca HTML/JS do combinador e guardrails."""

    def test_montar_html_combinador_embute_css_triagem_localstorage_e_zero_innerhtml(self) -> None:
        payload = {
            "categorias": [
                {
                    "chave": "header",
                    "titulo": "Headers",
                    "itens": [{"id": "header_classico", "nome": "Clássico", "template": "v3/headers/header_classico.html"}],
                },
                {
                    "chave": "hero",
                    "titulo": "Heroes",
                    "itens": [{"id": "hero_dividido", "nome": "Dividido", "template": "v3/heroes/hero_dividido.html"}],
                },
                {
                    "chave": "servicos",
                    "titulo": "Seções de Serviços",
                    "itens": [{"id": "servicos_grade", "nome": "Grade", "template": "v3/servicos/servicos_grade.html"}],
                },
                {
                    "chave": "footer",
                    "titulo": "Footers",
                    "itens": [{"id": "rodape_mapa_dividido", "nome": "Mapa", "template": "v3/rodapes/rodape_mapa_dividido.html"}],
                },
            ],
            "perfis": [
                {
                    "id": "serralheria_industrial",
                    "rotulo": "Serralheria · Industrial",
                    "nicho": "serralheria",
                    "dna_id": "industrial",
                    "google_fonts_url": "https://fonts.googleapis.com/css2?family=Barlow:wght@400;600&display=swap",
                    "css_vars": "--brand:#C2410C;--surface:#141619;",
                    "blocos": {
                        "header": {"header_classico": "<header>H</header>"},
                        "hero": {"hero_dividido": "<section>Hero</section>"},
                        "servicos": {"servicos_grade": "<section>Srv</section>"},
                        "footer": {"rodape_mapa_dividido": "<footer>F</footer>"},
                    },
                }
            ],
        }
        html_out = montar_html_combinador(
            compiled_css=".v3-container{max-width:74rem} .v3-btn-primary{background:var(--brand)}",
            catalogo_payload=payload,
        )
        self.assertIn("sgs_combinador_triagem_v1", html_out)
        self.assertIn("localStorage", html_out)
        self.assertIn("Celular (390px)", html_out)
        self.assertIn("Desktop (100%)", html_out)
        self.assertIn("Copiar Relatório", html_out)
        self.assertIn("Aprovar", html_out)
        self.assertIn("Ajustar", html_out)
        self.assertIn("Lixo", html_out)
        self.assertIn(".v3-container{max-width:74rem}", html_out)
        self.assertNotIn("innerHTML", html_out)
        self.assertNotIn("outerHTML", html_out)
        self.assertNotIn("document.write", html_out)

    def test_limite_500_linhas_arquivos_combinador(self) -> None:
        for rel in (
            "gerar_catalogo.py",
            "core/combinador_preview_dados.py",
            "core/combinador_preview_html.py",
            "tests/test_combinador_preview.py",
        ):
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


class TestCombinadorPreviewCompleto(unittest.TestCase):
    """Renderiza todos os 15 blocos x 4 nichos reais usando o pipeline real do Motor v3."""

    @classmethod
    def setUpClass(cls) -> None:
        try:
            import gerar_catalogo
            from core.builder_utils import localizar_tailwind_cli
        except ImportError as exc:
            raise unittest.SkipTest(f"Dependências do Motor v3 indisponíveis neste ambiente: {exc}")

        cls.gerar_catalogo = gerar_catalogo
        cls.localizar_tailwind_cli = staticmethod(localizar_tailwind_cli)

    def test_gerar_preview_combinador_renderiza_15_blocos_e_4_nichos_com_css_real(self) -> None:
        def _css_fallback(_tokens: Path, out_css: Path, **_kwargs) -> int:
            out_css.write_text(".v3-container{width:100%}.v3-btn-primary{color:var(--brand-ink)}", encoding="utf-8")
            return out_css.stat().st_size

        # Usa Tailwind CLI real quando disponível (Windows / CI); fallback só se ausente
        usar_real = True
        try:
            self.localizar_tailwind_cli(BASE_DIR)
        except Exception:
            usar_real = False

        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp) / "preview_combinador.html"
            gerado = self.gerar_catalogo.gerar_preview_combinador(
                base_dir=BASE_DIR,
                output_path=destino,
                css_compiler=None if usar_real else _css_fallback,
            )
            self.assertTrue(gerado.is_file())
            conteudo = gerado.read_text(encoding="utf-8")

            m_css = re.search(
                r'<script id="sgs-compiled-css" type="application/json">(.*?)</script>',
                conteudo,
                re.S,
            )
            m_data = re.search(
                r'<script id="sgs-catalog-data" type="application/json">(.*?)</script>',
                conteudo,
                re.S,
            )
            self.assertIsNotNone(m_css)
            self.assertIsNotNone(m_data)

            css_embutido = json.loads(m_css.group(1).replace("<\\/", "</"))
            dados = json.loads(m_data.group(1).replace("<\\/", "</"))

            self.assertIn(".v3-container", css_embutido)
            self.assertIn(".v3-btn-primary", css_embutido)
            if usar_real:
                self.assertGreater(len(css_embutido), 15_000)

            self.assertEqual(len(dados["perfis"]), 4)
            contagem = {c["chave"]: len(c["itens"]) for c in dados["categorias"]}
            self.assertEqual(contagem, {"header": 3, "hero": 5, "servicos": 5, "footer": 2})

            for perfil in dados["perfis"]:
                self.assertIn("--brand:", perfil["css_vars"])
                self.assertIn("--surface:", perfil["css_vars"])
                self.assertIn("fonts.googleapis.com", perfil["google_fonts_url"])
                for chave, esperado in contagem.items():
                    self.assertEqual(len(perfil["blocos"][chave]), esperado)
                    for bloco_id, html_bloco in perfil["blocos"][chave].items():
                        self.assertGreater(len(html_bloco.strip()), 80, f"{perfil['id']}/{bloco_id} vazio")


if __name__ == "__main__":
    unittest.main()

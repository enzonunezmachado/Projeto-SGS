"""Testes de captura de prints (viewport e página inteira) no Preview e no Estúdio."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import urlopen

from core.preview_screenshot import (
    PreviewPrintError,
    capturar_print_preview,
    montar_nome_arquivo_print,
    resolver_spec_print,
)

BASE_DIR = Path(__file__).resolve().parent.parent

try:
    import fastapi  # noqa: F401
    import jinja2  # noqa: F401
    import pydantic  # noqa: F401

    TEM_STACK_WEB = True
except ModuleNotFoundError:
    TEM_STACK_WEB = False


class _FakePage:
    def __init__(self, registro: dict) -> None:
        self._reg = registro

    def goto(self, url: str, **kwargs: object) -> None:
        self._reg["url"] = url
        with urlopen(url, timeout=3) as resp:
            self._reg["html_servido"] = resp.read().decode("utf-8")

    def wait_for_load_state(self, state: str, **kwargs: object) -> None:
        self._reg["load_state"] = state

    def evaluate(self, script: str, arg: object = None) -> None:
        self._reg["scroll_eval"] = arg

    def wait_for_timeout(self, ms: int) -> None:
        self._reg["wait_ms"] = ms

    def screenshot(self, **kwargs: object) -> bytes:
        self._reg["screenshot_kwargs"] = dict(kwargs)
        return b"\x89PNG\r\n\x1a\nfakepng"


class _FakeContext:
    def __init__(self, registro: dict) -> None:
        self._reg = registro

    def new_page(self) -> _FakePage:
        return _FakePage(self._reg)

    def close(self) -> None:
        self._reg["context_closed"] = True


class _FakeBrowser:
    def __init__(self, registro: dict) -> None:
        self._reg = registro

    def new_context(self, **kwargs: object) -> _FakeContext:
        self._reg["context_kwargs"] = dict(kwargs)
        return _FakeContext(self._reg)

    def close(self) -> None:
        self._reg["browser_closed"] = True


class _FakeChromium:
    def __init__(self, registro: dict) -> None:
        self._reg = registro

    def launch(self, **kwargs: object) -> _FakeBrowser:
        self._reg["launch_kwargs"] = dict(kwargs)
        return _FakeBrowser(self._reg)


class _FakePlaywrightCM:
    def __init__(self, registro: dict) -> None:
        self.chromium = _FakeChromium(registro)

    def __enter__(self) -> _FakePlaywrightCM:
        return self

    def __exit__(self, *args: object) -> None:
        return None


class TestPreviewPrintPuro(unittest.TestCase):
    """Testes puros (stdlib) da engine de screenshot e contratos dos templates/JS."""

    def test_resolver_spec_print_mobile_e_desktop(self) -> None:
        s_mob = resolver_spec_print("mobile", "viewport", scroll_y=420)
        self.assertEqual((s_mob.largura, s_mob.altura, s_mob.device_scale_factor), (390, 844, 2))
        self.assertTrue(s_mob.is_mobile)
        self.assertFalse(s_mob.full_page)
        self.assertEqual(s_mob.scroll_y, 420)

        s_mob_full = resolver_spec_print("mobile", "full", scroll_y=999)
        self.assertTrue(s_mob_full.full_page)
        self.assertEqual(s_mob_full.scroll_y, 0)

        s_pc = resolver_spec_print("desktop", "full")
        self.assertEqual((s_pc.largura, s_pc.altura, s_pc.device_scale_factor), (1440, 900, 1))
        self.assertFalse(s_pc.is_mobile)
        self.assertTrue(s_pc.full_page)

        with self.assertRaises(PreviewPrintError):
            resolver_spec_print("tablet", "viewport")
        with self.assertRaises(PreviewPrintError):
            resolver_spec_print("mobile", "invalido")

    def test_montar_nome_arquivo_print(self) -> None:
        self.assertEqual(
            montar_nome_arquivo_print("serralheria-ale", "mobile", "viewport"),
            "serralheria-ale-celular-tela.png",
        )
        self.assertEqual(
            montar_nome_arquivo_print("serralheria-ale", "mobile", "full"),
            "serralheria-ale-celular-pagina-inteira.png",
        )
        self.assertEqual(
            montar_nome_arquivo_print("serralheria-ale", "desktop", "full", rascunho=True),
            "serralheria-ale-pc-pagina-inteira-rascunho.png",
        )

    def test_capturar_print_preview_sobe_servidor_efemero_e_passa_parametros(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dist_dir = Path(tmp) / "site"
            dist_dir.mkdir()
            (dist_dir / "index.html").write_text("<html><body><h1>Site Alê</h1></body></html>", encoding="utf-8")

            reg: dict = {}
            png = capturar_print_preview(
                dist_dir,
                viewport="mobile",
                modo="full",
                playwright_factory=lambda: _FakePlaywrightCM(reg),
            )
            self.assertTrue(png.startswith(b"\x89PNG"))
            self.assertIn("Site Alê", reg["html_servido"])
            self.assertEqual(reg["context_kwargs"]["viewport"], {"width": 390, "height": 844})
            self.assertEqual(reg["context_kwargs"]["device_scale_factor"], 2)
            self.assertTrue(reg["screenshot_kwargs"]["full_page"])
            self.assertTrue(reg["context_closed"])
            self.assertTrue(reg["browser_closed"])

    def test_contratos_botoes_print_e_limite_500_linhas(self) -> None:
        for rel in ("painel_web/templates/preview.html", "painel_web/templates/estudio.html"):
            txt = (BASE_DIR / rel).read_text(encoding="utf-8")
            self.assertIn('data-print-modo="viewport"', txt)
            self.assertIn('data-print-modo="full"', txt)
            self.assertIn("/static/preview_print.js", txt)

        for rel in (
            "core/preview_screenshot.py",
            "painel_web/routes_print.py",
            "painel_web/app.py",
            "painel_web/static/preview_print.js",
            "painel_web/static/preview.js",
            "painel_web/static/preview.css",
            "painel_web/static/estudio.js",
            "painel_web/static/estudio.css",
            "painel_web/templates/preview.html",
            "painel_web/templates/estudio.html",
        ):
            txt = (BASE_DIR / rel).read_text(encoding="utf-8")
            linhas = len(txt.splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")
            if rel.endswith(".js"):
                for proibido in ("innerHTML", "outerHTML", "document.write"):
                    self.assertNotIn(proibido, txt, f"{rel} contém '{proibido}'.")
            if rel.endswith(".py"):
                self.assertNotIn("shell=True", txt, f"{rel} contém 'shell=True'.")


@unittest.skipUnless(TEM_STACK_WEB, "FastAPI/Pydantic/Jinja2 não instalados neste container.")
class TestPreviewPrintIntegracao(unittest.TestCase):
    """Valida a rota POST /api/clientes/{slug}/preview/print com FastAPI TestClient."""

    def test_rota_print_retorna_png_oficial_e_rascunho_e_valida_erros(self) -> None:
        from fastapi.testclient import TestClient

        from core.workspace import salvar_cliente
        from painel_web.app import criar_app

        raw = json.loads(
            (BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8")
        )
        raw["slug"] = "oficina-print"
        raw["nome_empresa"] = "Oficina Print"

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-print", raw, base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            # Sem dist ainda -> 404
            r_404 = client.post(
                "/api/clientes/oficina-print/preview/print",
                json={"viewport": "mobile", "modo": "viewport"},
            )
            self.assertEqual(r_404.status_code, 404)

            dist_dir = root / "dist" / "oficina-print"
            dist_dir.mkdir(parents=True, exist_ok=True)
            (dist_dir / "index.html").write_text("<html><body><h1>Oficial</h1></body></html>", encoding="utf-8")

            # Modo inválido -> 422
            r_422 = client.post(
                "/api/clientes/oficina-print/preview/print",
                json={"viewport": "mobile", "modo": "panoramico"},
            )
            self.assertEqual(r_422.status_code, 422)

            # Sucesso oficial (celular página inteira)
            with patch("painel_web.routes_print.capturar_print_preview", return_value=b"\x89PNG\r\n\x1a\nok") as m_cap:
                r_ok = client.post(
                    "/api/clientes/oficina-print/preview/print",
                    json={"viewport": "mobile", "modo": "full", "origem": "oficial"},
                )
            self.assertEqual(r_ok.status_code, 200)
            self.assertEqual(r_ok.headers["content-type"], "image/png")
            self.assertEqual(r_ok.headers["x-sgs-print-filename"], "oficina-print-celular-pagina-inteira.png")
            self.assertEqual(m_cap.call_args.kwargs["viewport"], "mobile")
            self.assertEqual(m_cap.call_args.kwargs["modo"], "full")

            # Sucesso rascunho quando pasta de rascunho existe
            rasc_dir = root / "dist" / "_rascunho_estudio" / "oficina-print"
            rasc_dir.mkdir(parents=True, exist_ok=True)
            (rasc_dir / "index.html").write_text("<html><body><h1>Rascunho</h1></body></html>", encoding="utf-8")
            with patch("painel_web.routes_print.capturar_print_preview", return_value=b"\x89PNG\r\n\x1a\nok") as m_rasc:
                r_rasc = client.post(
                    "/api/clientes/oficina-print/preview/print",
                    json={"viewport": "desktop", "modo": "viewport", "origem": "rascunho", "scroll_y": 300},
                )
            self.assertEqual(r_rasc.status_code, 200)
            self.assertEqual(r_rasc.headers["x-sgs-print-filename"], "oficina-print-pc-tela-rascunho.png")
            self.assertEqual(m_rasc.call_args.args[0], rasc_dir)
            self.assertEqual(m_rasc.call_args.kwargs["scroll_y"], 300)


if __name__ == "__main__":
    unittest.main()

"""Testes unitários da importação direta de avaliações reais do Google Maps."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from core.maps_media_utils import (
    MapsCollectionResult,
    MapsPhotoInfo,
    MapsPlaceDetails,
    MapsReviewInfo,
)
from core.maps_photos import SELECTORS
from core.maps_reviews import coletar_avaliacoes_google_maps, mesclar_avaliacoes_google
from core.schemas import GoogleReview
from core.workspace import carregar_cliente, salvar_cliente
from painel_web.app import criar_app

BASE_DIR = Path(__file__).resolve().parent.parent
MAX_CSS_BYTES = 30_720


def _dados_base(slug: str = "oficina-rev-maps", nome: str = "Serralheria Reviews Maps") -> dict:
    raw = json.loads(
        (BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8")
    )
    raw["slug"] = slug
    raw["nome_empresa"] = nome
    raw["link_maps"] = "https://www.google.com/maps/place/Serralheria+Reviews"
    raw["avaliacoes_reais"] = []
    return raw


class _FakeLocator:
    def __init__(self, items: list[dict[str, Any]]) -> None:
        self._items = items

    @property
    def first(self) -> "_FakeLocator":
        return _FakeLocator(self._items[:1])

    def count(self) -> int:
        return len(self._items)

    def nth(self, idx: int) -> "_FakeLocator":
        return _FakeLocator([self._items[idx]])

    def is_visible(self, timeout: int = 0) -> bool:
        return bool(self._items and self._items[0].get("visible", True))

    def click(self, timeout: int = 0) -> None:
        return None

    def inner_text(self, timeout: int = 0) -> str:
        return str(self._items[0].get("text", "")) if self._items else ""

    def get_attribute(self, name: str, timeout: int = 0) -> str:
        if not self._items:
            return ""
        return str(self._items[0].get("attrs", {}).get(name, ""))

    def evaluate(self, _script: str) -> None:
        return None

    def locator(self, selector: str) -> "_FakeLocator":
        if not self._items:
            return _FakeLocator([])
        return _FakeLocator(self._items[0].get("children", {}).get(selector, []))


class _FakePage:
    def __init__(self, final_url: str, selectors_map: dict[str, list[dict[str, Any]]]) -> None:
        self.url = final_url
        self._map = selectors_map

    def set_default_timeout(self, _ms: int) -> None:
        return None

    def goto(self, _url: str, **_kwargs: Any) -> None:
        return None

    def wait_for_timeout(self, _ms: int) -> None:
        return None

    def locator(self, selector: str) -> _FakeLocator:
        return _FakeLocator(self._map.get(selector, []))


class _FakePlaywrightCtx:
    def __init__(self, page: Any) -> None:
        self._page = page
        self.closed = False

    def __enter__(self) -> "_FakePlaywrightCtx":
        return self

    def __exit__(self, *_args: Any) -> None:
        return None

    @property
    def chromium(self) -> "_FakePlaywrightCtx":
        return self

    def launch(self, **_kwargs: Any) -> "_FakePlaywrightCtx":
        return self

    def new_context(self, **_kwargs: Any) -> "_FakePlaywrightCtx":
        return self

    def new_page(self) -> Any:
        return self._page

    def close(self) -> None:
        self.closed = True


def _card_review(autor: str, texto: str, estrelas: str = "5 estrelas", data_rel: str = "há 1 mês") -> dict[str, Any]:
    return {
        "children": {
            SELECTORS["review_author"][0]: [{"text": autor}],
            SELECTORS["review_text"][0]: [{"text": texto}],
            SELECTORS["review_date"][0]: [{"text": data_rel}],
            SELECTORS["review_stars"][0]: [{"attrs": {"aria-label": estrelas}}],
        }
    }


class TestAvaliacoesGoogleMaps(unittest.TestCase):
    """Valida coleta direta, salvamento automático, API 1-clique e exibição no site."""

    def test_coletor_dedicado_filtra_4_5_estrelas_deduplica_e_bloqueia_url_invalida(self) -> None:
        res_bad = coletar_avaliacoes_google_maps("http://127.0.0.1:8000/interno")
        self.assertFalse(res_bad.ok)
        self.assertTrue(res_bad.erro)

        fake_page = _FakePage(
            final_url="https://www.google.com/maps/place/Serralheria+Boa",
            selectors_map={
                SELECTORS["place_name"][0]: [{"text": "Serralheria Boa"}],
                SELECTORS["rating"][0]: [{"text": "4,9"}],
                SELECTORS["reviews_count"][0]: [{"attrs": {"aria-label": "52 avaliações"}}],
                SELECTORS["reviews_tab"][0]: [{"visible": True}],
                SELECTORS["review_card"][0]: [
                    _card_review("Ana Paula", "Serviço excelente, portão instalado no prazo certinho.", "5 estrelas"),
                    _card_review("Ana Paula", "Serviço excelente, portão instalado no prazo certinho.", "5 estrelas"),
                    _card_review("Cliente Ruim", "Demorou muito para responder no WhatsApp.", "2 estrelas"),
                    _card_review("Carlos Lima", "Acabamento limpo e ótimo atendimento na visita técnica.", "4 estrelas"),
                ],
            },
        )
        fake_pw = _FakePlaywrightCtx(fake_page)
        res = coletar_avaliacoes_google_maps(
            "https://maps.app.goo.gl/TesteReviews123",
            playwright_factory=lambda: fake_pw,
        )
        self.assertTrue(res.ok)
        self.assertTrue(fake_pw.closed)
        self.assertEqual(res.dados_negocio.nota_google, 4.9)
        self.assertEqual(res.dados_negocio.total_avaliacoes, 52)
        self.assertEqual(len(res.dados_negocio.avaliacoes), 2)
        self.assertEqual([r.autor for r in res.dados_negocio.avaliacoes], ["Ana Paula", "Carlos Lima"])

        # Mesclagem não duplica avaliações já salvas
        existentes = [GoogleReview(autor="Ana Paula", nota=5, texto="Serviço excelente, portão instalado no prazo certinho.")]
        mescladas, qtd_novas = mesclar_avaliacoes_google(existentes, res.dados_negocio.avaliacoes)
        self.assertEqual(qtd_novas, 1)
        self.assertEqual(len(mescladas), 2)

    def test_api_coletar_avaliacoes_maps_wizard_estudio_e_build_com_link_google(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-rev", _dados_base("oficina-rev", "Oficina Reviews"), base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            # Botões presentes no Wizard e no Estúdio
            self.assertIn('id="btn-av-buscar-maps"', client.get("/clientes/oficina-rev").text)
            self.assertIn('id="est-btn-av-maps"', client.get("/clientes/oficina-rev/estudio").text)

            # URL inválida rejeitada com 422
            r_inval = client.post(
                "/api/clientes/oficina-rev/avaliacoes/coletar-maps",
                json={"link_maps": "https://site-qualquer.example.com/x"},
            )
            self.assertEqual(r_inval.status_code, 422)

            fake_res = MapsCollectionResult(
                ok=True,
                url_original="https://maps.app.goo.gl/RevTeste1",
                url_final="https://www.google.com/maps/place/Oficina+Reviews",
                dados_negocio=MapsPlaceDetails(
                    nota_google=4.8,
                    total_avaliacoes=47,
                    avaliacoes=[
                        MapsReviewInfo(
                            autor="Roberto Ferreira",
                            nota=5,
                            texto="Instalaram meu portão automático em um dia, acabamento impecável.",
                            data_relativa="há 2 semanas",
                        ),
                        MapsReviewInfo(
                            autor="Juliana Costa",
                            nota=5,
                            texto="Atendimento super transparente desde a medição até a entrega.",
                            data_relativa="há 1 mês",
                        ),
                    ],
                ),
            )
            with patch("painel_web.routes_avaliacoes.coletar_avaliacoes_google_maps", return_value=fake_res):
                r_ok = client.post(
                    "/api/clientes/oficina-rev/avaliacoes/coletar-maps",
                    json={"link_maps": "https://maps.app.goo.gl/RevTeste1"},
                )
            self.assertEqual(r_ok.status_code, 200, r_ok.text)
            body = r_ok.json()
            self.assertTrue(body["ok"])
            self.assertEqual(body["importadas"], 2)
            self.assertEqual(len(body["avaliacoes"]), 2)

            facts_salvo, _ = carregar_cliente("oficina-rev", base_dir=root)
            self.assertEqual(len(facts_salvo.avaliacoes_reais), 2)
            self.assertEqual(facts_salvo.nota_google, 4.8)
            self.assertEqual(facts_salvo.total_avaliacoes, 47)

            # Gera o site no Estúdio sem IA e confirma avaliações + link direto do Google Maps no HTML
            r_build = client.post(
                "/api/clientes/oficina-rev/estudio/salvar-e-gerar",
                json={"visual": {"dna": "clean", "secoes_visiveis": {"avaliacoes": True}}},
            )
            self.assertEqual(r_build.status_code, 200, r_build.text)
            self.assertLess(r_build.json()["css_bytes"], MAX_CSS_BYTES)
            html = (root / "dist" / "oficina-rev" / "index.html").read_text(encoding="utf-8")
            self.assertIn("Roberto Ferreira", html)
            self.assertIn("Juliana Costa", html)
            self.assertIn("https://maps.app.goo.gl/RevTeste1", html)
            self.assertIn("Google Maps", html)

    def test_coleta_fotos_maps_tambem_salva_avaliacoes_automaticamente(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-auto", _dados_base("oficina-auto", "Oficina Auto"), base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            buf = io.BytesIO()
            Image.new("RGB", (1200, 800), (30, 80, 120)).save(buf, format="JPEG")
            jpg_bytes = buf.getvalue()

            def _fake_coletar_tudo(url: str, destino_dir: Path, **_kwargs):
                destino_dir.mkdir(parents=True, exist_ok=True)
                (destino_dir / "maps_01.jpg").write_bytes(jpg_bytes)
                return MapsCollectionResult(
                    ok=True,
                    url_original=url,
                    url_final=url,
                    fotos=[
                        MapsPhotoInfo(
                            filename="maps_01.jpg",
                            rel_path="raw_photos/maps_01.jpg",
                            width=1200,
                            height=800,
                            orientation="horizontal",
                            adequada_hero=True,
                            sugerida_hero=True,
                        )
                    ],
                    hero_sugerido="maps_01.jpg",
                    dados_negocio=MapsPlaceDetails(
                        nota_google=5.0,
                        total_avaliacoes=19,
                        avaliacoes=[
                            MapsReviewInfo(
                                autor="Marcelo Dias",
                                nota=5,
                                texto="Trabalho nota dez, estrutura reforçada e instalação bem limpa.",
                                data_relativa="há 3 semanas",
                            )
                        ],
                    ),
                )

            with patch("painel_web.routes_wizard.coletar_midia_e_dados_maps", side_effect=_fake_coletar_tudo):
                r_col = client.post(
                    "/api/clientes/oficina-auto/maps-fotos/coletar",
                    json={"link_maps": "https://maps.app.goo.gl/AutoRev99"},
                )
            self.assertEqual(r_col.status_code, 200, r_col.text)
            self.assertEqual(r_col.json()["avaliacoes_coletadas"], 1)
            facts_salvo, _ = carregar_cliente("oficina-auto", base_dir=root)
            self.assertEqual(len(facts_salvo.avaliacoes_reais), 1)
            self.assertEqual(facts_salvo.avaliacoes_reais[0].autor, "Marcelo Dias")

    def test_guardrails_500_linhas_e_seguranca(self) -> None:
        arquivos = (
            "core/maps_reviews.py",
            "core/maps_photos.py",
            "painel_web/routes_wizard.py",
            "painel_web/routes_avaliacoes.py",
            "painel_web/templates/_cliente_avaliacoes.html",
            "painel_web/templates/estudio.html",
            "painel_web/static/avaliacoes_editor.js",
            "painel_web/static/estudio_midia.js",
            "painel_web/static/wizard_cliente.js",
            "tests/test_avaliacoes_maps.py",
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

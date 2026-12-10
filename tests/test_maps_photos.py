"""Testes unitários isolados da Fase 1: Coletor Google Maps HD e otimização WebP."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from typing import Any

from PIL import Image

from core.maps_photos import (
    SELECTORS,
    analisar_foto_local,
    classificar_orientacao,
    coletar_midia_e_dados_maps,
    deduplicar_e_normalizar_urls,
    eh_url_foto_maps_valida,
    finalizar_fotos_selecionadas,
    marcar_melhor_hero,
    normalizar_url_foto_hd,
    validar_url_maps,
)

BASE_DIR = Path(__file__).resolve().parent.parent


class _FakeLocator:
    """Stub leve de Locator do Playwright para testar o fluxo sem abrir Chromium."""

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
        if self._items and callable(self._items[0].get("on_click")):
            self._items[0]["on_click"]()

    def inner_text(self, timeout: int = 0) -> str:
        return str(self._items[0].get("text", "")) if self._items else ""

    def get_attribute(self, name: str, timeout: int = 0) -> str:
        if not self._items:
            return ""
        attrs = self._items[0].get("attrs", {})
        return str(attrs.get(name, ""))

    def evaluate(self, _script: str) -> None:
        return None

    def locator(self, selector: str) -> "_FakeLocator":
        if not self._items:
            return _FakeLocator([])
        nested = self._items[0].get("children", {})
        return _FakeLocator(nested.get(selector, []))


class _FakePage:
    def __init__(self, *, final_url: str, selectors_map: dict[str, list[dict[str, Any]]]) -> None:
        self.url = final_url
        self._map = selectors_map
        self.visited_urls: list[str] = []

    def set_default_timeout(self, _ms: int) -> None:
        return None

    def goto(self, url: str, **_kwargs: Any) -> None:
        self.visited_urls.append(url)

    def wait_for_timeout(self, _ms: int) -> None:
        return None

    def locator(self, selector: str) -> _FakeLocator:
        return _FakeLocator(self._map.get(selector, []))


class _FakePlaywrightCtx:
    def __init__(self, page: Any = None, *, error_on_launch: Exception | None = None) -> None:
        self._page = page
        self._error = error_on_launch
        self.closed = False

    def __enter__(self) -> "_FakePlaywrightCtx":
        return self

    def __exit__(self, *_args: Any) -> None:
        return None

    @property
    def chromium(self) -> "_FakePlaywrightCtx":
        return self

    def launch(self, **_kwargs: Any) -> "_FakePlaywrightCtx":
        if self._error is not None:
            raise self._error
        return self

    def new_context(self, **_kwargs: Any) -> "_FakePlaywrightCtx":
        return self

    def new_page(self) -> Any:
        return self._page

    def close(self) -> None:
        self.closed = True


class TestMapsPhotosFase1(unittest.TestCase):
    """Cobre validação de URL, normalização HD, orientação, coleta mockada e conversão WebP."""

    def test_validar_url_maps_aceita_links_validos_e_bloqueia_ssrf(self) -> None:
        for valida in (
            "https://maps.app.goo.gl/abcXYZ123",
            "https://goo.gl/maps/teste123",
            "https://www.google.com/maps/place/Serralheria+Exemplo",
            "https://www.google.com.br/maps/place/Oficina",
            "https://g.page/oficina-exemplo",
        ):
            self.assertEqual(validar_url_maps(valida), valida)

        for invalida in (
            "",
            "http://127.0.0.1:8000/maps",
            "file:///C:/Windows/win.ini",
            "https://evil.example.com/maps/place/foo",
            "https://www.google.com/mail/u/0/",
            "https://maps.app.goo.gl/com espaco",
        ):
            with self.assertRaises(ValueError, msg=f"Deveria rejeitar: {invalida}"):
                validar_url_maps(invalida)

    def test_normalizacao_hd_e_deduplicacao_urls_maps(self) -> None:
        brutas = [
            'background-image: url("https://lh5.googleusercontent.com/p/AF1QipFotoUm123456=w203-h152-k-no")',
            "https://lh5.googleusercontent.com/p/AF1QipFotoUm123456=w800-h600-k-no",  # duplicada
            "https://lh3.googleusercontent.com/a-/ALV-UjAvatarUsuario123=s40-c-rp",  # avatar
            "https://lh5.googleusercontent.com/p/AF1QipIconePequeno123=w48-h48-k-no",  # ícone
            "https://cdn.outrosite.com/foto.jpg",  # domínio externo
            "https://geo0.ggpht.com/cbk/AF1QipFotoDois654321=s120-p-k-no",
            "https://lh5.googleusercontent.com/p/AF1QipFotoTres987654",
        ]
        self.assertFalse(eh_url_foto_maps_valida(brutas[2]))
        self.assertFalse(eh_url_foto_maps_valida(brutas[3]))
        self.assertFalse(eh_url_foto_maps_valida(brutas[4]))

        limpas = deduplicar_e_normalizar_urls(brutas, limite=20, largura=1600)
        self.assertEqual(
            limpas,
            [
                "https://lh5.googleusercontent.com/p/AF1QipFotoUm123456=w1600",
                "https://geo0.ggpht.com/cbk/AF1QipFotoDois654321=w1600",
                "https://lh5.googleusercontent.com/p/AF1QipFotoTres987654=w1600",
            ],
        )
        self.assertEqual(
            normalizar_url_foto_hd("http://lh5.googleusercontent.com/p/AF1QipTeste999=s0", largura=1600),
            "https://lh5.googleusercontent.com/p/AF1QipTeste999=w1600",
        )

    def test_classificacao_orientacao_e_melhor_hero(self) -> None:
        self.assertEqual(classificar_orientacao(1600, 900), "horizontal")
        self.assertEqual(classificar_orientacao(720, 1280), "vertical")
        self.assertEqual(classificar_orientacao(800, 820), "quadrada")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p_vert = root / "maps_01.jpg"
            p_horiz_media = root / "maps_02.jpg"
            p_horiz_hd = root / "maps_03.jpg"
            p_tiny = root / "maps_04.jpg"

            Image.new("RGB", (720, 1280), (40, 50, 60)).save(p_vert)
            Image.new("RGB", (1100, 700), (60, 70, 80)).save(p_horiz_media)
            Image.new("RGB", (1600, 1000), (80, 90, 100)).save(p_horiz_hd)
            Image.new("RGB", (120, 90), (20, 20, 20)).save(p_tiny)

            self.assertIsNone(analisar_foto_local(p_tiny))
            infos = [
                analisar_foto_local(p_vert),
                analisar_foto_local(p_horiz_media),
                analisar_foto_local(p_horiz_hd),
            ]
            validas = [i for i in infos if i is not None]
            marcadas, hero = marcar_melhor_hero(validas)

            self.assertEqual(hero, "maps_03.jpg")
            por_nome = {f.filename: f for f in marcadas}
            self.assertEqual(por_nome["maps_01.jpg"].orientation, "vertical")
            self.assertFalse(por_nome["maps_01.jpg"].adequada_hero)
            self.assertFalse(por_nome["maps_01.jpg"].sugerida_hero)
            self.assertTrue(por_nome["maps_03.jpg"].adequada_hero)
            self.assertTrue(por_nome["maps_03.jpg"].sugerida_hero)

    def test_coletor_completo_mockado_fotos_e_dados_negocio(self) -> None:
        u1 = "https://lh5.googleusercontent.com/p/AF1QipCapaLarga0001=w300-h200-k-no"
        u1_dup = "https://lh5.googleusercontent.com/p/AF1QipCapaLarga0001=w800-h533-k-no"
        u2 = "https://lh5.googleusercontent.com/p/AF1QipCelularVert0002=w200-h350-k-no"
        u3 = "https://geo0.ggpht.com/cbk/AF1QipQuadrada0003=s200-k-no"

        review_card = {
            "children": {
                SELECTORS["review_author"][0]: [{"text": "Marcos Silva"}],
                SELECTORS["review_text"][0]: [
                    {"text": "Portão basculante entregue no prazo com solda muito limpa e bem alinhada."}
                ],
                SELECTORS["review_date"][0]: [{"text": "há 3 semanas"}],
                SELECTORS["review_stars"][0]: [{"attrs": {"aria-label": "5 estrelas"}}],
            }
        }
        fake_page = _FakePage(
            final_url="https://www.google.com/maps/place/Serralheria+Boa+Esperanca/@-23.8,-46.8,17z",
            selectors_map={
                SELECTORS["place_name"][0]: [{"text": "Serralheria Boa Esperança"}],
                SELECTORS["address"][0]: [{"text": "Av. Independência, 450 - Embu-Guaçu - SP"}],
                SELECTORS["phone"][0]: [{"text": "(11) 99888-7766"}],
                SELECTORS["hours"][0]: [{"text": "Seg a Sex 08h às 18h"}],
                SELECTORS["rating"][0]: [{"text": "4,9"}],
                SELECTORS["reviews_count"][0]: [{"attrs": {"aria-label": "64 avaliações"}}],
                SELECTORS["reviews_tab"][0]: [{"visible": True}],
                SELECTORS["review_card"][0]: [review_card],
                SELECTORS["photos_tab"][0]: [{"visible": True}],
                SELECTORS["photo_elements"][2]: [
                    {"attrs": {"src": u1}},
                    {"attrs": {"src": u1_dup}},
                    {"attrs": {"src": u2}},
                ],
                SELECTORS["photo_elements"][3]: [
                    {"attrs": {"style": f'background-image: url("{u3}")'}},
                ],
            },
        )
        fake_pw = _FakePlaywrightCtx(fake_page)

        dimensoes = {
            "AF1QipCapaLarga0001": (1600, 1000),
            "AF1QipCelularVert0002": (720, 1280),
            "AF1QipQuadrada0003": (900, 900),
        }
        urls_baixadas: list[str] = []

        def _fake_downloader(img_url: str, destino: Path) -> bool:
            urls_baixadas.append(img_url)
            tam = next((wh for k, wh in dimensoes.items() if k in img_url), (800, 600))
            destino.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", tam, (32, 64, 96)).save(destino, quality=85)
            return True

        with tempfile.TemporaryDirectory() as tmp:
            raw_dir = Path(tmp) / "inputs" / "serralheria-boa-esperanca" / "raw_maps"
            res = coletar_midia_e_dados_maps(
                "https://maps.app.goo.gl/ExemploCurto123",
                raw_dir,
                playwright_factory=lambda: fake_pw,
                downloader=_fake_downloader,
            )

            self.assertTrue(res.ok)
            self.assertTrue(fake_pw.closed)
            self.assertEqual(len(res.fotos), 3)
            self.assertTrue(all(u.endswith("=w1600") for u in urls_baixadas))
            self.assertEqual(res.hero_sugerido, "maps_01.jpg")
            self.assertEqual(res.fotos[0].orientation, "horizontal")
            self.assertEqual(res.fotos[1].orientation, "vertical")
            self.assertEqual(res.fotos[2].orientation, "quadrada")
            self.assertEqual(res.dados_negocio.nome, "Serralheria Boa Esperança")
            self.assertEqual(res.dados_negocio.nota_google, 4.9)
            self.assertEqual(res.dados_negocio.total_avaliacoes, 64)
            self.assertEqual(len(res.dados_negocio.avaliacoes), 1)
            self.assertEqual(res.dados_negocio.avaliacoes[0].autor, "Marcos Silva")

    def test_coletor_nao_bloqueante_em_timeout_ou_url_invalida(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw_dir = Path(tmp) / "raw_maps"
            res_url = coletar_midia_e_dados_maps("http://127.0.0.1/interno", raw_dir)
            self.assertFalse(res_url.ok)
            self.assertTrue(res_url.erro)

            res_err = coletar_midia_e_dados_maps(
                "https://maps.app.goo.gl/FalhaSimulada",
                raw_dir,
                playwright_factory=lambda: _FakePlaywrightCtx(error_on_launch=TimeoutError("30s")),
            )
            self.assertFalse(res_err.ok)
            self.assertIn("TimeoutError", res_err.erro or "")

    def test_finalizar_fotos_selecionadas_webp_e_protecao_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw_dir = root / "raw_maps"
            dest_dir = root / "inputs" / "oficina-teste"
            raw_dir.mkdir(parents=True)
            dest_dir.mkdir(parents=True)
            (dest_dir / "hero.jpg").write_bytes(b"antigo")

            Image.new("RGB", (2200, 1400), (20, 40, 80)).save(raw_dir / "maps_01.jpg")
            Image.new("RGB", (1800, 1200), (60, 80, 40)).save(raw_dir / "maps_02.jpg")
            Image.new("RGB", (900, 1200), (90, 40, 40)).save(raw_dir / "maps_03.jpg")

            res = finalizar_fotos_selecionadas(
                raw_dir,
                dest_dir,
                hero_filename="maps_01.jpg",
                gallery_filenames=["maps_01.jpg", "maps_02.jpg", "maps_03.jpg", "../segredo.jpg"],
            )

            self.assertEqual(res.hero_arquivo, "hero.webp")
            self.assertEqual(res.galeria_arquivos, ["galeria_01.webp", "galeria_02.webp"])
            self.assertIn("../segredo.jpg", res.descartadas)
            self.assertFalse((dest_dir / "hero.jpg").exists())

            with Image.open(dest_dir / "hero.webp") as hero_img:
                self.assertEqual(hero_img.format, "WEBP")
                self.assertLessEqual(hero_img.width, 1600)

            with Image.open(dest_dir / "galeria_01.webp") as gal_img:
                self.assertEqual(gal_img.format, "WEBP")
                self.assertLessEqual(gal_img.width, 1200)

    def test_seletores_isolados_e_limite_500_linhas(self) -> None:
        for chave in ("cookie_accept", "photos_tab", "photos_scroll_container", "photo_elements"):
            self.assertIn(chave, SELECTORS)
            self.assertTrue(SELECTORS[chave])

        for rel in ("core/maps_photos.py", "core/maps_media_utils.py", "tests/test_maps_photos.py"):
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


if __name__ == "__main__":
    unittest.main()

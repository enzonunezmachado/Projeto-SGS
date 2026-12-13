"""Testes do pacote de produção: SEO estático, menu mobile, lightbox, redes sociais e copiar endereço."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from core.layout_simetria import auditar_header_html, auditar_simetria_grades_html
from core.seo_producao import (
    gerar_arquivos_seo_producao,
    gerar_html_404,
    gerar_robots_txt,
    gerar_sitemap_xml,
    montar_faq_json_ld,
    normalizar_email_contato,
    normalizar_url_facebook,
    normalizar_url_instagram,
)

BASE_DIR = Path(__file__).resolve().parent.parent
BLOCOS_DIR = BASE_DIR / "blocos"

_PADROES_PROIBIDOS_V3 = (
    re.compile(r"#[0-9A-Fa-f]{6}\b"),
    re.compile(r"\bbg-white\b"),
    re.compile(r"\btext-white\b"),
    re.compile(r"\btext-slate-"),
    re.compile(r"\btext-red-"),
    re.compile(r"\bborder-l-4\b"),
    re.compile(r"\bborder-l-2\b"),
    re.compile(r"\bfont-sans\b"),
    re.compile(r"\binnerHTML\b"),
)


class TestSeoProducaoPuro(unittest.TestCase):
    """Testes unitários puros (stdlib) que rodam em qualquer ambiente."""

    def test_normalizacao_instagram_facebook_e_email(self) -> None:
        self.assertEqual(normalizar_url_instagram("@oficina.alfa"), "https://www.instagram.com/oficina.alfa")
        self.assertEqual(normalizar_url_instagram("oficina_alfa"), "https://www.instagram.com/oficina_alfa")
        self.assertEqual(
            normalizar_url_instagram("instagram.com/oficina.alfa"),
            "https://instagram.com/oficina.alfa",
        )
        self.assertEqual(
            normalizar_url_instagram("https://www.instagram.com/oficina.alfa/"),
            "https://www.instagram.com/oficina.alfa/",
        )
        self.assertIsNone(normalizar_url_instagram("   "))

        self.assertEqual(normalizar_url_facebook("oficinaalfa"), "https://www.facebook.com/oficinaalfa")
        self.assertEqual(
            normalizar_url_facebook("facebook.com/oficinaalfa"),
            "https://facebook.com/oficinaalfa",
        )
        self.assertIsNone(normalizar_url_facebook(None))

        self.assertEqual(normalizar_email_contato("  Contato@Oficina.COM.BR "), "contato@oficina.com.br")
        self.assertIsNone(normalizar_email_contato(""))

        for malicioso in ("javascript:alert(1)", "data:text/html,abc", "vbscript:msgbox(1)"):
            with self.assertRaises(ValueError):
                normalizar_url_instagram(malicioso)
            with self.assertRaises(ValueError):
                normalizar_url_facebook(malicioso)

        with self.assertRaises(ValueError):
            normalizar_email_contato("sem-arroba.com")

    def test_faq_json_ld_robots_sitemap_e_404(self) -> None:
        itens = [
            SimpleNamespace(pergunta="Vocês dão garantia?", resposta="Sim, garantia direta em contrato."),
            SimpleNamespace(pergunta="Atendem urgência?", resposta="Atendemos de segunda a sábado."),
        ]
        faq_str = montar_faq_json_ld(itens)
        self.assertIsNotNone(faq_str)
        faq_obj = json.loads(faq_str or "{}")
        self.assertEqual(faq_obj["@type"], "FAQPage")
        self.assertEqual(len(faq_obj["mainEntity"]), 2)
        self.assertEqual(faq_obj["mainEntity"][0]["name"], "Vocês dão garantia?")
        self.assertIsNone(montar_faq_json_ld([]))

        self.assertIn("Disallow: /", gerar_robots_txt(modo_demonstracao=True, deploy_url="https://ex.com"))
        robots_prod = gerar_robots_txt(modo_demonstracao=False, deploy_url="https://oficina.pages.dev/")
        self.assertIn("Allow: /", robots_prod)
        self.assertIn("Sitemap: https://oficina.pages.dev/sitemap.xml", robots_prod)

        xml = gerar_sitemap_xml("https://oficina.pages.dev", lastmod_iso="2026-04-01")
        self.assertIsNotNone(xml)
        self.assertIn("<loc>https://oficina.pages.dev/</loc>", xml or "")
        self.assertIn("<lastmod>2026-04-01</lastmod>", xml or "")
        self.assertIsNone(gerar_sitemap_xml(None))

        html_404 = gerar_html_404(
            nome_empresa='Alfa & <Teste>',
            cidade="Campinas",
            uf="SP",
            whatsapp_e164="5519999999999",
            brand_hex="#1E3A8A",
            brand_ink_hex="#FFFFFF",
            surface_hex="#F8FAFC",
            ink_hex="#0F172A",
            muted_hex="#475569",
        )
        self.assertIn("Alfa &amp; &lt;Teste&gt;", html_404)
        self.assertIn('name="robots" content="noindex"', html_404)
        self.assertIn("https://wa.me/5519999999999", html_404)
        self.assertNotIn("innerHTML", html_404)

    def test_gerar_arquivos_seo_producao_cria_e_limpa_sitemap_no_modo_demo(self) -> None:
        theme = SimpleNamespace(
            brand="#1E3A8A",
            brand_ink="#FFFFFF",
            surface="#F8FAFC",
            ink="#0F172A",
            muted="#475569",
        )
        facts_prod = SimpleNamespace(
            nome_empresa="Oficina Alfa",
            cidade="Campinas",
            uf="SP",
            whatsapp_e164="5519999999999",
            modo_demonstracao=False,
        )
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp)
            gerados = gerar_arquivos_seo_producao(
                dist,
                facts=facts_prod,
                theme=theme,
                deploy_url="https://oficina-alfa.pages.dev",
            )
            self.assertTrue((dist / "robots.txt").is_file())
            self.assertTrue((dist / "sitemap.xml").is_file())
            self.assertTrue((dist / "404.html").is_file())
            self.assertIn("sitemap", gerados)

            facts_demo = SimpleNamespace(**{**facts_prod.__dict__, "modo_demonstracao": True})
            gerados_demo = gerar_arquivos_seo_producao(
                dist,
                facts=facts_demo,
                theme=theme,
                deploy_url="https://oficina-alfa.pages.dev",
            )
            self.assertNotIn("sitemap", gerados_demo)
            self.assertFalse((dist / "sitemap.xml").exists())
            self.assertIn("Disallow: /", (dist / "robots.txt").read_text(encoding="utf-8"))

    def test_higiene_templates_v3_e_limite_500_linhas(self) -> None:
        arquivos_v3 = sorted((BLOCOS_DIR / "v3").rglob("*.html"))
        self.assertGreater(len(arquivos_v3), 10)
        for arq in arquivos_v3:
            conteudo = arq.read_text(encoding="utf-8")
            rel = arq.relative_to(BASE_DIR).as_posix()
            for pat in _PADROES_PROIBIDOS_V3:
                self.assertIsNone(
                    pat.search(conteudo),
                    f"Padrão proibido {pat.pattern!r} encontrado em {rel}.",
                )

        arquivos_tocados = (
            "core/seo_producao.py",
            "core/schemas.py",
            "core/builder_utils.py",
            "core/builder_v3.py",
            "blocos/icons.html",
            "blocos/v3/base_v3.html",
            "blocos/v3/site_v3.html",
            "blocos/v3/_lightbox_v3.html",
            "blocos/v3/headers/_mobile_menu_macro.html",
            "blocos/v3/headers/header_classico.html",
            "blocos/v3/headers/header_barra_info.html",
            "blocos/v3/headers/header_centralizado.html",
            "blocos/v3/header_v3.html",
            "blocos/v3/rodapes/_social_links_macro.html",
            "blocos/v3/rodapes/_local_conversion_js.html",
            "blocos/v3/rodapes/rodape_mapa_dividido.html",
            "blocos/v3/rodapes/rodape_compacto_direto.html",
            "blocos/v3/footer_v3.html",
            "painel_web/templates/cliente.html",
            "painel_web/routes_clientes.py",
            "painel_web/templates/estudio.html",
            "painel_web/static/estudio.js",
            "painel_web/routes_estudio.py",
            "tests/test_seo_menu_lightbox_social.py",
        )
        for rel in arquivos_tocados:
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


class TestSiteV3RecursosProducao(unittest.TestCase):
    """Testes completos de build v3 e rotas do painel (rodam no .venv / GitHub Actions CI)."""

    @classmethod
    def setUpClass(cls) -> None:
        try:
            from fastapi.testclient import TestClient

            from core.builder import carregar_config_nicho
            from core.builder_v3 import construir_site_v3
            from core.galeria_fixtures_data import obter_facts_e_copy_perfil
            from core.galeria_teste import garantir_fixtures_galeria
            from core.schemas import ClientFacts
            from core.workspace import salvar_cliente
            from painel_web.app import criar_app
        except ImportError as exc:
            raise unittest.SkipTest(f"Dependências do Motor v3 / Painel indisponíveis neste ambiente: {exc}")

        cls.TestClient = TestClient
        cls.carregar_config_nicho = staticmethod(carregar_config_nicho)
        cls.construir_site_v3 = staticmethod(construir_site_v3)
        cls.obter_facts_e_copy_perfil = staticmethod(obter_facts_e_copy_perfil)
        cls.garantir_fixtures_galeria = staticmethod(garantir_fixtures_galeria)
        cls.ClientFacts = ClientFacts
        cls.salvar_cliente = staticmethod(salvar_cliente)
        cls.criar_app = staticmethod(criar_app)

    def test_build_v3_producao_gera_seo_menu_mobile_lightbox_social_e_copiar_endereco(self) -> None:
        facts_base, copy_base = self.obter_facts_e_copy_perfil("teste-ideal")
        facts = self.ClientFacts.model_validate(
            {
                **facts_base.model_dump(mode="python"),
                "modo_demonstracao": False,
                "instagram_url": "@alfa.serralheria",
                "facebook_url": "facebook.com/alfaserralheria",
                "email_contato": "Contato@AlfaSerralheria.com.br",
            }
        )
        self.assertEqual(facts.instagram_url, "https://www.instagram.com/alfa.serralheria")
        self.assertEqual(facts.facebook_url, "https://facebook.com/alfaserralheria")
        self.assertEqual(facts.email_contato, "contato@alfaserralheria.com.br")

        niche, niche_dir = self.carregar_config_nicho(facts.nicho, BASE_DIR / "nichos")

        def _fake_css(_tokens: Path, out_css: Path, **_kwargs) -> int:
            out_css.write_text("/* stub */\nbody{color:var(--ink);}\n", encoding="utf-8")
            return out_css.stat().st_size

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pastas = self.garantir_fixtures_galeria(base_dir=root, force=True)
            client_dir = pastas["teste-ideal"]

            for hid, fid in (
                ("header_classico", "rodape_mapa_dividido"),
                ("header_barra_info", "rodape_compacto_direto"),
                ("header_centralizado", "rodape_mapa_dividido"),
            ):
                dist_dir = root / "dist" / hid
                self.construir_site_v3(
                    facts,
                    niche,
                    client_dir=client_dir,
                    niche_dir=niche_dir,
                    base_dir=BASE_DIR,
                    pasta_entrada=client_dir.parent,
                    pasta_cache=root / "cache",
                    pasta_blocos=BLOCOS_DIR,
                    dist_dir=dist_dir,
                    dna_override="industrial",
                    header_override=hid,
                    rodape_override=fid,
                    deploy_url_override="https://alfa-serralheria.pages.dev",
                    sem_ia=True,
                    usar_rembg=False,
                    copy_override=copy_base,
                    css_compiler=_fake_css,
                )
                html = (dist_dir / "index.html").read_text(encoding="utf-8")

                # SEO de produção
                self.assertTrue((dist_dir / "robots.txt").is_file())
                self.assertTrue((dist_dir / "sitemap.xml").is_file())
                self.assertTrue((dist_dir / "404.html").is_file())
                self.assertIn('rel="canonical" href="https://alfa-serralheria.pages.dev/"', html)
                self.assertIn('name="theme-color"', html)
                self.assertIn('name="twitter:card"', html)
                self.assertIn('"@type": "FAQPage"', html)
                self.assertIn("https://www.instagram.com/alfa.serralheria", html)
                self.assertIn("https://facebook.com/alfaserralheria", html)
                self.assertIn("mailto:contato@alfaserralheria.com.br", html)

                # Menu mobile + integridade estrita do <header>
                self.assertIn("data-v3-menu-open", html)
                self.assertIn('id="v3-mobile-menu"', html)
                rel_h = auditar_header_html(html)
                self.assertTrue(rel_h.ok, f"Header {hid} falhou: {rel_h}")
                self.assertEqual(rel_h.qtd_orcamento_href, 1)

                # Lightbox + Copiar endereço + Simetria intacta
                self.assertIn('id="v3-lightbox"', html)
                self.assertIn("data-lightbox-img", html)
                self.assertIn("data-copy-address", html)
                self.assertIn('data-social-link="instagram"', html)
                self.assertIn('data-social-link="facebook"', html)
                self.assertIn('data-social-link="email"', html)
                self.assertEqual(auditar_simetria_grades_html(html), [])

    def test_painel_salva_instagram_facebook_e_email_no_cliente_e_estudio(self) -> None:
        facts_base, _ = self.obter_facts_e_copy_perfil("teste-ideal")
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            self.salvar_cliente(facts_base.slug, facts_base, base_dir=base)
            app = self.criar_app(base_dir=base)
            client = self.TestClient(app)

            resp = client.post(
                f"/api/clientes/{facts_base.slug}",
                json={
                    "instagram_url": "@alfa.oficial",
                    "facebook_url": "alfaoficial",
                    "email_contato": "vendas@alfa.com.br",
                },
            )
            self.assertEqual(resp.status_code, 200, resp.text)
            page = client.get(f"/clientes/{facts_base.slug}")
            self.assertEqual(page.status_code, 200)
            self.assertIn("https://www.instagram.com/alfa.oficial", page.text)
            self.assertIn("https://www.facebook.com/alfaoficial", page.text)
            self.assertIn("vendas@alfa.com.br", page.text)

            est_page = client.get(f"/clientes/{facts_base.slug}/estudio")
            self.assertEqual(est_page.status_code, 200)
            self.assertIn('id="est-instagram"', est_page.text)
            self.assertIn('id="est-facebook"', est_page.text)
            self.assertIn('id="est-email"', est_page.text)


if __name__ == "__main__":
    unittest.main()

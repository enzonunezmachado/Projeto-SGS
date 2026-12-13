"""Testes unitários das melhorias de UX: Fontes v3, Barra de Confiança 4 cards e Maps paginado (até 48/60 coleta, máx. 12 escolha)."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from core.builder import carregar_config_nicho, construir_site
from core.copy_sanitizer import sanitizar_payload
from core.fontes_v3 import (
    FONTES_VALIDAS_V3,
    garantir_quatro_itens_confianca,
    listar_fontes_v3_para_painel,
)
from core.maps_media_utils import (
    DEFAULT_MAX_FOTOS,
    MAX_FOTOS_COLETA,
    MapsCollectionResult,
    MapsPhotoInfo,
    deduplicar_e_normalizar_urls,
)
from core.schemas import ClientFacts, TrustMetric
from core.workspace import carregar_cliente, salvar_cliente, sincronizar_para_entrada
from painel_web.app import criar_app

BASE_DIR = Path(__file__).resolve().parent.parent
MAX_CSS_BYTES = 30_720


def _dados_base(slug: str = "oficina-ux", nome: str = "Serralheria UX Teste") -> dict:
    raw = json.loads(
        (BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8")
    )
    raw["slug"] = slug
    raw["nome_empresa"] = nome
    raw["link_maps"] = "https://www.google.com/maps/place/Serralheria+Teste"
    return raw


def _bytes_jpeg(largura: int = 1200, altura: int = 800, cor: tuple[int, int, int] = (40, 90, 140)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (largura, altura), cor).save(buf, format="JPEG", quality=85)
    return buf.getvalue()


class TestMelhoriasUXFontesMaps(unittest.TestCase):
    """Valida catálogo de fontes, barra de confiança equilibrada (4 cards) e Maps profundo com limite de 12."""

    def test_fontes_v3_catalogo_estudio_wizard_e_build(self) -> None:
        itens = listar_fontes_v3_para_painel()
        self.assertEqual(len(itens), 8)
        self.assertEqual({it["id"] for it in itens}, set(FONTES_VALIDAS_V3))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-fontes", _dados_base("oficina-fontes", "Oficina Fontes"), base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            # Estúdio renderiza todas as 8 opções + preview Google Fonts + paginador JS
            r_est = client.get("/clientes/oficina-fontes/estudio")
            self.assertEqual(r_est.status_code, 200)
            self.assertIn('name="est_fonte_preset"', r_est.text)
            self.assertIn("fonts.googleapis.com", r_est.text)
            self.assertIn("/static/maps_paginador.js", r_est.text)
            for fonte_id in FONTES_VALIDAS_V3:
                self.assertIn(f'value="{fonte_id}"', r_est.text)

            # Wizard renderiza select de fontes e paginador JS
            r_wiz = client.get("/clientes/oficina-fontes")
            self.assertEqual(r_wiz.status_code, 200)
            self.assertIn('id="ed-fonte-preset"', r_wiz.text)
            self.assertIn("/static/maps_paginador.js", r_wiz.text)

            # Aplica fonte Elegante Alto Padrão (Cormorant Garamond + Manrope) no Estúdio sem IA
            r1 = client.post(
                "/api/clientes/oficina-fontes/estudio/salvar-e-gerar",
                json={"visual": {"dna": "clean", "fonte_preset": "elegante_luxo"}},
            )
            self.assertEqual(r1.status_code, 200, r1.text)
            self.assertLess(r1.json()["css_bytes"], MAX_CSS_BYTES)
            html1 = (root / "dist" / "oficina-fontes" / "index.html").read_text(encoding="utf-8")
            self.assertIn('data-fonte="elegante_luxo"', html1)
            self.assertIn("Cormorant Garamond", html1)
            self.assertIn("Cormorant+Garamond", html1)
            facts1, _ = carregar_cliente("oficina-fontes", base_dir=root)
            self.assertEqual(facts1.design_v3.fonte_preset, "elegante_luxo")

            # Aplica fonte Impacto Comercial (Oswald + uppercase)
            r2 = client.post(
                "/api/clientes/oficina-fontes/estudio/salvar-e-gerar",
                json={"visual": {"dna": "editorial", "fonte_preset": "impacto_urbano"}},
            )
            self.assertEqual(r2.status_code, 200, r2.text)
            html2 = (root / "dist" / "oficina-fontes" / "index.html").read_text(encoding="utf-8")
            self.assertIn('data-fonte="impacto_urbano"', html2)
            self.assertIn("Oswald", html2)
            self.assertIn("--heading-transform: uppercase;", html2)

            # Rejeita fonte inválida com 422
            r_bad = client.post(
                "/api/clientes/oficina-fontes/estudio/salvar-e-gerar",
                json={"visual": {"fonte_preset": "comic_sans_invalida"}},
            )
            self.assertEqual(r_bad.status_code, 422)

            # Salva fonte diretamente pelo Wizard
            r_save = client.post(
                "/api/clientes/oficina-fontes",
                json={"fonte_preset": "contemporanea_studio"},
            )
            self.assertEqual(r_save.status_code, 200, r_save.text)
            facts_wiz, _ = carregar_cliente("oficina-fontes", base_dir=root)
            self.assertEqual(facts_wiz.design_v3.fonte_preset, "contemporanea_studio")

    def test_barra_confianca_sempre_tem_4_cards_fatuais_sem_inventar_numeros(self) -> None:
        raw = _dados_base("oficina-trust", "Oficina Confiança")
        raw["anos_experiencia"] = None
        raw["nota_google"] = 4.9
        raw["total_avaliacoes"] = 38
        facts = ClientFacts.model_validate(raw)

        # Cenário real relatado: apenas 3 itens (Nota Google, Sob Medida, Visita Técnica)
        tres_itens = [
            TrustMetric(valor="4.9 ★", rotulo="Nota no Google", icone="award"),
            TrustMetric(valor="Sob Medida", rotulo="Projeto Personalizado", icone="ruler"),
            TrustMetric(valor="Visita", rotulo="Visita Técnica no Local", icone="home"),
        ]
        quatro = garantir_quatro_itens_confianca(tres_itens, facts)
        self.assertEqual(len(quatro), 4)
        # Não duplica os 3 temas já existentes e não inventa anos de experiência
        self.assertNotIn("Anos", quatro[3].valor)
        self.assertNotIn("Google", quatro[3].rotulo)

        # Sanitizador também completa quando a IA retorna 3 itens
        niche_cfg, _ = carregar_config_nicho("serralheria", BASE_DIR / "nichos")
        san, _ = sanitizar_payload(
            {"barra_confianca": [it.model_dump() for it in tres_itens]},
            facts,
            niche_cfg,
        )
        self.assertEqual(len(san["barra_confianca"]), 4)

        # Build v3 usando cache antigo de 3 itens gera HTML com 4 cards preenchidos
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-trust", facts, base_dir=root)
            sincronizar_para_entrada("oficina-trust", base_dir=root)

            cache_dir = root / "cache"
            cache_dir.mkdir(parents=True, exist_ok=True)
            # Primeiro gera uma copy válida via sanitizador e força 3 itens no cache simulando site antigo
            san_cache, _ = sanitizar_payload({}, facts, niche_cfg)
            san_cache["barra_confianca"] = [it.model_dump() for it in tres_itens]
            (cache_dir / "oficina-trust_copy.json").write_text(
                json.dumps(san_cache, ensure_ascii=False), encoding="utf-8"
            )

            res = construir_site(
                "oficina-trust",
                sem_ia=True,
                base_dir=root,
                entrada_dir=root / "entrada",
                cache_dir=cache_dir,
                dist_root=root / "dist",
                nichos_dir=BASE_DIR / "nichos",
                blocos_dir=BASE_DIR / "blocos",
            )
            self.assertLess(res.css_bytes, MAX_CSS_BYTES)
            html = (root / "dist" / "oficina-trust" / "index.html").read_text(encoding="utf-8")
            self.assertIn('data-trust-count="4"', html)
            self.assertEqual(html.count("data-trust-card"), 4)

    def test_maps_coleta_profunda_ate_60_e_limite_12_na_aplicacao(self) -> None:
        self.assertGreaterEqual(DEFAULT_MAX_FOTOS, 48)
        self.assertEqual(MAX_FOTOS_COLETA, 60)

        # Deduplicador aceita 55 URLs únicas (não corta em 12 ou 30)
        urls_55 = [f"https://lh5.googleusercontent.com/p/AF1QipTeste{i:03d}=w400-h300-k-no" for i in range(1, 56)]
        limpas = deduplicar_e_normalizar_urls(urls_55, limite=MAX_FOTOS_COLETA)
        self.assertEqual(len(limpas), 55)
        self.assertTrue(all(u.endswith("=w1600") for u in limpas))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-maps", _dados_base("oficina-maps", "Oficina Maps"), base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            # Simula coleta profunda com 18 fotos (3 páginas de 6)
            def _fake_coletar(url: str, destino_dir: Path, max_fotos: int = DEFAULT_MAX_FOTOS, **_kwargs):
                self.assertGreaterEqual(max_fotos, 48)
                destino_dir.mkdir(parents=True, exist_ok=True)
                fotos_info: list[MapsPhotoInfo] = []
                jpg_h = _bytes_jpeg(1200, 800)
                for idx in range(1, 19):
                    nome = f"maps_{idx:02d}.jpg"
                    (destino_dir / nome).write_bytes(jpg_h)
                    fotos_info.append(
                        MapsPhotoInfo(
                            filename=nome,
                            rel_path=f"raw_photos/{nome}",
                            width=1200,
                            height=800,
                            orientation="horizontal",
                            adequada_hero=True,
                            sugerida_hero=(idx == 1),
                            source_url=f"https://lh5.googleusercontent.com/p/AF1QipFake{idx:02d}=w1600",
                        )
                    )
                return MapsCollectionResult(
                    ok=True,
                    url_original=url,
                    url_final=url,
                    fotos=fotos_info,
                    hero_sugerido="maps_01.jpg",
                )

            with patch("painel_web.routes_wizard.coletar_midia_e_dados_maps", side_effect=_fake_coletar):
                r_col = client.post(
                    "/api/clientes/oficina-maps/maps-fotos/coletar",
                    json={"link_maps": "https://maps.app.goo.gl/teste18", "max_fotos": 48},
                )
            self.assertEqual(r_col.status_code, 200, r_col.text)
            body_col = r_col.json()
            self.assertTrue(body_col["ok"])
            self.assertEqual(body_col["total"], 18)

            # Tentar aplicar 13 fotos únicas (1 capa + 12 galeria) deve retornar 422
            r_over = client.post(
                "/api/clientes/oficina-maps/maps-fotos/aplicar",
                json={
                    "hero": "maps_01.jpg",
                    "galeria": [f"maps_{i:02d}.jpg" for i in range(2, 14)],
                },
            )
            self.assertEqual(r_over.status_code, 422)

            # Aplicar exatamente 12 fotos únicas (1 capa + 11 galeria) funciona e gera 12 .webp
            r_ok = client.post(
                "/api/clientes/oficina-maps/maps-fotos/aplicar",
                json={
                    "hero": "maps_01.jpg",
                    "galeria": [f"maps_{i:02d}.jpg" for i in range(2, 13)],
                },
            )
            self.assertEqual(r_ok.status_code, 200, r_ok.text)
            pasta_in = root / "inputs" / "oficina-maps"
            self.assertTrue((pasta_in / "hero.webp").is_file())
            galerias = sorted(pasta_in.glob("galeria_*.webp"))
            self.assertEqual(len(galerias), 11)

    def test_guardrails_500_linhas_e_seguranca_arquivos_alterados(self) -> None:
        arquivos = (
            "core/fontes_v3.py",
            "core/schemas_v3.py",
            "core/builder_v3.py",
            "core/copy_sanitizer.py",
            "core/maps_media_utils.py",
            "core/maps_photos.py",
            "painel_web/routes_clientes.py",
            "painel_web/routes_wizard.py",
            "painel_web/routes_estudio.py",
            "painel_web/templates/cliente.html",
            "painel_web/templates/_cliente_maps_hd.html",
            "painel_web/templates/estudio.html",
            "painel_web/static/maps_paginador.js",
            "painel_web/static/wizard_cliente.js",
            "painel_web/static/wizard_home.css",
            "painel_web/static/estudio.js",
            "painel_web/static/estudio_midia.js",
            "painel_web/static/estudio.css",
            "tests/test_melhorias_ux_fontes_maps.py",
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

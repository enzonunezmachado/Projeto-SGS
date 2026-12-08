"""Testes da Etapa 3 do Motor v3: Catálogo de 3 Headers + 5 Heroes, trava >=1200px e Bancada de Topo."""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from core.builder import (
    BASE_DIR,
    BuilderError,
    carregar_config_nicho,
    compilar_tailwind,
    localizar_tailwind_cli,
)
from core.builder_v3 import construir_site_v3
from core.catalogo_v3 import (
    HEADERS_V3,
    HEROES_V3,
    HERO_TELA_CHEIA_MIN_WIDTH,
    ORDEM_HEADERS_V3,
    ORDEM_HEROES_V3,
    obter_header_v3,
    obter_hero_v3,
    resolver_hero_v3,
)
from core.galeria_fixtures_data import obter_facts_e_copy_perfil
from core.galeria_teste import _criar_logo_limpa, garantir_fixtures_galeria
from core.galeria_topo import construir_bancada_topo
from core.schemas_v3 import AjustesV3, BlocosV3, DesignV3Config
from painel_web.app import criar_app


def _fake_css_compiler(_tokens: Path, out_css: Path, **_kwargs) -> int:
    out_css.write_text("/* stub */\nbody{background:var(--surface);color:var(--ink);}\n", encoding="utf-8")
    return out_css.stat().st_size


def _criar_foto_rgb(destino: Path, largura: int, altura: int, cor: tuple[int, int, int] = (34, 60, 96)) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (largura, altura), cor)
    img.save(destino, format="JPEG", quality=85)


class TestMotorV3Etapa3HeadersHeroes(unittest.TestCase):
    """Valida catálogo declarativo, trava >=1200px, 3 Headers, 5 Heroes, higiene e Bancada de Topo."""

    def test_catalogo_3_headers_5_heroes_templates_e_aliases(self) -> None:
        self.assertEqual(len(ORDEM_HEADERS_V3), 3)
        self.assertEqual(len(ORDEM_HEROES_V3), 5)
        self.assertEqual(set(ORDEM_HEADERS_V3), set(HEADERS_V3.keys()))
        self.assertEqual(set(ORDEM_HEROES_V3), set(HEROES_V3.keys()))
        self.assertEqual(HERO_TELA_CHEIA_MIN_WIDTH, 1200)
        self.assertTrue(HEROES_V3["hero_tela_cheia"].exige_hero_largo)

        blocos_dir = BASE_DIR / "blocos"
        for spec in (*HEADERS_V3.values(), *HEROES_V3.values()):
            self.assertTrue(
                (blocos_dir / spec.template).is_file(),
                f"Template ausente no disco: {spec.template}",
            )

        # Aliases retrocompatíveis (Etapas 1-2 -> Etapa 3)
        self.assertEqual(obter_header_v3("header_v3").id, "header_classico")
        self.assertEqual(obter_header_v3("centralizado").id, "header_centralizado")
        self.assertEqual(obter_header_v3("barra_info").id, "header_barra_info")
        self.assertEqual(obter_header_v3("desconhecido").id, "header_classico")

        self.assertEqual(obter_hero_v3("hero_v3").id, "hero_dividido")
        self.assertEqual(obter_hero_v3("split").id, "hero_dividido")
        self.assertEqual(obter_hero_v3("tela_cheia").id, "hero_tela_cheia")
        self.assertEqual(obter_hero_v3("mosaico_obra").id, "hero_mosaico_obra")
        self.assertEqual(obter_hero_v3("desconhecido").id, "hero_dividido")

    def test_resolver_hero_v3_trava_1200px_orientacao_e_min_fotos(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            foto_larga = root / "larga.jpg"
            foto_estreita = root / "estreita.jpg"
            foto_vertical = root / "vertical.jpg"
            _criar_foto_rgb(foto_larga, 1400, 900)
            _criar_foto_rgb(foto_estreita, 900, 600)
            _criar_foto_rgb(foto_vertical, 1200, 1600)

            # 1) 1400x900 horizontal -> hero_tela_cheia aprovado
            r_ok = resolver_hero_v3("hero_tela_cheia", hero_image_abs=foto_larga, qtd_fotos_galeria=4)
            self.assertFalse(r_ok.rebaixado)
            self.assertEqual(r_ok.efetivo.id, "hero_tela_cheia")
            self.assertIsNone(r_ok.motivo_rebaixamento)
            self.assertEqual((r_ok.hero_width, r_ok.hero_height), (1400, 900))

            # 2) 900x600 (< 1200px) -> rebaixado para hero_dividido
            r_narrow = resolver_hero_v3("hero_tela_cheia", hero_image_abs=foto_estreita, qtd_fotos_galeria=4)
            self.assertTrue(r_narrow.rebaixado)
            self.assertEqual(r_narrow.efetivo.id, "hero_dividido")
            self.assertIn("1200px", r_narrow.motivo_rebaixamento or "")

            # 3) 1200x1600 vertical (w < h) -> rebaixado para hero_dividido
            r_vert = resolver_hero_v3("hero_tela_cheia", hero_image_abs=foto_vertical, qtd_fotos_galeria=4)
            self.assertTrue(r_vert.rebaixado)
            self.assertEqual(r_vert.efetivo.id, "hero_dividido")
            self.assertIn("foto_vertical", r_vert.motivo_rebaixamento or "")

            # 4) Sem foto de capa -> rebaixado para hero_tipografico
            r_none = resolver_hero_v3("hero_tela_cheia", hero_image_abs=None, qtd_fotos_galeria=0)
            self.assertTrue(r_none.rebaixado)
            self.assertEqual(r_none.efetivo.id, "hero_tipografico")
            self.assertEqual(r_none.motivo_rebaixamento, "sem_foto_capa")

            # 5) hero_mosaico_obra exige min_fotos=2 (capa + pelo menos 1 da galeria)
            r_mosaico_fail = resolver_hero_v3("hero_mosaico_obra", hero_image_abs=foto_larga, qtd_fotos_galeria=0)
            self.assertTrue(r_mosaico_fail.rebaixado)
            self.assertEqual(r_mosaico_fail.efetivo.id, "hero_dividido")
            self.assertIn("fotos_insuficientes", r_mosaico_fail.motivo_rebaixamento or "")

            r_mosaico_ok = resolver_hero_v3("hero_mosaico_obra", hero_image_abs=foto_larga, qtd_fotos_galeria=2)
            self.assertFalse(r_mosaico_ok.rebaixado)
            self.assertEqual(r_mosaico_ok.efetivo.id, "hero_mosaico_obra")

    def test_construir_site_v3_todos_headers_heroes_flip_e_fallback_1200px(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pastas = garantir_fixtures_galeria(base_dir=root, force=True)
            client_dir = pastas["teste-ideal"]
            facts, copy = obter_facts_e_copy_perfil("teste-ideal")
            niche_config, niche_dir = carregar_config_nicho(facts.nicho, BASE_DIR / "nichos")

            # 1) Todos os 3 Headers
            for hid in ORDEM_HEADERS_V3:
                dist_dir = root / "dist" / f"hdr_{hid}"
                res = construir_site_v3(
                    facts,
                    niche_config,
                    client_dir=client_dir,
                    niche_dir=niche_dir,
                    base_dir=BASE_DIR,
                    pasta_entrada=client_dir.parent,
                    pasta_cache=root / "cache",
                    pasta_blocos=BASE_DIR / "blocos",
                    dist_dir=dist_dir,
                    dna_override="editorial",
                    header_override=hid,
                    hero_override="hero_dividido",
                    sem_ia=True,
                    usar_rembg=False,
                    copy_override=copy,
                    css_compiler=_fake_css_compiler,
                )
                html = (dist_dir / "index.html").read_text(encoding="utf-8")
                self.assertIn(f'data-header-variante="{hid}"', html)
                self.assertLessEqual(res.ctas_count, 4)

            # 2) Todos os 5 Heroes no Perfil Ideal (1400x900 + 6 fotos -> nenhum rebaixamento)
            for heroid in ORDEM_HEROES_V3:
                dist_dir = root / "dist" / f"hero_{heroid}"
                res = construir_site_v3(
                    facts,
                    niche_config,
                    client_dir=client_dir,
                    niche_dir=niche_dir,
                    base_dir=BASE_DIR,
                    pasta_entrada=client_dir.parent,
                    pasta_cache=root / "cache",
                    pasta_blocos=BASE_DIR / "blocos",
                    dist_dir=dist_dir,
                    dna_override="industrial",
                    header_override="header_classico",
                    hero_override=heroid,
                    sem_ia=True,
                    usar_rembg=False,
                    copy_override=copy,
                    css_compiler=_fake_css_compiler,
                )
                html = (dist_dir / "index.html").read_text(encoding="utf-8")
                self.assertIn(f'data-hero-variante="{heroid}"', html)
                self.assertEqual(res.hero_template, HEROES_V3[heroid].template)
                self.assertIn('fetchpriority="high"', html)
                self.assertLessEqual(res.ctas_count, 4)

            # 3) Micro-ajuste imagem_lado="esquerda" no hero_dividido inverte ordem desktop
            facts_flip = facts.model_copy(
                update={
                    "motor_visual": "v3_modular",
                    "design_v3": DesignV3Config(
                        dna="clean",
                        blocos=BlocosV3(header="header_classico", hero="hero_dividido"),
                        ajustes=AjustesV3(imagem_lado="esquerda"),
                    ),
                }
            )
            dist_flip = root / "dist" / "hero_flip"
            construir_site_v3(
                facts_flip,
                niche_config,
                client_dir=client_dir,
                niche_dir=niche_dir,
                base_dir=BASE_DIR,
                pasta_entrada=client_dir.parent,
                pasta_cache=root / "cache",
                pasta_blocos=BASE_DIR / "blocos",
                dist_dir=dist_flip,
                sem_ia=True,
                usar_rembg=False,
                copy_override=copy,
                css_compiler=_fake_css_compiler,
            )
            html_flip = (dist_flip / "index.html").read_text(encoding="utf-8")
            self.assertIn("lg:order-2", html_flip)
            self.assertIn("lg:order-1", html_flip)

            # 4) Foto 1050x700 (aceita pelo image_processor >=1000px, mas <1200px) rebaixa hero_tela_cheia
            narrow_dir = root / "inputs" / "serralheria-1050"
            _criar_logo_limpa(narrow_dir / "logo.png")
            _criar_foto_rgb(narrow_dir / "fotos" / "01_capa.jpg", 1050, 700)
            facts_narrow = facts.model_copy(
                update={
                    "slug": "serralheria-1050",
                    "logo_arquivo": "logo.png",
                    "fotos_arquivos": ["fotos/01_capa.jpg"],
                }
            )
            dist_narrow = root / "dist" / "narrow_fullbleed"
            res_narrow = construir_site_v3(
                facts_narrow,
                niche_config,
                client_dir=narrow_dir,
                niche_dir=niche_dir,
                base_dir=BASE_DIR,
                pasta_entrada=narrow_dir.parent,
                pasta_cache=root / "cache",
                pasta_blocos=BASE_DIR / "blocos",
                dist_dir=dist_narrow,
                dna_override="grade_tecnica",
                hero_override="hero_tela_cheia",
                sem_ia=True,
                usar_rembg=False,
                copy_override=copy,
                css_compiler=_fake_css_compiler,
            )
            html_narrow = (dist_narrow / "index.html").read_text(encoding="utf-8")
            self.assertEqual(res_narrow.hero_template, "v3/heroes/hero_dividido.html")
            self.assertIn('data-hero-variante="hero_dividido"', html_narrow)

            # 5) Se Tailwind CLI real estiver disponível no ambiente, styles.css fica abaixo de 30 KB
            try:
                tw_bin: str | None = localizar_tailwind_cli(BASE_DIR)
            except BuilderError:
                tw_bin = None
            if tw_bin is not None:
                dist_real = root / "dist" / "real_css"
                res_real = construir_site_v3(
                    facts,
                    niche_config,
                    client_dir=client_dir,
                    niche_dir=niche_dir,
                    base_dir=BASE_DIR,
                    pasta_entrada=client_dir.parent,
                    pasta_cache=root / "cache",
                    pasta_blocos=BASE_DIR / "blocos",
                    dist_dir=dist_real,
                    dna_override="industrial",
                    header_override="header_barra_info",
                    hero_override="hero_mosaico_obra",
                    sem_ia=True,
                    usar_rembg=False,
                    copy_override=copy,
                    css_compiler=compilar_tailwind,
                )
                self.assertGreater(res_real.css_bytes, 1024)
                self.assertLess(res_real.css_bytes, 30 * 1024)

    def test_higiene_recursiva_todos_templates_v3_sem_cores_ou_fontes_fixas(self) -> None:
        v3_root = BASE_DIR / "blocos" / "v3"
        html_files = sorted(v3_root.rglob("*.html"))
        self.assertGreaterEqual(len(html_files), 15)

        proibidos = (
            re.compile(r"#[0-9A-Fa-f]{6}\b"),
            re.compile(r"\bbg-white\b"),
            re.compile(r"\btext-white\b"),
            re.compile(r"\btext-slate-"),
            re.compile(r"\btext-red-"),
            re.compile(r"\bborder-l-4\b"),
            re.compile(r"\bborder-l-2\b"),
            re.compile(r"\bfont-sans\b"),
        )
        for path in html_files:
            conteudo = path.read_text(encoding="utf-8")
            for padrao in proibidos:
                self.assertIsNone(
                    padrao.search(conteudo),
                    f"Padrão proibido '{padrao.pattern}' encontrado em {path.relative_to(BASE_DIR)}",
                )

    def test_bancada_de_topo_8_pecas_rotas_e_seguranca(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            celulas = construir_bancada_topo(
                base_dir=workspace,
                dna_id="industrial",
                perfil_id="teste-ideal",
                force_fixtures=True,
                usar_rembg=False,
                css_compiler=_fake_css_compiler,
            )
            self.assertEqual(len(celulas), 8)
            por_chave = {(c["tipo"], c["variante"]): c for c in celulas}
            self.assertEqual(sum(1 for c in celulas if c["tipo"] == "header"), 3)
            self.assertEqual(sum(1 for c in celulas if c["tipo"] == "hero"), 5)
            self.assertFalse(por_chave[("hero", "hero_tela_cheia")]["rebaixado"])
            self.assertEqual(por_chave[("hero", "hero_mosaico_obra")]["variante_efetiva"], "hero_mosaico_obra")

            app = criar_app(base_dir=workspace)
            client = TestClient(app)

            pagina = client.get("/galeria-teste?aba=topo&dna_topo=industrial&perfil_topo=teste-ideal")
            self.assertEqual(pagina.status_code, 200)
            self.assertIn("Topo: 3 Headers + 5 Heroes", pagina.text)
            self.assertIn("header_barra_info", pagina.text)
            self.assertIn("hero_mosaico_obra", pagina.text)

            prev_hdr = client.get("/galeria-teste/topo-preview/industrial/teste-ideal/header/header_centralizado/")
            self.assertEqual(prev_hdr.status_code, 200)
            self.assertIn('data-header-variante="header_centralizado"', prev_hdr.text)

            prev_hero = client.get("/galeria-teste/topo-preview/industrial/teste-ideal/hero/hero_cartao_flutuante/")
            self.assertEqual(prev_hero.status_code, 200)
            self.assertIn('data-hero-variante="hero_cartao_flutuante"', prev_hero.text)

            traversal = client.get(
                "/galeria-teste/topo-preview/industrial/teste-ideal/hero/hero_dividido/..%2F..%2Fdados.json"
            )
            self.assertIn(traversal.status_code, (400, 404))

            invalido = client.get("/galeria-teste/topo-preview/industrial/teste-ideal/hero/hero_inexistente/")
            self.assertEqual(invalido.status_code, 404)

            bad_post = client.post("/api/galeria-teste/gerar-topo", json={"tipo": "invalido"})
            self.assertEqual(bad_post.status_code, 400)


if __name__ == "__main__":
    unittest.main()

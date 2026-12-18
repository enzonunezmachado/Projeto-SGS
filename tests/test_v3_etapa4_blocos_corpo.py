"""Testes da Etapa 4 do Motor v3: 14 Blocos de Corpo, Galeria 6-12 fotos e Conversão Local."""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from core.builder import (
    BASE_DIR,
    BuilderError,
    carregar_config_nicho,
    compilar_tailwind,
    localizar_tailwind_cli,
)
from core.builder_v3 import construir_site_v3
from core.catalogo_v3 import (
    AVALIACOES_V3,
    GALERIAS_V3,
    HEADERS_V3,
    HEROES_V3,
    ORDEM_AVALIACOES_V3,
    ORDEM_GALERIAS_V3,
    ORDEM_QUALIFICADORES_V3,
    ORDEM_RODAPES_V3,
    ORDEM_SERVICOS_V3,
    QUALIFICADORES_V3,
    RODAPES_V3,
    SERVICOS_V3,
    obter_avaliacoes_v3,
    obter_galeria_v3,
    obter_qualificador_v3,
    obter_rodape_v3,
    obter_servicos_v3,
)
from core.galeria_blocos import construir_bancada_blocos
from core.galeria_fixtures_data import obter_facts_e_copy_perfil
from core.galeria_teste import garantir_fixtures_galeria
from core.image_processor import processar_midia_cliente
from core.schemas import ClientFacts
from core.schemas_v3 import BlocosV3, DesignV3Config
from core.workspace import carregar_cliente, salvar_cliente
from painel_web.app import criar_app


def _fake_css_compiler(_tokens: Path, out_css: Path, **_kwargs) -> int:
    out_css.write_text("/* stub */\nbody{background:var(--surface);color:var(--ink);}\n", encoding="utf-8")
    return out_css.stat().st_size


class TestMotorV3Etapa4BlocosCorpo(unittest.TestCase):
    """Valida 14 variantes de corpo, suporte 6-12 fotos, chips de toque, mapa lazy e aba Blocos."""

    def test_catalogo_completo_24_variantes_templates_e_aliases(self) -> None:
        self.assertEqual(len(ORDEM_SERVICOS_V3), 5)
        self.assertEqual(len(ORDEM_GALERIAS_V3), 4)
        self.assertEqual(len(ORDEM_AVALIACOES_V3), 3)
        self.assertEqual(len(ORDEM_QUALIFICADORES_V3), 2)
        self.assertEqual(len(ORDEM_RODAPES_V3), 2)

        todas = (
            *HEADERS_V3.values(),
            *HEROES_V3.values(),
            *SERVICOS_V3.values(),
            *GALERIAS_V3.values(),
            *AVALIACOES_V3.values(),
            *QUALIFICADORES_V3.values(),
            *RODAPES_V3.values(),
        )
        self.assertEqual(len(todas), 24)

        blocos_dir = BASE_DIR / "blocos"
        for spec in todas:
            self.assertTrue(
                (blocos_dir / spec.template).is_file(),
                f"Template ausente no disco: {spec.template}",
            )

        # Aliases retrocompatíveis (Etapas 1-3 -> Etapa 4)
        self.assertEqual(obter_servicos_v3("services_v3").id, "servicos_grade")
        self.assertEqual(obter_servicos_v3("bento").id, "servicos_bento")
        self.assertEqual(obter_servicos_v3("carrossel").id, "servicos_carrossel")
        self.assertEqual(obter_galeria_v3("gallery_v3").id, "galeria_mosaico")
        self.assertEqual(obter_galeria_v3("miniaturas").id, "galeria_destaque_miniaturas")
        self.assertEqual(obter_galeria_v3("cinema").id, "galeria_faixa_cinema")
        self.assertEqual(obter_avaliacoes_v3("reviews_v3").id, "avaliacoes_grade")
        self.assertEqual(obter_qualificador_v3("qualifier_v3").id, "qualificador_etapas")
        self.assertEqual(obter_qualificador_v3("chips").id, "qualificador_chips_toque")
        self.assertEqual(obter_rodape_v3("footer_v3").id, "rodape_mapa_dividido")
        self.assertEqual(obter_rodape_v3("compacto").id, "rodape_compacto_direto")

    def test_galeria_suporta_12_fotos_no_v3_sem_quebrar_limite_6_do_v2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pastas = garantir_fixtures_galeria(base_dir=root, force=True)
            dir_b = pastas["teste-texturizado"]
            facts_b, copy_b = obter_facts_e_copy_perfil("teste-texturizado")
            niche_b, niche_dir_b = carregar_config_nicho(facts_b.nicho, BASE_DIR / "nichos")

            # V2 default (max_galeria=6) permanece intacto
            assets_v2 = processar_midia_cliente(
                client_dir=dir_b,
                fallback_dir=niche_dir_b / "assets_fallback",
                output_assets_dir=root / "v2_assets",
                slug=facts_b.slug,
                logo_arquivo=facts_b.logo_arquivo,
                fotos_arquivos=facts_b.fotos_arquivos,
                usar_rembg=False,
            )
            self.assertEqual(len(assets_v2.galeria_rel_paths), 6)

            # V3 (max_galeria=12) aproveita todas as 11 fotos restantes (12 menos a capa)
            for gid in ORDEM_GALERIAS_V3:
                dist_dir = root / "dist" / f"gal_b_{gid}"
                res = construir_site_v3(
                    facts_b,
                    niche_b,
                    client_dir=dir_b,
                    niche_dir=niche_dir_b,
                    base_dir=BASE_DIR,
                    pasta_entrada=dir_b.parent,
                    pasta_cache=root / "cache",
                    pasta_blocos=BASE_DIR / "blocos",
                    dist_dir=dist_dir,
                    dna_override="editorial",
                    galeria_override=gid,
                    sem_ia=True,
                    usar_rembg=False,
                    copy_override=copy_b,
                    css_compiler=_fake_css_compiler,
                )
                html = (dist_dir / "index.html").read_text(encoding="utf-8")
                self.assertGreaterEqual(len(res.assets.galeria_rel_paths), 11)
                self.assertLessEqual(len(res.assets.galeria_rel_paths), 12)
                self.assertIn(f'data-galeria-variante="{gid}"', html)
                self.assertIn('loading="lazy"', html)
                self.assertIn("assets/obra_11.webp", html)

            # Perfil C (4 fotos verticais pequenas) não quebra em nenhuma galeria
            dir_c = pastas["teste-pobre"]
            facts_c, copy_c = obter_facts_e_copy_perfil("teste-pobre")
            niche_c, niche_dir_c = carregar_config_nicho(facts_c.nicho, BASE_DIR / "nichos")
            for gid in ORDEM_GALERIAS_V3:
                dist_c = root / "dist" / f"gal_c_{gid}"
                res_c = construir_site_v3(
                    facts_c,
                    niche_c,
                    client_dir=dir_c,
                    niche_dir=niche_dir_c,
                    base_dir=BASE_DIR,
                    pasta_entrada=dir_c.parent,
                    pasta_cache=root / "cache",
                    pasta_blocos=BASE_DIR / "blocos",
                    dist_dir=dist_c,
                    dna_override="clean",
                    galeria_override=gid,
                    sem_ia=True,
                    usar_rembg=False,
                    copy_override=copy_c,
                    css_compiler=_fake_css_compiler,
                )
                html_c = (dist_c / "index.html").read_text(encoding="utf-8")
                self.assertEqual(len(res_c.assets.galeria_rel_paths), 4)
                self.assertIn(f'data-galeria-variante="{gid}"', html_c)

    def test_todas_14_variantes_corpo_chips_toque_mapa_lazy_e_aberto_agora(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pastas = garantir_fixtures_galeria(base_dir=root, force=True)
            client_dir = pastas["teste-ideal"]
            facts, copy = obter_facts_e_copy_perfil("teste-ideal")
            niche_cfg, niche_dir = carregar_config_nicho(facts.nicho, BASE_DIR / "nichos")

            def _build(nome: str, **overrides: str):
                dist_dir = root / "dist" / nome
                res = construir_site_v3(
                    facts,
                    niche_cfg,
                    client_dir=client_dir,
                    niche_dir=niche_dir,
                    base_dir=BASE_DIR,
                    pasta_entrada=client_dir.parent,
                    pasta_cache=root / "cache",
                    pasta_blocos=BASE_DIR / "blocos",
                    dist_dir=dist_dir,
                    dna_override="industrial",
                    sem_ia=True,
                    usar_rembg=False,
                    copy_override=copy,
                    css_compiler=_fake_css_compiler,
                    **overrides,
                )
                return res, (dist_dir / "index.html").read_text(encoding="utf-8")

            for sid in ORDEM_SERVICOS_V3:
                res, html = _build(f"srv_{sid}", servicos_override=sid)
                self.assertIn(f'data-servicos-variante="{sid}"', html)
                self.assertEqual(res.services_template, SERVICOS_V3[sid].template)
                self.assertLessEqual(res.ctas_count, 4)
                if sid == "servicos_grade" and len(copy.servicos) == 4:
                    # 4 serviços em 2x2 no PC (zero card órfão) + swipe horizontal no celular
                    self.assertIn("lg:grid-cols-2", html)
                    self.assertIn("v3-mobile-swipe", html)
                if sid == "servicos_carrossel":
                    self.assertIn("data-srv-carrossel-track", html)

            for aid in ORDEM_AVALIACOES_V3:
                res, html = _build(f"av_{aid}", avaliacoes_override=aid)
                self.assertIn(f'data-avaliacoes-variante="{aid}"', html)
                self.assertLessEqual(res.ctas_count, 4)

            for qid in ORDEM_QUALIFICADORES_V3:
                res, html = _build(f"q_{qid}", qualificador_override=qid)
                self.assertIn(f'data-qualificador-variante="{qid}"', html)
                self.assertIn('data-cta="qualifier"', html)
                self.assertLessEqual(res.ctas_count, 4)
                if qid == "qualificador_chips_toque":
                    self.assertIn('data-chip-grupo="servico"', html)
                    self.assertIn('data-chip-grupo="cidade"', html)
                    self.assertIn("data-qual-bairro-input", html)

            for rid in ORDEM_RODAPES_V3:
                res, html = _build(f"rod_{rid}", rodape_override=rid)
                self.assertIn(f'data-rodape-variante="{rid}"', html)
                self.assertIn('data-cta="final"', html)
                self.assertIn("data-status-horario", html)
                self.assertIn("data-map-lazy", html)
                self.assertNotIn("<iframe", html)
                self.assertLessEqual(res.ctas_count, 4)

            # Tailwind real (< 30 KB) combinando variantes ricas interativas
            try:
                tw_bin: str | None = localizar_tailwind_cli(BASE_DIR)
            except BuilderError:
                tw_bin = None
            if tw_bin is not None:
                dist_real = root / "dist" / "real_etapa4"
                res_real = construir_site_v3(
                    facts,
                    niche_cfg,
                    client_dir=client_dir,
                    niche_dir=niche_dir,
                    base_dir=BASE_DIR,
                    pasta_entrada=client_dir.parent,
                    pasta_cache=root / "cache",
                    pasta_blocos=BASE_DIR / "blocos",
                    dist_dir=dist_real,
                    dna_override="grade_tecnica",
                    header_override="header_barra_info",
                    hero_override="hero_mosaico_obra",
                    servicos_override="servicos_abas",
                    galeria_override="galeria_destaque_miniaturas",
                    avaliacoes_override="avaliacoes_faixa_citacao",
                    qualificador_override="qualificador_chips_toque",
                    rodape_override="rodape_mapa_dividido",
                    sem_ia=True,
                    usar_rembg=False,
                    copy_override=copy,
                    css_compiler=compilar_tailwind,
                )
                self.assertGreater(res_real.css_bytes, 1024)
                self.assertLess(res_real.css_bytes, 30 * 1024)

    def test_higiene_recursiva_todos_templates_v3_sem_cores_fontes_fixas_ou_innerhtml(self) -> None:
        v3_root = BASE_DIR / "blocos" / "v3"
        html_files = sorted(v3_root.rglob("*.html"))
        self.assertGreaterEqual(len(html_files), 28)

        proibidos = (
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
        for path in html_files:
            conteudo = path.read_text(encoding="utf-8")
            for padrao in proibidos:
                self.assertIsNone(
                    padrao.search(conteudo),
                    f"Padrão proibido '{padrao.pattern}' encontrado em {path.relative_to(BASE_DIR)}",
                )

    def test_bancada_blocos_16_variantes_rotas_e_seguranca(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            celulas = construir_bancada_blocos(
                base_dir=workspace,
                dna_id="editorial",
                perfil_id="teste-texturizado",
                force_fixtures=True,
                usar_rembg=False,
                css_compiler=_fake_css_compiler,
            )
            self.assertEqual(len(celulas), 16)
            galerias = [c for c in celulas if c["categoria"] == "galeria"]
            self.assertEqual(len(galerias), 4)
            for g in galerias:
                self.assertGreaterEqual(g["fotos_galeria"], 11)

            app = criar_app(base_dir=workspace)
            client = TestClient(app)

            pagina = client.get("/galeria-teste?aba=blocos&dna_blocos=editorial&perfil_blocos=teste-texturizado")
            self.assertEqual(pagina.status_code, 200)
            self.assertIn("Blocos do Corpo", pagina.text)
            self.assertIn("servicos_carrossel", pagina.text)
            self.assertIn("galeria_faixa_cinema", pagina.text)
            self.assertIn("qualificador_chips_toque", pagina.text)
            self.assertIn("rodape_mapa_dividido", pagina.text)

            prev_chips = client.get(
                "/galeria-teste/blocos-preview/editorial/teste-texturizado/qualificador/qualificador_chips_toque/"
            )
            self.assertEqual(prev_chips.status_code, 200)
            self.assertIn('data-qualificador-variante="qualificador_chips_toque"', prev_chips.text)

            prev_cinema = client.get(
                "/galeria-teste/blocos-preview/editorial/teste-texturizado/galeria/galeria_faixa_cinema/"
            )
            self.assertEqual(prev_cinema.status_code, 200)
            self.assertIn('data-galeria-variante="galeria_faixa_cinema"', prev_cinema.text)

            prev_rod = client.get(
                "/galeria-teste/blocos-preview/editorial/teste-texturizado/rodape/rodape_mapa_dividido/"
            )
            self.assertEqual(prev_rod.status_code, 200)
            self.assertIn("data-map-lazy", prev_rod.text)

            traversal = client.get(
                "/galeria-teste/blocos-preview/editorial/teste-texturizado/rodape/rodape_mapa_dividido/..%2F..%2Fdados.json"
            )
            self.assertIn(traversal.status_code, (400, 404))

            invalido = client.get(
                "/galeria-teste/blocos-preview/editorial/teste-texturizado/categoria_fake/variante/"
            )
            self.assertEqual(invalido.status_code, 404)

            bad_post = client.post("/api/galeria-teste/gerar-blocos", json={"categoria": "inexistente"})
            self.assertEqual(bad_post.status_code, 400)

    def test_editor_rapido_avaliacoes_reais_preserva_layout_travado(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            design_travado = DesignV3Config(
                dna="industrial",
                seed=909,
                blocos=BlocosV3(
                    servicos="servicos_carrossel",
                    galeria="galeria_faixa_cinema",
                ),
                travas=["dna", "servicos"],
            )
            facts = ClientFacts(
                slug="serralheria-reviews",
                nicho="serralheria",
                nome_empresa="Serralheria Forte",
                whatsapp_e164="5511999998888",
                telefone_exibicao="(11) 99999-8888",
                cidade="Embu das Artes",
                uf="SP",
                bairro="Centro",
                endereco_completo="Av. Elias Yazbek, 1200 - Centro, Embu das Artes - SP",
                horario_funcionamento="Seg a Sex 08h às 18h",
                servicos_brutos=["Portão basculante", "Estrutura metálica"],
                motor_visual="v3_modular",
                design_v3=design_travado,
            )
            salvar_cliente("serralheria-reviews", facts, base_dir=workspace)

            app = criar_app(base_dir=workspace)
            client = TestClient(app)

            pagina = client.get("/clientes/serralheria-reviews")
            self.assertEqual(pagina.status_code, 200)
            self.assertIn("Avaliações reais do Google", pagina.text)

            texto_longo = "Atendimento excelente e instalação muito limpa no portão basculante. " * 6
            r_add = client.post(
                "/api/clientes/serralheria-reviews/avaliacoes",
                json={
                    "autor": "Carlos Eduardo",
                    "nota": 5,
                    "texto": texto_longo,
                    "data_relativa": "há 1 mês",
                },
            )
            self.assertEqual(r_add.status_code, 200)
            payload = r_add.json()
            self.assertTrue(payload["ok"])
            self.assertEqual(len(payload["avaliacoes"]), 1)
            self.assertLessEqual(len(payload["avaliacoes"][0]["texto"]), 240)

            r_list = client.get("/api/clientes/serralheria-reviews/avaliacoes")
            self.assertEqual(r_list.status_code, 200)
            self.assertEqual(r_list.json()["avaliacoes"][0]["autor"], "Carlos Eduardo")

            recarregado, _ = carregar_cliente("serralheria-reviews", base_dir=workspace)
            self.assertEqual(len(recarregado.avaliacoes_reais), 1)
            self.assertIsNotNone(recarregado.design_v3)
            self.assertEqual(recarregado.design_v3.dna, "industrial")
            self.assertEqual(recarregado.design_v3.blocos.servicos, "servicos_carrossel")

            r_del = client.delete("/api/clientes/serralheria-reviews/avaliacoes/0")
            self.assertEqual(r_del.status_code, 200)
            self.assertEqual(len(r_del.json()["avaliacoes"]), 0)


if __name__ == "__main__":
    unittest.main()

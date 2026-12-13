"""Testes exaustivos de simetria de grades (zero cards órfãos) e unicidade de botões no header."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from core.layout_simetria import (
    auditar_header_html,
    auditar_simetria_grades_html,
    simular_preenchimento_grade,
)

BASE_DIR = Path(__file__).resolve().parent.parent
BLOCOS_DIR = BASE_DIR / "blocos"


class TestAuditoriaPuraLayoutSimetria(unittest.TestCase):
    """Testes unitários puros do auditor (rodam mesmo sem dependências externas)."""

    def test_simulador_detecta_buracos_e_aprova_grades_completas(self) -> None:
        # 3 cards em grade de 4 colunas -> 1 célula vazia!
        self.assertEqual(simular_preenchimento_grade(4, [(1, 1), (1, 1), (1, 1)]), 1)
        # 3 cards em grade de 3 colunas -> 0 células vazias!
        self.assertEqual(simular_preenchimento_grade(3, [(1, 1), (1, 1), (1, 1)]), 0)
        # Mosaico 12 cols: destaque 8x2 + 2 laterais 4x1 + 2 inferiores 6x1 (5 fotos) -> 0 vazias!
        self.assertEqual(
            simular_preenchimento_grade(12, [(8, 2), (4, 1), (4, 1), (6, 1), (6, 1)]),
            0,
        )
        # Mosaico quebrado (4 fotos com destaque 8x2 + 3 laterais 4x1) -> 8 células vazias!
        self.assertEqual(
            simular_preenchimento_grade(12, [(8, 2), (4, 1), (4, 1), (4, 1)]),
            8,
        )

    def test_auditor_header_detecta_orcamento_duplicado(self) -> None:
        html_ruim = """
        <header>
          <a href="#topo">Marca</a>
          <nav>
            <a href="#servicos">Serviços</a>
            <a href="#orcamento">Orçamento</a>
          </nav>
          <a href="#orcamento" class="v3-btn-primary"><span>Orçamento</span></a>
        </header>
        """
        rel = auditar_header_html(html_ruim)
        self.assertFalse(rel.ok)
        self.assertEqual(rel.qtd_orcamento_href, 2)
        self.assertIn("#orcamento", rel.hrefs_duplicados)

        html_bom = """
        <header>
          <a href="#topo">Marca</a>
          <nav>
            <a href="#servicos">Serviços</a>
            <a href="#como-trabalhamos">Como funciona</a>
            <a href="#faq">Dúvidas</a>
          </nav>
          <a href="#orcamento" class="v3-btn-primary"><span>Orçamento</span></a>
        </header>
        """
        rel_ok = auditar_header_html(html_bom)
        self.assertTrue(rel_ok.ok)
        self.assertEqual(rel_ok.qtd_orcamento_href, 1)


class TestTemplatesV3SimetriaEHeaders(unittest.TestCase):
    """Renderiza todos os headers e todas as grades do Motor v3 em todas as combinações de quantidades."""

    @classmethod
    def setUpClass(cls) -> None:
        try:
            from jinja2 import Environment, FileSystemLoader, select_autoescape

            from core.builder import carregar_config_nicho
            from core.builder_v3 import LogoProtection, construir_site_v3
            from core.color_engine import resolver_tema_cores
            from core.dna import obter_dna
            from core.galeria_fixtures_data import obter_facts_e_copy_perfil
            from core.galeria_teste import garantir_fixtures_galeria
            from core.image_processor import ProcessedAssets
            from core.schemas import (
                FAQItem,
                GoogleReview,
                ProcessoItem,
                QualificadorCopy,
                ServicoItem,
                TrustMetric,
            )
            from core.schemas_v3 import ORDENS_V3, SecoesVisiveisV3
        except ImportError as exc:
            raise unittest.SkipTest(f"Dependências do Motor v3 indisponíveis neste ambiente: {exc}")

        cls.env = Environment(
            loader=FileSystemLoader(str(BLOCOS_DIR)),
            autoescape=select_autoescape(["html"]),
        )
        cls.carregar_config_nicho = staticmethod(carregar_config_nicho)
        cls.construir_site_v3 = staticmethod(construir_site_v3)
        cls.LogoProtection = LogoProtection
        cls.resolver_tema_cores = staticmethod(resolver_tema_cores)
        cls.obter_dna = staticmethod(obter_dna)
        cls.obter_facts_e_copy_perfil = staticmethod(obter_facts_e_copy_perfil)
        cls.garantir_fixtures_galeria = staticmethod(garantir_fixtures_galeria)
        cls.ProcessedAssets = ProcessedAssets
        cls.FAQItem = FAQItem
        cls.GoogleReview = GoogleReview
        cls.ProcessoItem = ProcessoItem
        cls.QualificadorCopy = QualificadorCopy
        cls.ServicoItem = ServicoItem
        cls.TrustMetric = TrustMetric
        cls.ORDENS_V3 = ORDENS_V3
        cls.SecoesVisiveisV3 = SecoesVisiveisV3

        cls.facts_base, cls.copy_base = obter_facts_e_copy_perfil("teste-ideal")
        cls.niche_base, cls.niche_dir_base = carregar_config_nicho(
            cls.facts_base.nicho, BASE_DIR / "nichos"
        )
        cls.tema_base = resolver_tema_cores(cls.niche_base)
        cls.dna_base = obter_dna("industrial")

    def _ctx_base(
        self,
        *,
        facts=None,
        copy=None,
        fotos: list[str] | None = None,
        secoes_visiveis=None,
        barra_confianca_exibicao=None,
    ) -> dict:
        f = facts or self.facts_base
        c = copy or self.copy_base
        gal = ["assets/obra_01.webp", "assets/obra_02.webp"] if fotos is None else fotos
        ctx = {
            "dna": self.dna_base,
            "facts": f,
            "niche": self.niche_base,
            "copy": c,
            "assets": self.ProcessedAssets(
                usar_wordmark=True,
                logo_rel_path=None,
                logo_origem="wordmark",
                logo_caminho_absoluto=None,
                hero_rel_path="assets/hero.webp",
                hero_origem="cliente",
                galeria_rel_paths=gal,
            ),
            "theme": self.tema_base,
            "theme_css_vars": self.tema_base.to_css_vars(),
            "json_ld_str": json.dumps({"@context": "https://schema.org", "@type": "LocalBusiness"}),
            "css_href": "styles.css",
            "section_order": self.ORDENS_V3["A"],
            "logo_v3": None,
            "logo_protection": self.LogoProtection(False, "", self.tema_base.surface_alt, None, None),
            "secoes_visiveis": secoes_visiveis or self.SecoesVisiveisV3(),
            "font_face_css": "",
            "google_fonts_fallback_url": "",
            "tem_custom_css": False,
            "custom_head_html": "",
            "custom_body_html": "",
        }
        if barra_confianca_exibicao is not None:
            ctx["barra_confianca_exibicao"] = barra_confianca_exibicao
        return ctx

    def test_todos_os_4_headers_tem_no_maximo_1_orcamento_e_zero_duplicidades(self) -> None:
        headers = (
            "v3/headers/header_classico.html",
            "v3/headers/header_barra_info.html",
            "v3/headers/header_centralizado.html",
            "v3/header_v3.html",
        )
        for tpl_path in headers:
            tpl = self.env.get_template(tpl_path)
            for ver_gal in (True, False):
                for ver_orc in (True, False):
                    for ver_rev in (True, False):
                        sv = self.SecoesVisiveisV3(
                            galeria=ver_gal,
                            qualificador_orcamento=ver_orc,
                            avaliacoes=ver_rev,
                        )
                        html = tpl.render(**self._ctx_base(secoes_visiveis=sv))
                        rel = auditar_header_html(html)
                        self.assertTrue(
                            rel.ok,
                            f"Falha em {tpl_path} (gal={ver_gal}, orc={ver_orc}, rev={ver_rev}): "
                            f"orc={rel.qtd_orcamento_href}, href_dup={rel.hrefs_duplicados}, txt_dup={rel.textos_duplicados}",
                        )
                        if tpl_path != "v3/header_v3.html":
                            esperado = 1 if ver_orc else 0
                            self.assertEqual(
                                rel.qtd_orcamento_href,
                                esperado,
                                f"{tpl_path} deveria ter {esperado} link(s) #orcamento (gal={ver_gal}, orc={ver_orc}).",
                            )
                        else:
                            self.assertEqual(rel.qtd_orcamento_href, 1)

    def test_processo_sem_espaco_vazio_de_1_a_6_etapas(self) -> None:
        tpl = self.env.get_template("v3/process_v3.html")
        for qtd in range(1, 7):
            passos = [
                self.ProcessoItem.model_construct(
                    titulo=f"Etapa {i}",
                    descricao=f"Descrição técnica da etapa {i} do atendimento.",
                )
                for i in range(1, qtd + 1)
            ]
            copy_mod = self.copy_base.model_copy(update={"como_trabalhamos": passos})
            html = tpl.render(**self._ctx_base(copy=copy_mod))
            falhas = auditar_simetria_grades_html(html)
            self.assertEqual(falhas, [], f"process_v3 falhou com {qtd} etapas: {falhas}")

    def test_barra_confianca_sem_espaco_vazio_de_1_a_4_cards(self) -> None:
        tpl = self.env.get_template("v3/trust_v3.html")
        for qtd in range(1, 5):
            itens = [
                self.TrustMetric.model_construct(
                    valor=f"Item {i}",
                    rotulo=f"Detalhe {i}",
                    icone="check-circle",
                )
                for i in range(1, qtd + 1)
            ]
            html = tpl.render(**self._ctx_base(barra_confianca_exibicao=itens))
            falhas = auditar_simetria_grades_html(html)
            self.assertEqual(falhas, [], f"trust_v3 falhou com {qtd} cards: {falhas}")

    def test_servicos_grade_bento_e_legado_sem_card_orfao_de_1_a_7_servicos(self) -> None:
        templates = (
            "v3/servicos/servicos_grade.html",
            "v3/servicos/servicos_bento.html",
            "v3/services_v3.html",
        )
        for tpl_path in templates:
            tpl = self.env.get_template(tpl_path)
            for qtd in range(1, 8):
                servicos = [
                    self.ServicoItem.model_construct(
                        titulo=f"Serviço {i}",
                        descricao=f"Execução técnica sob medida do serviço {i}.",
                        destaque_tecnico="Garantia direta",
                        icone="wrench",
                    )
                    for i in range(1, qtd + 1)
                ]
                copy_mod = self.copy_base.model_copy(update={"servicos": servicos})
                html = tpl.render(**self._ctx_base(copy=copy_mod))
                falhas = auditar_simetria_grades_html(html)
                self.assertEqual(falhas, [], f"{tpl_path} falhou com {qtd} serviços: {falhas}")

    def test_galerias_sem_buracos_vazios_de_1_a_12_fotos_inclusive_expandido(self) -> None:
        templates = (
            "v3/galerias/galeria_mosaico.html",
            "v3/galerias/galeria_destaque_miniaturas.html",
            "v3/gallery_v3.html",
        )
        for tpl_path in templates:
            tpl = self.env.get_template(tpl_path)
            for qtd in range(1, 13):
                fotos = [f"assets/obra_{i:02d}.webp" for i in range(1, qtd + 1)]
                html = tpl.render(**self._ctx_base(fotos=fotos))
                falhas = auditar_simetria_grades_html(html)
                self.assertEqual(falhas, [], f"{tpl_path} falhou com {qtd} fotos (inicial): {falhas}")

                # No mosaico, testa também o estado expandido no celular (removendo `hidden`)
                if tpl_path == "v3/galerias/galeria_mosaico.html":
                    html_expandido = html.replace("hidden sm:block", "block")
                    falhas_exp = auditar_simetria_grades_html(html_expandido)
                    self.assertEqual(
                        falhas_exp,
                        [],
                        f"galeria_mosaico falhou com {qtd} fotos (expandido no celular): {falhas_exp}",
                    )

    def test_avaliacoes_sem_card_orfao_de_1_a_7_depoimentos(self) -> None:
        templates = (
            "v3/avaliacoes/avaliacoes_grade.html",
            "v3/avaliacoes/avaliacoes_faixa_citacao.html",
            "v3/reviews_v3.html",
        )
        for tpl_path in templates:
            tpl = self.env.get_template(tpl_path)
            for qtd in range(1, 8):
                revs = [
                    self.GoogleReview(
                        autor=f"Cliente {i}",
                        nota=5,
                        texto=f"Serviço excelente e entrega pontual no pedido {i}.",
                        data_relativa="há 1 mês",
                    )
                    for i in range(1, qtd + 1)
                ]
                facts_mod = self.facts_base.model_copy(update={"avaliacoes_reais": revs})
                html = tpl.render(**self._ctx_base(facts=facts_mod))
                falhas = auditar_simetria_grades_html(html)
                self.assertEqual(falhas, [], f"{tpl_path} falhou com {qtd} avaliações: {falhas}")

    def test_qualificadores_hero_mosaico_e_rodapes_sem_espacos_vazios(self) -> None:
        # 1) Qualificadores com 2, 3, 4 e 5 opções por etapa
        for tpl_path in ("v3/qualificadores/qualificador_etapas.html", "v3/qualifier_v3.html"):
            tpl = self.env.get_template(tpl_path)
            for qtd_op in (2, 3, 4, 5):
                q_mod = self.QualificadorCopy.model_construct(
                    titulo=self.copy_base.qualificador.titulo,
                    subtitulo=self.copy_base.qualificador.subtitulo,
                    etapa1_pergunta="Qual serviço?",
                    etapa1_opcoes=[f"Opção A{i}" for i in range(1, qtd_op + 1)],
                    etapa1_opcao_indeciso="Preciso de ajuda",
                    etapa2_pergunta="Qual porte?",
                    etapa2_opcoes=[f"Porte B{i}" for i in range(1, qtd_op + 1)],
                    etapa2_opcao_indeciso="Não sei medir",
                    etapa3_pergunta="Seu bairro?",
                    cta_label="Enviar no WhatsApp",
                )
                copy_mod = self.copy_base.model_copy(update={"qualificador": q_mod})
                html = tpl.render(**self._ctx_base(copy=copy_mod))
                falhas = auditar_simetria_grades_html(html)
                self.assertEqual(falhas, [], f"{tpl_path} falhou com {qtd_op} opções: {falhas}")

        # 2) Hero mosaico com 1 e 2 fotos extras
        tpl_hero = self.env.get_template("v3/heroes/hero_mosaico_obra.html")
        for qtd_fotos in (1, 2, 4):
            fotos = [f"assets/obra_{i:02d}.webp" for i in range(1, qtd_fotos + 1)]
            html_h = tpl_hero.render(**self._ctx_base(fotos=fotos))
            self.assertEqual(auditar_simetria_grades_html(html_h), [])

        # 3) Rodapés com mapa ligado e desligado
        for tpl_path in ("v3/rodapes/rodape_compacto_direto.html", "v3/rodapes/rodape_mapa_dividido.html"):
            tpl_rod = self.env.get_template(tpl_path)
            for ver_mapa in (True, False):
                sv = self.SecoesVisiveisV3(mapa=ver_mapa)
                html_r = tpl_rod.render(**self._ctx_base(secoes_visiveis=sv))
                falhas_r = auditar_simetria_grades_html(html_r)
                self.assertEqual(falhas_r, [], f"{tpl_path} falhou com mapa={ver_mapa}: {falhas_r}")

    def test_build_completo_v3_sem_ia_passa_auditoria_header_grades_e_higiene(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pastas = self.garantir_fixtures_galeria(base_dir=root, force=True)
            client_dir = pastas["teste-ideal"]

            def _fake_css(_tokens: Path, out_css: Path, **_kwargs) -> int:
                out_css.write_text("/* stub */\nbody{color:var(--ink);}\n", encoding="utf-8")
                return out_css.stat().st_size

            for hid in ("header_classico", "header_barra_info", "header_centralizado"):
                dist_dir = root / "dist" / hid
                self.construir_site_v3(
                    self.facts_base,
                    self.niche_base,
                    client_dir=client_dir,
                    niche_dir=self.niche_dir_base,
                    base_dir=BASE_DIR,
                    pasta_entrada=client_dir.parent,
                    pasta_cache=root / "cache",
                    pasta_blocos=BLOCOS_DIR,
                    dist_dir=dist_dir,
                    dna_override="editorial",
                    header_override=hid,
                    sem_ia=True,
                    usar_rembg=False,
                    copy_override=self.copy_base,
                    css_compiler=_fake_css,
                )
                html = (dist_dir / "index.html").read_text(encoding="utf-8")
                rel_h = auditar_header_html(html)
                self.assertTrue(rel_h.ok, f"Build completo com {hid} falhou no header: {rel_h}")
                self.assertEqual(rel_h.qtd_orcamento_href, 1)
                falhas_g = auditar_simetria_grades_html(html)
                self.assertEqual(falhas_g, [], f"Build completo com {hid} deixou grade assimétrica: {falhas_g}")

        # Limite de 500 linhas em todos os arquivos tocados
        for rel in (
            "core/layout_simetria.py",
            "tests/test_layout_simetria_e_headers.py",
            "blocos/v3/headers/header_classico.html",
            "blocos/v3/headers/header_barra_info.html",
            "blocos/v3/headers/header_centralizado.html",
            "blocos/v3/header_v3.html",
            "blocos/v3/process_v3.html",
            "blocos/v3/trust_v3.html",
            "blocos/v3/servicos/servicos_grade.html",
            "blocos/v3/servicos/servicos_bento.html",
            "blocos/v3/services_v3.html",
            "blocos/v3/galerias/galeria_mosaico.html",
            "blocos/v3/galerias/galeria_destaque_miniaturas.html",
            "blocos/v3/gallery_v3.html",
            "blocos/v3/avaliacoes/avaliacoes_grade.html",
            "blocos/v3/avaliacoes/avaliacoes_faixa_citacao.html",
            "blocos/v3/reviews_v3.html",
            "blocos/v3/qualificadores/qualificador_etapas.html",
            "blocos/v3/qualifier_v3.html",
            "blocos/v3/rodapes/rodape_compacto_direto.html",
            "blocos/v3/rodapes/rodape_mapa_dividido.html",
        ):
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


if __name__ == "__main__":
    unittest.main()

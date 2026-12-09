"""Testes automatizados da V2 — MT 1.2: Rótulos e navegação 100% dirigidos pelo nicho."""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, select_autoescape

from core.builder_v3 import LogoProtection
from core.color_engine import resolver_tema_cores
from core.dna import obter_dna
from core.image_processor import ProcessedAssets
from core.schemas import ClientFacts, GoogleReview, NicheConfig, SiteCopyAI
from core.schemas_v3 import ORDENS_V3

BASE_DIR = Path(__file__).resolve().parent.parent
BLOCOS_DIR = BASE_DIR / "blocos"


def _criar_niche_climatizacao() -> NicheConfig:
    return NicheConfig.model_validate(
        {
            "nicho": "climatizacao",
            "nome_exibicao": "Climatização e Ar-Condicionado",
            "schema_org_type": "HVACBusiness",
            "icone_wordmark": "sun",
            "paleta_padrao": "gelo_azul",
            "paletas": {
                "gelo_azul": {
                    "nome": "Azul Técnico",
                    "brand": "#0369A1",
                    "brand_ink": "#FFFFFF",
                    "accent": "#F59E0B",
                    "accent_ink": "#111827",
                    "surface": "#F8FAFC",
                    "surface_alt": "#FFFFFF",
                    "ink": "#0F172A",
                    "muted": "#475569",
                    "border": "#E2E8F0",
                }
            },
            "fontes": {
                "display": "Archivo",
                "body": "Public Sans",
                "google_fonts_url": "https://fonts.googleapis.com/css2?family=Archivo:wght@600;700&family=Public+Sans:wght@400;600&display=swap",
            },
            "radius": "0.5rem",
            "blocos_ativos": [
                "header",
                "hero",
                "trust_bar",
                "services",
                "process",
                "gallery",
                "qualifier",
                "reviews",
                "faq",
                "location_footer",
            ],
            "qualificador_padrao": {
                "etapa1_opcoes": ["Split Inverter", "Cassete", "Piso Teto", "Higienização"],
                "etapa1_opcao_indeciso": "Não sei qual aparelho escolher",
                "etapa2_opcoes": ["Até 12.000 BTUs", "18.000 a 24.000 BTUs", "Acima de 30.000 BTUs"],
                "etapa2_opcao_indeciso": "Não sei os BTUs ideais",
            },
            "labels": {
                "nav_servicos": "Soluções",
                "nav_galeria": "Instalações",
                "nav_orcamento": "Cotação",
                "nav_faq": "Perguntas",
                "servicos_eyebrow": "Especialidades em climatização",
                "servicos_subtitulo_grid": "Instalação e manutenção de ar-condicionado em {cidade} - {uf}.",
                "servicos_subtitulo_editorial": "Projetos de climatização sob medida em {cidade} - {uf}.",
                "servicos_card_sem_foto_titulo": "Atendimento técnico especializado",
                "servicos_card_sem_foto_desc": "Dimensionamento térmico do ambiente antes de fechar o serviço.",
                "process_eyebrow": "Etapas do atendimento",
                "process_titulo": "Do dimensionamento à instalação agendada",
                "galeria_eyebrow": "Instalações entregues",
                "galeria_titulo": "Projetos concluídos em {cidade}",
                "galeria_unidade": "em campo",
                "galeria_alt_prefixo": "Instalação realizada por",
                "reviews_eyebrow": "Opiniões no Google",
                "reviews_titulo": "Clientes satisfeitos em {cidade}",
                "faq_eyebrow": "Perguntas frequentes",
                "faq_titulo": "Dúvidas antes de agendar",
                "faq_subtitulo": "Prazos, garantia e manutenção preventiva em {cidade}.",
                "cta_whatsapp_padrao": "Olá, {empresa}! Vim pelo site e preciso de orçamento para ar-condicionado.",
                "cta_whatsapp_footer": "Olá, {empresa}! Quero agendar uma visita técnica.",
            },
        }
    )


def _criar_facts_e_copy_climatizacao() -> tuple[ClientFacts, SiteCopyAI]:
    facts = ClientFacts(
        slug="clima-sul",
        nicho="climatizacao",
        nome_empresa="ClimaSul Engenharia",
        whatsapp_e164="5511999998888",
        telefone_exibicao="(11) 99999-8888",
        cidade="Sorocaba",
        uf="SP",
        bairro="Campolim",
        endereco_completo="Av. Barão de Tatuí, 450 - Sorocaba/SP",
        horario_funcionamento="Seg a Sex: 8h às 18h",
        nota_google=4.9,
        total_avaliacoes=42,
        servicos_brutos=["Instalação Split Inverter", "Limpeza Química", "PMOC"],
        avaliacoes_reais=[
            GoogleReview(
                autor="Marcos Tavares",
                nota=5,
                texto="Instalação limpa com bomba de vácuo e acabamento impecável no apartamento.",
                data_relativa="há 2 semanas",
            )
        ],
    )
    copy = SiteCopyAI.model_validate(
        {
            "layout": {
                "hero_variant": "hero_split",
                "services_variant": "services_grid",
                "paleta_preferida": "gelo_azul",
            },
            "seo": {
                "title": "ClimaSul Engenharia — Ar-Condicionado em Sorocaba",
                "description": "Instalação e higienização de ar-condicionado Split e Inverter em Sorocaba com garantia técnica.",
            },
            "hero": {
                "eyebrow": "Climatização em Sorocaba",
                "headline": "Ar-condicionado instalado com padrão técnico",
                "subheadline": "Dimensionamento correto em BTUs, tubulação de cobre e atendimento rápido em Sorocaba.",
                "cta_label": "Simular Cotação Grátis",
            },
            "barra_confianca": [
                {"valor": "4.9 ★", "rotulo": "Nota no Google", "icone": "award"},
                {"valor": "100%", "rotulo": "Cobre virgem", "icone": "shield-check"},
                {"valor": "12 meses", "rotulo": "Garantia instalação", "icone": "clock"},
            ],
            "servicos_titulo": "Serviços para residências e clínicas",
            "servicos": [
                {
                    "titulo": "Instalação Split Inverter",
                    "descricao": "Instalação completa seguindo especificações do fabricante com teste de estanqueidade.",
                    "destaque_tecnico": "Teste com bomba de vácuo",
                    "icone": "sun",
                },
                {
                    "titulo": "Higienização Completa",
                    "descricao": "Limpeza técnica profunda de evaporadora, turbina e bandeja com bactericida.",
                    "destaque_tecnico": "Ar mais saudável e econômico",
                    "icone": "sparkles",
                },
                {
                    "titulo": "Manutenção Preventiva",
                    "descricao": "Revisão elétrica, carga de fluido refrigerante e plano PMOC para empresas.",
                    "destaque_tecnico": "Atendimento agendado em horas",
                    "icone": "wrench",
                },
            ],
            "como_trabalhamos": [
                {"titulo": "Avaliação do ambiente", "descricao": "Calculamos a carga térmica certa para cada cômodo."},
                {"titulo": "Instalação padronizada", "descricao": "Equipe própria com ferramental completo e limpeza."},
                {"titulo": "Testes e entrega", "descricao": "Conferência de pressão, dreno e entrega com garantia."},
            ],
            "qualificador": {
                "titulo": "Solicite sua cotação em 3 passos",
                "subtitulo": "Escolha o serviço e o porte do ambiente para agilizar o atendimento.",
                "etapa1_pergunta": "Qual serviço você precisa?",
                "etapa1_opcoes": ["Split Inverter", "Higienização", "Manutenção", "PMOC"],
                "etapa1_opcao_indeciso": "Não sei qual serviço escolher",
                "etapa2_pergunta": "Qual a capacidade aproximada?",
                "etapa2_opcoes": ["Até 12.000 BTUs", "18.000 a 24.000 BTUs", "Acima de 30.000 BTUs"],
                "etapa2_opcao_indeciso": "Não sei os BTUs ideais",
                "etapa3_pergunta": "Em qual bairro de Sorocaba?",
                "cta_label": "Enviar no WhatsApp",
            },
            "faq": [
                {
                    "pergunta": "Vocês fazem teste com bomba de vácuo?",
                    "resposta": "Sim, todas as instalações novas passam por processo de vácuo e conferência antes da partida.",
                },
                {
                    "pergunta": "Qual o prazo de garantia do serviço?",
                    "resposta": "Oferecemos doze meses de garantia na mão de obra e vedações conforme termo entregue no local.",
                },
                {
                    "pergunta": "Atendem apartamentos em condomínio?",
                    "resposta": "Sim, seguimos horários de condomínio e normas de segurança para área técnica e fachadas.",
                },
                {
                    "pergunta": "Como calcular os BTUs do ambiente?",
                    "resposta": "Consideramos metragem, incidência solar e número de pessoas durante a orientação inicial.",
                },
            ],
            "cta_final": {
                "headline": "Agende sua instalação com equipe própria",
                "subtext": "Atendimento técnico em Sorocaba sem dor de cabeça e com garantia documentada.",
                "cta_label": "Falar no WhatsApp",
            },
        }
    )
    return facts, copy


class TestV2NicheLabels(unittest.TestCase):
    def test_niche_config_retrocompativel_sem_bloco_labels_e_serralheria_com_labels(self) -> None:
        raw_serralheria = json.loads(
            (BASE_DIR / "nichos" / "serralheria" / "config.json").read_text(encoding="utf-8")
        )
        cfg_serralheria = NicheConfig.model_validate(raw_serralheria)
        self.assertEqual(cfg_serralheria.labels.nav_galeria, "Obras")
        self.assertEqual(cfg_serralheria.labels.galeria_eyebrow, "Obras realizadas")

        sem_labels = dict(raw_serralheria)
        sem_labels.pop("labels", None)
        cfg_legado = NicheConfig.model_validate(sem_labels)
        self.assertEqual(cfg_legado.labels.nav_servicos, "Serviços")
        self.assertEqual(cfg_legado.labels.faq_eyebrow, "Dúvidas frequentes")

    def test_nicho_sintetico_climatizacao_nao_vaza_vocabulario_de_serralheria(self) -> None:
        niche = _criar_niche_climatizacao()
        facts, copy = _criar_facts_e_copy_climatizacao()
        tema = resolver_tema_cores(niche, paleta_preferida="gelo_azul")
        dna = obter_dna("industrial")
        env = Environment(
            loader=FileSystemLoader(str(BLOCOS_DIR)),
            autoescape=select_autoescape(["html"]),
        )
        template = env.get_template("v3/site_v3.html")

        for srv_tpl, galeria, hero_rel in (
            ("v3/servicos/servicos_grade.html", ["assets/obra_01.webp", "assets/obra_02.webp"], "assets/hero.webp"),
            ("v3/servicos/servicos_bento.html", [], None),
        ):
            html = template.render(
                dna=dna,
                facts=facts,
                niche=niche,
                copy=copy,
                assets=ProcessedAssets(
                    usar_wordmark=True,
                    logo_rel_path=None,
                    logo_origem="wordmark",
                    logo_caminho_absoluto=None,
                    hero_rel_path=hero_rel,
                    hero_origem="cliente" if hero_rel else "nenhuma",
                    galeria_rel_paths=galeria,
                ),
                theme=tema,
                theme_css_vars=tema.to_css_vars(),
                json_ld_str=json.dumps({"@context": "https://schema.org", "@type": niche.schema_org_type}),
                css_href="styles.css",
                section_order=ORDENS_V3["A"],
                header_template_v3="v3/headers/header_classico.html",
                hero_template_v3="v3/heroes/hero_dividido.html",
                servicos_template_v3=srv_tpl,
                galeria_template_v3="v3/galerias/galeria_mosaico.html",
                qualificador_template_v3="v3/qualificadores/qualificador_etapas.html",
                avaliacoes_template_v3="v3/avaliacoes/avaliacoes_grade.html",
                rodape_template_v3="v3/rodapes/rodape_mapa_dividido.html",
                logo_v3=None,
                logo_protection=LogoProtection(False, "", tema.surface_alt, None, None),
                font_face_css="",
                google_fonts_fallback_url="",
                tem_custom_css=False,
                custom_head_html="",
                custom_body_html="",
            )

            # Termos de serralheria não podem vazar em nenhum trecho
            for termo_proibido in (
                "oficina",
                "Obras realizadas",
                "Obra executada",
                "instalação na obra",
                "galpões",
                "Antes de pedir seu orçamento",
            ):
                self.assertNotIn(
                    termo_proibido,
                    html,
                    f"Termo proibido '{termo_proibido}' vazou em {srv_tpl} para nicho climatizacao.",
                )

            # Rótulos do nicho devem aparecer com placeholders resolvidos
            self.assertIn("Soluções", html)
            self.assertIn("Instalações", html)
            self.assertIn("Cotação", html)
            self.assertIn("Perguntas", html)
            self.assertIn("Especialidades em climatização", html)
            self.assertIn("Instalação e manutenção de ar-condicionado em Sorocaba - SP.", html)
            self.assertIn("Etapas do atendimento", html)
            self.assertIn("Do dimensionamento à instalação agendada", html)
            self.assertIn("Opiniões no Google", html)
            self.assertIn("Clientes satisfeitos em Sorocaba", html)
            self.assertIn("Dúvidas antes de agendar", html)
            self.assertIn("Prazos, garantia e manutenção preventiva em Sorocaba.", html)

            msg_float = quote("Olá, ClimaSul Engenharia! Vim pelo site e preciso de orçamento para ar-condicionado.")
            msg_footer = quote("Olá, ClimaSul Engenharia! Quero agendar uma visita técnica.")
            self.assertIn(msg_float, html)
            self.assertIn(msg_footer, html)

            if galeria:
                self.assertIn("Instalações entregues", html)
                self.assertIn("Projetos concluídos em Sorocaba", html)
                self.assertIn("2 fotos reais em campo", html)
                self.assertIn("Instalação realizada por ClimaSul Engenharia — foto 1", html)
                self.assertIn("Instalação realizada por ClimaSul Engenharia em Sorocaba", html)
            else:
                self.assertNotIn('id="galeria"', html)

    def test_arquivos_mt12_respeitam_limite_500_linhas(self) -> None:
        for rel in (
            "core/schemas.py",
            "nichos/serralheria/config.json",
            "blocos/v3/headers/header_classico.html",
            "blocos/v3/servicos/servicos_grade.html",
            "blocos/v3/servicos/servicos_bento.html",
            "blocos/v3/process_v3.html",
            "blocos/v3/galerias/galeria_mosaico.html",
            "blocos/v3/avaliacoes/avaliacoes_grade.html",
            "blocos/v3/faq_v3.html",
            "blocos/v3/rodapes/rodape_mapa_dividido.html",
            "blocos/v3/site_v3.html",
            "tests/test_v2_niche_labels.py",
        ):
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


if __name__ == "__main__":
    unittest.main()

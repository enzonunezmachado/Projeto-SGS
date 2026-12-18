"""Perfis realistas de nichos reais do SGS para o Combinador Visual (`gerar_catalogo.py`)."""

from __future__ import annotations

import base64
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core.builder import carregar_config_nicho
from core.color_engine import resolver_tema_cores
from core.copy_sanitizer import sanitizar_payload
from core.dna import VisualDNA, montar_css_vars_v3, obter_dna, resolver_tema_dna
from core.image_processor import ProcessedAssets
from core.schemas import ClientFacts, GoogleReview, NicheConfig, SiteCopyAI


@dataclass(frozen=True)
class PerfilCombinadorSpec:
    """Especificação de um nicho/paleta real exibido no Combinador Visual."""

    id: str
    rotulo: str
    nicho: str
    dna_id: str
    paleta: str
    dados_cliente: dict[str, Any]
    copy_parcial: dict[str, Any]
    hero_fallback_url: str
    galeria_fallback_urls: tuple[str, ...]
    pasta_fotos_local: str = ""


PERFIS_COMBINADOR: tuple[PerfilCombinadorSpec, ...] = (
    PerfilCombinadorSpec(
        id="serralheria_industrial",
        rotulo="Serralheria · Industrial (Grafite & Laranja)",
        nicho="serralheria",
        dna_id="industrial",
        paleta="aco_laranja",
        pasta_fotos_local="entrada/serralheria-forjasul-24-horas-zona-sul/fotos",
        hero_fallback_url="https://picsum.photos/seed/sgs-serralheria-hero/1400/900",
        galeria_fallback_urls=(
            "https://picsum.photos/seed/sgs-serralheria-01/1000/750",
            "https://picsum.photos/seed/sgs-serralheria-02/1000/750",
            "https://picsum.photos/seed/sgs-serralheria-03/1000/750",
            "https://picsum.photos/seed/sgs-serralheria-04/1000/750",
        ),
        dados_cliente={
            "slug": "preview-serralheria",
            "nicho": "serralheria",
            "nome_empresa": "Serralheria Aço Forte",
            "whatsapp_e164": "5519998765432",
            "telefone_exibicao": "(19) 99876-5432",
            "cidade": "Campinas",
            "uf": "SP",
            "bairro": "Jardim Chapadão",
            "endereco_completo": "Av. Andrade Neves, 1420 - Jardim Chapadão, Campinas - SP",
            "horario_funcionamento": "Seg a Sex: 08h às 18h · Sáb: 08h às 12h",
            "nota_google": 4.9,
            "total_avaliacoes": 148,
            "anos_experiencia": 15,
            "instagram_url": "https://www.instagram.com/serralheriaacoforte",
            "facebook_url": "https://www.facebook.com/serralheriaacoforte",
            "email_contato": "orcamento@acoforte.com.br",
            "servicos_brutos": [
                "Portões Automáticos",
                "Estruturas Metálicas",
                "Coberturas em Policarbonato",
                "Grades e Corrimãos",
                "Mezaninos Industriais",
                "Escadas Metálicas",
            ],
        },
        copy_parcial={
            "hero": {
                "eyebrow": "Serralheria em Campinas - SP",
                "headline": "Portões e Estruturas Metálicas Sob Medida",
                "subheadline": "Fabricação própria em aço galvanizado com solda reforçada, pintura eletrostática e visita técnica agendada em Campinas.",
                "cta_label": "Simular Orçamento Grátis",
            },
            "servicos_titulo": "Especialidades da Serralheria",
            "servicos": [
                {
                    "titulo": "Portões Automáticos",
                    "descricao": "Basculantes, deslizantes e pivotantes fabricados em tubo galvanizado com motor rápido e trava de segurança.",
                    "destaque_tecnico": "Aço galvanizado reforçado",
                    "icone": "shield",
                },
                {
                    "titulo": "Estruturas Metálicas",
                    "descricao": "Galpões, mezaninos e reforços estruturais executados sob projeto técnico com nivelamento preciso.",
                    "destaque_tecnico": "Solda MIG certificada",
                    "icone": "building-2",
                },
                {
                    "titulo": "Coberturas e Toldos",
                    "descricao": "Coberturas em policarbonato alveolar, compacto ou telha termoacústica para garagens e áreas gourmet.",
                    "destaque_tecnico": "Proteção UV e vedação",
                    "icone": "sun",
                },
                {
                    "titulo": "Grades e Corrimãos",
                    "descricao": "Grades de proteção, guarda-corpos e corrimãos sob medida seguindo padrões residenciais e comerciais.",
                    "destaque_tecnico": "Pintura eletrostática",
                    "icone": "ruler",
                },
                {
                    "titulo": "Escadas Metálicas",
                    "descricao": "Escadas retas, em L ou espinha de peixe com degraus antiderrapantes e acabamento industrial limpo.",
                    "destaque_tecnico": "Medição técnica no local",
                    "icone": "wrench",
                },
                {
                    "titulo": "Manutenção e Reforço",
                    "descricao": "Troca de cabos de aço, roldanas, dobradiças pesadas e recuperação estrutural de portões antigos.",
                    "destaque_tecnico": "Atendimento ágil local",
                    "icone": "check-circle",
                },
            ],
            "cta_final": {
                "headline": "Precisa de um orçamento sem enrolação?",
                "subtext": "Envie as medidas aproximadas ou agende uma visita técnica direta com a oficina em Campinas e região.",
                "cta_label": "Chamar no WhatsApp",
            },
        },
    ),
    PerfilCombinadorSpec(
        id="marcenaria_editorial",
        rotulo="Marcenaria · Editorial (Marfim & Nogueira)",
        nicho="marcenaria",
        dna_id="editorial",
        paleta="nogueira_carvalho",
        hero_fallback_url="https://picsum.photos/seed/sgs-marcenaria-hero/1400/900",
        galeria_fallback_urls=(
            "https://picsum.photos/seed/sgs-marcenaria-01/1000/750",
            "https://picsum.photos/seed/sgs-marcenaria-02/1000/750",
            "https://picsum.photos/seed/sgs-marcenaria-03/1000/750",
            "https://picsum.photos/seed/sgs-marcenaria-04/1000/750",
        ),
        dados_cliente={
            "slug": "preview-marcenaria",
            "nicho": "marcenaria",
            "nome_empresa": "Ateliê Nogueira Planejados",
            "whatsapp_e164": "5511994421800",
            "telefone_exibicao": "(11) 99442-1800",
            "cidade": "São Paulo",
            "uf": "SP",
            "bairro": "Vila Mariana",
            "endereco_completo": "Rua Domingos de Morais, 2180 - Vila Mariana, São Paulo - SP",
            "horario_funcionamento": "Seg a Sex: 09h às 18h · Sáb: 09h às 13h",
            "nota_google": 5.0,
            "total_avaliacoes": 94,
            "anos_experiencia": 12,
            "instagram_url": "https://www.instagram.com/atelienogueiraplanejados",
            "email_contato": "projetos@atelienogueira.com.br",
            "servicos_brutos": [
                "Cozinhas Planejadas",
                "Closets e Dormitórios",
                "Painéis Ripados e Salas",
                "Banheiros e Lavabos",
                "Home Office Sob Medida",
                "Marcenaria Comercial",
            ],
        },
        copy_parcial={
            "hero": {
                "eyebrow": "Marcenaria em São Paulo - SP",
                "headline": "Móveis Planejados com Acabamento Fino",
                "subheadline": "Marcenaria própria com MDF de alta densidade, ferragens com amortecimento e entrega pontual acordada em contrato.",
                "cta_label": "Solicitar Orçamento",
            },
            "servicos_titulo": "Ambientes Sob Medida",
            "servicos": [
                {
                    "titulo": "Cozinhas Planejadas",
                    "descricao": "Armários superiores, torres quentes e ilhas com corrediças telescópicas e proteção contra umidade.",
                    "destaque_tecnico": "MDF naval resistente",
                    "icone": "home",
                },
                {
                    "titulo": "Closets e Dormitórios",
                    "descricao": "Divisórias inteligentes, portas de correr alinhadas, iluminação embutida e gavetas organizadoras.",
                    "destaque_tecnico": "Ferragens com amortecimento",
                    "icone": "ruler",
                },
                {
                    "titulo": "Salas e Painéis Ripados",
                    "descricao": "Racks suspensos, estantes sob medida e painéis ripados com passagem oculta para fiação e som.",
                    "destaque_tecnico": "Corte preciso sem emendas",
                    "icone": "sparkles",
                },
                {
                    "titulo": "Home Office e Estúdios",
                    "descricao": "Bancadas ergonômicas, nichos aéreos e armários funcionais desenhados para a rotina do imóvel.",
                    "destaque_tecnico": "Projeto 3D detalhado",
                    "icone": "building-2",
                },
                {
                    "titulo": "Banheiros e Lavabos",
                    "descricao": "Gabinetes suspensos e espelheiras com vedação nas bordas e acabamento pensado para áreas úmidas.",
                    "destaque_tecnico": "Fita de borda vedada",
                    "icone": "shield",
                },
                {
                    "titulo": "Lojas e Consultórios",
                    "descricao": "Balcões de recepção, expositores e mobiliário corporativo alinhado à identidade do negócio.",
                    "destaque_tecnico": "Montagem limpa agendada",
                    "icone": "award",
                },
            ],
            "cta_final": {
                "headline": "Vamos tirar seu projeto do papel?",
                "subtext": "Envie a planta ou medidas aproximadas e receba orientação direta do marceneiro sem compromisso.",
                "cta_label": "Falar com a Marcenaria",
            },
        },
    ),
    PerfilCombinadorSpec(
        id="climatizacao_tecnica",
        rotulo="Climatização · Grade Técnica (Azul Técnico)",
        nicho="climatizacao",
        dna_id="grade_tecnica",
        paleta="azul_climatizacao",
        hero_fallback_url="https://picsum.photos/seed/sgs-climatizacao-hero/1400/900",
        galeria_fallback_urls=(
            "https://picsum.photos/seed/sgs-climatizacao-01/1000/750",
            "https://picsum.photos/seed/sgs-climatizacao-02/1000/750",
            "https://picsum.photos/seed/sgs-climatizacao-03/1000/750",
            "https://picsum.photos/seed/sgs-climatizacao-04/1000/750",
        ),
        dados_cliente={
            "slug": "preview-climatizacao",
            "nicho": "climatizacao",
            "nome_empresa": "ClimaSul Engenharia Térmica",
            "whatsapp_e164": "5541996123344",
            "telefone_exibicao": "(41) 99612-3344",
            "cidade": "Curitiba",
            "uf": "PR",
            "bairro": "Batel",
            "endereco_completo": "Av. do Batel, 1550 - Batel, Curitiba - PR",
            "horario_funcionamento": "Seg a Sex: 08h às 19h · Sáb: 08h às 14h",
            "nota_google": 4.9,
            "total_avaliacoes": 212,
            "anos_experiencia": 11,
            "instagram_url": "https://www.instagram.com/climasultermica",
            "email_contato": "atendimento@climasul.com.br",
            "servicos_brutos": [
                "Instalação de Split Inverter",
                "Higienização Completa",
                "Manutenção Corretiva",
                "Infraestrutura de Cobre",
                "Contratos PMOC",
                "Sistemas Multi-Split",
            ],
        },
        copy_parcial={
            "hero": {
                "eyebrow": "Climatização em Curitiba - PR",
                "headline": "Instalação e Manutenção de Ar-Condicionado",
                "subheadline": "Equipe técnica credenciada com bomba de vácuo, tubulação em cobre padrão fábrica e garantia documentada.",
                "cta_label": "Agendar Visita Técnica",
            },
            "servicos_titulo": "Serviços Técnicos de Climatização",
            "servicos": [
                {
                    "titulo": "Instalação Split Inverter",
                    "descricao": "Instalação completa seguindo normas do fabricante com teste de estanqueidade e vácuo no sistema.",
                    "destaque_tecnico": "Preserva garantia de fábrica",
                    "icone": "wrench",
                },
                {
                    "titulo": "Higienização Sem Sujeira",
                    "descricao": "Limpeza profunda de serpentina, turbina e dreno com bolsa coletora e bactericida aprovado.",
                    "destaque_tecnico": "Ar limpo e econômico",
                    "icone": "sparkles",
                },
                {
                    "titulo": "Diagnóstico e Conserto",
                    "descricao": "Identificação precisa de vazamentos, placas eletrônicas, capacitores e recarga técnica de fluido.",
                    "destaque_tecnico": "Laudo claro antes do reparo",
                    "icone": "shield",
                },
                {
                    "titulo": "Infraestrutura para Obras",
                    "descricao": "Passagem de tubulação de cobre, cabeamento PP e dreno embutido durante a reforma ou construção.",
                    "destaque_tecnico": "Cobre com isolamento térmico",
                    "icone": "ruler",
                },
                {
                    "titulo": "Contratos PMOC Empresas",
                    "descricao": "Plano mensal de manutenção preventiva com ART e relatórios para clínicas, lojas e escritórios.",
                    "destaque_tecnico": "Conformidade sanitária",
                    "icone": "check-circle",
                },
                {
                    "titulo": "Multi-Split e Cassete",
                    "descricao": "Dimensionamento de carga térmica (BTUs) e instalação de sistemas comerciais de alto rendimento.",
                    "destaque_tecnico": "Cálculo térmico preciso",
                    "icone": "building-2",
                },
            ],
            "cta_final": {
                "headline": "Precisa instalar ou revisar seu aparelho?",
                "subtext": "Chame nossa equipe técnica em Curitiba para receber orçamento objetivo e agendar o melhor horário.",
                "cta_label": "Agendar pelo WhatsApp",
            },
        },
    ),
    PerfilCombinadorSpec(
        id="marmoraria_clean",
        rotulo="Marmoraria · Clean Moderno (Ardósia & Bronze)",
        nicho="marmoraria",
        dna_id="clean",
        paleta="ardosia_bronze",
        hero_fallback_url="https://picsum.photos/seed/sgs-marmoraria-hero/1400/900",
        galeria_fallback_urls=(
            "https://picsum.photos/seed/sgs-marmoraria-01/1000/750",
            "https://picsum.photos/seed/sgs-marmoraria-02/1000/750",
            "https://picsum.photos/seed/sgs-marmoraria-03/1000/750",
            "https://picsum.photos/seed/sgs-marmoraria-04/1000/750",
        ),
        dados_cliente={
            "slug": "preview-marmoraria",
            "nicho": "marmoraria",
            "nome_empresa": "Pedra Nobre Marmoraria",
            "whatsapp_e164": "5531997554411",
            "telefone_exibicao": "(31) 99755-4411",
            "cidade": "Belo Horizonte",
            "uf": "MG",
            "bairro": "Savassi",
            "endereco_completo": "Av. Cristóvão Colombo, 490 - Savassi, Belo Horizonte - MG",
            "horario_funcionamento": "Seg a Sex: 08h às 18h · Sáb: 08h às 12h",
            "nota_google": 4.9,
            "total_avaliacoes": 127,
            "anos_experiencia": 18,
            "instagram_url": "https://www.instagram.com/pedranobrebh",
            "facebook_url": "https://www.facebook.com/pedranobrebh",
            "email_contato": "vendas@pedranobrebh.com.br",
            "servicos_brutos": [
                "Bancadas de Cozinha",
                "Lavatórios Esculpidos",
                "Ilhas e Áreas Gourmet",
                "Escadas em Granito",
                "Soleiras e Peitoris",
                "Nichos e Revestimentos",
            ],
        },
        copy_parcial={
            "hero": {
                "eyebrow": "Marmoraria em Belo Horizonte - MG",
                "headline": "Bancadas em Quartzo, Granito e Mármore",
                "subheadline": "Corte em meia-esquadria de precisão, impermeabilização profissional e assentamento limpo em Belo Horizonte.",
                "cta_label": "Pedir Orçamento Agora",
            },
            "servicos_titulo": "Peças Sob Medida em Pedra",
            "servicos": [
                {
                    "titulo": "Bancadas de Cozinha",
                    "descricao": "Pias e bancadas em granito, quartzo ou ultracompacto com recorte exato para cuba e cooktop.",
                    "destaque_tecnico": "Acabamento meia-esquadria",
                    "icone": "sparkles",
                },
                {
                    "titulo": "Lavatórios Esculpidos",
                    "descricao": "Cubas esculpidas com rampa removível para limpeza prática e visual contínuo no banheiro.",
                    "destaque_tecnico": "Vedação de alta durabilidade",
                    "icone": "home",
                },
                {
                    "titulo": "Ilhas e Áreas Gourmet",
                    "descricao": "Chapas selecionadas com continuidade de veios e impermeabilização contra manchas e calor.",
                    "destaque_tecnico": "Chapas selecionadas no pátio",
                    "icone": "award",
                },
                {
                    "titulo": "Escadas e Patamares",
                    "descricao": "Degraus e espelhos alinhados a laser com frisos antiderrapantes discretos e polimento uniforme.",
                    "destaque_tecnico": "Medição a laser na obra",
                    "icone": "ruler",
                },
                {
                    "titulo": "Soleiras e Peitoris",
                    "descricao": "Corte padronizado em granito ou mármore com pingadeira inferior para proteger a fachada.",
                    "destaque_tecnico": "Entrega rápida para obra",
                    "icone": "shield",
                },
                {
                    "titulo": "Nichos e Revestimentos",
                    "descricao": "Nichos embutidos sem emendas aparentes e revestimentos para lareiras e paredes de destaque.",
                    "destaque_tecnico": "Colagem estrutural invisível",
                    "icone": "check-circle",
                },
            ],
            "cta_final": {
                "headline": "Quer cotar suas bancadas sem surpresas?",
                "subtext": "Envie as medidas ou a planta pelo WhatsApp e receba a recomendação ideal de pedra e prazo.",
                "cta_label": "Solicitar Cotação",
            },
        },
    ),
)


def _arquivo_para_data_uri(caminho: Path) -> str:
    ext = caminho.suffix.lower().lstrip(".")
    mime = "image/webp" if ext == "webp" else ("image/png" if ext == "png" else "image/jpeg")
    b64 = base64.b64encode(caminho.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _resolver_assets_perfil(spec: PerfilCombinadorSpec, base_dir: Path) -> ProcessedAssets:
    hero_src = spec.hero_fallback_url
    gal_srcs = list(spec.galeria_fallback_urls)

    if spec.pasta_fotos_local:
        pasta = base_dir / spec.pasta_fotos_local
        hero_local = pasta / "hero.webp"
        if hero_local.is_file():
            hero_src = _arquivo_para_data_uri(hero_local)
        locais = [
            pasta / nome
            for nome in ("galeria_01.webp", "galeria_02.webp", "galeria_06.webp", "galeria_03.webp")
            if (pasta / nome).is_file()
        ]
        if len(locais) >= 2:
            gal_srcs = [_arquivo_para_data_uri(p) for p in locais[:4]]

    return ProcessedAssets(
        usar_wordmark=True,
        logo_rel_path=None,
        logo_origem="wordmark",
        logo_caminho_absoluto=None,
        hero_rel_path=hero_src,
        hero_origem="cliente",
        galeria_rel_paths=gal_srcs,
    )


def montar_contexto_nicho_combinador(
    spec: PerfilCombinadorSpec,
    *,
    base_dir: Path,
) -> tuple[dict[str, Any], VisualDNA, NicheConfig, dict[str, str]]:
    """Monta o contexto completo e real do Motor v3 para um perfil do Combinador."""
    niche_cfg, _ = carregar_config_nicho(spec.nicho, base_dir / "nichos")
    facts = ClientFacts.model_validate(
        {
            **spec.dados_cliente,
            "avaliacoes_reais": [
                GoogleReview(
                    autor="Marcelo Andrade",
                    nota=5,
                    texto="Atendimento pontual, orçamento claro e acabamento acima do esperado.",
                    data_relativa="há 2 semanas",
                ).model_dump(),
            ],
        }
    )
    san, _ = sanitizar_payload(spec.copy_parcial, facts, niche_cfg)
    copy_obj = SiteCopyAI.model_validate(san)
    dna = obter_dna(spec.dna_id)
    theme_base = resolver_tema_cores(niche_cfg, paleta_preferida=spec.paleta)
    theme = resolver_tema_dna(theme_base, dna)
    theme_css_vars = montar_css_vars_v3(theme, dna)
    assets = _resolver_assets_perfil(spec, base_dir)

    from core.builder_v3 import LogoProtection
    from core.melhorias_v3 import (
        enriquecer_hero_com_experiencia,
        gerar_sigla_monograma,
        montar_endereco_exibicao,
        montar_query_mapa,
        resolver_cidades_qualificador,
    )
    from core.schemas_v3 import SecoesVisiveisV3

    ctx = {
        "facts": facts,
        "niche": niche_cfg,
        "copy": enriquecer_hero_com_experiencia(copy_obj, facts),
        "assets": assets,
        "logo_v3": None,
        "logo_protection": LogoProtection(False, "", theme.surface_alt, None, None),
        "theme": theme,
        "dna": dna,
        "theme_css_vars": theme_css_vars,
        "secoes_visiveis": SecoesVisiveisV3(galeria=True, qualificador_orcamento=True, mapa=True, avaliacoes=True),
        "ajustes_v3": None,
        "design_v3": None,
        "monograma_v3": gerar_sigla_monograma(facts.nome_empresa),
        "map_query_v3": montar_query_mapa(facts),
        "endereco_exibicao_v3": montar_endereco_exibicao(facts),
        "cidades_qualificador_v3": resolver_cidades_qualificador(facts),
    }
    return ctx, dna, niche_cfg, theme_css_vars

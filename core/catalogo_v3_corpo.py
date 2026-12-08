"""Catálogo declarativo dos 14 blocos de corpo do Motor v3 (Etapa 4).

Define as variantes estruturais de:
- Serviços (4): grade, bento, lista_numerada, abas
- Galerias (3): carrossel, mosaico, destaque_miniaturas (suportando 6 a 12 fotos)
- Avaliações (3): grade, destaque_lateral, faixa_citacao
- Qualificadores (2): etapas, chips_toque
- Rodapés (2): mapa_dividido, compacto_direto
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Optional

CategoriaBlocoV3 = Literal[
    "header",
    "hero",
    "servicos",
    "galeria",
    "avaliacoes",
    "qualificador",
    "rodape",
]

CategoriaCorpoV3 = Literal[
    "servicos",
    "galeria",
    "avaliacoes",
    "qualificador",
    "rodape",
]


@dataclass(frozen=True)
class BlocoVarianteSpec:
    """Metadados declarativos de uma variante de bloco do Motor v3."""

    id: str
    categoria: CategoriaBlocoV3
    nome: str
    descricao: str
    template: str
    familia_layout: str
    exige_hero_largo: bool = False
    min_fotos: int = 0
    max_fotos: int = 12
    dnas_incompativeis: tuple[str, ...] = ()


SERVICOS_V3: dict[str, BlocoVarianteSpec] = {
    "servicos_grade": BlocoVarianteSpec(
        id="servicos_grade",
        categoria="servicos",
        nome="Grade 3 Colunas",
        descricao="Cartões uniformes com ícone, numeração discreta e destaque técnico na base.",
        template="v3/servicos/servicos_grade.html",
        familia_layout="grade_cards",
    ),
    "servicos_bento": BlocoVarianteSpec(
        id="servicos_bento",
        categoria="servicos",
        nome="Bento Assimétrico",
        descricao="Primeiro serviço em destaque profundo (4 colunas) com irmãos equilibrados ao lado.",
        template="v3/servicos/servicos_bento.html",
        familia_layout="bento_assimetrico",
    ),
    "servicos_lista_numerada": BlocoVarianteSpec(
        id="servicos_lista_numerada",
        categoria="servicos",
        nome="Lista Editorial Numerada",
        descricao="Cabeçalho lateral fixo e especificações em linhas numeradas com divisórias de 1px.",
        template="v3/servicos/servicos_lista_numerada.html",
        familia_layout="lista_editorial",
    ),
    "servicos_abas": BlocoVarianteSpec(
        id="servicos_abas",
        categoria="servicos",
        nome="Abas Interativas",
        descricao="Navegação por abas acessíveis destacando cada serviço com especificação e CTA.",
        template="v3/servicos/servicos_abas.html",
        familia_layout="abas_interativas",
    ),
    "servicos_carrossel": BlocoVarianteSpec(
        id="servicos_carrossel",
        categoria="servicos",
        nome="Carrossel Deslizante",
        descricao="Deck horizontal com setas e loop suave tanto no PC quanto no celular (zero card órfão).",
        template="v3/servicos/servicos_carrossel.html",
        familia_layout="carrossel_servicos",
    ),
}

ORDEM_SERVICOS_V3: tuple[str, ...] = (
    "servicos_grade",
    "servicos_bento",
    "servicos_lista_numerada",
    "servicos_abas",
    "servicos_carrossel",
)

GALERIAS_V3: dict[str, BlocoVarianteSpec] = {
    "galeria_carrossel": BlocoVarianteSpec(
        id="galeria_carrossel",
        categoria="galeria",
        nome="Carrossel Horizontal",
        descricao="Trilho scroll-snap suave com setas de navegação suportando de 1 a 12 fotos.",
        template="v3/galerias/galeria_carrossel.html",
        familia_layout="carrossel_horizontal",
        min_fotos=1,
        max_fotos=12,
    ),
    "galeria_mosaico": BlocoVarianteSpec(
        id="galeria_mosaico",
        categoria="galeria",
        nome="Mosaico Assimétrico",
        descricao="Primeira foto em destaque 2×2 seguida de grade limpa para até 12 obras reais.",
        template="v3/galerias/galeria_mosaico.html",
        familia_layout="mosaico_obra",
        min_fotos=1,
        max_fotos=12,
    ),
    "galeria_destaque_miniaturas": BlocoVarianteSpec(
        id="galeria_destaque_miniaturas",
        categoria="galeria",
        nome="Palco + Miniaturas",
        descricao="Foto principal ampliada em 16:10 com grade lateral clicável de até 12 miniaturas.",
        template="v3/galerias/galeria_destaque_miniaturas.html",
        familia_layout="vitrine_miniaturas",
        min_fotos=1,
        max_fotos=12,
    ),
    "galeria_faixa_cinema": BlocoVarianteSpec(
        id="galeria_faixa_cinema",
        categoria="galeria",
        nome="Slide Cinema 16:9",
        descricao="Apresentação em tela única 16:9 com setas, índice numerado e swipe fluido no celular.",
        template="v3/galerias/galeria_faixa_cinema.html",
        familia_layout="faixa_cinema",
        min_fotos=1,
        max_fotos=12,
    ),
}

ORDEM_GALERIAS_V3: tuple[str, ...] = (
    "galeria_carrossel",
    "galeria_mosaico",
    "galeria_destaque_miniaturas",
    "galeria_faixa_cinema",
)

AVALIACOES_V3: dict[str, BlocoVarianteSpec] = {
    "avaliacoes_grade": BlocoVarianteSpec(
        id="avaliacoes_grade",
        categoria="avaliacoes",
        nome="Grade 3 Colunas",
        descricao="Três cartões equilibrados com estrelas, depoimento real e autoria verificada.",
        template="v3/avaliacoes/avaliacoes_grade.html",
        familia_layout="grade_cards",
    ),
    "avaliacoes_destaque_lateral": BlocoVarianteSpec(
        id="avaliacoes_destaque_lateral",
        categoria="avaliacoes",
        nome="Nota Lateral + Lista",
        descricao="Nota média ampliada fixa à esquerda com depoimentos empilhados em linhas de 1px.",
        template="v3/avaliacoes/avaliacoes_destaque_lateral.html",
        familia_layout="split_editorial",
    ),
    "avaliacoes_faixa_citacao": BlocoVarianteSpec(
        id="avaliacoes_faixa_citacao",
        categoria="avaliacoes",
        nome="Faixa Citação Profunda",
        descricao="Depoimento principal em tipografia display sobre superfície profunda da marca.",
        template="v3/avaliacoes/avaliacoes_faixa_citacao.html",
        familia_layout="citacao_profunda",
    ),
}

ORDEM_AVALIACOES_V3: tuple[str, ...] = (
    "avaliacoes_grade",
    "avaliacoes_destaque_lateral",
    "avaliacoes_faixa_citacao",
)

QUALIFICADORES_V3: dict[str, BlocoVarianteSpec] = {
    "qualificador_etapas": BlocoVarianteSpec(
        id="qualificador_etapas",
        categoria="qualificador",
        nome="Guiado em 3 Passos",
        descricao="Fluxo progressivo com barra de avanço, resumo lateral e prévia da mensagem.",
        template="v3/qualificadores/qualificador_etapas.html",
        familia_layout="etapas_guiadas",
    ),
    "qualificador_chips_toque": BlocoVarianteSpec(
        id="qualificador_chips_toque",
        categoria="qualificador",
        nome="Chips 100% por Toque",
        descricao="Seleção instantânea por chips (zero digitação) + atalho discreto para WhatsApp direto.",
        template="v3/qualificadores/qualificador_chips_toque.html",
        familia_layout="chips_toque",
    ),
}

ORDEM_QUALIFICADORES_V3: tuple[str, ...] = (
    "qualificador_etapas",
    "qualificador_chips_toque",
)

RODAPES_V3: dict[str, BlocoVarianteSpec] = {
    "rodape_mapa_dividido": BlocoVarianteSpec(
        id="rodape_mapa_dividido",
        categoria="rodape",
        nome="Mapa Sob Clique + Status",
        descricao="CTA final, indicador dinâmico 'Aberto agora' e mapa interativo carregado sob clique.",
        template="v3/rodapes/rodape_mapa_dividido.html",
        familia_layout="mapa_dividido",
    ),
    "rodape_compacto_direto": BlocoVarianteSpec(
        id="rodape_compacto_direto",
        categoria="rodape",
        nome="Compacto Direto + Gaveta",
        descricao="Faixa de conversão enxuta com telefone, status 'Aberto agora' e gaveta de mapa sob clique.",
        template="v3/rodapes/rodape_compacto_direto.html",
        familia_layout="compacto_direto",
    ),
}

ORDEM_RODAPES_V3: tuple[str, ...] = (
    "rodape_mapa_dividido",
    "rodape_compacto_direto",
)

ALIASES_SERVICOS_V3: dict[str, str] = {
    "services_v3": "servicos_grade",
    "grade": "servicos_grade",
    "bento": "servicos_bento",
    "lista_numerada": "servicos_lista_numerada",
    "abas": "servicos_abas",
    "carrossel": "servicos_carrossel",
}

ALIASES_GALERIA_V3: dict[str, str] = {
    "gallery_v3": "galeria_mosaico",
    "carrossel": "galeria_carrossel",
    "mosaico": "galeria_mosaico",
    "destaque_miniaturas": "galeria_destaque_miniaturas",
    "miniaturas": "galeria_destaque_miniaturas",
    "faixa_cinema": "galeria_faixa_cinema",
    "cinema": "galeria_faixa_cinema",
}

ALIASES_AVALIACOES_V3: dict[str, str] = {
    "reviews_v3": "avaliacoes_grade",
    "grade": "avaliacoes_grade",
    "destaque_lateral": "avaliacoes_destaque_lateral",
    "faixa_citacao": "avaliacoes_faixa_citacao",
}

ALIASES_QUALIFICADOR_V3: dict[str, str] = {
    "qualifier_v3": "qualificador_etapas",
    "etapas": "qualificador_etapas",
    "chips_toque": "qualificador_chips_toque",
    "chips": "qualificador_chips_toque",
}

ALIASES_RODAPE_V3: dict[str, str] = {
    "footer_v3": "rodape_mapa_dividido",
    "mapa_dividido": "rodape_mapa_dividido",
    "compacto_direto": "rodape_compacto_direto",
    "compacto": "rodape_compacto_direto",
}

ORDEM_CATEGORIAS_CORPO_V3: tuple[CategoriaCorpoV3, ...] = (
    "servicos",
    "galeria",
    "avaliacoes",
    "qualificador",
    "rodape",
)

METADADOS_CATEGORIAS_CORPO_V3: dict[CategoriaCorpoV3, dict[str, object]] = {
    "servicos": {
        "titulo": "Serviços",
        "ancora": "#servicos",
        "ordem": ORDEM_SERVICOS_V3,
        "mapa": SERVICOS_V3,
    },
    "galeria": {
        "titulo": "Galerias (6–12 fotos)",
        "ancora": "#galeria",
        "ordem": ORDEM_GALERIAS_V3,
        "mapa": GALERIAS_V3,
    },
    "avaliacoes": {
        "titulo": "Avaliações",
        "ancora": "#avaliacoes",
        "ordem": ORDEM_AVALIACOES_V3,
        "mapa": AVALIACOES_V3,
    },
    "qualificador": {
        "titulo": "Qualificadores",
        "ancora": "#orcamento",
        "ordem": ORDEM_QUALIFICADORES_V3,
        "mapa": QUALIFICADORES_V3,
    },
    "rodape": {
        "titulo": "Rodapés & Mapa",
        "ancora": "#rodape",
        "ordem": ORDEM_RODAPES_V3,
        "mapa": RODAPES_V3,
    },
}


def obter_servicos_v3(variante_id: Optional[str]) -> BlocoVarianteSpec:
    chave = (variante_id or "servicos_grade").strip().lower()
    chave = ALIASES_SERVICOS_V3.get(chave, chave)
    return SERVICOS_V3.get(chave, SERVICOS_V3["servicos_grade"])


def obter_galeria_v3(variante_id: Optional[str]) -> BlocoVarianteSpec:
    chave = (variante_id or "galeria_mosaico").strip().lower()
    chave = ALIASES_GALERIA_V3.get(chave, chave)
    return GALERIAS_V3.get(chave, GALERIAS_V3["galeria_mosaico"])


def obter_avaliacoes_v3(variante_id: Optional[str]) -> BlocoVarianteSpec:
    chave = (variante_id or "avaliacoes_grade").strip().lower()
    chave = ALIASES_AVALIACOES_V3.get(chave, chave)
    return AVALIACOES_V3.get(chave, AVALIACOES_V3["avaliacoes_grade"])


def obter_qualificador_v3(variante_id: Optional[str]) -> BlocoVarianteSpec:
    chave = (variante_id or "qualificador_etapas").strip().lower()
    chave = ALIASES_QUALIFICADOR_V3.get(chave, chave)
    return QUALIFICADORES_V3.get(chave, QUALIFICADORES_V3["qualificador_etapas"])


def obter_rodape_v3(variante_id: Optional[str]) -> BlocoVarianteSpec:
    chave = (variante_id or "rodape_mapa_dividido").strip().lower()
    chave = ALIASES_RODAPE_V3.get(chave, chave)
    return RODAPES_V3.get(chave, RODAPES_V3["rodape_mapa_dividido"])

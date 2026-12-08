"""Catálogo declarativo de variantes estruturais do Motor v3 (Etapa 3+).

Centraliza nomes, templates, famílias de layout e travas técnicas (como
`exige_hero_largo` >= 1200px para Hero tela cheia) para consumo simultâneo por:
- `core/builder_v3.py` (renderização e fallback seguro)
- `core/galeria_topo.py` (validação visual na Galeria de Teste)
- Compositor determinístico (Etapa 5) e IA Diretora de Arte (Etapa 6)
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PIL import Image, UnidentifiedImageError

from core.catalogo_v3_corpo import (
    ALIASES_AVALIACOES_V3,
    ALIASES_GALERIA_V3,
    ALIASES_QUALIFICADOR_V3,
    ALIASES_RODAPE_V3,
    ALIASES_SERVICOS_V3,
    AVALIACOES_V3,
    GALERIAS_V3,
    METADADOS_CATEGORIAS_CORPO_V3,
    ORDEM_AVALIACOES_V3,
    ORDEM_CATEGORIAS_CORPO_V3,
    ORDEM_GALERIAS_V3,
    ORDEM_QUALIFICADORES_V3,
    ORDEM_RODAPES_V3,
    ORDEM_SERVICOS_V3,
    QUALIFICADORES_V3,
    RODAPES_V3,
    SERVICOS_V3,
    BlocoVarianteSpec,
    CategoriaBlocoV3,
    CategoriaCorpoV3,
    obter_avaliacoes_v3,
    obter_galeria_v3,
    obter_qualificador_v3,
    obter_rodape_v3,
    obter_servicos_v3,
)

HERO_TELA_CHEIA_MIN_WIDTH = 1200


HEADERS_V3: dict[str, BlocoVarianteSpec] = {
    "header_classico": BlocoVarianteSpec(
        id="header_classico",
        categoria="header",
        nome="Clássico 3 Zonas",
        descricao="Marca à esquerda, 4 links curtos centralizados e ação principal à direita.",
        template="v3/headers/header_classico.html",
        familia_layout="horizontal_limpo",
    ),
    "header_centralizado": BlocoVarianteSpec(
        id="header_centralizado",
        categoria="header",
        nome="Editorial Centralizado",
        descricao="Marca centralizada no eixo com links equilibrados nas laterais (desktop).",
        template="v3/headers/header_centralizado.html",
        familia_layout="editorial_central",
    ),
    "header_barra_info": BlocoVarianteSpec(
        id="header_barra_info",
        categoria="header",
        nome="Barra Técnica + Direto",
        descricao="Faixa superior discreta com cidade, horário e telefone (desktop) + topo enxuto.",
        template="v3/headers/header_barra_info.html",
        familia_layout="faixa_utilitaria",
    ),
}

ORDEM_HEADERS_V3: tuple[str, ...] = (
    "header_classico",
    "header_centralizado",
    "header_barra_info",
)

HEROES_V3: dict[str, BlocoVarianteSpec] = {
    "hero_dividido": BlocoVarianteSpec(
        id="hero_dividido",
        categoria="hero",
        nome="Dividido 50/50",
        descricao="Texto editorial e CTAs em uma coluna com foto de capa emoldurada na outra.",
        template="v3/heroes/hero_dividido.html",
        familia_layout="split_foto",
    ),
    "hero_tela_cheia": BlocoVarianteSpec(
        id="hero_tela_cheia",
        categoria="hero",
        nome="Tela Cheia Cinematográfico",
        descricao="Capa sangrada em largura total com véu escuro calibrado (exige foto >= 1200px).",
        template="v3/heroes/hero_tela_cheia.html",
        familia_layout="full_bleed",
        exige_hero_largo=True,
        min_fotos=1,
    ),
    "hero_tipografico": BlocoVarianteSpec(
        id="hero_tipografico",
        categoria="hero",
        nome="Editorial Tipográfico",
        descricao="Hierarquia tipográfica em 2 colunas com divisória fina e faixa panorâmica opcional.",
        template="v3/heroes/hero_tipografico.html",
        familia_layout="tipografico",
        min_fotos=0,
    ),
    "hero_cartao_flutuante": BlocoVarianteSpec(
        id="hero_cartao_flutuante",
        categoria="hero",
        nome="Painel Sobreposto",
        descricao="Fundo profundo da marca com cartão de oferta ancorado sobre a foto principal.",
        template="v3/heroes/hero_cartao_flutuante.html",
        familia_layout="card_destaque",
        min_fotos=1,
    ),
    "hero_mosaico_obra": BlocoVarianteSpec(
        id="hero_mosaico_obra",
        categoria="hero",
        nome="Vitrine Mosaico",
        descricao="Coluna de chamada à esquerda com mosaico assimétrico de até 3 fotos reais à direita.",
        template="v3/heroes/hero_mosaico_obra.html",
        familia_layout="mosaico_obra",
        min_fotos=2,
    ),
}

ORDEM_HEROES_V3: tuple[str, ...] = (
    "hero_dividido",
    "hero_tela_cheia",
    "hero_tipografico",
    "hero_cartao_flutuante",
    "hero_mosaico_obra",
)

ALIASES_HEADER_V3: dict[str, str] = {
    "header_v3": "header_classico",
    "classico": "header_classico",
    "centralizado": "header_centralizado",
    "barra_info": "header_barra_info",
}

ALIASES_HERO_V3: dict[str, str] = {
    "hero_v3": "hero_dividido",
    "dividido": "hero_dividido",
    "split": "hero_dividido",
    "tela_cheia": "hero_tela_cheia",
    "tipografico": "hero_tipografico",
    "cartao_flutuante": "hero_cartao_flutuante",
    "mosaico_obra": "hero_mosaico_obra",
}


@dataclass(frozen=True)
class HeroResolutionV3:
    """Resultado da resolução segura de uma variante de Hero com trava >= 1200px."""

    solicitado: str
    efetivo: BlocoVarianteSpec
    rebaixado: bool
    motivo_rebaixamento: Optional[str]
    hero_width: int
    hero_height: int


def obter_header_v3(header_id: Optional[str]) -> BlocoVarianteSpec:
    """Resolve variante de cabeçalho aceitando aliases legados (`header_v3`)."""
    chave = (header_id or "header_classico").strip().lower()
    chave = ALIASES_HEADER_V3.get(chave, chave)
    return HEADERS_V3.get(chave, HEADERS_V3["header_classico"])


def obter_hero_v3(hero_id: Optional[str]) -> BlocoVarianteSpec:
    """Resolve variante de Hero aceitando aliases legados (`hero_v3`, `split`)."""
    chave = (hero_id or "hero_dividido").strip().lower()
    chave = ALIASES_HERO_V3.get(chave, chave)
    return HEROES_V3.get(chave, HEROES_V3["hero_dividido"])


def medir_imagem(caminho: Optional[Path]) -> tuple[int, int]:
    """Lê dimensões `(largura, altura)` de uma imagem de forma segura."""
    if not caminho or not caminho.is_file():
        return 0, 0
    try:
        with Image.open(caminho) as img:
            return int(img.width), int(img.height)
    except (UnidentifiedImageError, OSError):
        return 0, 0


def resolver_hero_v3(
    hero_id: Optional[str],
    *,
    hero_image_abs: Optional[Path],
    qtd_fotos_galeria: int = 0,
    dna_id: Optional[str] = None,
) -> HeroResolutionV3:
    """Aplica travas técnicas (`>= 1200px` horizontal, mínimo de fotos e DNA) na escolha do Hero."""
    spec = obter_hero_v3(hero_id)
    w, h = medir_imagem(hero_image_abs)
    tem_hero = w > 0 and h > 0
    total_fotos_disponiveis = (1 if tem_hero else 0) + max(0, qtd_fotos_galeria)

    if dna_id and dna_id in spec.dnas_incompativeis:
        return HeroResolutionV3(
            solicitado=spec.id,
            efetivo=HEROES_V3["hero_dividido"],
            rebaixado=True,
            motivo_rebaixamento=f"incompativel_com_dna:{dna_id}",
            hero_width=w,
            hero_height=h,
        )

    if spec.exige_hero_largo:
        if not tem_hero or w < HERO_TELA_CHEIA_MIN_WIDTH or w < h:
            fallback = HEROES_V3["hero_dividido"] if tem_hero else HEROES_V3["hero_tipografico"]
            motivo = (
                "sem_foto_capa"
                if not tem_hero
                else (
                    f"largura_inferior_{HERO_TELA_CHEIA_MIN_WIDTH}px:{w}x{h}"
                    if w < HERO_TELA_CHEIA_MIN_WIDTH
                    else f"foto_vertical:{w}x{h}"
                )
            )
            return HeroResolutionV3(
                solicitado=spec.id,
                efetivo=fallback,
                rebaixado=True,
                motivo_rebaixamento=motivo,
                hero_width=w,
                hero_height=h,
            )

    if spec.min_fotos > 0 and total_fotos_disponiveis < spec.min_fotos:
        fallback = HEROES_V3["hero_dividido"] if tem_hero else HEROES_V3["hero_tipografico"]
        return HeroResolutionV3(
            solicitado=spec.id,
            efetivo=fallback,
            rebaixado=True,
            motivo_rebaixamento=f"fotos_insuficientes:{total_fotos_disponiveis}<{spec.min_fotos}",
            hero_width=w,
            hero_height=h,
        )

    return HeroResolutionV3(
        solicitado=spec.id,
        efetivo=spec,
        rebaixado=False,
        motivo_rebaixamento=None,
        hero_width=w,
        hero_height=h,
    )

"""Motor de Presets Visuais Curados e Proteção de Contraste da Logo (V2 — MT 1.3).

Responsabilidades:
- Definir presets curados distintos (`industrial_forte`, `editorial_claro`,
  `tecnico_direto`, `marca_forte`, `vitrine_primeiro`) com header, Hero, serviços,
  estilo de cards e ordem de seções sem duplicatas ou omissões.
- Avaliar contraste da logo contra o fundo do cabeçalho (`header_style`) e ativar
  container protetor neutro quando o contraste ficar abaixo do limiar WCAG AA.
- Resolver o preset com prioridade determinística e fallback seguro.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, Optional

from core.color_engine import CONTRASTE_MINIMO_WCAG_AA, ResolvedTheme, razao_contraste

if TYPE_CHECKING:
    from core.schemas import ClientFacts, NicheConfig

HeaderStyle = Literal["claro", "escuro", "marca", "compacto"]
HeroVariant = Literal["hero_split", "hero_dark", "hero_central"]
ServicesVariant = Literal["services_grid", "services_cards_photo"]

SECOES_OBRIGATORIAS: tuple[str, ...] = (
    "hero",
    "trust_bar",
    "services",
    "process",
    "gallery",
    "qualifier",
    "reviews",
    "faq",
    "location_footer",
)

PRESET_PADRAO_SISTEMA = "editorial_claro"


@dataclass(frozen=True)
class VisualPreset:
    """Configuração estrutural curada para diferenciar sites gerados em série."""

    nome: str
    titulo: str
    descricao: str
    header_style: HeaderStyle
    hero_variant: HeroVariant
    services_variant: ServicesVariant
    section_order: tuple[str, ...]
    card_style: str = "card-surface"

    def __post_init__(self) -> None:
        if len(self.section_order) != len(SECOES_OBRIGATORIAS):
            raise ValueError(
                f"Preset '{self.nome}' deve conter todas as {len(SECOES_OBRIGATORIAS)} seções obrigatórias."
            )
        if len(set(self.section_order)) != len(self.section_order):
            raise ValueError(f"Preset '{self.nome}' possui seções duplicadas em section_order.")
        if set(self.section_order) != set(SECOES_OBRIGATORIAS):
            raise ValueError(f"Preset '{self.nome}' contém seções inválidas ou ausentes.")
        if self.section_order[0] != "hero" or self.section_order[-1] != "location_footer":
            raise ValueError(
                f"Preset '{self.nome}' deve iniciar com 'hero' e finalizar com 'location_footer'."
            )


@dataclass(frozen=True)
class LogoProtection:
    """Resultado da avaliação de contraste da logo contra o fundo do cabeçalho."""

    precisa_protecao: bool
    container_class: str
    header_bg_hex: str
    logo_cor_avaliada: Optional[str]
    contraste: Optional[float]


PRESETS_CURADOS: dict[str, VisualPreset] = {
    "industrial_forte": VisualPreset(
        nome="industrial_forte",
        titulo="Industrial Forte",
        descricao="Cabeçalho escuro em --brand-deep, Hero escuro de alto impacto e serviços em grade.",
        header_style="escuro",
        hero_variant="hero_dark",
        services_variant="services_grid",
        section_order=(
            "hero",
            "trust_bar",
            "services",
            "process",
            "gallery",
            "qualifier",
            "reviews",
            "faq",
            "location_footer",
        ),
        card_style="card-surface",
    ),
    "editorial_claro": VisualPreset(
        nome="editorial_claro",
        titulo="Editorial Claro",
        descricao="Cabeçalho claro com linha --accent, vitrine e avaliações destacadas antes do orçamento.",
        header_style="claro",
        hero_variant="hero_split",
        services_variant="services_cards_photo",
        section_order=(
            "hero",
            "trust_bar",
            "gallery",
            "services",
            "reviews",
            "process",
            "qualifier",
            "faq",
            "location_footer",
        ),
        card_style="card-surface card-preset-top",
    ),
    "tecnico_direto": VisualPreset(
        nome="tecnico_direto",
        titulo="Técnico Direto",
        descricao="Cabeçalho compacto com foco em orçamento, Hero central e qualificador logo após serviços.",
        header_style="compacto",
        hero_variant="hero_central",
        services_variant="services_grid",
        section_order=(
            "hero",
            "services",
            "qualifier",
            "trust_bar",
            "gallery",
            "process",
            "reviews",
            "faq",
            "location_footer",
        ),
        card_style="card-surface card-preset-left",
    ),
    "marca_forte": VisualPreset(
        nome="marca_forte",
        titulo="Marca Forte",
        descricao="Cabeçalho colorido em --brand com identidade marcante e prova visual cedo na página.",
        header_style="marca",
        hero_variant="hero_split",
        services_variant="services_grid",
        section_order=(
            "hero",
            "trust_bar",
            "services",
            "gallery",
            "qualifier",
            "process",
            "reviews",
            "faq",
            "location_footer",
        ),
        card_style="card-surface card-preset-top",
    ),
    "vitrine_primeiro": VisualPreset(
        nome="vitrine_primeiro",
        titulo="Vitrine Primeiro",
        descricao="Galeria de trabalhos imediatamente abaixo do Hero para comércios com portfólio visual forte.",
        header_style="claro",
        hero_variant="hero_split",
        services_variant="services_cards_photo",
        section_order=(
            "hero",
            "gallery",
            "trust_bar",
            "services",
            "process",
            "qualifier",
            "reviews",
            "faq",
            "location_footer",
        ),
        card_style="card-surface",
    ),
}


def preset_foi_solicitado(
    cliente: Optional[ClientFacts] = None,
    preset_override: Optional[str] = None,
) -> bool:
    """Indica se operador ou cliente definiu explicitamente um preset válido."""
    if preset_override and preset_override.strip() in PRESETS_CURADOS:
        return True
    if cliente and cliente.preset and cliente.preset.strip() in PRESETS_CURADOS:
        return True
    return False


def resolver_preset(
    cliente: Optional[ClientFacts] = None,
    nicho_config: Optional[NicheConfig] = None,
    *,
    preset_override: Optional[str] = None,
) -> VisualPreset:
    """Resolve o preset visual com prioridade: override -> cliente -> nicho -> sistema."""
    candidatos = [
        preset_override,
        cliente.preset if cliente else None,
        nicho_config.preset_padrao if nicho_config else None,
        PRESET_PADRAO_SISTEMA,
    ]
    for chave in candidatos:
        if isinstance(chave, str):
            limpo = chave.strip().lower()
            if limpo in PRESETS_CURADOS:
                return PRESETS_CURADOS[limpo]
    return PRESETS_CURADOS[PRESET_PADRAO_SISTEMA]


def _cor_fundo_header(header_style: str, theme: ResolvedTheme) -> str:
    if header_style == "escuro":
        return theme.brand_deep
    if header_style == "marca":
        return theme.brand
    return theme.surface_alt


def proteger_contraste_logo(
    header_style: str,
    theme: ResolvedTheme,
    *,
    logo_cor: Optional[str] = None,
    logo_clara: Optional[bool] = None,
    usar_wordmark: bool = False,
) -> LogoProtection:
    """Avalia contraste da logo no cabeçalho e retorna container protetor se < 4.5:1."""
    header_bg = _cor_fundo_header(header_style, theme)
    if usar_wordmark:
        return LogoProtection(
            precisa_protecao=False,
            container_class="",
            header_bg_hex=header_bg,
            logo_cor_avaliada=None,
            contraste=None,
        )

    cor_avaliada: Optional[str] = None
    if logo_cor:
        cor_avaliada = logo_cor.upper()
    elif logo_clara is True:
        cor_avaliada = "#F8FAFC"
    elif logo_clara is False:
        cor_avaliada = "#111827"
    elif theme.origem in ("manual", "logo"):
        cor_avaliada = theme.brand

    if not cor_avaliada:
        return LogoProtection(
            precisa_protecao=False,
            container_class="",
            header_bg_hex=header_bg,
            logo_cor_avaliada=None,
            contraste=None,
        )

    contraste = round(razao_contraste(header_bg, cor_avaliada), 2)
    if contraste >= CONTRASTE_MINIMO_WCAG_AA:
        return LogoProtection(
            precisa_protecao=False,
            container_class="",
            header_bg_hex=header_bg,
            logo_cor_avaliada=cor_avaliada,
            contraste=contraste,
        )

    contraste_claro = razao_contraste(theme.surface_alt, cor_avaliada)
    contraste_escuro = razao_contraste(theme.brand_deep, cor_avaliada)
    badge_bg = "bg-[var(--surface-alt)]" if contraste_claro >= contraste_escuro else "bg-[var(--brand-deep)]"
    container_cls = (
        f"inline-flex items-center rounded-[var(--radius)] {badge_bg} "
        "border border-[var(--border)] px-2.5 py-1 shadow-sm"
    )
    return LogoProtection(
        precisa_protecao=True,
        container_class=container_cls,
        header_bg_hex=header_bg,
        logo_cor_avaliada=cor_avaliada,
        contraste=contraste,
    )

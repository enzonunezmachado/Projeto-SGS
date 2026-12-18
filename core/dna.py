"""Sistema de 4 DNAs Visuais, tokens semânticos e adaptação WCAG AA do Motor v3.

Cada DNA define superfície (clara, quente ou escura), par tipográfico, geometria,
bordas, sombras e ritmo vertical. Nenhum bloco HTML do Motor v3 deve declarar cor,
fonte ou raio fixo: tudo lê este contrato semântico via CSS Variables.
"""

from __future__ import annotations

import colorsys
import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Optional

from core.color_engine import (
    BRANCO,
    CONTRASTE_MINIMO_WCAG_AA,
    GRAFITE,
    ResolvedTheme,
    calcular_brand_deep,
    calcular_brand_hover,
    escolher_ink_ideal,
    hex_para_rgb,
    luminancia_relativa,
    razao_contraste,
    rgb_para_hex,
)

CONTRASTE_SUPERFICIE_DARK = 4.5
CONTRASTE_SUPERFICIE_LIGHT = 4.5


@dataclass(frozen=True)
class VisualDNA:
    """Especificação completa de um DNA visual do Motor v3."""

    id: Literal["industrial", "editorial", "clean", "grade_tecnica"]
    nome: str
    subtitulo: str
    esquema: Literal["dark", "light"]
    surface: str
    surface_alt: str
    ink: str
    muted: str
    border: str
    on_deep: str
    on_deep_muted: str
    font_display: str
    font_body: str
    font_display_stack: str
    font_body_stack: str
    google_fonts_url: str
    radius_card: str
    radius_btn: str
    shadow_card: str
    border_w: str
    heading_transform: str
    heading_weight: str
    heading_tracking: str
    body_tracking: str
    section_py: str
    container_max: str
    tabular_nums: bool = False
    brand_deep_fixo: Optional[str] = None


DNAS_V3: dict[str, VisualDNA] = {
    "industrial": VisualDNA(
        id="industrial",
        nome="Industrial",
        subtitulo="Fundo escuro grafite, Barlow Condensed em caixa alta controlada e cortes retos de 2px.",
        esquema="dark",
        surface="#141619",
        surface_alt="#1D2127",
        ink="#F3F4F6",
        muted="#A1A1AA",
        border="#2E343E",
        on_deep="#F3F4F6",
        on_deep_muted="#A1A1AA",
        font_display="Barlow Condensed",
        font_body="Barlow",
        font_display_stack='"Barlow Condensed", ui-sans-serif, system-ui, sans-serif',
        font_body_stack='"Barlow", ui-sans-serif, system-ui, sans-serif',
        google_fonts_url=(
            "https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700"
            "&family=Barlow:wght@400;500;600&display=swap"
        ),
        radius_card="2px",
        radius_btn="2px",
        shadow_card="none",
        border_w="1px",
        heading_transform="uppercase",
        heading_weight="700",
        heading_tracking="0.02em",
        body_tracking="0.01em",
        section_py="4.25rem",
        container_max="76rem",
        tabular_nums=True,
        brand_deep_fixo="#0B0D10",
    ),
    "editorial": VisualDNA(
        id="editorial",
        nome="Editorial",
        subtitulo="Papel marfim quente, serifa Playfair Display + DM Sans e divisórias nítidas de 1px.",
        esquema="light",
        surface="#F7F4EF",
        surface_alt="#FFFFFF",
        ink="#1C1917",
        muted="#57534E",
        border="#E2DDD5",
        on_deep="#F7F4EF",
        on_deep_muted="#D6D0C7",
        font_display="Playfair Display",
        font_body="DM Sans",
        font_display_stack='"Playfair Display", Georgia, ui-serif, serif',
        font_body_stack='"DM Sans", ui-sans-serif, system-ui, sans-serif',
        google_fonts_url=(
            "https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700"
            "&family=DM+Sans:wght@400;500;600&display=swap"
        ),
        radius_card="4px",
        radius_btn="4px",
        shadow_card="none",
        border_w="1px",
        heading_transform="none",
        heading_weight="600",
        heading_tracking="-0.015em",
        body_tracking="0em",
        section_py="5rem",
        container_max="72rem",
        tabular_nums=False,
    ),
    "clean": VisualDNA(
        id="clean",
        nome="Clean Moderno",
        subtitulo="Superfície clara suave, Plus Jakarta Sans, cards arredondados 16px e botões pílula.",
        esquema="light",
        surface="#F8FAFC",
        surface_alt="#FFFFFF",
        ink="#0F172A",
        muted="#475569",
        border="#E2E8F0",
        on_deep="#F8FAFC",
        on_deep_muted="#CBD5E1",
        font_display="Plus Jakarta Sans",
        font_body="Plus Jakarta Sans",
        font_display_stack='"Plus Jakarta Sans", ui-sans-serif, system-ui, sans-serif',
        font_body_stack='"Plus Jakarta Sans", ui-sans-serif, system-ui, sans-serif',
        google_fonts_url=(
            "https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap"
        ),
        radius_card="16px",
        radius_btn="9999px",
        shadow_card="0 10px 28px -12px rgba(15, 23, 42, 0.10)",
        border_w="1px",
        heading_transform="none",
        heading_weight="700",
        heading_tracking="-0.025em",
        body_tracking="0em",
        section_py="4.5rem",
        container_max="74rem",
        tabular_nums=False,
    ),
    "grade_tecnica": VisualDNA(
        id="grade_tecnica",
        nome="Grade Técnica",
        subtitulo="Catálogo arquitetônico branco com grades expostas de 1px, cantos 0px e IBM Plex Sans.",
        esquema="light",
        surface="#FFFFFF",
        surface_alt="#F4F5F7",
        ink="#0F172A",
        muted="#475569",
        border="#CBD5E1",
        on_deep="#FFFFFF",
        on_deep_muted="#CBD5E1",
        font_display="IBM Plex Sans",
        font_body="IBM Plex Sans",
        font_display_stack='"IBM Plex Sans", ui-sans-serif, system-ui, sans-serif',
        font_body_stack='"IBM Plex Sans", ui-sans-serif, system-ui, sans-serif',
        google_fonts_url=(
            "https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&display=swap"
        ),
        radius_card="0px",
        radius_btn="0px",
        shadow_card="none",
        border_w="1px",
        heading_transform="none",
        heading_weight="600",
        heading_tracking="-0.02em",
        body_tracking="0em",
        section_py="3.75rem",
        container_max="78rem",
        tabular_nums=True,
    ),
}

ORDEM_DNAS_V3: tuple[str, ...] = ("industrial", "editorial", "clean", "grade_tecnica")


def obter_dna(dna_id: Optional[str]) -> VisualDNA:
    """Retorna o VisualDNA correspondente com fallback seguro para 'clean'."""
    if isinstance(dna_id, str):
        chave = dna_id.strip().lower()
        if chave in DNAS_V3:
            return DNAS_V3[chave]
    return DNAS_V3["clean"]


def _hls_hex(h: float, l: float, s: float) -> str:
    r, g, b = colorsys.hls_to_rgb(h % 1.0, max(0.0, min(1.0, l)), max(0.0, min(1.0, s)))
    return rgb_para_hex(r * 255.0, g * 255.0, b * 255.0)


def _adaptar_cor_para_superficie(
    cor_hex: str,
    surface_hex: str,
    surface_alt_hex: str,
    esquema: Literal["dark", "light"],
) -> tuple[str, Literal["#FFFFFF", "#111827"], float]:
    """Ajusta luminosidade da cor de marca/destaque preservando o matiz para cumprir WCAG AA.

    Em DNAs escuros (ex.: industrial), eleva a luminosidade para contrastar >= 4.5:1
    contra `#141619`/`#1D2127` e contra `#111827` no texto do botão.
    Em DNAs claros (editorial, clean, grade_tecnica), escurece até contrastar >= 4.5:1
    contra a superfície clara e contra `#FFFFFF` no texto do botão.
    """
    r, g, b = (c / 255.0 for c in hex_para_rgb(cor_hex))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    s = min(s, 0.82)

    if esquema == "dark":
        # Em fundo escuro, a cor precisa brilhar o suficiente para ser lida em cima de surface_alt
        # e manter texto grafite legível dentro de botões.
        l = max(l, 0.50)
        candidata = _hls_hex(h, l, s)
        for _ in range(45):
            c_surf = min(
                razao_contraste(candidata, surface_hex),
                razao_contraste(candidata, surface_alt_hex),
            )
            ink = escolher_ink_ideal(candidata)
            c_ink = razao_contraste(candidata, ink)
            if c_surf >= CONTRASTE_SUPERFICIE_DARK and c_ink >= CONTRASTE_MINIMO_WCAG_AA:
                return candidata, ink, round(c_ink, 2)
            l = min(0.84, l + 0.02)
            candidata = _hls_hex(h, l, s)
        ink = escolher_ink_ideal(candidata)
        return candidata, ink, round(razao_contraste(candidata, ink), 2)

    # DNA claro: garante contraste AA tanto como texto na superfície quanto em botão com ink
    if l > 0.52:
        l = 0.44
    candidata = _hls_hex(h, l, s)
    for _ in range(45):
        c_surf = min(
            razao_contraste(candidata, surface_hex),
            razao_contraste(candidata, surface_alt_hex),
        )
        ink = escolher_ink_ideal(candidata)
        c_ink = razao_contraste(candidata, ink)
        if c_surf >= CONTRASTE_SUPERFICIE_LIGHT and c_ink >= CONTRASTE_MINIMO_WCAG_AA:
            return candidata, ink, round(c_ink, 2)
        if l <= 0.14:
            break
        l = max(0.14, l - 0.02)
        candidata = _hls_hex(h, l, s)

    ink = escolher_ink_ideal(candidata)
    return candidata, ink, round(razao_contraste(candidata, ink), 2)


def resolver_tema_dna(theme_base: ResolvedTheme, dna: VisualDNA) -> ResolvedTheme:
    """Adapta um ResolvedTheme para as superfícies e contraste WCAG AA do DNA escolhido."""
    brand, brand_ink, contraste_brand = _adaptar_cor_para_superficie(
        theme_base.brand, dna.surface, dna.surface_alt, dna.esquema
    )
    accent, accent_ink, contraste_accent = _adaptar_cor_para_superficie(
        theme_base.accent, dna.surface, dna.surface_alt, dna.esquema
    )
    brand_hover = calcular_brand_hover(brand, brand_ink)
    brand_deep = dna.brand_deep_fixo or calcular_brand_deep(brand)

    # Garante leitura alta (>= 7:1) do texto claro sobre brand_deep
    if razao_contraste(brand_deep, dna.on_deep) < 7.0:
        brand_deep = "#0F172A" if dna.esquema == "light" else "#0B0D10"

    return ResolvedTheme(
        origem=theme_base.origem,
        paleta_base=f"{theme_base.paleta_base}:{dna.id}",
        brand=brand,
        brand_ink=brand_ink,
        brand_hover=brand_hover,
        brand_deep=brand_deep,
        accent=accent,
        accent_ink=accent_ink,
        surface=dna.surface,
        surface_alt=dna.surface_alt,
        ink=dna.ink,
        muted=dna.muted,
        border=dna.border,
        contraste_botao=contraste_brand,
        contraste_accent=contraste_accent,
    )


def montar_css_vars_v3(theme: ResolvedTheme, dna: VisualDNA) -> dict[str, str]:
    """Monta o mapa completo de CSS Custom Properties do contrato semântico v3."""
    css_vars = theme.to_css_vars()
    css_vars.update(
        {
            "--on-deep": dna.on_deep,
            "--on-deep-muted": dna.on_deep_muted,
            "--radius": dna.radius_card,
            "--radius-card": dna.radius_card,
            "--radius-btn": dna.radius_btn,
            "--shadow-card": dna.shadow_card,
            "--border-w": dna.border_w,
            "--font-display": dna.font_display_stack,
            "--font-body": dna.font_body_stack,
            "--default-font-family": dna.font_body_stack,
            "--heading-transform": dna.heading_transform,
            "--heading-weight": dna.heading_weight,
            "--heading-tracking": dna.heading_tracking,
            "--body-tracking": dna.body_tracking,
            "--section-py": dna.section_py,
            "--container-max": dna.container_max,
        }
    )
    return css_vars


def preparar_fontes_dna(
    dna: VisualDNA,
    fonts_root: Path,
    dist_assets_dir: Path,
) -> tuple[str, Optional[str]]:
    """Copia fontes WOFF2 locais do DNA quando disponíveis; caso contrário retorna URL fallback.

    Se `blocos/v3/fonts/<dna.id>/manifest.json` existir com todos os `.woff2` íntegros,
    copia apenas os arquivos desse DNA para `dist/<slug>/assets/fonts/` e devolve
    o bloco `@font-face` inline com zero dependência externa.
    """
    dna_fonts_dir = fonts_root / dna.id
    manifest_path = dna_fonts_dir / "manifest.json"
    if not manifest_path.is_file():
        return "", dna.google_fonts_url

    try:
        entries = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return "", dna.google_fonts_url

    if not isinstance(entries, list) or not entries:
        return "", dna.google_fonts_url

    dest_dir = dist_assets_dir / "fonts"
    regras: list[str] = []
    arquivos_validos: list[tuple[Path, str]] = []

    for item in entries:
        if not isinstance(item, dict):
            continue
        arquivo = str(item.get("file") or "").strip()
        family = str(item.get("family") or "").strip()
        weight = str(item.get("weight") or "400").strip()
        unicode_range = str(item.get("unicode_range") or "").strip()
        if not arquivo or not family or "/" in arquivo or "\\" in arquivo or ".." in arquivo:
            continue
        origem = (dna_fonts_dir / arquivo).resolve()
        if origem.parent != dna_fonts_dir.resolve() or not origem.is_file() or origem.stat().st_size == 0:
            return "", dna.google_fonts_url
        arquivos_validos.append((origem, arquivo))
        ur_rule = f" unicode-range: {unicode_range};" if unicode_range else ""
        regras.append(
            f'@font-face {{ font-family: "{family}"; font-style: normal; font-weight: {weight}; '
            f'font-display: swap; src: url("assets/fonts/{arquivo}") format("woff2");{ur_rule} }}'
        )

    if not regras:
        return "", dna.google_fonts_url

    dest_dir.mkdir(parents=True, exist_ok=True)
    for origem, nome in arquivos_validos:
        shutil.copy2(origem, dest_dir / nome)

    return "\n".join(regras), None


def verificar_contraste_dna(theme: ResolvedTheme, dna: VisualDNA) -> dict[str, float]:
    """Retorna métricas WCAG usadas pela Galeria de Teste e pelos testes automatizados."""
    return {
        "brand_sobre_surface": round(razao_contraste(theme.brand, theme.surface), 2),
        "brand_sobre_surface_alt": round(razao_contraste(theme.brand, theme.surface_alt), 2),
        "brand_ink_sobre_brand": round(razao_contraste(theme.brand, theme.brand_ink), 2),
        "ink_sobre_surface": round(razao_contraste(theme.ink, theme.surface), 2),
        "muted_sobre_surface": round(razao_contraste(theme.muted, theme.surface), 2),
        "on_deep_sobre_brand_deep": round(razao_contraste(dna.on_deep, theme.brand_deep), 2),
        "luminancia_surface": round(luminancia_relativa(theme.surface), 4),
    }

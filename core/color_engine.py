"""Motor de cores e contraste WCAG AA (Microfase 4).

Regras aplicadas:
- Extrai cor dominante apenas de logos válidas via Pillow (nunca de fotos de fachada).
- Mantém 90% da interface em neutros da paleta pré-aprovada do nicho (regra 60-30-10).
- Garante contraste mínimo WCAG AA (>= 4.5:1) entre `--brand` e `--brand-ink`,
  além de separação visual mínima contra o fundo claro (`--surface`).
"""

from __future__ import annotations

import colorsys
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Optional

from PIL import Image, UnidentifiedImageError

from core.schemas import NicheConfig, NichePalette

HEX_RE = re.compile(r"^#?[0-9A-Fa-f]{6}$")
BRANCO = "#FFFFFF"
GRAFITE = "#111827"
CONTRASTE_MINIMO_WCAG_AA = 4.5
SEPARACAO_MINIMA_SUPERFICIE = 1.85


@dataclass(frozen=True)
class ResolvedTheme:
    """Tema de cores final pronto para injeção em CSS Variables (`tokens.css`)."""

    origem: Literal["logo", "paleta_nicho"]
    paleta_base: str
    brand: str
    brand_ink: Literal["#FFFFFF", "#111827"]
    brand_hover: str
    surface: str
    surface_alt: str
    ink: str
    muted: str
    border: str
    contraste_botao: float

    def to_css_vars(self) -> dict[str, str]:
        """Retorna mapa de CSS custom properties para o template base."""
        return {
            "--brand": self.brand,
            "--brand-ink": self.brand_ink,
            "--brand-hover": self.brand_hover,
            "--surface": self.surface,
            "--surface-alt": self.surface_alt,
            "--ink": self.ink,
            "--muted": self.muted,
            "--border": self.border,
        }


def hex_para_rgb(hex_color: str) -> tuple[int, int, int]:
    """Converte string `#RRGGBB` para tupla RGB (0-255)."""
    limpo = hex_color.strip()
    if not HEX_RE.match(limpo):
        raise ValueError(f"Cor hexadecimal inválida: '{hex_color}'")
    limpo = limpo.lstrip("#")
    return (
        int(limpo[0:2], 16),
        int(limpo[2:4], 16),
        int(limpo[4:6], 16),
    )


def rgb_para_hex(r: float, g: float, b: float) -> str:
    """Converte valores RGB (0-255) para `#RRGGBB` maiúsculo."""
    ri = max(0, min(255, round(r)))
    gi = max(0, min(255, round(g)))
    bi = max(0, min(255, round(b)))
    return f"#{ri:02X}{gi:02X}{bi:02X}"


def _hls_para_hex(h: float, l: float, s: float) -> str:
    r, g, b = colorsys.hls_to_rgb(h, max(0.0, min(1.0, l)), max(0.0, min(1.0, s)))
    return rgb_para_hex(r * 255.0, g * 255.0, b * 255.0)


def luminancia_relativa(hex_color: str) -> float:
    """Calcula luminância relativa conforme especificação W3C WCAG 2.1."""
    r, g, b = (canal / 255.0 for canal in hex_para_rgb(hex_color))
    lineares = [
        c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        for c in (r, g, b)
    ]
    return 0.2126 * lineares[0] + 0.7152 * lineares[1] + 0.0722 * lineares[2]


def razao_contraste(cor_a: str, cor_b: str) -> float:
    """Retorna a razão de contraste WCAG entre duas cores hex (1.0 a 21.0)."""
    l1 = luminancia_relativa(cor_a)
    l2 = luminancia_relativa(cor_b)
    maior, menor = max(l1, l2), min(l1, l2)
    return (maior + 0.05) / (menor + 0.05)


def escolher_ink_ideal(brand_hex: str) -> Literal["#FFFFFF", "#111827"]:
    """Escolhe branco ou grafite conforme o maior contraste WCAG."""
    if razao_contraste(brand_hex, BRANCO) >= razao_contraste(brand_hex, GRAFITE):
        return BRANCO
    return GRAFITE


def garantir_contraste_wcag(
    brand_hex: str,
    surface_hex: str = "#F8FAFC",
) -> tuple[str, Literal["#FFFFFF", "#111827"], float]:
    """Normaliza uma cor de marca para cumprir WCAG AA (>= 4.5:1) e visibilidade."""
    r, g, b = (c / 255.0 for c in hex_para_rgb(brand_hex))
    h, l, s = colorsys.rgb_to_hls(r, g, b)

    # Contém saturação neon extrema e evita cores lavadas/invisíveis
    if s > 0.85:
        s = 0.85
    if l > 0.72:
        l = 0.42
    if l < 0.12 and s > 0.15:
        l = 0.22

    candidata = _hls_para_hex(h, l, s)

    # Garante separação visual contra o fundo claro da página
    passos = 0
    while razao_contraste(candidata, surface_hex) < SEPARACAO_MINIMA_SUPERFICIE and l > 0.18 and passos < 30:
        l = max(0.18, l - 0.03)
        candidata = _hls_para_hex(h, l, s)
        passos += 1

    ink = escolher_ink_ideal(candidata)

    # Ajusta luminosidade até bater contraste mínimo WCAG AA (4.5:1)
    passos = 0
    while razao_contraste(candidata, ink) < CONTRASTE_MINIMO_WCAG_AA and passos < 40:
        if ink == BRANCO:
            l = max(0.08, l - 0.025)
        else:
            l = min(0.75, l + 0.025)
        candidata = _hls_para_hex(h, l, s)
        ink = escolher_ink_ideal(candidata)
        passos += 1

    contraste_final = round(razao_contraste(candidata, ink), 2)
    return candidata, ink, contraste_final


def calcular_brand_hover(
    brand_hex: str,
    brand_ink: Literal["#FFFFFF", "#111827"],
) -> str:
    """Gera tom de hover ligeiramente deslocado preservando contraste WCAG AA."""
    r, g, b = (c / 255.0 for c in hex_para_rgb(brand_hex))
    h, l, s = colorsys.rgb_to_hls(r, g, b)

    delta = -0.07 if l > 0.22 else 0.09
    hover_hex = _hls_para_hex(h, l + delta, s)
    if razao_contraste(hover_hex, brand_ink) >= CONTRASTE_MINIMO_WCAG_AA:
        return hover_hex
    return brand_hex


def extrair_cor_dominante_logo(logo_path: Path | str) -> Optional[str]:
    """Extrai a cor cromática dominante de uma logo válida via Pillow.

    Ignora transparência, brancos, pretos e cinzas neutros.
    Retorna `None` se o arquivo for inválido ou a logo for monocromática/neutra.
    """
    caminho = Path(logo_path)
    if not caminho.is_file():
        return None

    try:
        with Image.open(caminho) as img:
            rgba = img.convert("RGBA")
            rgba.thumbnail((120, 120))
            obter_pixels = getattr(rgba, "get_flattened_data", rgba.getdata)
            pixels = list(obter_pixels())
    except (UnidentifiedImageError, OSError):
        return None

    total_opacos = 0
    total_cromaticos = 0
    buckets: dict[tuple[int, int, int], list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0.0])

    for r, g, b, a in pixels:
        if a < 180:
            continue
        total_opacos += 1
        _, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
        if l > 0.90 or l < 0.08 or s < 0.16:
            continue

        total_cromaticos += 1
        chave = (r // 16, g // 16, b // 16)
        acc = buckets[chave]
        acc[0] += 1.0  # contagem
        acc[1] += r
        acc[2] += g
        acc[3] += b
        acc[4] += s

    if total_opacos == 0 or (total_cromaticos / total_opacos) < 0.02 or not buckets:
        return None

    melhor = max(
        buckets.values(),
        key=lambda acc: acc[0] * (0.6 + 0.4 * (acc[4] / acc[0])),
    )
    count = melhor[0]
    return rgb_para_hex(melhor[1] / count, melhor[2] / count, melhor[3] / count)


def _selecionar_paleta_base(
    niche_config: NicheConfig,
    paleta_preferida: Optional[str],
) -> tuple[str, NichePalette]:
    if paleta_preferida and paleta_preferida in niche_config.paletas:
        return paleta_preferida, niche_config.paletas[paleta_preferida]
    chave = niche_config.paleta_padrao
    return chave, niche_config.paletas[chave]


def resolver_tema_cores(
    niche_config: NicheConfig,
    paleta_preferida: Optional[str] = None,
    logo_path: Optional[Path | str] = None,
    forcar_paleta_nicho: bool = False,
) -> ResolvedTheme:
    """Resolve o tema final 60-30-10 com fallback automático para a paleta do nicho."""
    paleta_chave, paleta = _selecionar_paleta_base(niche_config, paleta_preferida)

    cor_logo: Optional[str] = None
    if logo_path and not forcar_paleta_nicho:
        cor_logo = extrair_cor_dominante_logo(logo_path)

    if cor_logo:
        brand, brand_ink, contraste = garantir_contraste_wcag(cor_logo, paleta.surface)
        origem: Literal["logo", "paleta_nicho"] = "logo"
    else:
        contraste_base = razao_contraste(paleta.brand, paleta.brand_ink)
        if contraste_base >= CONTRASTE_MINIMO_WCAG_AA:
            brand = paleta.brand.upper()
            brand_ink = paleta.brand_ink
            contraste = round(contraste_base, 2)
        else:
            brand, brand_ink, contraste = garantir_contraste_wcag(paleta.brand, paleta.surface)
        origem = "paleta_nicho"

    return ResolvedTheme(
        origem=origem,
        paleta_base=paleta_chave,
        brand=brand,
        brand_ink=brand_ink,
        brand_hover=calcular_brand_hover(brand, brand_ink),
        surface=paleta.surface.upper(),
        surface_alt=paleta.surface_alt.upper(),
        ink=paleta.ink.upper(),
        muted=paleta.muted.upper(),
        border=paleta.border.upper(),
        contraste_botao=contraste,
    )

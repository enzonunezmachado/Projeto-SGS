"""Motor de cores dupla marca e contraste WCAG AA (V2 MT 1.1).

Regras aplicadas:
- Prioridade para cores: manual (`dados.json`) -> logo original (pré-`rembg`) -> paleta do nicho.
- Extrai par `(primária, secundária)` de logos válidas via Pillow sem depender de foto de fachada.
- Mantém 90% da interface em neutros da paleta pré-aprovada do nicho (regra 60-30-10).
- Gera `--brand-deep` derivado da marca para faixas escuras (sem azul-marinho chumbado) e `--accent`/`--accent-ink`.
- Garante contraste mínimo WCAG AA (>= 4.5:1) para `--brand`/`--brand-ink` e `--accent`/`--accent-ink`.
"""

from __future__ import annotations

import colorsys
import math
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
CONTRASTE_MINIMO_BRAND_DEEP = 7.0
SEPARACAO_MINIMA_SUPERFICIE = 1.85


@dataclass(frozen=True)
class ResolvedTheme:
    """Tema de cores final pronto para injeção em CSS Variables (`tokens.css`)."""

    origem: Literal["manual", "logo", "paleta_nicho"]
    paleta_base: str
    brand: str
    brand_ink: Literal["#FFFFFF", "#111827"]
    brand_hover: str
    brand_deep: str
    accent: str
    accent_ink: Literal["#FFFFFF", "#111827"]
    surface: str
    surface_alt: str
    ink: str
    muted: str
    border: str
    contraste_botao: float
    contraste_accent: float

    def to_css_vars(self) -> dict[str, str]:
        """Retorna mapa de CSS custom properties para o template base."""
        return {
            "--brand": self.brand,
            "--brand-ink": self.brand_ink,
            "--brand-hover": self.brand_hover,
            "--brand-deep": self.brand_deep,
            "--accent": self.accent,
            "--accent-ink": self.accent_ink,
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
    r, g, b = colorsys.hls_to_rgb(h % 1.0, max(0.0, min(1.0, l)), max(0.0, min(1.0, s)))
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

    if s > 0.85:
        s = 0.85
    if l > 0.72:
        l = 0.42
    if l < 0.12 and s > 0.15:
        l = 0.22

    candidata = _hls_para_hex(h, l, s)

    passos = 0
    while razao_contraste(candidata, surface_hex) < SEPARACAO_MINIMA_SUPERFICIE and l > 0.18 and passos < 30:
        l = max(0.18, l - 0.03)
        candidata = _hls_para_hex(h, l, s)
        passos += 1

    ink = escolher_ink_ideal(candidata)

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


def calcular_brand_deep(brand_hex: str) -> str:
    """Deriva fundo escuro harmônico com a marca (WCAG >= 7:1 contra texto branco)."""
    r, g, b = (c / 255.0 for c in hex_para_rgb(brand_hex))
    h, l, s = colorsys.rgb_to_hls(r, g, b)

    # Evita amarelos/olivas turvos mantendo o matiz em faixa profunda elegante
    cap_sat = 0.28 if 0.11 <= h <= 0.22 else 0.45
    s_deep = min(s, cap_sat)
    l_deep = max(0.09, min(0.15, l * 0.48))

    deep_hex = _hls_para_hex(h, l_deep, s_deep)
    passos = 0
    while razao_contraste(deep_hex, BRANCO) < CONTRASTE_MINIMO_BRAND_DEEP and l_deep > 0.05 and passos < 15:
        l_deep = max(0.05, l_deep - 0.015)
        deep_hex = _hls_para_hex(h, l_deep, s_deep)
        passos += 1
    return deep_hex


def _cores_distintas(hex_a: str, hex_b: str) -> bool:
    """Verifica se duas cores são visualmente distintas (evita bordas anti-aliased)."""
    ra, ga, ba = hex_para_rgb(hex_a)
    rb, gb, bb = hex_para_rgb(hex_b)
    distancia_rgb = math.sqrt((ra - rb) ** 2 + (ga - gb) ** 2 + (ba - bb) ** 2)
    if distancia_rgb >= 65.0:
        return True
    ha, _, sa = colorsys.rgb_to_hls(ra / 255.0, ga / 255.0, ba / 255.0)
    hb, _, sb = colorsys.rgb_to_hls(rb / 255.0, gb / 255.0, bb / 255.0)
    delta_hue = min(abs(ha - hb), 1.0 - abs(ha - hb))
    return sa >= 0.16 and sb >= 0.16 and delta_hue >= 0.12


def _derivar_accent_complementar(brand_hex: str) -> str:
    """Gera cor de destaque complementar quando não há cor secundária explícita."""
    r, g, b = (c / 255.0 for c in hex_para_rgb(brand_hex))
    h, _, _ = colorsys.rgb_to_hls(r, g, b)
    # Se a marca já for quente (vermelho/laranja/amarelo), desloca para âmbar/azul-aço;
    # se for fria (azul/roxo/verde), aquece para dourado/cobre industrial.
    if h < 0.16 or h > 0.90:
        h_acc = (h + 0.50) % 1.0
        return _hls_para_hex(h_acc, 0.45, 0.70)
    return "#D97706"


def extrair_dupla_cores_logo(logo_path: Path | str) -> tuple[Optional[str], Optional[str]]:
    """Extrai `(primária, secundária)` de uma logo válida via Pillow.

    Ignora transparência, brancos, pretos e cinzas neutros.
    Retorna `(None, None)` se o arquivo for inválido ou monocromático.
    """
    caminho = Path(logo_path)
    if not caminho.is_file():
        return None, None

    try:
        with Image.open(caminho) as img:
            rgba = img.convert("RGBA")
            rgba.thumbnail((120, 120))
            obter_pixels = getattr(rgba, "get_flattened_data", rgba.getdata)
            pixels = list(obter_pixels())
    except (UnidentifiedImageError, OSError):
        return None, None

    total_opacos = 0
    total_cromaticos = 0
    buckets: dict[tuple[int, int, int], list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0.0])

    for r, g, b, a in pixels:
        if a < 180:
            continue
        total_opacos += 1
        max_c = max(r, g, b)
        min_c = min(r, g, b)
        s_hsv = ((max_c - min_c) / max_c) if max_c > 0 else 0.0
        _, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
        if l > 0.90 or l < 0.08 or s < 0.16 or s_hsv < 0.22:
            continue

        total_cromaticos += 1
        chave = (r // 16, g // 16, b // 16)
        acc = buckets[chave]
        acc[0] += 1.0
        acc[1] += r
        acc[2] += g
        acc[3] += b
        acc[4] += s

    if total_opacos == 0 or (total_cromaticos / total_opacos) < 0.02 or not buckets:
        return None, None

    ordenados = sorted(
        buckets.values(),
        key=lambda acc: acc[0] * (0.6 + 0.4 * (acc[4] / acc[0])),
        reverse=True,
    )
    prim = ordenados[0]
    primaria_hex = rgb_para_hex(prim[1] / prim[0], prim[2] / prim[0], prim[3] / prim[0])

    corte_minimo = max(3.0, total_cromaticos * 0.03)
    secundaria_hex: Optional[str] = None
    for acc in ordenados[1:]:
        if acc[0] < corte_minimo:
            continue
        cand_hex = rgb_para_hex(acc[1] / acc[0], acc[2] / acc[0], acc[3] / acc[0])
        if _cores_distintas(primaria_hex, cand_hex):
            secundaria_hex = cand_hex
            break

    return primaria_hex, secundaria_hex


def extrair_cor_dominante_logo(logo_path: Path | str) -> Optional[str]:
    """Extrai a cor cromática dominante de uma logo válida via Pillow."""
    primaria, _ = extrair_dupla_cores_logo(logo_path)
    return primaria


def extrair_paleta_neutra_logo(logo_path: Path | str) -> tuple[Optional[str], Optional[str]]:
    """Deriva par aço/grafite harmônico para logos brancas, cinzas, prateadas ou P&B válidas."""
    caminho = Path(logo_path)
    if not caminho.is_file():
        return None, None
    try:
        with Image.open(caminho) as img:
            rgba = img.convert("RGBA")
            rgba.thumbnail((120, 120))
            obter_pixels = getattr(rgba, "get_flattened_data", rgba.getdata)
            opacos = [p for p in obter_pixels() if p[3] >= 180]
    except (UnidentifiedImageError, OSError):
        return None, None

    if not opacos:
        return None, None

    nao_brancos = [p for p in opacos if min(p[0], p[1], p[2]) < 242]
    amostra = nao_brancos if len(nao_brancos) >= max(3, int(len(opacos) * 0.02)) else opacos
    total = float(len(amostra))
    r_med = sum(p[0] for p in amostra) / total
    g_med = sum(p[1] for p in amostra) / total
    b_med = sum(p[2] for p in amostra) / total

    if b_med - r_med >= 4.0 and b_med - g_med >= 1.5:
        return "#334155", "#64748B"
    if r_med - b_med >= 6.0:
        return "#3F3F46", "#71717A"
    return "#27272A", "#52525B"


def _selecionar_paleta_base(
    niche_config: NicheConfig,
    paleta_preferida: Optional[str],
) -> tuple[str, NichePalette]:
    if paleta_preferida and paleta_preferida in niche_config.paletas:
        return paleta_preferida, niche_config.paletas[paleta_preferida]
    chave = niche_config.paleta_padrao
    return chave, niche_config.paletas[chave]


def _resolver_accent(
    *,
    cor_secundaria_manual: Optional[str],
    secundaria_logo: Optional[str],
    paleta: NichePalette,
    brand: str,
    forcar_paleta_nicho: bool,
) -> tuple[str, Literal["#FFFFFF", "#111827"], float]:
    """Resolve cor de destaque (`--accent`) com prioridade manual -> logo -> nicho -> derivada."""
    candidata = None
    if cor_secundaria_manual:
        candidata = cor_secundaria_manual
    elif secundaria_logo and not forcar_paleta_nicho and _cores_distintas(secundaria_logo, brand):
        candidata = secundaria_logo

    if candidata:
        return garantir_contraste_wcag(candidata, paleta.surface)

    if paleta.accent:
        if paleta.accent_ink and razao_contraste(paleta.accent, paleta.accent_ink) >= CONTRASTE_MINIMO_WCAG_AA:
            return paleta.accent.upper(), paleta.accent_ink, round(
                razao_contraste(paleta.accent, paleta.accent_ink), 2
            )
        return garantir_contraste_wcag(paleta.accent, paleta.surface)

    return garantir_contraste_wcag(_derivar_accent_complementar(brand), paleta.surface)


def resolver_tema_cores(
    niche_config: NicheConfig,
    paleta_preferida: Optional[str] = None,
    logo_path: Optional[Path | str] = None,
    forcar_paleta_nicho: bool = False,
    *,
    logo_original_path: Optional[Path | str] = None,
    cor_primaria_manual: Optional[str] = None,
    cor_secundaria_manual: Optional[str] = None,
    cores_extraidas_logo: Optional[tuple[Optional[str], Optional[str]]] = None,
) -> ResolvedTheme:
    """Resolve tema 60-30-10 com prioridade: manual -> logo original -> paleta do nicho."""
    paleta_chave, paleta = _selecionar_paleta_base(niche_config, paleta_preferida)

    primaria_logo: Optional[str] = None
    secundaria_logo: Optional[str] = None
    if not forcar_paleta_nicho:
        if cores_extraidas_logo is not None:
            primaria_logo, secundaria_logo = cores_extraidas_logo
        else:
            fonte_logo = None
            if logo_original_path and Path(logo_original_path).is_file():
                fonte_logo = logo_original_path
            elif logo_path:
                fonte_logo = logo_path
            if fonte_logo:
                primaria_logo, secundaria_logo = extrair_dupla_cores_logo(fonte_logo)

    if cor_primaria_manual:
        brand, brand_ink, contraste = garantir_contraste_wcag(cor_primaria_manual, paleta.surface)
        origem: Literal["manual", "logo", "paleta_nicho"] = "manual"
    elif primaria_logo:
        brand, brand_ink, contraste = garantir_contraste_wcag(primaria_logo, paleta.surface)
        origem = "logo"
    else:
        contraste_base = razao_contraste(paleta.brand, paleta.brand_ink)
        if contraste_base >= CONTRASTE_MINIMO_WCAG_AA:
            brand = paleta.brand.upper()
            brand_ink = paleta.brand_ink
            contraste = round(contraste_base, 2)
        else:
            brand, brand_ink, contraste = garantir_contraste_wcag(paleta.brand, paleta.surface)
        origem = "paleta_nicho"

    brand_deep = calcular_brand_deep(brand)
    accent, accent_ink, contraste_accent = _resolver_accent(
        cor_secundaria_manual=cor_secundaria_manual,
        secundaria_logo=secundaria_logo,
        paleta=paleta,
        brand=brand,
        forcar_paleta_nicho=forcar_paleta_nicho,
    )

    return ResolvedTheme(
        origem=origem,
        paleta_base=paleta_chave,
        brand=brand,
        brand_ink=brand_ink,
        brand_hover=calcular_brand_hover(brand, brand_ink),
        brand_deep=brand_deep,
        accent=accent,
        accent_ink=accent_ink,
        surface=paleta.surface.upper(),
        surface_alt=paleta.surface_alt.upper(),
        ink=paleta.ink.upper(),
        muted=paleta.muted.upper(),
        border=paleta.border.upper(),
        contraste_botao=contraste,
        contraste_accent=contraste_accent,
    )

"""Motor de Logo em 4 Modos com amostragem CIELAB nas bordas (Motor v3 — Etapa 2).

Modos suportados:
- `recortar`: usa a logo recortada (RGBA / flood-fill / rembg) sobre o header do DNA.
- `integrar_fundo`: amostra faixa de 4% nas bordas em CIELAB, pinta o header com a
  cor da borda, deriva `--brand-deep` harmônico e aplica máscara CSS suave nas 4 bordas.
- `selo`: emoldura a logo integral em um selo arredondado limpo (ideal para logos 3D/texturizadas).
- `wordmark`: exibe marca tipográfica limpa com ícone do nicho (ideal quando não há logo boa).
- `auto`: escolhe automaticamente pela árvore de decisão CIELAB (sobrescrevível em 1 clique).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Optional

from PIL import Image, ImageOps, UnidentifiedImageError

from core.color_engine import (
    BRANCO,
    CONTRASTE_MINIMO_WCAG_AA,
    GRAFITE,
    calcular_brand_deep,
    razao_contraste,
    rgb_para_hex,
)
from core.image_processor import (
    LOGO_MAX_WIDTH,
    LOGO_MIN_HEIGHT,
    LOGO_MIN_WIDTH,
    WEBP_QUALITY,
)
from core.schemas_v3 import LogoModoV3

LogoModoEfetivo = Literal["recortar", "integrar_fundo", "selo", "wordmark"]
ORDEM_MODOS_LOGO_V3: tuple[LogoModoEfetivo, ...] = (
    "recortar",
    "integrar_fundo",
    "selo",
    "wordmark",
)

ROTULOS_MODOS_LOGO: dict[LogoModoEfetivo, dict[str, str]] = {
    "recortar": {
        "titulo": "Recortar fundo",
        "descricao": "Fundo removido (transparente) direto sobre o cabeçalho.",
    },
    "integrar_fundo": {
        "titulo": "Integrar fundo",
        "descricao": "Cabeçalho assume a cor da borda + máscara suave nas 4 bordas.",
    },
    "selo": {
        "titulo": "Selo arredondado",
        "descricao": "Emblema limpo para logos 3D, fotográficas ou texturizadas.",
    },
    "wordmark": {
        "titulo": "Wordmark",
        "descricao": "Nome tipográfico limpo com ícone do nicho (sem imagem).",
    },
}

FAIXA_BORDA_RATIO = 0.04
LIMIAR_LAB_L_BRANCO = 90.0
LIMIAR_LAB_CROMA_BRANCO = 10.0
LIMIAR_DELTA_E_MEDIO_BRANCO = 6.5
LIMIAR_DELTA_E_P90_BRANCO = 12.0
LIMIAR_DELTA_E_MEDIO_UNIFORME = 8.5
LIMIAR_DELTA_E_P90_UNIFORME = 15.0


@dataclass(frozen=True)
class AnaliseBordaLogo:
    """Resultado determinístico da amostragem CIELAB na faixa de 4% das bordas."""

    valida: bool
    largura: int
    altura: int
    borda_transparente: bool
    cor_borda_hex: Optional[str]
    lab_l_medio: float
    delta_e_medio: float
    delta_e_p90: float
    modo_recomendado: LogoModoEfetivo
    motivo: str


@dataclass(frozen=True)
class ResolvedLogoV3:
    """Estado resolvido da logo pronto para injeção no template v3 e nos tokens CSS."""

    modo_solicitado: LogoModoV3
    modo_efetivo: LogoModoEfetivo
    modo_recomendado: LogoModoEfetivo
    motivo_auto: str
    cor_borda_hex: Optional[str]
    delta_e_medio: float
    usar_wordmark: bool
    usar_mascara_bordas: bool
    usar_selo: bool
    logo_rel_path: Optional[str]
    logo_width: Optional[int]
    logo_height: Optional[int]
    header_bg_override: Optional[str] = None
    header_ink_override: Optional[str] = None
    header_muted_override: Optional[str] = None
    header_border_override: Optional[str] = None
    brand_deep_override: Optional[str] = None


def rgb_para_cielab(r: int, g: int, b: int) -> tuple[float, float, float]:
    """Converte sRGB (0-255) para CIE 1976 L*a*b* (iluminante padrão D65)."""

    def _linear(c: int) -> float:
        v = c / 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    rl, gl, bl = _linear(r), _linear(g), _linear(b)
    x = (rl * 0.4124564 + gl * 0.3575761 + bl * 0.1804375) / 0.95047
    y = (rl * 0.2126729 + gl * 0.7151522 + bl * 0.0721750) / 1.00000
    z = (rl * 0.0193339 + gl * 0.1191920 + bl * 0.9503041) / 1.08883

    def _f(t: float) -> float:
        return t ** (1.0 / 3.0) if t > 0.008856 else (7.787 * t) + (16.0 / 116.0)

    fx, fy, fz = _f(x), _f(y), _f(z)
    l_val = (116.0 * fy) - 16.0
    a_val = 500.0 * (fx - fy)
    b_val = 200.0 * (fy - fz)
    return l_val, a_val, b_val


def _coletar_pixels_borda_4pct(rgba: Image.Image) -> list[tuple[int, int, int, int]]:
    """Amostra todos os pixels dentro da faixa externa de 4% nas 4 bordas."""
    w, h = rgba.size
    bw = max(2, round(w * FAIXA_BORDA_RATIO))
    bh = max(2, round(h * FAIXA_BORDA_RATIO))
    acesso = rgba.load()
    if acesso is None:
        return []

    pixels: list[tuple[int, int, int, int]] = []
    for y in range(h):
        if y < bh or y >= h - bh:
            for x in range(w):
                pixels.append(acesso[x, y])
        else:
            for x in range(bw):
                pixels.append(acesso[x, y])
            for x in range(max(bw, w - bw), w):
                pixels.append(acesso[x, y])
    return pixels


def analisar_bordas_logo_cielab(logo_path: Optional[Path | str]) -> AnaliseBordaLogo:
    """Analisa a faixa de 4% das bordas em CIELAB e recomenda um dos 4 modos."""
    if not logo_path:
        return AnaliseBordaLogo(
            valida=False, largura=0, altura=0, borda_transparente=False,
            cor_borda_hex=None, lab_l_medio=0.0, delta_e_medio=0.0, delta_e_p90=0.0,
            modo_recomendado="wordmark", motivo="logo_ausente",
        )

    caminho = Path(logo_path)
    if not caminho.is_file():
        return AnaliseBordaLogo(
            valida=False, largura=0, altura=0, borda_transparente=False,
            cor_borda_hex=None, lab_l_medio=0.0, delta_e_medio=0.0, delta_e_p90=0.0,
            modo_recomendado="wordmark", motivo="arquivo_nao_encontrado",
        )

    try:
        with Image.open(caminho) as img:
            corrigida = ImageOps.exif_transpose(img)
            largura, altura = corrigida.size
            if largura < LOGO_MIN_WIDTH or altura < LOGO_MIN_HEIGHT:
                return AnaliseBordaLogo(
                    valida=False, largura=largura, altura=altura, borda_transparente=False,
                    cor_borda_hex=None, lab_l_medio=0.0, delta_e_medio=0.0, delta_e_p90=0.0,
                    modo_recomendado="wordmark", motivo="resolucao_baixa",
                )
            rgba = corrigida.convert("RGBA")
            rgba.thumbnail((220, 220), Image.Resampling.LANCZOS)
    except (UnidentifiedImageError, OSError):
        return AnaliseBordaLogo(
            valida=False, largura=0, altura=0, borda_transparente=False,
            cor_borda_hex=None, lab_l_medio=0.0, delta_e_medio=0.0, delta_e_p90=0.0,
            modo_recomendado="wordmark", motivo="imagem_invalida",
        )

    borda = _coletar_pixels_borda_4pct(rgba)
    if not borda:
        return AnaliseBordaLogo(
            valida=True, largura=largura, altura=altura, borda_transparente=True,
            cor_borda_hex=None, lab_l_medio=100.0, delta_e_medio=0.0, delta_e_p90=0.0,
            modo_recomendado="recortar", motivo="borda_vazia",
        )

    transparentes = sum(1 for _, _, _, a in borda if a < 180)
    if (transparentes / len(borda)) >= 0.60:
        return AnaliseBordaLogo(
            valida=True, largura=largura, altura=altura, borda_transparente=True,
            cor_borda_hex=None, lab_l_medio=100.0, delta_e_medio=0.0, delta_e_p90=0.0,
            modo_recomendado="recortar", motivo="transparencia_nativa",
        )

    opacos = [(r, g, b) for r, g, b, a in borda if a >= 180]
    n = float(len(opacos))
    r_med = sum(p[0] for p in opacos) / n
    g_med = sum(p[1] for p in opacos) / n
    b_med = sum(p[2] for p in opacos) / n
    cor_borda_hex = rgb_para_hex(r_med, g_med, b_med)

    labs = [rgb_para_cielab(r, g, b) for r, g, b in opacos]
    l_med = sum(p[0] for p in labs) / n
    a_med = sum(p[1] for p in labs) / n
    b_lab_med = sum(p[2] for p in labs) / n
    croma_med = math.hypot(a_med, b_lab_med)

    deltas = sorted(
        math.sqrt((p[0] - l_med) ** 2 + (p[1] - a_med) ** 2 + (p[2] - b_lab_med) ** 2)
        for p in labs
    )
    delta_e_medio = round(sum(deltas) / n, 2)
    idx_p90 = min(len(deltas) - 1, int(len(deltas) * 0.90))
    delta_e_p90 = round(deltas[idx_p90], 2)

    if (
        l_med >= LIMIAR_LAB_L_BRANCO
        and croma_med <= LIMIAR_LAB_CROMA_BRANCO
        and delta_e_medio <= LIMIAR_DELTA_E_MEDIO_BRANCO
        and delta_e_p90 <= LIMIAR_DELTA_E_P90_BRANCO
    ):
        return AnaliseBordaLogo(
            valida=True, largura=largura, altura=altura, borda_transparente=False,
            cor_borda_hex=cor_borda_hex, lab_l_medio=round(l_med, 2),
            delta_e_medio=delta_e_medio, delta_e_p90=delta_e_p90,
            modo_recomendado="recortar", motivo="fundo_branco_uniforme",
        )

    if delta_e_medio <= LIMIAR_DELTA_E_MEDIO_UNIFORME and delta_e_p90 <= LIMIAR_DELTA_E_P90_UNIFORME:
        return AnaliseBordaLogo(
            valida=True, largura=largura, altura=altura, borda_transparente=False,
            cor_borda_hex=cor_borda_hex, lab_l_medio=round(l_med, 2),
            delta_e_medio=delta_e_medio, delta_e_p90=delta_e_p90,
            modo_recomendado="integrar_fundo", motivo="borda_uniforme_colorida_ou_escura",
        )

    return AnaliseBordaLogo(
        valida=True, largura=largura, altura=altura, borda_transparente=False,
        cor_borda_hex=cor_borda_hex, lab_l_medio=round(l_med, 2),
        delta_e_medio=delta_e_medio, delta_e_p90=delta_e_p90,
        modo_recomendado="selo", motivo="borda_texturizada_complexa",
    )


def _exportar_logo_integral_webp(logo_original: Path, output_assets_dir: Path) -> Optional[tuple[str, int, int]]:
    """Salva versão WebP otimizada preservando o fundo original (usada por integrar_fundo e selo)."""
    try:
        with Image.open(logo_original) as img:
            corrigida = ImageOps.exif_transpose(img).convert("RGBA")
            if corrigida.width > LOGO_MAX_WIDTH:
                proporcao = LOGO_MAX_WIDTH / float(corrigida.width)
                corrigida = corrigida.resize(
                    (LOGO_MAX_WIDTH, max(1, round(corrigida.height * proporcao))),
                    Image.Resampling.LANCZOS,
                )
            output_assets_dir.mkdir(parents=True, exist_ok=True)
            destino = output_assets_dir / "logo_full.webp"
            corrigida.save(destino, format="WEBP", quality=WEBP_QUALITY, method=6)
            return "assets/logo_full.webp", corrigida.width, corrigida.height
    except (UnidentifiedImageError, OSError):
        return None


def _dimensoes_imagem(caminho: Optional[Path]) -> tuple[Optional[int], Optional[int]]:
    if not caminho or not caminho.is_file():
        return None, None
    try:
        with Image.open(caminho) as img:
            return img.size
    except (UnidentifiedImageError, OSError):
        return None, None


def _cores_texto_sobre_header(header_bg: str) -> tuple[str, str, str]:
    """Retorna `(ink, muted, border)` garantindo contraste WCAG AA sobre `header_bg`."""
    c_branco = razao_contraste(header_bg, BRANCO)
    c_grafite = razao_contraste(header_bg, GRAFITE)
    if c_branco >= c_grafite:
        muted = "#CBD5E1" if razao_contraste(header_bg, "#CBD5E1") >= CONTRASTE_MINIMO_WCAG_AA else "#E2E8F0"
        return "#F8FAFC", muted, "rgba(248, 250, 252, 0.16)"
    muted = "#475569" if razao_contraste(header_bg, "#475569") >= CONTRASTE_MINIMO_WCAG_AA else "#1E293B"
    return "#0F172A", muted, "rgba(15, 23, 42, 0.14)"


def resolver_logo_v3(
    *,
    modo_solicitado: LogoModoV3,
    logo_original_path: Optional[Path],
    logo_recortada_rel: Optional[str],
    logo_recortada_abs: Optional[Path],
    forcar_wordmark: bool,
    output_assets_dir: Path,
    default_header_bg: str,
) -> ResolvedLogoV3:
    """Resolve o modo efetivo de exibição da logo, assets e overrides de cabeçalho."""
    analise = analisar_bordas_logo_cielab(logo_original_path)

    if forcar_wordmark or not analise.valida:
        modo_efetivo: LogoModoEfetivo = "wordmark"
    elif modo_solicitado == "auto":
        modo_efetivo = analise.modo_recomendado
    else:
        modo_efetivo = modo_solicitado

    if modo_efetivo == "wordmark":
        return ResolvedLogoV3(
            modo_solicitado=modo_solicitado,
            modo_efetivo="wordmark",
            modo_recomendado=analise.modo_recomendado,
            motivo_auto=analise.motivo,
            cor_borda_hex=analise.cor_borda_hex,
            delta_e_medio=analise.delta_e_medio,
            usar_wordmark=True,
            usar_mascara_bordas=False,
            usar_selo=False,
            logo_rel_path=None,
            logo_width=None,
            logo_height=None,
        )

    if modo_efetivo == "recortar":
        if logo_recortada_rel and logo_recortada_abs and logo_recortada_abs.is_file():
            w, h = _dimensoes_imagem(logo_recortada_abs)
            return ResolvedLogoV3(
                modo_solicitado=modo_solicitado,
                modo_efetivo="recortar",
                modo_recomendado=analise.modo_recomendado,
                motivo_auto=analise.motivo,
                cor_borda_hex=analise.cor_borda_hex,
                delta_e_medio=analise.delta_e_medio,
                usar_wordmark=False,
                usar_mascara_bordas=False,
                usar_selo=False,
                logo_rel_path=logo_recortada_rel,
                logo_width=w,
                logo_height=h,
            )
        # Fallback seguro se recorte não produziu arquivo: usa integral em selo
        modo_efetivo = "selo"

    integral = (
        _exportar_logo_integral_webp(logo_original_path, output_assets_dir)
        if logo_original_path
        else None
    )
    if integral is None:
        return ResolvedLogoV3(
            modo_solicitado=modo_solicitado,
            modo_efetivo="wordmark",
            modo_recomendado=analise.modo_recomendado,
            motivo_auto="falha_exportacao_integral",
            cor_borda_hex=analise.cor_borda_hex,
            delta_e_medio=analise.delta_e_medio,
            usar_wordmark=True,
            usar_mascara_bordas=False,
            usar_selo=False,
            logo_rel_path=None,
            logo_width=None,
            logo_height=None,
        )

    rel_full, w_full, h_full = integral

    if modo_efetivo == "integrar_fundo":
        header_bg = analise.cor_borda_hex or default_header_bg
        h_ink, h_muted, h_border = _cores_texto_sobre_header(header_bg)
        deep_harmonico = (
            header_bg
            if razao_contraste(header_bg, BRANCO) >= 7.0
            else calcular_brand_deep(header_bg)
        )
        return ResolvedLogoV3(
            modo_solicitado=modo_solicitado,
            modo_efetivo="integrar_fundo",
            modo_recomendado=analise.modo_recomendado,
            motivo_auto=analise.motivo,
            cor_borda_hex=analise.cor_borda_hex,
            delta_e_medio=analise.delta_e_medio,
            usar_wordmark=False,
            usar_mascara_bordas=not analise.borda_transparente,
            usar_selo=False,
            logo_rel_path=rel_full,
            logo_width=w_full,
            logo_height=h_full,
            header_bg_override=header_bg,
            header_ink_override=h_ink,
            header_muted_override=h_muted,
            header_border_override=h_border,
            brand_deep_override=deep_harmonico,
        )

    # modo_efetivo == "selo"
    return ResolvedLogoV3(
        modo_solicitado=modo_solicitado,
        modo_efetivo="selo",
        modo_recomendado=analise.modo_recomendado,
        motivo_auto=analise.motivo,
        cor_borda_hex=analise.cor_borda_hex,
        delta_e_medio=analise.delta_e_medio,
        usar_wordmark=False,
        usar_mascara_bordas=False,
        usar_selo=True,
        logo_rel_path=rel_full,
        logo_width=w_full,
        logo_height=h_full,
    )

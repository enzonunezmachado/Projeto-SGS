"""Processador de imagens e porteiro de qualidade de mídia (Microfase 5).

Responsabilidades:
- Converter imagens aprovadas para `.webp` leve e otimizado (com correção EXIF).
- Porteiro do Hero: aceitar foto real apenas se horizontal (>= 1000px); caso contrário,
  usar foto fallback curada do nicho (`nichos/<nicho>/assets_fallback/`).
- Porteiro de Logo em 3 estágios:
  1. PNG/WebP RGBA já transparente -> preserva e recorta margens.
  2. Fundo branco sólido nas bordas -> flood-fill via Pillow (preserva branco interno).
  3. Fundo complexo -> `rembg` com modelo `isnet-general-use` + `alpha_matting=True`.
  Qualquer falha, ausência ou logo muito pequena (< 140px) ativa automaticamente `usar_wordmark`.
"""

from __future__ import annotations

import hashlib
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Optional

from PIL import Image, ImageOps, UnidentifiedImageError

HERO_MIN_WIDTH = 1000
HERO_FALLBACK_MIN_WIDTH = 800
HERO_MAX_WIDTH = 1600
GALLERY_MIN_SIDE = 320
GALLERY_MAX_WIDTH = 1200
GALLERY_MAX_ITEMS = 6
LOGO_MIN_WIDTH = 140
LOGO_MIN_HEIGHT = 40
LOGO_MAX_WIDTH = 560
WEBP_QUALITY = 82
EXTENSOES_IMAGEM = {".jpg", ".jpeg", ".png", ".webp"}

_REMBG_SESSION: Any = None


@dataclass(frozen=True)
class ProcessedAssets:
    """Resumo determinístico dos arquivos de mídia prontos em `dist/<slug>/assets/`."""

    usar_wordmark: bool
    logo_rel_path: Optional[str]
    logo_origem: Literal[
        "wordmark", "rgba_original", "pillow_branco", "rembg", "original_sem_recorte"
    ]
    logo_caminho_absoluto: Optional[Path]
    hero_rel_path: Optional[str]
    hero_origem: Literal["cliente", "fallback_nicho", "nenhuma"]
    galeria_rel_paths: list[str]
    logo_clara: Optional[bool] = None
    logo_cor_predominante: Optional[str] = None


def _obter_pixels(img: Image.Image) -> list[tuple[int, ...]]:
    metodo = getattr(img, "get_flattened_data", img.getdata)
    return list(metodo())


def _abrir_imagem_segura(caminho: Path) -> Optional[Image.Image]:
    if not caminho.is_file():
        return None
    try:
        with Image.open(caminho) as img:
            corrigida = ImageOps.exif_transpose(img)
            corrigida.load()
            return corrigida.copy()
    except (UnidentifiedImageError, OSError):
        return None


def _redimensionar_largura(img: Image.Image, max_width: int) -> Image.Image:
    if img.width <= max_width:
        return img
    proporcao = max_width / float(img.width)
    nova_altura = max(1, round(img.height * proporcao))
    return img.resize((max_width, nova_altura), Image.Resampling.LANCZOS)


def _possui_transparencia_real(rgba: Image.Image) -> bool:
    pixels = _obter_pixels(rgba)
    if not pixels:
        return False
    transparentes = sum(1 for p in pixels if p[3] < 220)
    return (transparentes / len(pixels)) >= 0.05


def _borda_eh_branco_solido(rgba: Image.Image) -> bool:
    w, h = rgba.size
    acesso = rgba.load()
    if acesso is None:
        return False

    bordas = (
        [acesso[x, 0] for x in range(w)]
        + [acesso[x, h - 1] for x in range(w)]
        + [acesso[0, y] for y in range(1, h - 1)]
        + [acesso[w - 1, y] for y in range(1, h - 1)]
    )
    if not bordas:
        return False
    brancos = sum(1 for r, g, b, a in bordas if a >= 220 and r >= 238 and g >= 238 and b >= 238)
    return (brancos / len(bordas)) >= 0.88


def _remover_fundo_branco_floodfill(rgba: Image.Image) -> Image.Image:
    """Remove apenas o fundo branco conectado às bordas, preservando branco interno."""
    resultado = rgba.copy()
    w, h = resultado.size
    acesso = resultado.load()
    if acesso is None:
        return resultado

    def eh_branco_fundo(x: int, y: int) -> bool:
        r, g, b, a = acesso[x, y]
        return a >= 200 and min(r, g, b) >= 242 and (max(r, g, b) - min(r, g, b)) <= 14

    visitado = bytearray(w * h)
    fila: deque[tuple[int, int]] = deque()

    for x in range(w):
        for y in (0, h - 1):
            idx = y * w + x
            if not visitado[idx] and eh_branco_fundo(x, y):
                visitado[idx] = 1
                fila.append((x, y))
    for y in range(1, h - 1):
        for x in (0, w - 1):
            idx = y * w + x
            if not visitado[idx] and eh_branco_fundo(x, y):
                visitado[idx] = 1
                fila.append((x, y))

    while fila:
        cx, cy = fila.popleft()
        acesso[cx, cy] = (255, 255, 255, 0)
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if 0 <= nx < w and 0 <= ny < h:
                idx = ny * w + nx
                if not visitado[idx] and eh_branco_fundo(nx, ny):
                    visitado[idx] = 1
                    fila.append((nx, ny))

    return resultado


def _remover_fundo_com_rembg(rgba: Image.Image) -> Image.Image:
    """Executa rembg com modelo isnet-general-use e alpha matting para logos."""
    global _REMBG_SESSION
    from rembg import new_session, remove  # import lazy para não pesar em testes/estágios 1 e 2

    if _REMBG_SESSION is None:
        _REMBG_SESSION = new_session("isnet-general-use")

    try:
        saida = remove(
            rgba,
            session=_REMBG_SESSION,
            alpha_matting=True,
            alpha_matting_foreground_threshold=245,
            alpha_matting_background_threshold=15,
            alpha_matting_erode_size=2,
        )
        if saida.getbbox():
            return saida
    except Exception:
        pass
    return remove(rgba, session=_REMBG_SESSION, alpha_matting=False)


def _limpar_halo_borda(rgba: Image.Image) -> Image.Image:
    """Remove pixels semitransparentes ou franja clara colada na borda externa após recorte."""
    resultado = rgba.copy()
    w, h = resultado.size
    acesso = resultado.load()
    if acesso is None:
        return resultado

    for y in range(h):
        for x in range(w):
            r, g, b, a = acesso[x, y]
            if a < 24:
                acesso[x, y] = (0, 0, 0, 0)

    for _ in range(2):
        remover: list[tuple[int, int]] = []
        for y in range(h):
            for x in range(w):
                r, g, b, a = acesso[x, y]
                if a == 0:
                    continue
                toca_transp = any(
                    not (0 <= nx < w and 0 <= ny < h) or acesso[nx, ny][3] == 0
                    for nx in range(x - 1, x + 2)
                    for ny in range(y - 1, y + 2)
                    if (nx, ny) != (x, y)
                )
                if not toca_transp:
                    continue
                delta = max(r, g, b) - min(r, g, b)
                if a < 220 and min(r, g, b) >= 175 and delta <= 42:
                    remover.append((x, y))
        for rx, ry in remover:
            acesso[rx, ry] = (0, 0, 0, 0)
    return resultado


def _recortar_e_salvar_logo(rgba: Image.Image, destino: Path) -> bool:
    limpa = rgba.copy()
    acesso = limpa.load()
    if acesso is not None:
        w, h = limpa.size
        for y in range(h):
            for x in range(w):
                if acesso[x, y][3] < 20:
                    acesso[x, y] = (0, 0, 0, 0)
    bbox = limpa.getbbox()
    if not bbox:
        return False
    recortada = limpa.crop(bbox)
    if recortada.width < 60 or recortada.height < 20:
        return False

    pixels = _obter_pixels(recortada)
    opacos = sum(1 for p in pixels if p[3] >= 180)
    if not pixels or (opacos / len(pixels)) < 0.03:
        return False

    final = _redimensionar_largura(recortada, LOGO_MAX_WIDTH)
    destino.parent.mkdir(parents=True, exist_ok=True)
    final.save(destino, format="WEBP", lossless=True, quality=92)
    return True


def _salvar_logo_original_webp(rgba: Image.Image, destino: Path) -> bool:
    final = _redimensionar_largura(rgba, LOGO_MAX_WIDTH)
    destino.parent.mkdir(parents=True, exist_ok=True)
    final.save(destino, format="WEBP", lossless=True, quality=92)
    return destino.is_file() and destino.stat().st_size > 0


def processar_logo(
    logo_path: Optional[Path],
    output_assets_dir: Path,
    forcar_wordmark: bool = False,
    usar_rembg: bool = True,
    manter_fundo_logo: bool = False,
) -> tuple[
    bool,
    Optional[str],
    Literal["wordmark", "rgba_original", "pillow_branco", "rembg", "original_sem_recorte"],
    Optional[Path],
]:
    """Valida e processa a logo nos 3 estágios, ativando Wordmark em caso de baixa qualidade."""
    if forcar_wordmark or logo_path is None:
        return True, None, "wordmark", None

    img = _abrir_imagem_segura(logo_path)
    if img is None or img.width < LOGO_MIN_WIDTH or img.height < LOGO_MIN_HEIGHT:
        return True, None, "wordmark", None

    proporcao = img.width / float(img.height)
    if proporcao > 10.0 or proporcao < 0.25:
        return True, None, "wordmark", None

    rgba = img.convert("RGBA")
    destino = output_assets_dir / "logo.webp"

    if manter_fundo_logo:
        if _salvar_logo_original_webp(rgba, destino):
            return False, "assets/logo.webp", "original_sem_recorte", destino
        return True, None, "wordmark", None

    # Estágio 1: já possui transparência real
    if _possui_transparencia_real(rgba):
        if _recortar_e_salvar_logo(rgba, destino):
            return False, "assets/logo.webp", "rgba_original", destino
        return True, None, "wordmark", None

    # Estágio 2: fundo branco uniforme conectado às bordas
    if _borda_eh_branco_solido(rgba):
        limpa = _limpar_halo_borda(_remover_fundo_branco_floodfill(rgba))
        if _recortar_e_salvar_logo(limpa, destino):
            return False, "assets/logo.webp", "pillow_branco", destino
        if _salvar_logo_original_webp(rgba, destino):
            return False, "assets/logo.webp", "original_sem_recorte", destino
        return True, None, "wordmark", None

    # Estágio 3: fundo complexo via rembg (isnet-general-use)
    if usar_rembg:
        try:
            limpa = _limpar_halo_borda(_remover_fundo_com_rembg(rgba).convert("RGBA"))
            if _recortar_e_salvar_logo(limpa, destino):
                return False, "assets/logo.webp", "rembg", destino
        except Exception:
            return True, None, "wordmark", None
        if _salvar_logo_original_webp(rgba, destino):
            return False, "assets/logo.webp", "original_sem_recorte", destino

    return True, None, "wordmark", None


def _srgb_linear(c: float) -> float:
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def analisar_contraste_logo_arquivo(logo_abs: Optional[Path]) -> tuple[Optional[bool], Optional[str]]:
    """Calcula se os pixels opacos da logo são claros e sua cor média predominante."""
    if logo_abs is None:
        return None, None
    img = _abrir_imagem_segura(logo_abs)
    if img is None:
        return None, None

    rgba = img.convert("RGBA")
    rgba.thumbnail((80, 80))
    opacos = [p for p in _obter_pixels(rgba) if p[3] >= 160]
    if not opacos:
        return None, None

    total = float(len(opacos))
    lums = [
        0.2126 * _srgb_linear(p[0] / 255.0)
        + 0.7152 * _srgb_linear(p[1] / 255.0)
        + 0.0722 * _srgb_linear(p[2] / 255.0)
        for p in opacos
    ]
    lum_media = sum(lums) / total
    escuras = [p for p, lum in zip(opacos, lums) if lum < 0.14]
    if len(escuras) / total >= 0.20 and lum_media < 0.55:
        amostra = escuras
    else:
        amostra = opacos
    n_amostra = float(len(amostra))
    r_med = sum(p[0] for p in amostra) / n_amostra
    g_med = sum(p[1] for p in amostra) / n_amostra
    b_med = sum(p[2] for p in amostra) / n_amostra
    cor_hex = f"#{round(r_med):02X}{round(g_med):02X}{round(b_med):02X}"
    return lum_media >= 0.45, cor_hex


def _eh_foto_hero_valida(img: Image.Image, min_width: int) -> bool:
    if img.width < min_width or img.width <= img.height:
        return False
    proporcao = img.width / float(img.height)
    return 1.15 <= proporcao <= 2.5


def _listar_imagens_pasta(pasta: Path) -> list[Path]:
    if not pasta.is_dir():
        return []
    return sorted(
        p for p in pasta.iterdir()
        if p.is_file() and p.suffix.lower() in EXTENSOES_IMAGEM
    )


def selecionar_e_processar_hero(
    fotos_cliente: list[Path],
    fallback_dir: Path,
    output_assets_dir: Path,
    slug: str,
) -> tuple[Optional[str], Literal["cliente", "fallback_nicho", "nenhuma"], Optional[Path]]:
    """Seleciona a melhor foto horizontal para o Hero ou cai no fallback do nicho."""
    melhor_cliente: Optional[tuple[int, Path, Image.Image]] = None
    capa_explicita = next((f for f in fotos_cliente if f.stem == "hero"), None)
    if capa_explicita is not None:
        img_capa = _abrir_imagem_segura(capa_explicita)
        if img_capa and min(img_capa.width, img_capa.height) >= GALLERY_MIN_SIDE:
            melhor_cliente = (img_capa.width * img_capa.height, capa_explicita, img_capa)

    if melhor_cliente is None:
        for foto in fotos_cliente:
            img = _abrir_imagem_segura(foto)
            if img and _eh_foto_hero_valida(img, HERO_MIN_WIDTH):
                area = img.width * img.height
                if melhor_cliente is None or area > melhor_cliente[0]:
                    melhor_cliente = (area, foto, img)

    destino = output_assets_dir / "hero.webp"
    output_assets_dir.mkdir(parents=True, exist_ok=True)

    if melhor_cliente is not None:
        _, origem_path, img = melhor_cliente
        otimizada = _redimensionar_largura(img.convert("RGB"), HERO_MAX_WIDTH)
        otimizada.save(destino, format="WEBP", quality=WEBP_QUALITY, method=6)
        if destino.is_file() and destino.stat().st_size > 0:
            return "assets/hero.webp", "cliente", origem_path

    # Fallback determinístico da pasta do nicho (varia por slug)
    candidatos_fallback: list[tuple[Path, Image.Image]] = []
    for foto in _listar_imagens_pasta(fallback_dir):
        img = _abrir_imagem_segura(foto)
        if img and _eh_foto_hero_valida(img, HERO_FALLBACK_MIN_WIDTH):
            candidatos_fallback.append((foto, img))

    if candidatos_fallback:
        indice = int(hashlib.sha256(slug.encode("utf-8")).hexdigest(), 16) % len(candidatos_fallback)
        origem_path, img = candidatos_fallback[indice]
        otimizada = _redimensionar_largura(img.convert("RGB"), HERO_MAX_WIDTH)
        otimizada.save(destino, format="WEBP", quality=WEBP_QUALITY, method=6)
        if destino.is_file() and destino.stat().st_size > 0:
            return "assets/hero.webp", "fallback_nicho", origem_path

    return None, "nenhuma", None


def processar_galeria(
    fotos_cliente: list[Path],
    output_assets_dir: Path,
    ignorar_path: Optional[Path] = None,
    max_galeria: int = GALLERY_MAX_ITEMS,
) -> list[str]:
    """Converte até `max_galeria` fotos reais de obras do cliente para `.webp` otimizado."""
    validas: list[tuple[Path, Image.Image]] = []
    for foto in fotos_cliente:
        img = _abrir_imagem_segura(foto)
        if img and min(img.width, img.height) >= GALLERY_MIN_SIDE:
            validas.append((foto, img))

    # Evita duplicar a foto já usada no Hero quando há variedade suficiente
    if ignorar_path is not None and len(validas) > 3:
        validas = [(p, i) for p, i in validas if p.resolve() != ignorar_path.resolve()]

    limite = max(1, min(12, int(max_galeria)))
    output_assets_dir.mkdir(parents=True, exist_ok=True)
    rel_paths: list[str] = []
    for idx, (_, img) in enumerate(validas[:limite], start=1):
        nome = f"obra_{idx:02d}.webp"
        destino = output_assets_dir / nome
        otimizada = _redimensionar_largura(img.convert("RGB"), GALLERY_MAX_WIDTH)
        otimizada.save(destino, format="WEBP", quality=WEBP_QUALITY, method=6)
        if destino.is_file() and destino.stat().st_size > 0:
            rel_paths.append(f"assets/{nome}")

    return rel_paths


def _resolver_caminho_arquivo(client_dir: Path, rel_ou_abs: str) -> Path:
    caminho = Path(rel_ou_abs)
    return caminho if caminho.is_absolute() else (client_dir / caminho)


def processar_midia_cliente(
    client_dir: Path,
    fallback_dir: Path,
    output_assets_dir: Path,
    slug: str,
    logo_arquivo: Optional[str] = None,
    fotos_arquivos: Optional[list[str]] = None,
    forcar_wordmark: bool = False,
    usar_rembg: bool = True,
    manter_fundo_logo: bool = False,
    max_galeria: int = GALLERY_MAX_ITEMS,
) -> ProcessedAssets:
    """Executa todo o pipeline de mídia do cliente e retorna os caminhos prontos."""
    logo_path = _resolver_caminho_arquivo(client_dir, logo_arquivo) if logo_arquivo else None
    fotos = (
        [_resolver_caminho_arquivo(client_dir, item) for item in fotos_arquivos]
        if fotos_arquivos
        else _listar_imagens_pasta(client_dir / "fotos")
    )
    usar_wordmark, logo_rel, logo_origem, logo_abs = processar_logo(
        logo_path=logo_path, output_assets_dir=output_assets_dir,
        forcar_wordmark=forcar_wordmark, usar_rembg=usar_rembg, manter_fundo_logo=manter_fundo_logo,
    )
    hero_rel, hero_origem, hero_path_usado = selecionar_e_processar_hero(
        fotos_cliente=fotos, fallback_dir=fallback_dir, output_assets_dir=output_assets_dir, slug=slug,
    )
    ignorar = hero_path_usado if hero_origem == "cliente" else None
    galeria_rel = processar_galeria(
        fotos_cliente=fotos, output_assets_dir=output_assets_dir,
        ignorar_path=ignorar, max_galeria=max_galeria,
    )
    logo_clara, logo_cor_predominante = (
        (None, None) if usar_wordmark else analisar_contraste_logo_arquivo(logo_abs)
    )
    return ProcessedAssets(
        usar_wordmark=usar_wordmark, logo_rel_path=logo_rel, logo_origem=logo_origem,
        logo_caminho_absoluto=logo_abs, hero_rel_path=hero_rel, hero_origem=hero_origem,
        galeria_rel_paths=galeria_rel, logo_clara=logo_clara, logo_cor_predominante=logo_cor_predominante,
    )

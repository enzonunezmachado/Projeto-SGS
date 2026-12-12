"""Coletor isolado de fotos em HD e metadados básicos do Google Maps (Fase 1).

Usa Playwright síncrono (estável no Windows) com seletores isolados no topo,
timeout curto e fallback não-bloqueante: se o Maps bloquear, mudar seletores
ou não tiver Playwright instalado, retorna erro estruturado sem travar o fluxo.
"""

from __future__ import annotations

import random
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Optional

from core.maps_media_utils import (
    DEFAULT_HD_WIDTH,
    DEFAULT_MAX_FOTOS,
    MAX_FOTOS_COLETA,
    FinalizedMediaResult,
    MapsCollectionResult,
    MapsPhotoInfo,
    MapsPlaceDetails,
    MapsReviewInfo,
    Orientation,
    analisar_foto_local,
    chave_deduplicacao_foto,
    classificar_orientacao,
    deduplicar_e_normalizar_urls,
    eh_url_foto_maps_valida,
    extrair_url_bruta,
    finalizar_fotos_selecionadas,
    marcar_melhor_hero,
    normalizar_url_foto_hd,
    validar_url_maps,
)

DEFAULT_TIMEOUT_MS = 30_000
HTTP_IMAGE_TIMEOUT_SEC = 15
MAX_IMAGE_BYTES = 12 * 1024 * 1024  # 12 MB por foto
MAX_AVALIACOES = 6

# Todos os seletores CSS/aria-label do Google Maps ficam isolados aqui para manutenção rápida.
SELECTORS: dict[str, tuple[str, ...]] = {
    "cookie_accept": (
        'button[aria-label*="Aceitar tudo" i]',
        'button[aria-label*="Accept all" i]',
        'button:has-text("Aceitar tudo")',
        'button:has-text("Accept all")',
        'form[action*="consent"] button[type="submit"]',
    ),
    "photos_tab": (
        'button[jsaction*="heroHeaderImage"]',
        'button[aria-label*="Foto" i]',
        'button[aria-label*="Photo" i]',
        'div[role="tablist"] button:has-text("Fotos")',
        'div[role="tablist"] button:has-text("Photos")',
    ),
    "photos_scroll_container": (
        'div[role="main"] div.m6QErb.DxyBCb',
        'div[aria-label*="Fotos" i]',
        'div[aria-label*="Photos" i]',
        'div[role="feed"]',
    ),
    "photo_elements": (
        'a[data-photo-index] div[style*="googleusercontent.com"]',
        'button[data-photo-index] div[style*="googleusercontent.com"]',
        'img[src*="googleusercontent.com"]',
        'div[style*="googleusercontent.com"]',
        'img[src*="ggpht.com"]',
        'div[style*="ggpht.com"]',
    ),
    "place_name": ("h1.DUwDvf", 'div[role="main"] h1'),
    "address": (
        'button[data-item-id="address"]',
        'button[aria-label*="Endereço" i]',
        'button[aria-label*="Address" i]',
    ),
    "phone": (
        'button[data-item-id^="phone:"]',
        'button[aria-label*="Telefone" i]',
        'button[aria-label*="Phone" i]',
    ),
    "hours": (
        'div[aria-label*="horário" i]',
        'button[data-item-id="oh"]',
        'div[aria-label*="Hours" i]',
    ),
    "rating": ('div.F7nice span[aria-hidden="true"]', "span.ceNzKf"),
    "reviews_count": (
        'div.F7nice span[aria-label*="avalia" i]',
        'div.F7nice span[aria-label*="review" i]',
    ),
    "reviews_tab": (
        'div[role="tablist"] button:has-text("Avaliações")',
        'div[role="tablist"] button:has-text("Reviews")',
        'button[aria-label*="Avaliações" i]',
        'button[aria-label*="Reviews" i]',
    ),
    "review_card": ("div.jftiEf", "div[data-review-id]"),
    "review_author": ("div.d4r55", "button.WEBjve"),
    "review_stars": (
        "span.kvMYJc",
        'span[aria-label*="estrela" i]',
        'span[aria-label*="star" i]',
    ),
    "review_text": ("span.wiI7pd", "div.MyEned span"),
    "review_date": ("span.rsqaWe",),
    "review_expand": ("button.w8nwRe", 'button:has-text("Mais")', 'button:has-text("More")'),
}

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

__all__ = [
    "DEFAULT_HD_WIDTH",
    "DEFAULT_MAX_FOTOS",
    "DEFAULT_TIMEOUT_MS",
    "FinalizedMediaResult",
    "MapsCollectionResult",
    "MapsPhotoInfo",
    "MapsPlaceDetails",
    "MapsReviewInfo",
    "Orientation",
    "SELECTORS",
    "analisar_foto_local",
    "chave_deduplicacao_foto",
    "classificar_orientacao",
    "coletar_midia_e_dados_maps",
    "deduplicar_e_normalizar_urls",
    "eh_url_foto_maps_valida",
    "extrair_url_bruta",
    "finalizar_fotos_selecionadas",
    "marcar_melhor_hero",
    "normalizar_url_foto_hd",
    "validar_url_maps",
]


def _baixar_imagem_segura(url: str, destino: Path) -> bool:
    """Baixa uma foto validada do Google em disco respeitando timeout e teto de tamanho."""
    if not eh_url_foto_maps_valida(url):
        return False
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=HTTP_IMAGE_TIMEOUT_SEC) as resp:
            content_type = (resp.headers.get("Content-Type") or "").lower()
            if content_type and not content_type.startswith("image/"):
                return False
            dados = resp.read(MAX_IMAGE_BYTES + 1)
    except (urllib.error.URLError, TimeoutError, OSError):
        return False

    if not dados or len(dados) > MAX_IMAGE_BYTES:
        return False
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(dados)
    return True


def _clicar_primeiro_visivel(page: Any, seletores: tuple[str, ...], timeout_ms: int = 2500) -> bool:
    for sel in seletores:
        try:
            loc = page.locator(sel).first
            if loc.count() > 0 and loc.is_visible(timeout=timeout_ms):
                loc.click(timeout=timeout_ms)
                return True
        except Exception:
            continue
    return False


def _texto_primeiro(page: Any, seletores: tuple[str, ...]) -> Optional[str]:
    for sel in seletores:
        try:
            loc = page.locator(sel).first
            if loc.count() > 0:
                txt = (loc.inner_text(timeout=1500) or "").strip()
                if txt:
                    return " ".join(txt.split())
                aria = (loc.get_attribute("aria-label", timeout=1500) or "").strip()
                if aria:
                    return " ".join(aria.split())
        except Exception:
            continue
    return None


def _extrair_numero_float(texto: Optional[str]) -> Optional[float]:
    if not texto:
        return None
    m = re.search(r"(\d[.,]\d)", texto)
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", "."))
    except ValueError:
        return None


def _extrair_numero_int(texto: Optional[str]) -> Optional[int]:
    if not texto:
        return None
    digits = re.sub(r"[^\d]", "", texto)
    return int(digits) if digits else None


def _extrair_dados_e_avaliacoes(page: Any) -> MapsPlaceDetails:
    """Captura metadados e até 6 avaliações 4-5★ em modo best-effort sem bloquear fotos."""
    nome = _texto_primeiro(page, SELECTORS["place_name"])
    endereco = _texto_primeiro(page, SELECTORS["address"])
    telefone = _texto_primeiro(page, SELECTORS["phone"])
    horario = _texto_primeiro(page, SELECTORS["hours"])
    nota = _extrair_numero_float(_texto_primeiro(page, SELECTORS["rating"]))
    total_av = _extrair_numero_int(_texto_primeiro(page, SELECTORS["reviews_count"]))

    avaliacoes: list[MapsReviewInfo] = []
    try:
        if _clicar_primeiro_visivel(page, SELECTORS["reviews_tab"], timeout_ms=2000):
            page.wait_for_timeout(1200)
            for sel_card in SELECTORS["review_card"]:
                cards = page.locator(sel_card)
                qtd = min(cards.count(), 10)
                if qtd == 0:
                    continue
                for idx in range(qtd):
                    card = cards.nth(idx)
                    _clicar_primeiro_visivel(card, SELECTORS["review_expand"], timeout_ms=500)
                    autor = _texto_primeiro(card, SELECTORS["review_author"]) or ""
                    texto = _texto_primeiro(card, SELECTORS["review_text"]) or ""
                    data_rel = _texto_primeiro(card, SELECTORS["review_date"])
                    stars_raw = ""
                    for s_sel in SELECTORS["review_stars"]:
                        try:
                            s_loc = card.locator(s_sel).first
                            if s_loc.count() > 0:
                                stars_raw = s_loc.get_attribute("aria-label", timeout=800) or ""
                                if stars_raw:
                                    break
                        except Exception:
                            continue
                    nota_av = _extrair_numero_int(stars_raw) or 5
                    if len(autor) >= 2 and len(texto) >= 10 and nota_av in (4, 5):
                        avaliacoes.append(
                            MapsReviewInfo(
                                autor=autor[:60],
                                nota=nota_av,
                                texto=texto[:240],
                                data_relativa=data_rel[:30] if data_rel else None,
                            )
                        )
                    if len(avaliacoes) >= MAX_AVALIACOES:
                        break
                if avaliacoes:
                    break
    except Exception:
        pass

    return MapsPlaceDetails(
        nome=nome,
        endereco=endereco,
        telefone=telefone,
        horario=horario,
        nota_google=nota,
        total_avaliacoes=total_av,
        avaliacoes=avaliacoes,
    )


def _coletar_urls_fotos_pagina(page: Any, *, max_fotos: int) -> list[str]:
    """Abre a aba Fotos, rola o painel profundamente com parada antecipada e coleta URLs brutas."""
    _clicar_primeiro_visivel(page, SELECTORS["photos_tab"], timeout_ms=3500)
    page.wait_for_timeout(1400)

    limite_seguro = max(1, min(MAX_FOTOS_COLETA, int(max_fotos)))
    brutas: list[str] = []
    total_anterior = 0
    sem_novas = 0

    for passo in range(24):
        for sel in SELECTORS["photo_elements"]:
            try:
                elementos = page.locator(sel)
                total = min(elementos.count(), 200)
                for idx in range(total):
                    el = elementos.nth(idx)
                    src = el.get_attribute("src", timeout=350) or ""
                    style = el.get_attribute("style", timeout=350) or ""
                    if src:
                        brutas.append(src)
                    if style:
                        brutas.append(style)
            except Exception:
                continue

        unicas = deduplicar_e_normalizar_urls(brutas, limite=limite_seguro)
        if len(unicas) >= limite_seguro:
            return unicas

        if len(unicas) > total_anterior:
            total_anterior = len(unicas)
            sem_novas = 0
        else:
            sem_novas += 1
            if sem_novas >= 3 and passo >= 3:
                return unicas

        rolou = False
        for sel_scroll in SELECTORS["photos_scroll_container"]:
            try:
                cont = page.locator(sel_scroll).first
                if cont.count() > 0:
                    cont.evaluate("el => { el.scrollTop = el.scrollTop + 1200; }")
                    rolou = True
                    break
            except Exception:
                continue
        if not rolou:
            try:
                if hasattr(page, "mouse"):
                    page.mouse.wheel(0, 1200)
                    rolou = True
            except Exception:
                pass
        if not rolou and passo >= 2:
            break
        page.wait_for_timeout(random.randint(320, 580))

    return deduplicar_e_normalizar_urls(brutas, limite=limite_seguro)


def coletar_midia_e_dados_maps(
    url: str,
    destino_raw_dir: Path,
    *,
    max_fotos: int = DEFAULT_MAX_FOTOS,
    timeout_ms: int = DEFAULT_TIMEOUT_MS,
    coletar_dados_extras: bool = True,
    playwright_factory: Optional[Callable[[], Any]] = None,
    downloader: Optional[Callable[[str, Path], bool]] = None,
) -> MapsCollectionResult:
    """Coleta até `max_fotos` imagens em HD (`=w1600`) e metadados do Google Maps.

    Nunca lança exceção operacional para não bloquear o fluxo de cadastro/upload manual.
    """
    try:
        url_validada = validar_url_maps(url)
    except ValueError as exc:
        return MapsCollectionResult(ok=False, url_original=url or "", url_final="", erro=str(exc))

    factory = playwright_factory
    if factory is None:
        try:
            from playwright.sync_api import sync_playwright

            factory = sync_playwright
        except ImportError:
            return MapsCollectionResult(
                ok=False,
                url_original=url_validada,
                url_final="",
                erro=(
                    "Playwright não está instalado. Execute "
                    "`pip install playwright` e `playwright install chromium`."
                ),
            )

    avisos: list[str] = []
    url_final = url_validada
    urls_hd: list[str] = []
    dados = MapsPlaceDetails()

    try:
        with factory() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                context = browser.new_context(
                    viewport={"width": 1366, "height": 900},
                    locale="pt-BR",
                    user_agent=_USER_AGENT,
                )
                page = context.new_page()
                page.set_default_timeout(timeout_ms)
                page.goto(url_validada, wait_until="domcontentloaded", timeout=timeout_ms)
                page.wait_for_timeout(1500)
                _clicar_primeiro_visivel(page, SELECTORS["cookie_accept"], timeout_ms=2500)
                page.wait_for_timeout(800)
                url_final = str(getattr(page, "url", "") or url_validada)

                urls_hd = _coletar_urls_fotos_pagina(page, max_fotos=max_fotos)
                if coletar_dados_extras:
                    _clicar_primeiro_visivel(
                        page,
                        (
                            'button[aria-label*="Voltar" i]',
                            'button[aria-label*="Back" i]',
                            'div[role="tablist"] button:has-text("Visão geral")',
                            'div[role="tablist"] button:has-text("Overview")',
                        ),
                        timeout_ms=2000,
                    )
                    page.wait_for_timeout(600)
                    dados = _extrair_dados_e_avaliacoes(page)
            finally:
                browser.close()
    except Exception as exc:
        return MapsCollectionResult(
            ok=False,
            url_original=url_validada,
            url_final=url_final,
            dados_negocio=dados,
            erro=f"Não foi possível coletar do Google Maps ({type(exc).__name__}): {exc}",
        )

    if not urls_hd:
        return MapsCollectionResult(
            ok=False,
            url_original=url_validada,
            url_final=url_final,
            dados_negocio=dados,
            erro="Nenhuma foto encontrada no link do Google Maps. Suba fotos manualmente.",
        )

    destino_raw_dir.mkdir(parents=True, exist_ok=True)
    for antigo in destino_raw_dir.glob("maps_*.jpg"):
        antigo.unlink(missing_ok=True)

    tarefas = [(idx, img_url, destino_raw_dir / f"maps_{idx:02d}.jpg") for idx, img_url in enumerate(urls_hd, start=1)]
    if downloader is not None:
        baixadas = [(idx, img_url, arq, bool(downloader(img_url, arq))) for idx, img_url, arq in tarefas]
    else:
        with ThreadPoolExecutor(max_workers=6) as pool:
            resultados_dl = list(pool.map(lambda item: _baixar_imagem_segura(item[1], item[2]), tarefas))
        baixadas = [(idx, img_url, arq, ok) for (idx, img_url, arq), ok in zip(tarefas, resultados_dl)]

    fotos_validas: list[MapsPhotoInfo] = []
    for idx, img_url, arq, ok_dl in baixadas:
        if not ok_dl:
            avisos.append(f"Falha ao baixar foto #{idx}.")
            continue
        info = analisar_foto_local(arq, rel_prefix=destino_raw_dir.name, source_url=img_url)
        if info is None:
            arq.unlink(missing_ok=True)
            avisos.append(f"Foto #{idx} ignorada (resolução muito baixa ou inválida).")
            continue
        fotos_validas.append(info)

    fotos_marcadas, hero_sugerido = marcar_melhor_hero(fotos_validas)
    if not fotos_marcadas:
        return MapsCollectionResult(
            ok=False,
            url_original=url_validada,
            url_final=url_final,
            dados_negocio=dados,
            erro="As fotos retornadas pelo Maps estavam inválidas ou pequenas demais.",
            avisos=avisos,
        )

    return MapsCollectionResult(
        ok=True,
        url_original=url_validada,
        url_final=url_final,
        fotos=fotos_marcadas,
        hero_sugerido=hero_sugerido,
        dados_negocio=dados,
        avisos=avisos,
    )

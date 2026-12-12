"""Coletor dedicado de avaliações reais (4–5★) direto do Google Maps.

Isolado de `core/maps_photos.py` para manter ambos os módulos abaixo de 500 linhas,
melhorar a confiabilidade da coleta (com rolagem na aba Avaliações e expansão de
textos truncados) e permitir importar avaliações sob demanda em 1 clique.
"""

from __future__ import annotations

import random
import re
import unicodedata
from typing import Any, Callable, Optional

from pydantic import ValidationError

from core.maps_media_utils import (
    MapsCollectionResult,
    MapsPlaceDetails,
    MapsReviewInfo,
    validar_url_maps,
)
from core.schemas import GoogleReview

DEFAULT_REVIEWS_TIMEOUT_MS = 30_000
MAX_AVALIACOES_MAPS = 6

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

REVIEWS_SCROLL_SELECTORS: tuple[str, ...] = (
    'div[role="main"] div.m6QErb.DxyBCb',
    'div.m6QErb.DxyBCb.kA9KIf.dS8AEf',
    'div[aria-label*="Avaliações" i]',
    'div[aria-label*="Reviews" i]',
    'div[role="feed"]',
)


def _clicar_primeiro_visivel(page_or_loc: Any, seletores: tuple[str, ...], timeout_ms: int = 2500) -> bool:
    for sel in seletores:
        try:
            loc = page_or_loc.locator(sel).first
            if loc.count() > 0 and loc.is_visible(timeout=timeout_ms):
                loc.click(timeout=timeout_ms)
                return True
        except Exception:
            continue
    return False


def _texto_primeiro(page_or_loc: Any, seletores: tuple[str, ...]) -> Optional[str]:
    for sel in seletores:
        try:
            loc = page_or_loc.locator(sel).first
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


def _norm_chave(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto or "")
    limpo = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return " ".join(limpo.lower().split())


def _truncar_limpo(texto: str, limite: int) -> str:
    limpo = " ".join((texto or "").split())
    if len(limpo) <= limite:
        return limpo
    return limpo[: limite - 1].rstrip(" ,.;:") + "…"


def extrair_dados_e_avaliacoes_pagina(
    page: Any,
    selectors: dict[str, tuple[str, ...]],
    *,
    max_avaliacoes: int = MAX_AVALIACOES_MAPS,
) -> MapsPlaceDetails:
    """Captura metadados e até `max_avaliacoes` avaliações reais 4–5★ na página do Google Maps."""
    nome = _texto_primeiro(page, selectors["place_name"])
    endereco = _texto_primeiro(page, selectors["address"])
    telefone = _texto_primeiro(page, selectors["phone"])
    horario = _texto_primeiro(page, selectors["hours"])
    nota = _extrair_numero_float(_texto_primeiro(page, selectors["rating"]))
    total_av = _extrair_numero_int(_texto_primeiro(page, selectors["reviews_count"]))

    limite = max(1, min(MAX_AVALIACOES_MAPS, int(max_avaliacoes)))
    avaliacoes: list[MapsReviewInfo] = []
    chaves_vistas: set[tuple[str, str]] = set()

    try:
        if _clicar_primeiro_visivel(page, selectors["reviews_tab"], timeout_ms=2800):
            page.wait_for_timeout(1200)
            sem_novas = 0

            for passo in range(5):
                antes = len(avaliacoes)
                for sel_card in selectors["review_card"]:
                    cards = page.locator(sel_card)
                    qtd = min(cards.count(), 25)
                    if qtd == 0:
                        continue
                    for idx in range(qtd):
                        if len(avaliacoes) >= limite:
                            break
                        card = cards.nth(idx)
                        _clicar_primeiro_visivel(card, selectors["review_expand"], timeout_ms=400)
                        autor = _texto_primeiro(card, selectors["review_author"]) or ""
                        texto = _texto_primeiro(card, selectors["review_text"]) or ""
                        data_rel = _texto_primeiro(card, selectors["review_date"])
                        stars_raw = ""
                        for s_sel in selectors["review_stars"]:
                            try:
                                s_loc = card.locator(s_sel).first
                                if s_loc.count() > 0:
                                    stars_raw = s_loc.get_attribute("aria-label", timeout=800) or ""
                                    if stars_raw:
                                        break
                            except Exception:
                                continue
                        nota_av = _extrair_numero_int(stars_raw) or 5
                        if len(autor) < 2 or len(texto) < 10 or nota_av not in (4, 5):
                            continue
                        autor_limpo = _truncar_limpo(autor, 60)
                        texto_limpo = _truncar_limpo(texto, 240)
                        chave = (_norm_chave(autor_limpo), _norm_chave(texto_limpo[:80]))
                        if chave in chaves_vistas:
                            continue
                        chaves_vistas.add(chave)
                        avaliacoes.append(
                            MapsReviewInfo(
                                autor=autor_limpo,
                                nota=nota_av,
                                texto=texto_limpo,
                                data_relativa=_truncar_limpo(data_rel, 30) if data_rel else None,
                            )
                        )
                    if len(avaliacoes) >= limite:
                        break

                if len(avaliacoes) >= limite:
                    break
                if len(avaliacoes) == antes:
                    sem_novas += 1
                    if sem_novas >= 2:
                        break
                else:
                    sem_novas = 0

                rolou = False
                for sel_scroll in REVIEWS_SCROLL_SELECTORS:
                    try:
                        cont = page.locator(sel_scroll).first
                        if cont.count() > 0:
                            cont.evaluate("el => { el.scrollTop = el.scrollTop + 1000; }")
                            rolou = True
                            break
                    except Exception:
                        continue
                if not rolou:
                    try:
                        if hasattr(page, "mouse"):
                            page.mouse.wheel(0, 1000)
                            rolou = True
                    except Exception:
                        pass
                if not rolou and passo >= 1:
                    break
                page.wait_for_timeout(random.randint(350, 600))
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


def mesclar_avaliacoes_google(
    existentes: list[GoogleReview],
    novas_maps: list[MapsReviewInfo],
    *,
    substituir: bool = False,
    limite: int = MAX_AVALIACOES_MAPS,
) -> tuple[list[GoogleReview], int]:
    """Converte `MapsReviewInfo` em `GoogleReview` validados e mescla sem duplicatas."""
    base: list[GoogleReview] = [] if substituir else list(existentes)
    chaves: set[tuple[str, str]] = {
        (_norm_chave(r.autor), _norm_chave(r.texto[:80])) for r in base
    }
    adicionadas = 0

    for item in novas_maps:
        if len(base) >= limite:
            break
        autor = _truncar_limpo(item.autor, 60)
        texto = _truncar_limpo(item.texto, 240)
        data_rel = _truncar_limpo(item.data_relativa or "", 30) or None
        chave = (_norm_chave(autor), _norm_chave(texto[:80]))
        if chave in chaves:
            continue
        try:
            rev = GoogleReview(autor=autor, nota=int(item.nota), texto=texto, data_relativa=data_rel)
        except (ValidationError, ValueError, TypeError):
            continue
        base.append(rev)
        chaves.add(chave)
        adicionadas += 1

    return base[:limite], adicionadas


def coletar_avaliacoes_google_maps(
    url: str,
    *,
    max_avaliacoes: int = MAX_AVALIACOES_MAPS,
    timeout_ms: int = DEFAULT_REVIEWS_TIMEOUT_MS,
    playwright_factory: Optional[Callable[[], Any]] = None,
) -> MapsCollectionResult:
    """Abre a ficha do Google Maps focada apenas nas avaliações reais 4–5★ (rápido e não-bloqueante)."""
    from core.maps_photos import SELECTORS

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

    url_final = url_validada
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
                page.wait_for_timeout(700)
                url_final = str(getattr(page, "url", "") or url_validada)
                dados = extrair_dados_e_avaliacoes_pagina(
                    page, SELECTORS, max_avaliacoes=max_avaliacoes
                )
            finally:
                browser.close()
    except Exception as exc:
        return MapsCollectionResult(
            ok=False,
            url_original=url_validada,
            url_final=url_final,
            dados_negocio=dados,
            erro=f"Não foi possível coletar avaliações do Google Maps ({type(exc).__name__}): {exc}",
        )

    if not dados.avaliacoes:
        return MapsCollectionResult(
            ok=False,
            url_original=url_validada,
            url_final=url_final,
            dados_negocio=dados,
            erro=(
                "Nenhuma avaliação 4–5★ com texto foi encontrada nesta ficha do Google Maps. "
                "Confirme o link ou adicione manualmente abaixo."
            ),
        )

    return MapsCollectionResult(
        ok=True,
        url_original=url_validada,
        url_final=url_final,
        dados_negocio=dados,
    )

"""Captura de prints (viewport visível ou página inteira) do preview local via Playwright Chromium.

Usa um servidor HTTP efêmero local (`127.0.0.1`, porta aleatória) apontando apenas para a pasta
estática do build (`dist/<slug>/` ou `dist/_rascunho_estudio/<slug>/`), evitando deadlocks com o
uvicorn e carregando CSS, fontes locais WOFF2 e imagens WebP com fidelidade total.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
from typing import Any, Callable, Literal, Optional

ViewportPrint = Literal["mobile", "desktop"]
ModoPrint = Literal["viewport", "full"]


class PreviewPrintError(RuntimeError):
    """Erro controlado ao capturar screenshot do preview local."""


@dataclass(frozen=True)
class SpecPrint:
    """Parâmetros normalizados de captura para o navegador headless."""

    viewport: ViewportPrint
    modo: ModoPrint
    largura: int
    altura: int
    device_scale_factor: int
    is_mobile: bool
    has_touch: bool
    full_page: bool
    scroll_y: int


def resolver_spec_print(
    viewport: str,
    modo: str,
    *,
    scroll_y: int = 0,
) -> SpecPrint:
    """Valida e normaliza viewport (`mobile`|`desktop`), modo (`viewport`|`full`) e rolagem."""
    vp = (viewport or "").strip().lower()
    if vp not in ("mobile", "desktop"):
        raise PreviewPrintError("Formato inválido. Use 'mobile' ou 'desktop'.")

    md = (modo or "").strip().lower()
    if md not in ("viewport", "full"):
        raise PreviewPrintError("Modo de print inválido. Use 'viewport' ou 'full'.")

    try:
        rolagem = int(scroll_y or 0)
    except (TypeError, ValueError) as exc:
        raise PreviewPrintError("Posição de rolagem inválida.") from exc
    rolagem = max(0, min(rolagem, 50_000))

    if vp == "mobile":
        return SpecPrint(
            viewport="mobile",
            modo=md,  # type: ignore[arg-type]
            largura=390,
            altura=844,
            device_scale_factor=2,
            is_mobile=True,
            has_touch=True,
            full_page=(md == "full"),
            scroll_y=0 if md == "full" else rolagem,
        )

    return SpecPrint(
        viewport="desktop",
        modo=md,  # type: ignore[arg-type]
        largura=1440,
        altura=900,
        device_scale_factor=1,
        is_mobile=False,
        has_touch=False,
        full_page=(md == "full"),
        scroll_y=0 if md == "full" else rolagem,
    )


def montar_nome_arquivo_print(
    slug: str,
    viewport: ViewportPrint,
    modo: ModoPrint,
    *,
    rascunho: bool = False,
) -> str:
    """Monta nome de arquivo PNG descritivo e seguro para download/envio."""
    sufixo_vp = "celular" if viewport == "mobile" else "pc"
    sufixo_modo = "pagina-inteira" if modo == "full" else "tela"
    sufixo_rasc = "-rascunho" if rascunho else ""
    return f"{slug}-{sufixo_vp}-{sufixo_modo}{sufixo_rasc}.png"


class _SilentStaticHandler(SimpleHTTPRequestHandler):
    """Handler estático somente leitura sem poluir stdout com logs de acesso."""

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


def _iniciar_servidor_estatico_local(dist_dir: Path) -> tuple[ThreadingHTTPServer, threading.Thread, str]:
    """Inicia servidor HTTP temporário em 127.0.0.1:0 restrito exclusivamente a `dist_dir`."""
    handler_cls = partial(_SilentStaticHandler, directory=str(dist_dir.resolve()))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    port = int(server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
    thread.start()
    return server, thread, f"http://127.0.0.1:{port}/index.html"


def _preparar_pagina_para_print(page: Any, spec: SpecPrint) -> None:
    """Garante fontes, imagens lazy e blocos `.reveal` visíveis antes de fotografar."""
    page.evaluate(
        """async (scrollY) => {
          document.documentElement.classList.remove("js-reveal");
          document.querySelectorAll(".reveal").forEach((el) => {
            el.classList.add("is-visible");
            el.style.opacity = "1";
            el.style.transform = "none";
            el.style.transition = "none";
          });
          document.querySelectorAll("img").forEach((img) => {
            try { img.loading = "eager"; } catch (_) {}
          });
          if (document.fonts && document.fonts.ready) {
            await Promise.race([document.fonts.ready, new Promise((r) => setTimeout(r, 2000))]);
          }
          const imgs = Array.from(document.images || []);
          await Promise.race([
            Promise.all(
              imgs.map((img) =>
                img.complete
                  ? Promise.resolve()
                  : new Promise((res) => {
                      img.addEventListener("load", res, { once: true });
                      img.addEventListener("error", res, { once: true });
                    })
              )
            ),
            new Promise((r) => setTimeout(r, 2500)),
          ]);
          if (scrollY > 0) {
            window.scrollTo({ top: scrollY, behavior: "instant" });
          } else {
            window.scrollTo({ top: 0, behavior: "instant" });
          }
        }""",
        spec.scroll_y,
    )
    page.wait_for_timeout(120)


def capturar_print_preview(
    dist_dir: Path,
    *,
    viewport: str,
    modo: str,
    scroll_y: int = 0,
    timeout_ms: int = 25_000,
    playwright_factory: Optional[Callable[[], Any]] = None,
) -> bytes:
    """Renderiza `dist_dir/index.html` no Chromium headless e devolve os bytes PNG."""
    spec = resolver_spec_print(viewport, modo, scroll_y=scroll_y)
    if not dist_dir.is_dir() or not (dist_dir / "index.html").is_file():
        raise PreviewPrintError("Site ainda não gerado. Gere o preview antes de tirar print.")

    factory = playwright_factory
    if factory is None:
        try:
            from playwright.sync_api import sync_playwright

            factory = sync_playwright
        except ModuleNotFoundError as exc:
            raise PreviewPrintError(
                "Playwright não está instalado. Execute 'pip install playwright' e 'playwright install chromium'."
            ) from exc

    server, thread, url = _iniciar_servidor_estatico_local(dist_dir)
    try:
        with factory() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                context = browser.new_context(
                    viewport={"width": spec.largura, "height": spec.altura},
                    device_scale_factor=spec.device_scale_factor,
                    is_mobile=spec.is_mobile,
                    has_touch=spec.has_touch,
                    locale="pt-BR",
                )
                try:
                    page = context.new_page()
                    page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                    try:
                        page.wait_for_load_state("networkidle", timeout=4_000)
                    except Exception:
                        pass
                    _preparar_pagina_para_print(page, spec)
                    return bytes(
                        page.screenshot(
                            type="png",
                            full_page=spec.full_page,
                            animations="disabled",
                            timeout=timeout_ms,
                        )
                    )
                finally:
                    context.close()
            finally:
                browser.close()
    except PreviewPrintError:
        raise
    except Exception as exc:
        msg = str(exc)
        if "Executable doesn't exist" in msg or "playwright install" in msg.lower():
            raise PreviewPrintError(
                "Navegador Chromium do Playwright não encontrado. Execute 'playwright install chromium'."
            ) from exc
        raise PreviewPrintError(f"Falha ao capturar print do preview: {msg}") from exc
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2.0)

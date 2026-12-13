"""Utilitários de SEO de produção, redes sociais seguras e arquivos estáticos (`robots.txt`, `sitemap.xml`, `404.html`).

Módulo puro (stdlib) para permitir validação unitária direta e manter `core/schemas.py`
e `core/builder_v3.py` enxutos (< 500 linhas).
"""

from __future__ import annotations

import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional
from urllib.parse import quote, urlparse

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_HANDLE_RE = re.compile(r"^@?([A-Za-z0-9._\-]{2,80})$")


def _validar_http_url(url: str) -> Optional[str]:
    limpa = url.strip()
    if not limpa:
        return None
    parsed = urlparse(limpa)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    return limpa


def normalizar_url_instagram(valor: Optional[str]) -> Optional[str]:
    """Aceita `@usuario`, `usuario`, `instagram.com/usuario` ou URL completa segura."""
    if not valor:
        return None
    bruto = str(valor).strip()
    if not bruto:
        return None
    low = bruto.lower()
    if low.startswith(("javascript:", "data:", "vbscript:")):
        raise ValueError("URL de Instagram inválida.")
    if low.startswith(("http://", "https://")):
        ok = _validar_http_url(bruto)
        if not ok:
            raise ValueError("URL de Instagram inválida.")
        return ok
    if "instagram.com/" in low or "instagr.am/" in low:
        ok = _validar_http_url("https://" + bruto.lstrip("/"))
        if not ok:
            raise ValueError("URL de Instagram inválida.")
        return ok
    m = _HANDLE_RE.match(bruto.strip("/"))
    if not m:
        raise ValueError("Informe um @usuário ou link válido do Instagram.")
    return f"https://www.instagram.com/{m.group(1)}"


def normalizar_url_facebook(valor: Optional[str]) -> Optional[str]:
    """Aceita nome de página, `facebook.com/pagina` ou URL completa segura."""
    if not valor:
        return None
    bruto = str(valor).strip()
    if not bruto:
        return None
    low = bruto.lower()
    if low.startswith(("javascript:", "data:", "vbscript:")):
        raise ValueError("URL de Facebook inválida.")
    if low.startswith(("http://", "https://")):
        ok = _validar_http_url(bruto)
        if not ok:
            raise ValueError("URL de Facebook inválida.")
        return ok
    if "facebook.com/" in low or "fb.com/" in low:
        ok = _validar_http_url("https://" + bruto.lstrip("/"))
        if not ok:
            raise ValueError("URL de Facebook inválida.")
        return ok
    m = _HANDLE_RE.match(bruto.strip("/"))
    if not m:
        raise ValueError("Informe um nome de página ou link válido do Facebook.")
    return f"https://www.facebook.com/{m.group(1)}"


def normalizar_email_contato(valor: Optional[str]) -> Optional[str]:
    """Valida e normaliza e-mail opcional de contato comercial."""
    if not valor:
        return None
    bruto = str(valor).strip().lower()
    if not bruto:
        return None
    if not _EMAIL_RE.match(bruto):
        raise ValueError("Informe um e-mail válido (ex.: contato@empresa.com.br).")
    return bruto


def montar_faq_json_ld(faq_itens: Iterable[Any]) -> Optional[str]:
    """Gera bloco Schema.org `FAQPage` a partir das perguntas reais do site."""
    entidades: list[dict[str, Any]] = []
    for item in faq_itens or ():
        pergunta = str(getattr(item, "pergunta", "") or "").strip()
        resposta = str(getattr(item, "resposta", "") or "").strip()
        if pergunta and resposta:
            entidades.append(
                {
                    "@type": "Question",
                    "name": pergunta,
                    "acceptedAnswer": {
                        "@type": "Answer",
                        "text": resposta,
                    },
                }
            )
    if not entidades:
        return None
    payload = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": entidades,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def gerar_robots_txt(*, modo_demonstracao: bool, deploy_url: Optional[str]) -> str:
    """Gera `robots.txt` respeitando `modo_demonstracao` (bloqueia indexação em prévia)."""
    if modo_demonstracao:
        return "User-agent: *\nDisallow: /\n"
    linhas = ["User-agent: *", "Allow: /"]
    url_ok = _validar_http_url(deploy_url or "")
    if url_ok:
        linhas.append(f"Sitemap: {url_ok.rstrip('/')}/sitemap.xml")
    return "\n".join(linhas) + "\n"


def gerar_sitemap_xml(deploy_url: Optional[str], *, lastmod_iso: Optional[str] = None) -> Optional[str]:
    """Gera `sitemap.xml` mínimo para sites em produção com URL pública definida."""
    url_ok = _validar_http_url(deploy_url or "")
    if not url_ok:
        return None
    data_mod = lastmod_iso or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    loc = html.escape(url_ok.rstrip("/") + "/", quote=True)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        "  <url>\n"
        f"    <loc>{loc}</loc>\n"
        f"    <lastmod>{html.escape(data_mod)}</lastmod>\n"
        "    <changefreq>monthly</changefreq>\n"
        "    <priority>1.0</priority>\n"
        "  </url>\n"
        "</urlset>\n"
    )


def gerar_html_404(
    *,
    nome_empresa: str,
    cidade: str,
    uf: str,
    whatsapp_e164: str,
    brand_hex: str,
    brand_ink_hex: str,
    surface_hex: str,
    ink_hex: str,
    muted_hex: str,
) -> str:
    """Gera página 404 estática leve e alinhada à paleta WCAG do cliente."""
    nome_esc = html.escape(nome_empresa)
    local_esc = html.escape(f"{cidade} - {uf}")
    msg_wa = quote(f"[Site] Olá, {nome_empresa}! Preciso de ajuda para encontrar uma informação no site.")
    wa_href = f"https://wa.me/{html.escape(whatsapp_e164)}?text={msg_wa}"
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="robots" content="noindex" />
  <meta name="theme-color" content="{html.escape(brand_hex)}" />
  <title>Página não encontrada — {nome_esc}</title>
  <style>
    body{{margin:0;min-height:100vh;display:grid;place-items:center;padding:24px;font-family:system-ui,-apple-system,sans-serif;background:{html.escape(surface_hex)};color:{html.escape(ink_hex)}}}
    main{{max-width:460px;text-align:center}}
    h1{{font-size:2rem;margin:0 0 12px}}
    p{{color:{html.escape(muted_hex)};line-height:1.5;margin:0 0 24px}}
    .acoes{{display:flex;flex-wrap:wrap;gap:12px;justify-content:center}}
    a{{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:10px 20px;border-radius:999px;font-weight:600;text-decoration:none}}
    .prim{{background:{html.escape(brand_hex)};color:{html.escape(brand_ink_hex)}}}
    .sec{{border:1px solid currentColor;color:{html.escape(ink_hex)}}}
  </style>
</head>
<body>
  <main>
    <p style="font-weight:700;letter-spacing:.08em;text-transform:uppercase;font-size:.75rem;margin-bottom:8px">{nome_esc} · {local_esc}</p>
    <h1>Página não encontrada</h1>
    <p>O endereço que você tentou acessar não existe ou foi movido. Volte para a página inicial ou fale direto no WhatsApp.</p>
    <div class="acoes">
      <a class="prim" href="./">Voltar ao início</a>
      <a class="sec" href="{wa_href}" target="_blank" rel="noopener noreferrer">Falar no WhatsApp</a>
    </div>
  </main>
</body>
</html>
"""


def gerar_arquivos_seo_producao(
    dist_dir: Path,
    *,
    facts: Any,
    theme: Any,
    deploy_url: Optional[str] = None,
) -> dict[str, Path]:
    """Escreve `robots.txt`, `sitemap.xml` (em produção com URL) e `404.html` em `dist_dir`."""
    dist_dir.mkdir(parents=True, exist_ok=True)
    gerados: dict[str, Path] = {}

    modo_demo = bool(getattr(facts, "modo_demonstracao", False))
    robots_path = dist_dir / "robots.txt"
    robots_path.write_text(
        gerar_robots_txt(modo_demonstracao=modo_demo, deploy_url=deploy_url),
        encoding="utf-8",
    )
    gerados["robots"] = robots_path

    sitemap_path = dist_dir / "sitemap.xml"
    sitemap_xml = None if modo_demo else gerar_sitemap_xml(deploy_url)
    if sitemap_xml:
        sitemap_path.write_text(sitemap_xml, encoding="utf-8")
        gerados["sitemap"] = sitemap_path
    elif sitemap_path.is_file():
        sitemap_path.unlink(missing_ok=True)

    p404_path = dist_dir / "404.html"
    p404_path.write_text(
        gerar_html_404(
            nome_empresa=str(getattr(facts, "nome_empresa", "")),
            cidade=str(getattr(facts, "cidade", "")),
            uf=str(getattr(facts, "uf", "")),
            whatsapp_e164=str(getattr(facts, "whatsapp_e164", "")),
            brand_hex=str(getattr(theme, "brand", "#0F172A")),
            brand_ink_hex=str(getattr(theme, "brand_ink", "#FFFFFF")),
            surface_hex=str(getattr(theme, "surface", "#F8FAFC")),
            ink_hex=str(getattr(theme, "ink", "#0F172A")),
            muted_hex=str(getattr(theme, "muted", "#475569")),
        ),
        encoding="utf-8",
    )
    gerados["404"] = p404_path
    return gerados

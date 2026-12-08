"""Baixa e empacota fontes WOFF2 (latin + latin-ext) para os 4 DNAs do Motor v3.

Uso na VM (executar apenas 1 vez):
    python scripts/baixar_fontes_v3.py

Após baixar, o Motor v3 detecta automaticamente os arquivos em `blocos/v3/fonts/<dna>/`
e embute apenas os `.woff2` do DNA escolhido em `dist/<slug>/assets/fonts/` (zero CDN).
"""

from __future__ import annotations

import json
import re
import sys
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from core.dna import DNAS_V3  # noqa: E402

FONTS_ROOT = BASE_DIR / "blocos" / "v3" / "fonts"
USER_AGENT_WOFF2 = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

_BLOCK_RE = re.compile(r"/\*\s*([a-z0-9-]+)\s*\*/\s*@font-face\s*\{([^}]+)\}", re.IGNORECASE)
_FAMILY_RE = re.compile(r"font-family:\s*['\"]([^'\"]+)['\"]")
_WEIGHT_RE = re.compile(r"font-weight:\s*(\d+)")
_URL_RE = re.compile(r"url\((https://[^)]+\.woff2)\)")
_RANGE_RE = re.compile(r"unicode-range:\s*([^;]+);")


def _slug_fonte(texto: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-")


def _baixar_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT_WOFF2})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read()


def baixar_fontes_todos_dnas(destino_root: Path = FONTS_ROOT) -> dict[str, int]:
    """Baixa subsets latin e latin-ext em WOFF2 para todos os 4 DNAs."""
    resumo: dict[str, int] = {}
    for dna_id, dna in DNAS_V3.items():
        css_texto = _baixar_bytes(dna.google_fonts_url).decode("utf-8")
        pasta_dna = destino_root / dna_id
        pasta_dna.mkdir(parents=True, exist_ok=True)

        manifest: list[dict[str, str]] = []
        vistos: set[str] = set()
        for match in _BLOCK_RE.finditer(css_texto):
            subset = match.group(1).strip().lower()
            if subset not in ("latin", "latin-ext"):
                continue
            bloco = match.group(2)
            m_fam = _FAMILY_RE.search(bloco)
            m_w = _WEIGHT_RE.search(bloco)
            m_url = _URL_RE.search(bloco)
            m_range = _RANGE_RE.search(bloco)
            if not (m_fam and m_w and m_url):
                continue

            family = m_fam.group(1)
            weight = m_w.group(1)
            url = m_url.group(1)
            unicode_range = m_range.group(1).strip() if m_range else ""
            nome_arquivo = f"{_slug_fonte(family)}-{weight}-{subset}.woff2"
            if nome_arquivo in vistos:
                continue
            vistos.add(nome_arquivo)

            dados = _baixar_bytes(url)
            (pasta_dna / nome_arquivo).write_bytes(dados)
            manifest.append(
                {
                    "family": family,
                    "weight": weight,
                    "subset": subset,
                    "file": nome_arquivo,
                    "unicode_range": unicode_range,
                }
            )

        manifest_path = pasta_dna / "manifest.json"
        manifest_path.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        resumo[dna_id] = len(manifest)
    return resumo


def main() -> int:
    print("Baixando fontes WOFF2 (latin + latin-ext) dos 4 DNAs do Motor v3...")
    resumo = baixar_fontes_todos_dnas()
    for dna_id, qtd in resumo.items():
        print(f"  - {dna_id}: {qtd} arquivo(s) .woff2 prontos em blocos/v3/fonts/{dna_id}/")
    print("Concluído! Os próximos builds v3 usarão fontes 100% locais (zero CDN).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

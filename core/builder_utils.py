"""Utilitários compartilhados do builder (JSON-LD e compilação Tailwind CLI)."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional

from core.schemas import ClientFacts, NicheConfig

BASE_DIR = Path(__file__).resolve().parent.parent


class BuilderError(RuntimeError):
    """Erro de montagem do site estático com instrução clara ao operador."""


def montar_json_ld(
    facts: ClientFacts,
    niche: NicheConfig,
    *,
    deploy_url: Optional[str] = None,
) -> str:
    """Constrói JSON-LD Schema.org determinístico apenas com dados factuais."""
    payload: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": niche.schema_org_type,
        "name": facts.nome_empresa,
        "telephone": f"+{facts.whatsapp_e164}",
        "address": {
            "@type": "PostalAddress",
            "streetAddress": facts.endereco_completo,
            "addressLocality": facts.cidade,
            "addressRegion": facts.uf,
            "addressCountry": "BR",
        },
        "openingHours": facts.horario_funcionamento,
    }
    if deploy_url and deploy_url.strip().startswith(("http://", "https://")):
        payload["url"] = deploy_url.strip().rstrip("/") + "/"
    if getattr(facts, "email_contato", None):
        payload["email"] = facts.email_contato
    same_as = [
        u for u in (
            getattr(facts, "instagram_url", None),
            getattr(facts, "facebook_url", None),
            getattr(facts, "link_maps", None),
        )
        if u and str(u).strip().startswith(("http://", "https://"))
    ]
    if same_as:
        payload["sameAs"] = same_as
    if facts.latitude is not None and facts.longitude is not None:
        payload["geo"] = {
            "@type": "GeoCoordinates",
            "latitude": facts.latitude,
            "longitude": facts.longitude,
        }
    if facts.nota_google is not None and facts.total_avaliacoes:
        payload["aggregateRating"] = {
            "@type": "AggregateRating",
            "ratingValue": facts.nota_google,
            "reviewCount": facts.total_avaliacoes,
        }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def localizar_tailwind_cli(base_dir: Path = BASE_DIR) -> str:
    """Localiza o binário do Tailwind Standalone CLI na raiz ou no PATH."""
    nome_bin = "tailwindcss.exe" if sys.platform.startswith("win") else "tailwindcss"
    local_bin = base_dir / nome_bin
    if local_bin.is_file():
        return str(local_bin)

    encontrado = shutil.which("tailwindcss")
    if encontrado:
        return encontrado

    raise BuilderError(
        "Tailwind Standalone CLI não encontrado. Instale com `pip install -r requirements.txt` "
        "ou coloque o executável na raiz do projeto."
    )


def _montar_tokens_por_site(tokens_css_path: Path, content_html_path: Path, entry_dir: Path) -> str:
    """Reescreve tokens.css com `source(none)` e `@source` apontando só para o HTML do cliente."""
    rel_html = os.path.relpath(content_html_path.resolve(), entry_dir.resolve()).replace("\\", "/")
    if not rel_html.startswith("."):
        rel_html = f"./{rel_html}"

    conteudo = tokens_css_path.read_text(encoding="utf-8")
    conteudo = re.sub(r"^\s*@source\s+[^;]+;\s*\r?\n?", "", conteudo, flags=re.MULTILINE)
    import_re = re.compile(r'@import\s+["\']tailwindcss["\'](?:\s+source\([^)]*\))?\s*;')
    substituicao = f'@import "tailwindcss" source(none);\n@source "{rel_html}";'
    if import_re.search(conteudo):
        return import_re.sub(substituicao, conteudo, count=1)
    return f"{substituicao}\n{conteudo}"


def compilar_tailwind(
    tokens_css_path: Path,
    output_css: Path,
    *,
    base_dir: Path = BASE_DIR,
    tailwind_bin: Optional[str] = None,
    content_html_path: Optional[Path] = None,
) -> int:
    """Compila `tokens.css` com `--minify` (por site se `content_html_path` for informado)."""
    if not tokens_css_path.is_file():
        raise BuilderError(f"Arquivo de tokens CSS não encontrado: {tokens_css_path}")

    cli = tailwind_bin or localizar_tailwind_cli(base_dir)
    output_css.parent.mkdir(parents=True, exist_ok=True)

    temp_entry: Optional[Path] = None
    input_css = tokens_css_path
    if content_html_path is not None and content_html_path.is_file():
        temp_entry = output_css.parent / "_tw_entry.css"
        temp_entry.write_text(
            _montar_tokens_por_site(tokens_css_path, content_html_path, output_css.parent),
            encoding="utf-8",
        )
        input_css = temp_entry

    try:
        cmd = [cli, "-i", str(input_css), "-o", str(output_css), "--minify"]
        proc = subprocess.run(cmd, cwd=base_dir, capture_output=True, text=True)
        if proc.returncode != 0 or not output_css.is_file():
            detalhe = (proc.stderr or proc.stdout or "falha desconhecida").strip()
            raise BuilderError(f"Erro ao compilar CSS via Tailwind CLI: {detalhe}")
        return output_css.stat().st_size
    finally:
        if temp_entry is not None:
            temp_entry.unlink(missing_ok=True)

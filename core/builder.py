"""Montador ponta a ponta da Fábrica de Sites Comerciais (Microfase 11).

Orquestra o pipeline completo sem misturar Fatos vs. Copy:
1. Carrega `ClientFacts` (`entrada/<slug>/dados.json`) e `NicheConfig` (`nichos/<nicho>/config.json`).
2. Processa logo/Hero/galeria via `core/image_processor.py`.
3. Obtém `SiteCopyAI` via `core/ai_writer.py` (cache local, API ou Plano B com `--sem-ia`).
4. Resolve tema WCAG AA (`>= 4.5:1`) via `core/color_engine.py`.
5. Monta JSON-LD determinístico, renderiza `blocos/site_completo.html` e compila `styles.css`
   via Tailwind CSS Standalone CLI (`--minify`) para `dist/<slug>/`.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape
from pydantic import ValidationError

from core.ai_writer import AIWriterError, WriterOutcome, gerar_copy_site
from core.color_engine import (
    ResolvedTheme,
    extrair_dupla_cores_logo,
    extrair_paleta_neutra_logo,
    resolver_tema_cores,
)
from core.image_processor import EXTENSOES_IMAGEM, ProcessedAssets, processar_midia_cliente
from core.presets import preset_foi_solicitado, proteger_contraste_logo, resolver_preset
from core.schemas import ClientFacts, NicheConfig, SiteCopyAI

BASE_DIR = Path(__file__).resolve().parent.parent
SLUG_REGEX = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
HERO_TEMPLATES = {
    "hero_split": "hero_split.html",
    "hero_dark": "hero_dark.html",
    "hero_central": "hero_central.html",
}
SERVICES_TEMPLATES = {
    "services_grid": "services_grid.html",
    "services_cards_photo": "services_cards_photo.html",
}


class BuilderError(RuntimeError):
    """Erro de montagem do site estático com instrução clara ao operador."""


@dataclass(frozen=True)
class BuildResult:
    """Resumo completo de um site estático gerado em `dist/<slug>/`."""

    slug: str
    nicho: str
    nome_empresa: str
    dist_dir: Path
    index_path: Path
    css_path: Path
    css_bytes: int
    assets: ProcessedAssets
    theme: ResolvedTheme
    cache_hit: bool
    modelo_usado: Optional[str]
    ajustado_por_truncamento: bool
    hero_template: str
    services_template: str
    ctas_count: int
    preset_nome: str = "editorial_claro"
    header_style: str = "claro"


def montar_json_ld(facts: ClientFacts, niche: NicheConfig) -> str:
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


def carregar_dados_cliente(slug: str, entrada_dir: Path) -> tuple[ClientFacts, Path]:
    """Valida o slug e carrega `entrada/<slug>/dados.json` via Pydantic."""
    slug_limpo = slug.strip()
    if not SLUG_REGEX.match(slug_limpo):
        raise BuilderError(
            f"Slug inválido '{slug}'. Use apenas letras minúsculas, números e hífens "
            "(ex.: 'exemplo-serralheria')."
        )

    client_dir = entrada_dir / slug_limpo
    dados_path = client_dir / "dados.json"
    if not dados_path.is_file():
        raise BuilderError(
            f"Arquivo do cliente não encontrado em {dados_path}. "
            "Crie a pasta seguindo docs/GUIA_MANUTENCAO.md."
        )

    try:
        raw = json.loads(dados_path.read_text(encoding="utf-8"))
        facts = ClientFacts.model_validate(raw)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise BuilderError(f"Erro de validação em {dados_path}: {exc}") from exc

    if facts.slug != slug_limpo:
        raise BuilderError(
            f"O campo 'slug' dentro de {dados_path} ('{facts.slug}') difere da pasta ('{slug_limpo}')."
        )
    return facts, client_dir


def carregar_config_nicho(nicho: str, nichos_dir: Path) -> tuple[NicheConfig, Path]:
    """Carrega e valida `nichos/<nicho>/config.json`."""
    niche_dir = nichos_dir / nicho
    config_path = niche_dir / "config.json"
    if not config_path.is_file():
        raise BuilderError(
            f"Nicho '{nicho}' não encontrado em {config_path}. "
            "Verifique o campo 'nicho' em dados.json."
        )

    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        config = NicheConfig.model_validate(raw)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise BuilderError(f"Erro em {config_path}: {exc}") from exc

    return config, niche_dir


def _limpar_assets_antigos(assets_dir: Path) -> None:
    if assets_dir.exists():
        shutil.rmtree(assets_dir)
    assets_dir.mkdir(parents=True, exist_ok=True)


def _localizar_logo_original(
    slug: str,
    logo_arquivo: Optional[str],
    pasta_entrada: Path,
    client_dir: Path,
    base_dir: Path,
) -> Optional[Path]:
    """Localiza o arquivo bruto da logo em `inputs/<slug>/` antes de qualquer remoção de fundo."""
    pastas = [pasta_entrada.parent / "inputs" / slug, base_dir / "inputs" / slug, client_dir]
    for pasta in pastas:
        if not pasta.is_dir():
            continue
        if logo_arquivo:
            cand = pasta / Path(logo_arquivo).name
            if cand.is_file():
                return cand
            cand_rel = pasta / logo_arquivo
            if cand_rel.is_file():
                return cand_rel
        for item in sorted(pasta.iterdir(), key=lambda p: p.name.lower()):
            if item.is_file() and item.stem == "logo" and item.suffix.lower() in EXTENSOES_IMAGEM:
                return item
    return None


def _ler_deploy_url_meta(slug: str, pasta_entrada: Path, base_dir: Path) -> Optional[str]:
    """Lê `deploy_url` em `inputs/<slug>/meta.json` se existir e for URL válida."""
    candidatos = [
        pasta_entrada.parent / "inputs" / slug / "meta.json",
        base_dir / "inputs" / slug / "meta.json",
    ]
    for meta_path in candidatos:
        if not meta_path.is_file():
            continue
        try:
            raw = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        url = str(raw.get("deploy_url") or "").strip()
        if url.startswith(("https://", "http://")):
            return url
    return None


def construir_site(
    slug: str,
    *,
    nicho_override: Optional[str] = None,
    sem_ia: bool = False,
    forcar_ia: bool = False,
    forcar_paleta_nicho: bool = False,
    usar_rembg: bool = True,
    base_dir: Path = BASE_DIR,
    entrada_dir: Optional[Path] = None,
    nichos_dir: Optional[Path] = None,
    cache_dir: Optional[Path] = None,
    dist_root: Optional[Path] = None,
    blocos_dir: Optional[Path] = None,
    ai_client: Any = None,
    tailwind_bin: Optional[str] = None,
    copy_override: Optional[SiteCopyAI] = None,
    preset_override: Optional[str] = None,
    deploy_url_override: Optional[str] = None,
) -> BuildResult:
    """Executa a fabricação completa e grava o site estático pronto em `dist/<slug>/`."""
    if sem_ia and forcar_ia:
        raise BuilderError("Não é possível usar --sem-ia e --forcar-ia ao mesmo tempo.")

    pasta_entrada = entrada_dir or (base_dir / "entrada")
    pasta_nichos = nichos_dir or (base_dir / "nichos")
    pasta_cache = cache_dir or (base_dir / "cache")
    pasta_dist = dist_root or (base_dir / "dist")
    pasta_blocos = blocos_dir or (base_dir / "blocos")

    if not (pasta_blocos / "site_completo.html").is_file():
        raise BuilderError(f"Templates não encontrados em {pasta_blocos}.")

    facts, client_dir = carregar_dados_cliente(slug, pasta_entrada)
    nicho_nome = (nicho_override or facts.nicho).strip()
    niche_config, niche_dir = carregar_config_nicho(nicho_nome, pasta_nichos)

    if facts.motor_visual == "v3_modular" and not preset_override:
        from core.builder_v3 import construir_site_v3

        return construir_site_v3(
            facts, niche_config, client_dir=client_dir, niche_dir=niche_dir, base_dir=base_dir,
            pasta_entrada=pasta_entrada, pasta_cache=pasta_cache, pasta_blocos=pasta_blocos,
            dist_dir=pasta_dist / facts.slug, sem_ia=sem_ia, forcar_ia=forcar_ia,
            forcar_paleta_nicho=forcar_paleta_nicho, usar_rembg=usar_rembg, ai_client=ai_client,
            tailwind_bin=tailwind_bin, copy_override=copy_override,
            deploy_url_override=deploy_url_override,
        )

    # Passo 1: Extrair paleta da logo original bruta (inputs/<slug>/logo.*) ANTES do rembg
    logo_original_path = _localizar_logo_original(
        facts.slug, facts.logo_arquivo, pasta_entrada, client_dir, base_dir
    )
    cores_logo_bruta: Optional[tuple[Optional[str], Optional[str]]] = None
    if logo_original_path and not facts.forcar_wordmark and not forcar_paleta_nicho:
        cores_logo_bruta = extrair_dupla_cores_logo(logo_original_path)

    # Passo 2: Processar mídia (rembg/floodfill + trim limpo de margens transparentes)
    dist_dir = pasta_dist / facts.slug
    assets_dir = dist_dir / "assets"
    _limpar_assets_antigos(assets_dir)

    assets = processar_midia_cliente(
        client_dir=client_dir,
        fallback_dir=niche_dir / "assets_fallback",
        output_assets_dir=assets_dir,
        slug=facts.slug,
        logo_arquivo=facts.logo_arquivo,
        fotos_arquivos=facts.fotos_arquivos,
        forcar_wordmark=facts.forcar_wordmark,
        usar_rembg=usar_rembg,
        manter_fundo_logo=facts.manter_fundo_logo,
    )

    if copy_override is not None:
        outcome = WriterOutcome(
            copy=copy_override,
            cache_hit=False,
            modelo_usado="override",
            tentativas=0,
            ajustado_por_truncamento=False,
            cache_path=pasta_cache / f"{facts.slug}_copy.json",
        )
    else:
        try:
            outcome = gerar_copy_site(
                facts,
                niche_config,
                prompt_regras_path=niche_dir / "prompt_regras.txt",
                cache_dir=pasta_cache,
                force_refresh=forcar_ia,
                sem_ia=sem_ia,
                client=ai_client,
            )
        except AIWriterError as exc:
            raise BuilderError(str(exc)) from exc

    copy = outcome.copy

    # Passo 3: Aplicar cores extraídas da logo original (ou manuais) nas variáveis CSS
    usar_logo_no_tema = bool(not facts.forcar_wordmark and not assets.usar_wordmark)
    cores_para_tema = cores_logo_bruta if usar_logo_no_tema else (None, None)
    if (
        usar_logo_no_tema
        and not facts.cor_primaria
        and not forcar_paleta_nicho
        and (cores_para_tema is None or cores_para_tema[0] is None)
    ):
        fonte_neutra = (
            assets.logo_caminho_absoluto
            if (assets.logo_caminho_absoluto and assets.logo_origem != "original_sem_recorte")
            else logo_original_path
        )
        if fonte_neutra:
            cores_para_tema = extrair_paleta_neutra_logo(fonte_neutra)

    theme = resolver_tema_cores(
        niche_config=niche_config,
        paleta_preferida=copy.layout.paleta_preferida,
        logo_path=assets.logo_caminho_absoluto if usar_logo_no_tema else None,
        forcar_paleta_nicho=forcar_paleta_nicho,
        logo_original_path=logo_original_path if usar_logo_no_tema else None,
        cor_primaria_manual=facts.cor_primaria,
        cor_secundaria_manual=facts.cor_secundaria,
        cores_extraidas_logo=cores_para_tema,
    )

    preset = resolver_preset(facts, niche_config, preset_override=preset_override)
    usar_layout_preset = preset_foi_solicitado(facts, preset_override=preset_override)
    hero_key = preset.hero_variant if usar_layout_preset else copy.layout.hero_variant
    services_key = preset.services_variant if usar_layout_preset else copy.layout.services_variant
    hero_template = HERO_TEMPLATES.get(hero_key, "hero_split.html")
    services_template = SERVICES_TEMPLATES.get(services_key, "services_grid.html")
    logo_protection = proteger_contraste_logo(
        preset.header_style,
        theme,
        logo_cor=assets.logo_cor_predominante,
        logo_clara=assets.logo_clara,
        usar_wordmark=assets.usar_wordmark,
    )
    json_ld_str = montar_json_ld(facts, niche_config)
    deploy_url = (deploy_url_override or "").strip() or _ler_deploy_url_meta(
        facts.slug, pasta_entrada, base_dir
    )

    env = Environment(
        loader=FileSystemLoader(str(pasta_blocos)),
        autoescape=select_autoescape(["html"]),
    )
    html = env.get_template("site_completo.html").render(
        facts=facts,
        niche=niche_config,
        copy=copy,
        assets=assets,
        theme=theme,
        theme_css_vars=theme.to_css_vars(),
        json_ld_str=json_ld_str,
        css_href="styles.css",
        hero_template=hero_template,
        services_template=services_template,
        preset=preset,
        logo_protection=logo_protection,
        deploy_url=deploy_url,
    )

    ctas_count = len(re.findall(r'data-cta="[^"]+"', html))
    if ctas_count > 4:
        raise BuilderError(
            f"Violação de regra anti-spam: foram encontrados {ctas_count} CTAs (máximo permitido: 4)."
        )

    referencias_assets = sorted(set(re.findall(r'(?:src|href)="(assets/[^"]+)"', html)))
    ausentes = [
        rel for rel in referencias_assets
        if not (dist_dir / rel).is_file() or (dist_dir / rel).stat().st_size == 0
    ]
    if ausentes:
        raise BuilderError(
            f"Assets referenciados no HTML estão ausentes ou vazios em {dist_dir}: {', '.join(ausentes)}"
        )

    dist_dir.mkdir(parents=True, exist_ok=True)
    index_path = dist_dir / "index.html"
    index_path.write_text(html, encoding="utf-8")

    css_path = dist_dir / "styles.css"
    css_bytes = compilar_tailwind(
        pasta_blocos / "tokens.css",
        css_path,
        base_dir=base_dir,
        tailwind_bin=tailwind_bin,
        content_html_path=index_path,
    )

    return BuildResult(
        slug=facts.slug,
        nicho=nicho_nome,
        nome_empresa=facts.nome_empresa,
        dist_dir=dist_dir,
        index_path=index_path,
        css_path=css_path,
        css_bytes=css_bytes,
        assets=assets,
        theme=theme,
        cache_hit=outcome.cache_hit,
        modelo_usado=outcome.modelo_usado,
        ajustado_por_truncamento=outcome.ajustado_por_truncamento,
        hero_template=hero_template,
        services_template=services_template,
        ctas_count=ctas_count,
        preset_nome=preset.nome,
        header_style=preset.header_style,
    )

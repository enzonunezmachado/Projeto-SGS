"""Montador unificado do Motor v3 da Fábrica de Sites Comerciais.

Orquestra o pipeline completo exclusivamente pelo Motor v3 (`core/builder_v3.py`):
1. Carrega `ClientFacts` (`entrada/<slug>/dados.json`) e `NicheConfig` (`nichos/<nicho>/config.json`).
2. Delega renderização, 4 Modos de Logo CIELAB, DNAs, blocos modulares, Direção de Arte IA,
   `custom/` protegido e compilação Tailwind CSS (`--minify`) para `construir_site_v3`.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from pydantic import ValidationError

from core.builder_utils import (
    BASE_DIR,
    BuilderError,
    _montar_tokens_por_site,
    compilar_tailwind,
    localizar_tailwind_cli,
    montar_json_ld,
)
from core.color_engine import ResolvedTheme
from core.image_processor import EXTENSOES_IMAGEM, ProcessedAssets
from core.schemas import ClientFacts, NicheConfig, SiteCopyAI
from core.schemas_v3 import mapear_preset_legado_para_dna

SLUG_REGEX = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


@dataclass(frozen=True)
class BuildResult:
    """Resumo completo de um site estático gerado em `dist/<slug>/` pelo Motor v3."""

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
    preset_nome: str = "v3:clean"
    header_style: str = "auto"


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
    dna_override: Optional[str] = None,
    preset_override: Optional[str] = None,
    deploy_url_override: Optional[str] = None,
) -> BuildResult:
    """Executa a fabricação completa exclusivamente via Motor v3 em `dist/<slug>/`."""
    if sem_ia and forcar_ia:
        raise BuilderError("Não é possível usar --sem-ia e --forcar-ia ao mesmo tempo.")

    pasta_entrada = entrada_dir or (base_dir / "entrada")
    pasta_nichos = nichos_dir or (base_dir / "nichos")
    pasta_cache = cache_dir or (base_dir / "cache")
    pasta_dist = dist_root or (base_dir / "dist")
    pasta_blocos = blocos_dir or (base_dir / "blocos")

    if not (pasta_blocos / "v3" / "site_v3.html").is_file():
        raise BuilderError(f"Templates do Motor v3 não encontrados em {pasta_blocos / 'v3'}.")

    facts, client_dir = carregar_dados_cliente(slug, pasta_entrada)
    nicho_nome = (nicho_override or facts.nicho).strip()
    niche_config, niche_dir = carregar_config_nicho(nicho_nome, pasta_nichos)

    dna_efetivo = dna_override or mapear_preset_legado_para_dna(preset_override)
    if dna_efetivo is None and facts.design_v3 is None and facts.preset:
        dna_efetivo = mapear_preset_legado_para_dna(facts.preset)

    from core.builder_v3 import construir_site_v3

    return construir_site_v3(
        facts,
        niche_config,
        client_dir=client_dir,
        niche_dir=niche_dir,
        base_dir=base_dir,
        pasta_entrada=pasta_entrada,
        pasta_cache=pasta_cache,
        pasta_blocos=pasta_blocos,
        dist_dir=pasta_dist / facts.slug,
        dna_override=dna_efetivo,
        sem_ia=sem_ia,
        forcar_ia=forcar_ia,
        forcar_paleta_nicho=forcar_paleta_nicho,
        usar_rembg=usar_rembg,
        ai_client=ai_client,
        tailwind_bin=tailwind_bin,
        copy_override=copy_override,
        deploy_url_override=deploy_url_override,
    )

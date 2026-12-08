"""Gerador da Bancada de Blocos do Corpo da Galeria de Teste (14 variantes — Etapa 4).

Compila sob demanda as 14 peças do corpo (4 Serviços, 3 Galerias, 3 Avaliações,
2 Qualificadores e 2 Rodapés) para qualquer par `(DNA, Perfil)` com 0 tokens de IA,
gravando em `dist/_galeria_teste_blocos/<dna>/<perfil>/<categoria>/<variante>/`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Optional

from core.builder import BASE_DIR, carregar_config_nicho
from core.builder_v3 import construir_site_v3
from core.catalogo_v3 import (
    METADADOS_CATEGORIAS_CORPO_V3,
    ORDEM_CATEGORIAS_CORPO_V3,
    BlocoVarianteSpec,
    CategoriaCorpoV3,
)
from core.dna import obter_dna
from core.galeria_fixtures_data import obter_facts_e_copy_perfil
from core.galeria_teste import PERFIS_GALERIA, garantir_fixtures_galeria

GALERIA_BLOCOS_DIST_SUBDIR = "_galeria_teste_blocos"


def _obter_spec_corpo(categoria: str, variante_id: str) -> tuple[CategoriaCorpoV3, BlocoVarianteSpec, str]:
    if categoria not in METADADOS_CATEGORIAS_CORPO_V3:
        raise ValueError(f"Categoria de bloco inválida: {categoria}")
    cat: CategoriaCorpoV3 = categoria  # type: ignore[assignment]
    meta = METADADOS_CATEGORIAS_CORPO_V3[cat]
    mapa: dict[str, BlocoVarianteSpec] = meta["mapa"]  # type: ignore[assignment]
    if variante_id not in mapa:
        raise ValueError(f"Variante '{variante_id}' inválida para categoria '{categoria}'.")
    ancora: str = str(meta["ancora"])
    return cat, mapa[variante_id], ancora


def construir_celula_bloco_galeria(
    categoria: str,
    variante_id: str,
    *,
    dna_id: str = "clean",
    perfil_id: str = "teste-texturizado",
    base_dir: Path = BASE_DIR,
    force_fixtures: bool = False,
    usar_rembg: bool = False,
    css_compiler: Optional[Callable[..., int]] = None,
) -> dict[str, Any]:
    """Compila uma variante de bloco de corpo isolada para validação visual."""
    if perfil_id not in PERFIS_GALERIA:
        raise ValueError(f"Perfil de teste inválido: {perfil_id}")
    cat, spec, ancora = _obter_spec_corpo(categoria, variante_id)

    dna = obter_dna(dna_id)
    pastas = garantir_fixtures_galeria(base_dir=base_dir, force=force_fixtures)
    client_dir = pastas[perfil_id]
    facts, copy = obter_facts_e_copy_perfil(perfil_id)

    nichos_dir = (base_dir / "nichos") if (base_dir / "nichos").is_dir() else (BASE_DIR / "nichos")
    blocos_dir = (base_dir / "blocos") if (base_dir / "blocos").is_dir() else (BASE_DIR / "blocos")
    niche_config, niche_dir = carregar_config_nicho(facts.nicho, nichos_dir)

    overrides: dict[str, Optional[str]] = {
        "servicos_override": variante_id if cat == "servicos" else "servicos_grade",
        "galeria_override": variante_id if cat == "galeria" else "galeria_mosaico",
        "avaliacoes_override": variante_id if cat == "avaliacoes" else "avaliacoes_grade",
        "qualificador_override": variante_id if cat == "qualificador" else "qualificador_etapas",
        "rodape_override": variante_id if cat == "rodape" else "rodape_mapa_dividido",
    }

    dist_dir = base_dir / "dist" / GALERIA_BLOCOS_DIST_SUBDIR / dna.id / perfil_id / cat / variante_id
    res = construir_site_v3(
        facts,
        niche_config,
        client_dir=client_dir,
        niche_dir=niche_dir,
        base_dir=BASE_DIR,
        pasta_entrada=client_dir.parent,
        pasta_cache=base_dir / "cache",
        pasta_blocos=blocos_dir,
        dist_dir=dist_dir,
        dna_override=dna.id,
        header_override="header_classico",
        hero_override="hero_dividido",
        sem_ia=True,
        usar_rembg=usar_rembg,
        copy_override=copy,
        css_compiler=css_compiler,
        **overrides,
    )

    url_base = f"/galeria-teste/blocos-preview/{dna.id}/{perfil_id}/{cat}/{variante_id}/"
    diag = {
        "ok": True,
        "pronto": True,
        "categoria": cat,
        "variante": variante_id,
        "variante_nome": spec.nome,
        "familia_layout": spec.familia_layout,
        "ancora": ancora,
        "dna": dna.id,
        "perfil": perfil_id,
        "fotos_galeria": len(res.assets.galeria_rel_paths),
        "css_bytes": res.css_bytes,
        "css_kb": f"{res.css_bytes / 1024:.1f} KB".replace(".", ","),
        "ctas_count": res.ctas_count,
        "url": url_base,
        "url_ancora": f"{url_base}{ancora}",
    }
    (dist_dir / "diag.json").write_text(
        json.dumps(diag, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return diag


def construir_bancada_blocos(
    base_dir: Path = BASE_DIR,
    *,
    dna_id: str = "clean",
    perfil_id: str = "teste-texturizado",
    categoria: Optional[str] = None,
    variante: Optional[str] = None,
    force_fixtures: bool = False,
    usar_rembg: bool = False,
    css_compiler: Optional[Callable[..., int]] = None,
) -> list[dict[str, Any]]:
    """Compila todas as 14 variantes do corpo ou um subconjunto (categoria/variante)."""
    alvos: list[tuple[CategoriaCorpoV3, str]] = []
    if categoria:
        if categoria not in METADADOS_CATEGORIAS_CORPO_V3:
            raise ValueError(f"Categoria de bloco inválida: {categoria}")
        cat: CategoriaCorpoV3 = categoria  # type: ignore[assignment]
        meta = METADADOS_CATEGORIAS_CORPO_V3[cat]
        ordem: tuple[str, ...] = meta["ordem"]  # type: ignore[assignment]
        mapa: dict[str, BlocoVarianteSpec] = meta["mapa"]  # type: ignore[assignment]
        lista = [variante] if (variante and variante in mapa) else list(ordem)
        alvos.extend((cat, vid) for vid in lista)
    else:
        for cat in ORDEM_CATEGORIAS_CORPO_V3:
            ordem_cat: tuple[str, ...] = METADADOS_CATEGORIAS_CORPO_V3[cat]["ordem"]  # type: ignore[assignment]
            alvos.extend((cat, vid) for vid in ordem_cat)

    return [
        construir_celula_bloco_galeria(
            cat,
            vid,
            dna_id=dna_id,
            perfil_id=perfil_id,
            base_dir=base_dir,
            force_fixtures=force_fixtures,
            usar_rembg=usar_rembg,
            css_compiler=css_compiler,
        )
        for cat, vid in alvos
    ]


def ler_estado_bancada_blocos(
    base_dir: Path = BASE_DIR,
    *,
    dna_id: str = "clean",
    perfil_id: str = "teste-texturizado",
) -> dict[str, dict[str, dict[str, Any]]]:
    """Lê o estado em disco das 14 variantes do corpo para o par `(DNA, Perfil)`."""
    dna = obter_dna(dna_id)
    perfil = perfil_id if perfil_id in PERFIS_GALERIA else "teste-texturizado"
    estado: dict[str, dict[str, dict[str, Any]]] = {}

    for cat in ORDEM_CATEGORIAS_CORPO_V3:
        meta = METADADOS_CATEGORIAS_CORPO_V3[cat]
        ordem: tuple[str, ...] = meta["ordem"]  # type: ignore[assignment]
        mapa: dict[str, BlocoVarianteSpec] = meta["mapa"]  # type: ignore[assignment]
        ancora = str(meta["ancora"])
        estado[cat] = {}
        for vid in ordem:
            spec = mapa[vid]
            dist_dir = base_dir / "dist" / GALERIA_BLOCOS_DIST_SUBDIR / dna.id / perfil / cat / vid
            diag_path = dist_dir / "diag.json"
            pronto = (dist_dir / "index.html").is_file() and (dist_dir / "styles.css").is_file()
            url_base = f"/galeria-teste/blocos-preview/{dna.id}/{perfil}/{cat}/{vid}/"
            if pronto and diag_path.is_file():
                try:
                    info = json.loads(diag_path.read_text(encoding="utf-8"))
                    info["pronto"] = True
                    info.setdefault("url_ancora", f"{url_base}{ancora}")
                    estado[cat][vid] = info
                    continue
                except (OSError, json.JSONDecodeError):
                    pass
            estado[cat][vid] = {
                "ok": False,
                "pronto": False,
                "categoria": cat,
                "variante": vid,
                "variante_nome": spec.nome,
                "familia_layout": spec.familia_layout,
                "ancora": ancora,
                "dna": dna.id,
                "perfil": perfil,
                "fotos_galeria": 0,
                "url": url_base,
                "url_ancora": f"{url_base}{ancora}",
            }
    return estado

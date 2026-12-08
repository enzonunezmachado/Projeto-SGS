"""Gerador da Bancada de Topo da Galeria de Teste: 3 Cabeçalhos + 5 Heroes (Etapa 3).

Compila sob demanda as 8 peças de topo para qualquer combinação `(DNA, Perfil)` com
0 tokens de IA, gravando em `dist/_galeria_teste_topo/<dna>/<perfil>/<tipo>/<variante>/`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Literal, Optional

from core.builder import BASE_DIR, carregar_config_nicho
from core.builder_v3 import construir_site_v3
from core.catalogo_v3 import (
    HEADERS_V3,
    HEROES_V3,
    ORDEM_HEADERS_V3,
    ORDEM_HEROES_V3,
    medir_imagem,
    resolver_hero_v3,
)
from core.dna import obter_dna
from core.galeria_fixtures_data import obter_facts_e_copy_perfil
from core.galeria_teste import PERFIS_GALERIA, garantir_fixtures_galeria

GALERIA_TOPO_DIST_SUBDIR = "_galeria_teste_topo"
TipoTopoV3 = Literal["header", "hero"]


def construir_celula_topo_galeria(
    tipo: TipoTopoV3,
    variante_id: str,
    *,
    dna_id: str = "clean",
    perfil_id: str = "teste-ideal",
    base_dir: Path = BASE_DIR,
    force_fixtures: bool = False,
    usar_rembg: bool = False,
    css_compiler: Optional[Callable[..., int]] = None,
) -> dict[str, Any]:
    """Compila uma variante de cabeçalho ou Hero na Bancada de Topo."""
    if perfil_id not in PERFIS_GALERIA:
        raise ValueError(f"Perfil de teste inválido: {perfil_id}")
    if tipo == "header":
        if variante_id not in HEADERS_V3:
            raise ValueError(f"Variante de cabeçalho inválida: {variante_id}")
        spec = HEADERS_V3[variante_id]
        header_ov: Optional[str] = variante_id
        hero_ov: Optional[str] = "hero_dividido"
    elif tipo == "hero":
        if variante_id not in HEROES_V3:
            raise ValueError(f"Variante de Hero inválida: {variante_id}")
        spec = HEROES_V3[variante_id]
        header_ov = "header_classico"
        hero_ov = variante_id
    else:
        raise ValueError(f"Tipo inválido na Bancada de Topo: {tipo}")

    dna = obter_dna(dna_id)
    pastas = garantir_fixtures_galeria(base_dir=base_dir, force=force_fixtures)
    client_dir = pastas[perfil_id]
    facts, copy = obter_facts_e_copy_perfil(perfil_id)

    nichos_dir = (base_dir / "nichos") if (base_dir / "nichos").is_dir() else (BASE_DIR / "nichos")
    blocos_dir = (base_dir / "blocos") if (base_dir / "blocos").is_dir() else (BASE_DIR / "blocos")
    niche_config, niche_dir = carregar_config_nicho(facts.nicho, nichos_dir)

    dist_dir = base_dir / "dist" / GALERIA_TOPO_DIST_SUBDIR / dna.id / perfil_id / tipo / variante_id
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
        header_override=header_ov,
        hero_override=hero_ov,
        sem_ia=True,
        usar_rembg=usar_rembg,
        copy_override=copy,
        css_compiler=css_compiler,
    )

    hero_abs = (dist_dir / res.assets.hero_rel_path) if res.assets.hero_rel_path else None
    w_hero, h_hero = medir_imagem(hero_abs)
    rebaixado = False
    motivo_rebaixamento: Optional[str] = None
    efetivo_id = variante_id
    if tipo == "hero":
        hres = resolver_hero_v3(
            variante_id,
            hero_image_abs=hero_abs,
            qtd_fotos_galeria=len(res.assets.galeria_rel_paths),
            dna_id=dna.id,
        )
        rebaixado = hres.rebaixado
        motivo_rebaixamento = hres.motivo_rebaixamento
        efetivo_id = hres.efetivo.id

    diag = {
        "ok": True,
        "pronto": True,
        "tipo": tipo,
        "variante": variante_id,
        "variante_nome": spec.nome,
        "variante_efetiva": efetivo_id,
        "familia_layout": spec.familia_layout,
        "exige_hero_largo": spec.exige_hero_largo,
        "rebaixado": rebaixado,
        "motivo_rebaixamento": motivo_rebaixamento,
        "hero_dimensoes": f"{w_hero}x{h_hero}" if w_hero else "sem capa",
        "dna": dna.id,
        "perfil": perfil_id,
        "css_bytes": res.css_bytes,
        "css_kb": f"{res.css_bytes / 1024:.1f} KB".replace(".", ","),
        "ctas_count": res.ctas_count,
        "url": f"/galeria-teste/topo-preview/{dna.id}/{perfil_id}/{tipo}/{variante_id}/",
    }
    (dist_dir / "diag.json").write_text(
        json.dumps(diag, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return diag


def construir_bancada_topo(
    base_dir: Path = BASE_DIR,
    *,
    dna_id: str = "clean",
    perfil_id: str = "teste-ideal",
    tipo: Optional[TipoTopoV3] = None,
    variante: Optional[str] = None,
    force_fixtures: bool = False,
    usar_rembg: bool = False,
    css_compiler: Optional[Callable[..., int]] = None,
) -> list[dict[str, Any]]:
    """Compila as 8 variantes de topo (3 Headers + 5 Heroes) para um `(DNA, Perfil)`."""
    alvos: list[tuple[TipoTopoV3, str]] = []
    if tipo == "header":
        lista = [variante] if (variante and variante in HEADERS_V3) else list(ORDEM_HEADERS_V3)
        alvos.extend(("header", v) for v in lista)
    elif tipo == "hero":
        lista = [variante] if (variante and variante in HEROES_V3) else list(ORDEM_HEROES_V3)
        alvos.extend(("hero", v) for v in lista)
    else:
        alvos.extend(("header", v) for v in ORDEM_HEADERS_V3)
        alvos.extend(("hero", v) for v in ORDEM_HEROES_V3)

    return [
        construir_celula_topo_galeria(
            t,
            v,
            dna_id=dna_id,
            perfil_id=perfil_id,
            base_dir=base_dir,
            force_fixtures=force_fixtures,
            usar_rembg=usar_rembg,
            css_compiler=css_compiler,
        )
        for t, v in alvos
    ]


def ler_estado_bancada_topo(
    base_dir: Path = BASE_DIR,
    *,
    dna_id: str = "clean",
    perfil_id: str = "teste-ideal",
) -> dict[str, dict[str, dict[str, Any]]]:
    """Lê o estado em disco das 8 peças de topo para o par `(DNA, Perfil)`."""
    dna = obter_dna(dna_id)
    perfil = perfil_id if perfil_id in PERFIS_GALERIA else "teste-ideal"
    estado: dict[str, dict[str, dict[str, Any]]] = {"header": {}, "hero": {}}

    grupos: tuple[tuple[TipoTopoV3, tuple[str, ...], dict[str, Any]], ...] = (
        ("header", ORDEM_HEADERS_V3, HEADERS_V3),
        ("hero", ORDEM_HEROES_V3, HEROES_V3),
    )
    for tipo, ordem, mapa in grupos:
        for vid in ordem:
            spec = mapa[vid]
            dist_dir = base_dir / "dist" / GALERIA_TOPO_DIST_SUBDIR / dna.id / perfil / tipo / vid
            diag_path = dist_dir / "diag.json"
            pronto = (dist_dir / "index.html").is_file() and (dist_dir / "styles.css").is_file()
            if pronto and diag_path.is_file():
                try:
                    info = json.loads(diag_path.read_text(encoding="utf-8"))
                    info["pronto"] = True
                    estado[tipo][vid] = info
                    continue
                except (OSError, json.JSONDecodeError):
                    pass
            estado[tipo][vid] = {
                "ok": False,
                "pronto": False,
                "tipo": tipo,
                "variante": vid,
                "variante_nome": spec.nome,
                "variante_efetiva": vid,
                "familia_layout": spec.familia_layout,
                "exige_hero_largo": spec.exige_hero_largo,
                "rebaixado": False,
                "motivo_rebaixamento": None,
                "hero_dimensoes": "—",
                "dna": dna.id,
                "perfil": perfil,
                "url": f"/galeria-teste/topo-preview/{dna.id}/{perfil}/{tipo}/{vid}/",
            }
    return estado

"""Motor do Cardápio de 30 Previews (paginado de 6 em 6) — Galeria de Teste e Cliente Real.

Mantém o navegador leve gerando sob demanda apenas os 6 cards da página ativa (1/5 a 5/5),
reaproveitando os assets WebP processados no lote (0 tokens de IA). No modo Cliente Real,
clicar em "Escolher este" grava o `design_v3` definitivo, compila `dist/<slug>/` e apaga
automaticamente a pasta temporária dos outros 29 previews.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import replace
from pathlib import Path
from typing import Any, Callable, Optional

from core.ai_writer import carregar_copy_cache
from core.builder import BASE_DIR, BuilderError, carregar_config_nicho
from core.builder_v3 import construir_site_v3
from core.compositor_v3 import (
    carregar_proibidos_v3,
    gerar_cardapio_30_receitas,
)
from core.galeria_fixtures_data import obter_facts_e_copy_perfil
from core.galeria_teste import PERFIS_GALERIA, garantir_fixtures_galeria
from core.image_processor import ProcessedAssets, processar_midia_cliente
from core.schemas import ClientFacts, NicheConfig, SiteCopyAI
from core.schemas_v3 import DesignV3Config
from core.workspace import (
    carregar_cliente,
    registrar_build,
    resolver_caminhos_cliente,
    salvar_cliente,
    sincronizar_para_entrada,
    validar_slug,
)

CARDAPIO_TOTAL = 30
CARDAPIO_POR_PAGINA = 6
CARDAPIO_TOTAL_PAGINAS = 5
CARDAPIO_GALERIA_SUBDIR = "_cardapio_30_galeria"
CARDAPIO_CLIENTES_SUBDIR = "_cardapio_30_clientes"


def _validar_pagina(pagina: int) -> int:
    try:
        p = int(pagina)
    except (TypeError, ValueError):
        p = 1
    return max(1, min(CARDAPIO_TOTAL_PAGINAS, p))


def _preparar_assets_base_lote(
    *,
    lote_dir: Path,
    facts: ClientFacts,
    niche_dir: Path,
    client_dir: Path,
    usar_rembg: bool = False,
) -> tuple[ProcessedAssets, Path]:
    """Processa mídia WebP uma única vez por lote para reaproveitar nos 6 cards da página."""
    base_assets_dir = lote_dir / "_media_base" / "assets"
    if base_assets_dir.exists():
        shutil.rmtree(base_assets_dir)
    base_assets_dir.mkdir(parents=True, exist_ok=True)
    assets = processar_midia_cliente(
        client_dir=client_dir,
        fallback_dir=niche_dir / "assets_fallback",
        output_assets_dir=base_assets_dir,
        slug=facts.slug,
        logo_arquivo=facts.logo_arquivo,
        fotos_arquivos=facts.fotos_arquivos,
        forcar_wordmark=facts.forcar_wordmark,
        usar_rembg=usar_rembg,
        manter_fundo_logo=facts.manter_fundo_logo,
        max_galeria=12,
    )
    return assets, base_assets_dir


def _clonar_assets_para_card(
    assets_base: ProcessedAssets,
    base_assets_dir: Path,
    card_dir: Path,
) -> ProcessedAssets:
    destino_assets = card_dir / "assets"
    if destino_assets.exists():
        shutil.rmtree(destino_assets)
    shutil.copytree(base_assets_dir, destino_assets)
    logo_abs = (
        destino_assets / assets_base.logo_caminho_absoluto.name
        if assets_base.logo_caminho_absoluto and (destino_assets / assets_base.logo_caminho_absoluto.name).is_file()
        else None
    )
    return replace(assets_base, logo_caminho_absoluto=logo_abs)


def _compilar_pagina_6_cards(
    *,
    facts_base: ClientFacts,
    niche_config: NicheConfig,
    niche_dir: Path,
    client_dir: Path,
    copy: SiteCopyAI,
    receitas_30: list[dict[str, Any]],
    pagina: int,
    lote_dir: Path,
    url_prefixo: str,
    base_dir: Path,
    force: bool = False,
    usar_rembg: bool = False,
    css_compiler: Optional[Callable[..., int]] = None,
) -> list[dict[str, Any]]:
    inicio = (pagina - 1) * CARDAPIO_POR_PAGINA
    fatia = receitas_30[inicio : inicio + CARDAPIO_POR_PAGINA]
    blocos_dir = (base_dir / "blocos") if (base_dir / "blocos").is_dir() else (BASE_DIR / "blocos")

    assets_base: Optional[ProcessedAssets] = None
    base_assets_dir: Optional[Path] = None
    cards_saida: list[dict[str, Any]] = []

    for item in fatia:
        idx = int(item["indice"])
        card_dir = lote_dir / f"card_{idx:02d}"
        diag_path = card_dir / "diag.json"
        url = f"{url_prefixo}/{idx}/"

        if (
            not force
            and (card_dir / "index.html").is_file()
            and (card_dir / "styles.css").is_file()
            and diag_path.is_file()
        ):
            try:
                salvo = json.loads(diag_path.read_text(encoding="utf-8"))
                if salvo.get("seed") == item["seed"] and salvo.get("dna") == item["dna"]:
                    salvo["url"] = url
                    salvo["pronto"] = True
                    cards_saida.append(salvo)
                    continue
            except (OSError, json.JSONDecodeError):
                pass

        if assets_base is None or base_assets_dir is None:
            assets_base, base_assets_dir = _preparar_assets_base_lote(
                lote_dir=lote_dir,
                facts=facts_base,
                niche_dir=niche_dir,
                client_dir=client_dir,
                usar_rembg=usar_rembg,
            )

        assets_card = _clonar_assets_para_card(assets_base, base_assets_dir, card_dir)
        design = DesignV3Config.model_validate(item["design_v3"])
        facts_card = facts_base.model_copy(
            update={"motor_visual": "v3_modular", "design_v3": design}
        )

        res = construir_site_v3(
            facts_card,
            niche_config,
            client_dir=client_dir,
            niche_dir=niche_dir,
            base_dir=BASE_DIR,
            pasta_entrada=client_dir.parent,
            pasta_cache=base_dir / "cache",
            pasta_blocos=blocos_dir,
            dist_dir=card_dir,
            sem_ia=True,
            usar_rembg=False,
            copy_override=copy,
            css_compiler=css_compiler,
            assets_override=assets_card,
        )

        card_diag = {
            **item,
            "ok": True,
            "pronto": True,
            "css_bytes": res.css_bytes,
            "css_kb": f"{res.css_bytes / 1024:.1f} KB".replace(".", ","),
            "ctas_count": res.ctas_count,
            "fotos_galeria": len(res.assets.galeria_rel_paths),
            "url": url,
        }
        diag_path.write_text(json.dumps(card_diag, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        cards_saida.append(card_diag)

    return cards_saida


def gerar_pagina_cardapio_galeria(
    perfil_id: str = "teste-ideal",
    *,
    pagina: int = 1,
    base_seed: int = 1001,
    base_dir: Path = BASE_DIR,
    force: bool = False,
    usar_rembg: bool = False,
    css_compiler: Optional[Callable[..., int]] = None,
) -> dict[str, Any]:
    """Gera sob demanda a página ativa (6 de 30) da Folha de 30 na Galeria de Teste."""
    if perfil_id not in PERFIS_GALERIA:
        raise ValueError(f"Perfil de teste inválido: {perfil_id}")
    pag = _validar_pagina(pagina)
    seed_lote = max(1, min(900_000_000, int(base_seed)))

    pastas = garantir_fixtures_galeria(base_dir=base_dir, force=False)
    client_dir = pastas[perfil_id]
    facts, copy = obter_facts_e_copy_perfil(perfil_id)
    nichos_dir = (base_dir / "nichos") if (base_dir / "nichos").is_dir() else (BASE_DIR / "nichos")
    niche_config, niche_dir = carregar_config_nicho(facts.nicho, nichos_dir)

    lote_dir = base_dir / "dist" / CARDAPIO_GALERIA_SUBDIR / perfil_id / f"lote_{seed_lote}"
    proibidos = carregar_proibidos_v3(base_dir)

    assets_probe, _ = _preparar_assets_base_lote(
        lote_dir=lote_dir, facts=facts, niche_dir=niche_dir, client_dir=client_dir, usar_rembg=False
    )
    hero_abs = (lote_dir / "_media_base" / assets_probe.hero_rel_path) if assets_probe.hero_rel_path else None
    receitas_30 = gerar_cardapio_30_receitas(
        base_seed=seed_lote,
        total=CARDAPIO_TOTAL,
        hero_image_abs=hero_abs,
        qtd_fotos_galeria=len(assets_probe.galeria_rel_paths),
        proibidos=proibidos,
    )

    cards = _compilar_pagina_6_cards(
        facts_base=facts,
        niche_config=niche_config,
        niche_dir=niche_dir,
        client_dir=client_dir,
        copy=copy,
        receitas_30=receitas_30,
        pagina=pag,
        lote_dir=lote_dir,
        url_prefixo=f"/galeria-teste/cardapio-30-preview/{perfil_id}/{seed_lote}",
        base_dir=base_dir,
        force=force,
        usar_rembg=usar_rembg,
        css_compiler=css_compiler,
    )

    return {
        "ok": True,
        "modo": "galeria",
        "perfil": perfil_id,
        "base_seed": seed_lote,
        "pagina": pag,
        "por_pagina": CARDAPIO_POR_PAGINA,
        "total_paginas": CARDAPIO_TOTAL_PAGINAS,
        "total_cards": CARDAPIO_TOTAL,
        "total_proibidos": len(proibidos),
        "cards": cards,
    }


def _carregar_copy_cliente_sem_tokens(
    slug: str,
    base_dir: Path,
    copy_override: Optional[SiteCopyAI],
) -> SiteCopyAI:
    if copy_override is not None:
        return copy_override
    cached = carregar_copy_cache(slug, base_dir / "cache")
    if cached is not None:
        return cached
    raise BuilderError(
        "Textos ainda não foram gerados em cache para este cliente. "
        "Clique em 'Gerar com IA' uma vez (salva em cache) e depois o Cardápio de 30 roda com 0 tokens."
    )


def gerar_pagina_cardapio_cliente(
    slug: str,
    *,
    pagina: int = 1,
    base_seed: int = 1001,
    base_dir: Path = BASE_DIR,
    force: bool = False,
    usar_rembg: bool = False,
    copy_override: Optional[SiteCopyAI] = None,
    css_compiler: Optional[Callable[..., int]] = None,
) -> dict[str, Any]:
    """Gera sob demanda a página ativa (6 de 30) do Cardápio de 30 para um cliente real."""
    slug_limpo = validar_slug(slug)
    facts, _ = carregar_cliente(slug_limpo, base_dir=base_dir)
    copy = _carregar_copy_cliente_sem_tokens(slug_limpo, base_dir, copy_override)

    pag = _validar_pagina(pagina)
    seed_lote = max(1, min(900_000_000, int(base_seed)))
    paths = resolver_caminhos_cliente(slug_limpo, base_dir=base_dir)
    sincronizar_para_entrada(slug_limpo, base_dir=base_dir)
    client_dir = base_dir / "entrada" / slug_limpo

    nichos_dir = (base_dir / "nichos") if (base_dir / "nichos").is_dir() else (BASE_DIR / "nichos")
    niche_config, niche_dir = carregar_config_nicho(facts.nicho, nichos_dir)

    lote_dir = base_dir / "dist" / CARDAPIO_CLIENTES_SUBDIR / slug_limpo / f"lote_{seed_lote}"
    proibidos = carregar_proibidos_v3(base_dir)

    assets_probe, _ = _preparar_assets_base_lote(
        lote_dir=lote_dir, facts=facts, niche_dir=niche_dir, client_dir=client_dir, usar_rembg=usar_rembg
    )
    hero_abs = (lote_dir / "_media_base" / assets_probe.hero_rel_path) if assets_probe.hero_rel_path else None
    receitas_30 = gerar_cardapio_30_receitas(
        base_seed=seed_lote,
        total=CARDAPIO_TOTAL,
        design_atual=facts.design_v3,
        travas=[],
        hero_image_abs=hero_abs,
        qtd_fotos_galeria=len(assets_probe.galeria_rel_paths),
        proibidos=proibidos,
    )

    cards = _compilar_pagina_6_cards(
        facts_base=facts,
        niche_config=niche_config,
        niche_dir=niche_dir,
        client_dir=client_dir,
        copy=copy,
        receitas_30=receitas_30,
        pagina=pag,
        lote_dir=lote_dir,
        url_prefixo=f"/clientes/{slug_limpo}/cardapio-30-preview/{seed_lote}",
        base_dir=base_dir,
        force=force,
        usar_rembg=usar_rembg,
        css_compiler=css_compiler,
    )

    return {
        "ok": True,
        "modo": "cliente",
        "slug": slug_limpo,
        "nome_empresa": facts.nome_empresa,
        "base_seed": seed_lote,
        "pagina": pag,
        "por_pagina": CARDAPIO_POR_PAGINA,
        "total_paginas": CARDAPIO_TOTAL_PAGINAS,
        "total_cards": CARDAPIO_TOTAL,
        "tem_inputs": paths.inputs_dir.is_dir(),
        "cards": cards,
    }


def limpar_temporarios_cardapio_cliente(slug: str, *, base_dir: Path = BASE_DIR) -> bool:
    """Apaga a pasta temporária do Cardápio de 30 do cliente (descartando os outros 29)."""
    slug_limpo = validar_slug(slug)
    temp_root = base_dir / "dist" / CARDAPIO_CLIENTES_SUBDIR / slug_limpo
    if not temp_root.exists():
        return False
    shutil.rmtree(temp_root, ignore_errors=True)
    return True


def escolher_card_cliente(
    slug: str,
    *,
    indice: int,
    base_seed: int = 1001,
    base_dir: Path = BASE_DIR,
    usar_rembg: bool = False,
    copy_override: Optional[SiteCopyAI] = None,
    css_compiler: Optional[Callable[..., int]] = None,
) -> dict[str, Any]:
    """Trava o card escolhido no JSON do cliente, compila o site definitivo e apaga os outros 29."""
    slug_limpo = validar_slug(slug)
    idx = int(indice)
    if idx < 1 or idx > CARDAPIO_TOTAL:
        raise ValueError(f"Índice de card inválido: {idx}. Deve estar entre 1 e {CARDAPIO_TOTAL}.")

    facts, meta = carregar_cliente(slug_limpo, base_dir=base_dir)
    copy = _carregar_copy_cliente_sem_tokens(slug_limpo, base_dir, copy_override)
    seed_lote = max(1, min(900_000_000, int(base_seed)))

    # Preferência: ler a receita exata salva no card; fallback determinístico
    diag_card = (
        base_dir / "dist" / CARDAPIO_CLIENTES_SUBDIR / slug_limpo / f"lote_{seed_lote}" / f"card_{idx:02d}" / "diag.json"
    )
    design_escolhido: Optional[DesignV3Config] = None
    if diag_card.is_file():
        try:
            raw = json.loads(diag_card.read_text(encoding="utf-8"))
            if isinstance(raw.get("design_v3"), dict):
                design_escolhido = DesignV3Config.model_validate(raw["design_v3"])
        except (OSError, json.JSONDecodeError, ValueError):
            design_escolhido = None

    if design_escolhido is None:
        proibidos = carregar_proibidos_v3(base_dir)
        receitas = gerar_cardapio_30_receitas(
            base_seed=seed_lote,
            total=CARDAPIO_TOTAL,
            design_atual=facts.design_v3,
            travas=[],
            proibidos=proibidos,
            validar_midia_hero=False,
        )
        design_escolhido = DesignV3Config.model_validate(receitas[idx - 1]["design_v3"])

    # Preserva o modo de logo já ajustado pelo operador, se existir
    if facts.design_v3 is not None:
        design_escolhido = design_escolhido.model_copy(update={"logo_modo": facts.design_v3.logo_modo})

    facts_travado = facts.model_copy(
        update={
            "motor_visual": "v3_modular",
            "design_v3": design_escolhido,
        }
    )
    salvar_cliente(slug_limpo, facts_travado, meta=meta, base_dir=base_dir)
    sincronizar_para_entrada(slug_limpo, base_dir=base_dir)

    nichos_dir = (base_dir / "nichos") if (base_dir / "nichos").is_dir() else (BASE_DIR / "nichos")
    blocos_dir = (base_dir / "blocos") if (base_dir / "blocos").is_dir() else (BASE_DIR / "blocos")
    niche_config, niche_dir = carregar_config_nicho(facts_travado.nicho, nichos_dir)

    res = construir_site_v3(
        facts_travado,
        niche_config,
        client_dir=base_dir / "entrada" / slug_limpo,
        niche_dir=niche_dir,
        base_dir=base_dir,
        pasta_entrada=base_dir / "entrada",
        pasta_cache=base_dir / "cache",
        pasta_blocos=blocos_dir,
        dist_dir=base_dir / "dist" / slug_limpo,
        sem_ia=True,
        usar_rembg=usar_rembg,
        copy_override=copy,
        css_compiler=css_compiler,
    )
    registrar_build(slug_limpo, res.preset_nome, res.css_bytes, base_dir=base_dir)
    temporarios_limpos = limpar_temporarios_cardapio_cliente(slug_limpo, base_dir=base_dir)

    css_kb = f"{res.css_bytes / 1024:.1f} KB".replace(".", ",")
    return {
        "ok": True,
        "slug": slug_limpo,
        "indice_escolhido": idx,
        "design_v3": design_escolhido.model_dump(mode="json"),
        "preset_nome": res.preset_nome,
        "css_bytes": res.css_bytes,
        "css_kb": css_kb,
        "temporarios_limpos": temporarios_limpos,
        "redirect_url": f"/clientes/{slug_limpo}?modelo_escolhido={idx}",
        "resumo": (
            f"Modelo #{idx} ({design_escolhido.dna}) travado no cliente e compilado ({css_kb}). "
            "Os outros 29 previews temporários foram descartados."
        ),
    }

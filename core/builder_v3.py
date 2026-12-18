"""Montador do Motor v3 (DNAs Visuais, Tokens Semânticos e Convivência Paralela).

Convive em paralelo com `core/builder.py` (Motor v2) sem alterar nenhum preset ou
cliente existente. Clientes com `motor_visual == 'v3_modular'` ou builds da
Galeria de Teste passam por aqui.
"""

from __future__ import annotations

import re
import shutil
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Callable, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from core.ai_writer import AIWriterError, WriterOutcome, gerar_copy_site
from core.color_engine import (
    CONTRASTE_MINIMO_WCAG_AA,
    extrair_dupla_cores_logo,
    extrair_paleta_neutra_logo,
    razao_contraste,
    resolver_tema_cores,
)
from core.dna import (
    VisualDNA,
    montar_css_vars_v3,
    obter_dna,
    preparar_fontes_dna,
    resolver_tema_dna,
)
from core.catalogo_v3 import (
    obter_avaliacoes_v3,
    obter_galeria_v3,
    obter_header_v3,
    obter_qualificador_v3,
    obter_rodape_v3,
    obter_servicos_v3,
    resolver_hero_v3,
)
from core.custom_overrides import (
    aplicar_custom_css_no_dist,
    carregar_custom_cliente,
)
from core.direcao_arte_v3 import (
    montar_bloco_direcao_arte_prompt,
    registrar_composicao_v3,
    resolver_design_inicial_v3,
)
from core.fontes_v3 import aplicar_fonte_preset_v3, garantir_quatro_itens_confianca
from core.image_processor import ProcessedAssets, processar_midia_cliente
from core.logo_modes import ResolvedLogoV3, resolver_logo_v3
from core.melhorias_v3 import (
    enriquecer_hero_com_experiencia,
    gerar_sigla_monograma,
    montar_endereco_exibicao,
    montar_query_mapa,
    resolver_cidades_qualificador,
)
from core.schemas import ClientFacts, NicheConfig, SiteCopyAI
from core.schemas_v3 import ORDENS_V3, LogoModoV3, SecoesVisiveisV3
from core.seo_producao import gerar_arquivos_seo_producao, montar_faq_json_ld


def _aplicar_cor_header_manual(theme_css_vars: dict[str, str], header_hex: str) -> None:
    """Aplica cor manual de cabeçalho garantindo contraste WCAG AA automático no texto e links."""
    cor = header_hex.strip().upper()
    contraste_claro = razao_contraste(cor, "#FFFFFF")
    contraste_escuro = razao_contraste(cor, "#0F172A")
    if contraste_claro >= contraste_escuro:
        theme_css_vars["--header-bg"] = cor
        theme_css_vars["--header-ink"] = "#FFFFFF"
        theme_css_vars["--header-muted"] = "#E2E8F0" if razao_contraste(cor, "#E2E8F0") >= CONTRASTE_MINIMO_WCAG_AA else "#FFFFFF"
        theme_css_vars["--header-border"] = "rgba(255,255,255,0.16)"
    else:
        theme_css_vars["--header-bg"] = cor
        theme_css_vars["--header-ink"] = "#0F172A"
        theme_css_vars["--header-muted"] = "#334155" if razao_contraste(cor, "#334155") >= CONTRASTE_MINIMO_WCAG_AA else "#0F172A"
        theme_css_vars["--header-border"] = "rgba(15,23,42,0.14)"


@dataclass(frozen=True)
class LogoProtection:
    """Resultado da avaliação de contraste da logo contra o fundo do cabeçalho."""

    precisa_protecao: bool
    container_class: str
    header_bg_hex: str
    logo_cor_avaliada: Optional[str]
    contraste: Optional[float]


def _proteger_logo_v3(dna: VisualDNA, theme: Any, assets: ProcessedAssets) -> LogoProtection:
    """Garante legibilidade da logo no header do DNA sem usar cores fixas."""
    header_bg = theme.surface_alt
    if assets.usar_wordmark:
        return LogoProtection(False, "", header_bg, None, None)

    cor_avaliada: Optional[str] = None
    if assets.logo_cor_predominante:
        cor_avaliada = assets.logo_cor_predominante.upper()
    elif assets.logo_clara is True:
        cor_avaliada = "#F8FAFC"
    elif assets.logo_clara is False:
        cor_avaliada = "#111827"

    if not cor_avaliada:
        return LogoProtection(False, "", header_bg, None, None)

    contraste = round(razao_contraste(header_bg, cor_avaliada), 2)
    if contraste >= CONTRASTE_MINIMO_WCAG_AA:
        return LogoProtection(False, "", header_bg, cor_avaliada, contraste)

    contraste_claro = razao_contraste(dna.on_deep, cor_avaliada)
    contraste_escuro = razao_contraste(theme.brand_deep, cor_avaliada)
    bg_cls = "bg-[var(--on-deep)]" if contraste_claro >= contraste_escuro else "bg-[var(--brand-deep)]"
    return LogoProtection(
        precisa_protecao=True,
        container_class=f"inline-flex items-center rounded-[var(--radius-card)] {bg_cls} px-3 py-1",
        header_bg_hex=header_bg,
        logo_cor_avaliada=cor_avaliada,
        contraste=contraste,
    )


def construir_site_v3(
    facts: ClientFacts,
    niche_config: NicheConfig,
    *,
    client_dir: Path,
    niche_dir: Path,
    base_dir: Path,
    pasta_entrada: Path,
    pasta_cache: Path,
    pasta_blocos: Path,
    dist_dir: Path,
    dna_override: Optional[str] = None,
    logo_modo_override: Optional[LogoModoV3] = None,
    header_override: Optional[str] = None,
    hero_override: Optional[str] = None,
    servicos_override: Optional[str] = None,
    galeria_override: Optional[str] = None,
    avaliacoes_override: Optional[str] = None,
    qualificador_override: Optional[str] = None,
    rodape_override: Optional[str] = None,
    sem_ia: bool = False,
    forcar_ia: bool = False,
    forcar_paleta_nicho: bool = False,
    usar_rembg: bool = True,
    ai_client: Any = None,
    tailwind_bin: Optional[str] = None,
    copy_override: Optional[SiteCopyAI] = None,
    deploy_url_override: Optional[str] = None,
    css_compiler: Optional[Callable[..., int]] = None,
    assets_override: Optional[ProcessedAssets] = None,
) -> Any:
    """Executa o pipeline completo do Motor v3 gravando HTML, CSS e assets em `dist_dir`."""
    from core.builder import (
        BuildResult,
        BuilderError,
        _ler_deploy_url_meta,
        _localizar_logo_original,
        compilar_tailwind,
        montar_json_ld,
    )

    tokens_v3_path = pasta_blocos / "v3" / "tokens_v3.css"
    if not (pasta_blocos / "v3" / "site_v3.html").is_file() or not tokens_v3_path.is_file():
        raise BuilderError(f"Templates do Motor v3 não encontrados em {pasta_blocos / 'v3'}.")

    design = facts.design_v3
    modo_logo_solicitado: LogoModoV3 = logo_modo_override or (design.logo_modo if design else "auto")

    logo_original_path = _localizar_logo_original(
        facts.slug, facts.logo_arquivo, pasta_entrada, client_dir, base_dir
    )
    cores_logo_bruta: Optional[tuple[Optional[str], Optional[str]]] = None
    if logo_original_path and not facts.forcar_wordmark and not forcar_paleta_nicho:
        cores_logo_bruta = extrair_dupla_cores_logo(logo_original_path)

    assets_dir = dist_dir / "assets"
    if assets_override is not None:
        assets = assets_override
        assets_dir.mkdir(parents=True, exist_ok=True)
    else:
        if assets_dir.exists():
            shutil.rmtree(assets_dir)
        assets_dir.mkdir(parents=True, exist_ok=True)
        assets = processar_midia_cliente(
            client_dir=client_dir,
            fallback_dir=niche_dir / "assets_fallback",
            output_assets_dir=assets_dir,
            slug=facts.slug,
            logo_arquivo=facts.logo_arquivo,
            fotos_arquivos=facts.fotos_arquivos,
            forcar_wordmark=facts.forcar_wordmark or (modo_logo_solicitado == "wordmark"),
            usar_rembg=usar_rembg,
            manter_fundo_logo=False if modo_logo_solicitado == "recortar" else facts.manter_fundo_logo,
            max_galeria=12,
        )

    hero_img_abs = (dist_dir / assets.hero_rel_path) if assets.hero_rel_path else None
    qtd_fotos_totais = len(assets.galeria_rel_paths) + (1 if assets.hero_rel_path else 0)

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
        contexto_v3 = (
            montar_bloco_direcao_arte_prompt(facts, qtd_fotos=qtd_fotos_totais, base_dir=base_dir)
            if not sem_ia
            else None
        )
        try:
            outcome = gerar_copy_site(
                facts,
                niche_config,
                prompt_regras_path=niche_dir / "prompt_regras.txt",
                cache_dir=pasta_cache,
                force_refresh=forcar_ia,
                sem_ia=sem_ia,
                client=ai_client,
                contexto_v3=contexto_v3,
            )
        except AIWriterError as exc:
            raise BuilderError(str(exc)) from exc

    copy = outcome.copy
    if design is None and dna_override is None and facts.motor_visual == "v3_modular":
        design = resolver_design_inicial_v3(
            facts,
            copy.direcao_arte_v3,
            hero_image_abs=hero_img_abs,
            qtd_fotos_galeria=len(assets.galeria_rel_paths),
            base_dir=base_dir,
        )
        # Persiste o design inicial no workspace do cliente (se existir em inputs/)
        if (base_dir / "inputs" / facts.slug / "dados.json").is_file():
            from core.workspace import salvar_cliente

            salvar_cliente(
                facts.slug,
                facts.model_copy(update={"motor_visual": "v3_modular", "design_v3": design}),
                base_dir=base_dir,
            )

    dna = obter_dna(dna_override or (design.dna if design else None))
    ordem_chave = design.ordem if design else "A"
    secoes_visiveis = design.secoes_visiveis if design else SecoesVisiveisV3()
    ocultas = {
        sec
        for sec, ativo in (
            ("gallery", secoes_visiveis.galeria),
            ("qualifier", secoes_visiveis.qualificador_orcamento),
            ("reviews", secoes_visiveis.avaliacoes),
        )
        if not ativo
    }
    section_order = tuple(sec for sec in ORDENS_V3.get(ordem_chave, ORDENS_V3["A"]) if sec not in ocultas)
    usar_logo_no_tema = bool(not facts.forcar_wordmark and logo_original_path is not None)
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

    theme_base = resolver_tema_cores(
        niche_config=niche_config,
        paleta_preferida=copy.layout.paleta_preferida,
        logo_path=assets.logo_caminho_absoluto if usar_logo_no_tema else None,
        forcar_paleta_nicho=forcar_paleta_nicho,
        logo_original_path=logo_original_path if usar_logo_no_tema else None,
        cor_primaria_manual=facts.cor_primaria,
        cor_secundaria_manual=facts.cor_secundaria,
        cores_extraidas_logo=cores_para_tema,
    )
    theme = resolver_tema_dna(theme_base, dna)
    logo_v3: ResolvedLogoV3 = resolver_logo_v3(
        modo_solicitado=modo_logo_solicitado,
        logo_original_path=logo_original_path,
        logo_recortada_rel=assets.logo_rel_path,
        logo_recortada_abs=assets.logo_caminho_absoluto,
        forcar_wordmark=facts.forcar_wordmark,
        output_assets_dir=assets_dir,
        default_header_bg=theme.surface_alt,
    )
    theme_css_vars = montar_css_vars_v3(theme, dna)
    if logo_v3.header_bg_override:
        theme_css_vars["--header-bg"] = logo_v3.header_bg_override
        if logo_v3.header_ink_override:
            theme_css_vars["--header-ink"] = logo_v3.header_ink_override
        if logo_v3.header_muted_override:
            theme_css_vars["--header-muted"] = logo_v3.header_muted_override
        if logo_v3.header_border_override:
            theme_css_vars["--header-border"] = logo_v3.header_border_override
        if logo_v3.brand_deep_override:
            theme_css_vars["--brand-deep"] = logo_v3.brand_deep_override
            theme = replace(theme, brand_deep=logo_v3.brand_deep_override)

    if design and design.cor_header_override:
        _aplicar_cor_header_manual(theme_css_vars, design.cor_header_override)

    logo_protection = _proteger_logo_v3(dna, theme, assets)

    font_face_css, google_fonts_fallback_url = preparar_fontes_dna(
        dna, pasta_blocos / "v3" / "fonts", assets_dir
    )
    fonte_preset_efetivo = design.fonte_preset if (design and design.fonte_preset) else "auto"
    fonte_override = aplicar_fonte_preset_v3(
        fonte_preset_efetivo, theme_css_vars, pasta_blocos / "v3" / "fonts", assets_dir
    )
    if fonte_override is not None:
        font_face_css, google_fonts_fallback_url = fonte_override

    barra_confianca_exibicao = garantir_quatro_itens_confianca(
        copy.barra_confianca, facts, niche_config
    )

    deploy_url = (deploy_url_override or "").strip() or _ler_deploy_url_meta(
        facts.slug, pasta_entrada, base_dir
    )
    json_ld_str = montar_json_ld(facts, niche_config, deploy_url=deploy_url)
    faq_json_ld_str = montar_faq_json_ld(copy.faq)

    header_spec = obter_header_v3(header_override or (design.blocos.header if design else None))
    hero_res = resolver_hero_v3(
        hero_override or (design.blocos.hero if design else None),
        hero_image_abs=hero_img_abs,
        qtd_fotos_galeria=len(assets.galeria_rel_paths),
        dna_id=dna.id,
    )
    servicos_spec = obter_servicos_v3(servicos_override or (design.blocos.servicos if design else None))
    galeria_spec = obter_galeria_v3(galeria_override or (design.blocos.galeria if design else None))
    avaliacoes_spec = obter_avaliacoes_v3(avaliacoes_override or (design.blocos.avaliacoes if design else None))
    qualificador_spec = obter_qualificador_v3(qualificador_override or (design.blocos.qualificador if design else None))
    rodape_spec = obter_rodape_v3(rodape_override or (design.blocos.rodape if design else None))

    custom_overrides = carregar_custom_cliente(facts.slug, base_dir=base_dir, client_dir=client_dir)
    tem_custom_css = aplicar_custom_css_no_dist(custom_overrides, dist_dir)

    copy = enriquecer_hero_com_experiencia(copy, facts)
    env = Environment(
        loader=FileSystemLoader(str(pasta_blocos)),
        autoescape=select_autoescape(["html"]),
    )
    html = env.get_template("v3/site_v3.html").render(
        facts=facts,
        niche=niche_config,
        copy=copy,
        assets=assets,
        logo_v3=logo_v3,
        theme=theme,
        dna=dna,
        theme_css_vars=theme_css_vars,
        font_face_css=font_face_css,
        google_fonts_fallback_url=google_fonts_fallback_url,
        json_ld_str=json_ld_str,
        faq_json_ld_str=faq_json_ld_str,
        css_href="styles.css",
        tem_custom_css=tem_custom_css,
        custom_head_html=custom_overrides.head_html,
        custom_body_html=custom_overrides.body_html,
        section_order=section_order,
        logo_protection=logo_protection,
        deploy_url=deploy_url,
        header_template_v3=header_spec.template,
        hero_template_v3=hero_res.efetivo.template,
        servicos_template_v3=servicos_spec.template,
        galeria_template_v3=galeria_spec.template,
        avaliacoes_template_v3=avaliacoes_spec.template,
        qualificador_template_v3=qualificador_spec.template,
        rodape_template_v3=rodape_spec.template,
        header_spec_v3=header_spec,
        hero_res_v3=hero_res,
        ajustes_v3=design.ajustes if design else None,
        design_v3=design,
        secoes_visiveis=secoes_visiveis,
        fonte_preset_efetivo=fonte_preset_efetivo,
        barra_confianca_exibicao=barra_confianca_exibicao,
        monograma_v3=gerar_sigla_monograma(facts.nome_empresa),
        map_query_v3=montar_query_mapa(facts),
        endereco_exibicao_v3=montar_endereco_exibicao(facts),
        cidades_qualificador_v3=resolver_cidades_qualificador(facts),
    )

    ctas_count = len(re.findall(r'data-cta="[^"]+"', html))
    if ctas_count > 4:
        raise BuilderError(
            f"Violação de regra anti-spam no Motor v3: {ctas_count} CTAs encontrados (máximo: 4)."
        )

    referencias_assets = sorted(set(re.findall(r'(?:src|href)="(assets/[^"]+)"', html)))
    ausentes = [
        rel for rel in referencias_assets
        if not (dist_dir / rel).is_file() or (dist_dir / rel).stat().st_size == 0
    ]
    if ausentes:
        raise BuilderError(
            f"Assets referenciados no HTML v3 estão ausentes ou vazios em {dist_dir}: {', '.join(ausentes)}"
        )

    dist_dir.mkdir(parents=True, exist_ok=True)
    index_path = dist_dir / "index.html"
    index_path.write_text(html, encoding="utf-8")
    gerar_arquivos_seo_producao(dist_dir, facts=facts, theme=theme, deploy_url=deploy_url)

    from core.builder import BASE_DIR as REPO_BASE_DIR

    css_path = dist_dir / "styles.css"
    compilador = css_compiler or compilar_tailwind
    tw_base_dir = base_dir if (base_dir / "bin").is_dir() else REPO_BASE_DIR
    css_bytes = compilador(
        tokens_v3_path,
        css_path,
        base_dir=tw_base_dir,
        tailwind_bin=tailwind_bin,
        content_html_path=index_path,
    )

    if (
        design is not None
        and not facts.slug.startswith(("teste-", "estresse-"))
        and dist_dir.parent.resolve() == (base_dir / "dist").resolve()
    ):
        registrar_composicao_v3(facts, design, base_dir=base_dir)

    return BuildResult(
        slug=facts.slug,
        nicho=niche_config.nicho,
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
        hero_template=hero_res.efetivo.template,
        services_template=servicos_spec.template,
        ctas_count=ctas_count,
        preset_nome=f"v3:{dna.id}",
        header_style=logo_v3.modo_efetivo,
    )

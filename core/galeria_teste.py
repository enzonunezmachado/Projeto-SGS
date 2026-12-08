"""Gerador determinístico dos 3 perfis de teste e da matriz 3 × 4 da Galeria de Teste.

Roda com ZERO chamadas de IA (0 tokens) usando 3 empresas fixas representativas:
1. `teste-ideal` (Serralheria): logo limpa em PNG + 6 fotos horizontais de alta resolução.
2. `teste-texturizado` (Marmoraria): logo escura/texturizada estilo 3D + 12 fotos horizontais.
3. `teste-pobre` (Marcenaria): sem logo (ativa Wordmark) + 4 fotos verticais menores.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

from PIL import Image, ImageDraw

from core.builder import BASE_DIR, carregar_config_nicho
from core.builder_v3 import construir_site_v3
from core.dna import DNAS_V3, ORDEM_DNAS_V3, obter_dna, verificar_contraste_dna
from core.galeria_fixtures_data import obter_facts_e_copy_perfil
from core.logo_modes import (
    ORDEM_MODOS_LOGO_V3,
    ROTULOS_MODOS_LOGO,
    analisar_bordas_logo_cielab,
)
from core.schemas_v3 import DesignV3Config, LogoModoV3

GALERIA_DIST_SUBDIR = "_galeria_teste"
GALERIA_LOGOS_DIST_SUBDIR = "_galeria_teste_logos"
GALERIA_INPUT_SUBDIR = "_galeria_teste"


@dataclass(frozen=True)
class PerfilTesteSpec:
    """Metadados descritivos de um perfil determinístico da Galeria de Teste."""

    id: str
    titulo: str
    resumo: str
    nicho: str
    qtd_fotos: int
    tem_logo: bool


PERFIS_GALERIA: dict[str, PerfilTesteSpec] = {
    "teste-ideal": PerfilTesteSpec(
        id="teste-ideal",
        titulo="Perfil A — Ideal (Serralheria)",
        resumo="Logo limpa horizontal + 6 fotos nítidas 1400×900",
        nicho="serralheria",
        qtd_fotos=6,
        tem_logo=True,
    ),
    "teste-texturizado": PerfilTesteSpec(
        id="teste-texturizado",
        titulo="Perfil B — Logo difícil + 12 fotos (Marmoraria)",
        resumo="Logo texturizada/escura 3D + portfólio cheio com 12 fotos",
        nicho="marmoraria",
        qtd_fotos=12,
        tem_logo=True,
    ),
    "teste-pobre": PerfilTesteSpec(
        id="teste-pobre",
        titulo="Perfil C — Sem logo + 4 fotos pequenas (Marcenaria)",
        resumo="Sem arquivo de logo (wordmark) + 4 fotos verticais 600×800",
        nicho="marcenaria",
        qtd_fotos=4,
        tem_logo=False,
    ),
}

ORDEM_PERFIS_GALERIA: tuple[str, ...] = ("teste-ideal", "teste-texturizado", "teste-pobre")


def _criar_foto_sintetica(
    destino: Path,
    largura: int,
    altura: int,
    cor_topo: tuple[int, int, int],
    cor_base: tuple[int, int, int],
    cor_acento: tuple[int, int, int],
    padrao: str,
    indice: int,
) -> None:
    """Gera imagem arquitetônica limpa e determinística via Pillow."""
    img = Image.new("RGB", (largura, altura), cor_topo)
    draw = ImageDraw.Draw(img)

    faixas = 24
    for i in range(faixas):
        t = i / max(1, faixas - 1)
        r = int(cor_topo[0] * (1 - t) + cor_base[0] * t)
        g = int(cor_topo[1] * (1 - t) + cor_base[1] * t)
        b = int(cor_topo[2] * (1 - t) + cor_base[2] * t)
        y0 = int(altura * i / faixas)
        y1 = int(altura * (i + 1) / faixas) + 1
        draw.rectangle([0, y0, largura, y1], fill=(r, g, b))

    if padrao == "metal":
        passo = max(48, largura // 12)
        for x in range(passo // 2, largura, passo):
            draw.rectangle([x, int(altura * 0.14), x + 10, int(altura * 0.86)], fill=cor_acento)
        draw.rectangle([int(largura * 0.08), int(altura * 0.14), int(largura * 0.92), int(altura * 0.18)], fill=cor_acento)
        draw.rectangle([int(largura * 0.08), int(altura * 0.82), int(largura * 0.92), int(altura * 0.86)], fill=cor_acento)
    elif padrao == "pedra":
        for k in range(5):
            y = int(altura * (0.16 + 0.16 * k))
            desloc = ((indice + k) % 3) * 40
            draw.line([(0, y + desloc), (largura, y - desloc + 30)], fill=cor_acento, width=4)
        draw.rectangle(
            [int(largura * 0.1), int(altura * 0.56), int(largura * 0.9), int(altura * 0.84)],
            fill=(242, 238, 231),
            outline=cor_acento,
            width=4,
        )
    else:
        for col in range(3):
            x0 = int(largura * (0.1 + col * 0.28))
            x1 = x0 + int(largura * 0.24)
            draw.rectangle([x0, int(altura * 0.18), x1, int(altura * 0.82)], fill=cor_acento, outline=cor_base, width=4)

    destino.parent.mkdir(parents=True, exist_ok=True)
    img.save(destino, format="JPEG", quality=86)


def _criar_logo_limpa(destino: Path) -> None:
    """Logo limpa sobre fundo branco (estilo industrial azul-aço e cobre)."""
    img = Image.new("RGB", (480, 180), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.polygon([(40, 140), (96, 36), (152, 140)], fill=(15, 76, 129))
    draw.polygon([(74, 140), (96, 86), (118, 140)], fill=(255, 255, 255))
    draw.rectangle([176, 52, 430, 82], fill=(15, 76, 129))
    draw.rectangle([176, 98, 355, 118], fill=(194, 65, 12))
    destino.parent.mkdir(parents=True, exist_ok=True)
    img.save(destino, format="PNG")


def _criar_logo_texturizada(destino: Path) -> None:
    """Logo escura texturizada estilo pedra/metal 3D com bordas heterogêneas (Perfil B)."""
    img = Image.new("RGB", (420, 220), (30, 34, 42))
    draw = ImageDraw.Draw(img)
    for y in range(0, 220, 6):
        tom = 22 + ((y * 13) % 72)
        draw.line([(0, y), (420, y)], fill=(tom, min(255, tom + 6), min(255, tom + 14)), width=6)
    for x in range(0, 420, 38):
        draw.line([(x, 0), (x + 28, 220)], fill=(138, 122, 92), width=3)
    draw.rectangle([28, 28, 392, 192], outline=(212, 175, 55), width=5)
    draw.polygon([(76, 152), (126, 62), (176, 152)], fill=(236, 239, 244))
    draw.rectangle([200, 74, 356, 102], fill=(236, 239, 244))
    draw.rectangle([200, 118, 320, 138], fill=(180, 132, 62))
    destino.parent.mkdir(parents=True, exist_ok=True)
    img.save(destino, format="PNG")


def garantir_fixtures_galeria(base_dir: Path = BASE_DIR, force: bool = False) -> dict[str, Path]:
    """Cria/garante os 3 clientes sintéticos determinísticos em `inputs/_galeria_teste/`."""
    raiz = base_dir / "inputs" / GALERIA_INPUT_SUBDIR
    pastas: dict[str, Path] = {}

    paletas_fotos = {
        "teste-ideal": ((36, 48, 66), (18, 24, 34), (194, 102, 46), "metal", 1400, 900),
        "teste-texturizado": ((72, 66, 62), (34, 32, 30), (182, 154, 114), "pedra", 1400, 900),
        "teste-pobre": ((124, 92, 68), (74, 52, 38), (198, 168, 132), "madeira", 600, 800),
    }

    for perfil_id, spec in PERFIS_GALERIA.items():
        pasta = raiz / perfil_id
        fotos_dir = pasta / "fotos"
        dados_path = pasta / "dados.json"
        if force and pasta.exists():
            shutil.rmtree(pasta)
        fotos_dir.mkdir(parents=True, exist_ok=True)

        facts, _ = obter_facts_e_copy_perfil(perfil_id)
        if force or not dados_path.is_file():
            dados_path.write_text(
                json.dumps(facts.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )

        if spec.tem_logo:
            logo_path = pasta / "logo.png"
            if force or not logo_path.is_file():
                if perfil_id == "teste-ideal":
                    _criar_logo_limpa(logo_path)
                else:
                    _criar_logo_texturizada(logo_path)

        cor_t, cor_b, cor_a, padrao, w, h = paletas_fotos[perfil_id]
        for idx in range(1, spec.qtd_fotos + 1):
            foto_path = fotos_dir / f"galeria_{idx:02d}.jpg"
            if force or not foto_path.is_file():
                delta = (idx * 7) % 24
                ct = (min(255, cor_t[0] + delta), min(255, cor_t[1] + delta // 2), cor_t[2])
                _criar_foto_sintetica(foto_path, w, h, ct, cor_b, cor_a, padrao, idx)

        pastas[perfil_id] = pasta
    return pastas


def construir_celula_galeria(
    perfil_id: str,
    dna_id: str,
    *,
    base_dir: Path = BASE_DIR,
    force_fixtures: bool = False,
    usar_rembg: bool = False,
    css_compiler: Optional[Callable[..., int]] = None,
) -> dict[str, Any]:
    """Compila uma célula `(perfil, dna)` em `dist/_galeria_teste/<perfil>/<dna>/`."""
    if perfil_id not in PERFIS_GALERIA:
        raise ValueError(f"Perfil de teste inválido: {perfil_id}")
    if dna_id not in DNAS_V3:
        raise ValueError(f"DNA inválido: {dna_id}")

    pastas = garantir_fixtures_galeria(base_dir=base_dir, force=force_fixtures)
    client_dir = pastas[perfil_id]
    facts, copy = obter_facts_e_copy_perfil(perfil_id)
    seed_base = facts.design_v3.seed if facts.design_v3 else 101
    facts_dna = facts.model_copy(update={"design_v3": DesignV3Config(dna=dna_id, seed=seed_base)})

    nichos_dir = (base_dir / "nichos") if (base_dir / "nichos").is_dir() else (BASE_DIR / "nichos")
    blocos_dir = (base_dir / "blocos") if (base_dir / "blocos").is_dir() else (BASE_DIR / "blocos")
    niche_config, niche_dir = carregar_config_nicho(facts.nicho, nichos_dir)

    dist_dir = base_dir / "dist" / GALERIA_DIST_SUBDIR / perfil_id / dna_id
    res = construir_site_v3(
        facts_dna,
        niche_config,
        client_dir=client_dir,
        niche_dir=niche_dir,
        base_dir=BASE_DIR,
        pasta_entrada=client_dir.parent,
        pasta_cache=base_dir / "cache",
        pasta_blocos=blocos_dir,
        dist_dir=dist_dir,
        dna_override=dna_id,
        sem_ia=True,
        usar_rembg=usar_rembg,
        copy_override=copy,
        css_compiler=css_compiler,
    )
    dna = obter_dna(dna_id)
    metricas = verificar_contraste_dna(res.theme, dna)
    css_kb = f"{res.css_bytes / 1024:.1f} KB".replace(".", ",")

    diag = {
        "ok": True,
        "perfil": perfil_id,
        "dna": dna_id,
        "dna_nome": dna.nome,
        "esquema": dna.esquema,
        "fontes": f"{dna.font_display} + {dna.font_body}",
        "url": f"/galeria-teste/preview/{perfil_id}/{dna_id}/",
        "css_bytes": res.css_bytes,
        "css_kb": css_kb,
        "ctas_count": res.ctas_count,
        "brand": res.theme.brand,
        "brand_ink": res.theme.brand_ink,
        "accent": res.theme.accent,
        "surface": res.theme.surface,
        "surface_alt": res.theme.surface_alt,
        "contraste_botao": metricas["brand_ink_sobre_brand"],
        "contraste_surface": metricas["brand_sobre_surface"],
        "usar_wordmark": res.assets.usar_wordmark,
        "logo_modo": res.header_style,
        "fotos_galeria": len(res.assets.galeria_rel_paths),
    }
    (dist_dir / "diag.json").write_text(
        json.dumps(diag, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return diag


def construir_matriz_dna(
    base_dir: Path = BASE_DIR,
    *,
    force_fixtures: bool = False,
    perfis: Optional[list[str]] = None,
    dnas: Optional[list[str]] = None,
    usar_rembg: bool = False,
    css_compiler: Optional[Callable[..., int]] = None,
) -> list[dict[str, Any]]:
    """Compila a matriz 3 × 4 (12 telas) da Galeria de Teste sem gastar tokens de IA."""
    lista_perfis = [p for p in (perfis or list(ORDEM_PERFIS_GALERIA)) if p in PERFIS_GALERIA]
    lista_dnas = [d for d in (dnas or list(ORDEM_DNAS_V3)) if d in DNAS_V3]

    resultados: list[dict[str, Any]] = []
    for perfil_id in lista_perfis:
        for dna_id in lista_dnas:
            resultados.append(
                construir_celula_galeria(
                    perfil_id,
                    dna_id,
                    base_dir=base_dir,
                    force_fixtures=force_fixtures,
                    usar_rembg=usar_rembg,
                    css_compiler=css_compiler,
                )
            )
    return resultados


def ler_estado_matriz_galeria(base_dir: Path = BASE_DIR) -> dict[str, dict[str, dict[str, Any]]]:
    """Lê o estado já compilado em disco da matriz 3 × 4 para renderização instantânea."""
    estado: dict[str, dict[str, dict[str, Any]]] = {}
    for perfil_id in ORDEM_PERFIS_GALERIA:
        estado[perfil_id] = {}
        for dna_id in ORDEM_DNAS_V3:
            dna = DNAS_V3[dna_id]
            dist_dir = base_dir / "dist" / GALERIA_DIST_SUBDIR / perfil_id / dna_id
            diag_path = dist_dir / "diag.json"
            pronto = (dist_dir / "index.html").is_file() and (dist_dir / "styles.css").is_file()
            if pronto and diag_path.is_file():
                try:
                    info = json.loads(diag_path.read_text(encoding="utf-8"))
                    info["pronto"] = True
                    estado[perfil_id][dna_id] = info
                    continue
                except (OSError, json.JSONDecodeError):
                    pass
            estado[perfil_id][dna_id] = {
                "ok": False,
                "pronto": False,
                "perfil": perfil_id,
                "dna": dna_id,
                "dna_nome": dna.nome,
                "esquema": dna.esquema,
                "fontes": f"{dna.font_display} + {dna.font_body}",
                "url": f"/galeria-teste/preview/{perfil_id}/{dna_id}/",
                "surface": dna.surface,
                "brand": "#64748B",
                "accent": "#94A3B8",
            }
    return estado


def construir_celula_logo_galeria(
    perfil_id: str,
    modo: LogoModoV3,
    *,
    dna_id: str = "clean",
    base_dir: Path = BASE_DIR,
    force_fixtures: bool = False,
    usar_rembg: bool = False,
    css_compiler: Optional[Callable[..., int]] = None,
) -> dict[str, Any]:
    """Compila uma célula da Bancada de Logo `(perfil, modo)` em `dist/_galeria_teste_logos/`."""
    if perfil_id not in PERFIS_GALERIA:
        raise ValueError(f"Perfil de teste inválido: {perfil_id}")
    if modo not in ORDEM_MODOS_LOGO_V3:
        raise ValueError(f"Modo de logo inválido: {modo}")
    dna = obter_dna(dna_id)

    pastas = garantir_fixtures_galeria(base_dir=base_dir, force=force_fixtures)
    client_dir = pastas[perfil_id]
    facts, copy = obter_facts_e_copy_perfil(perfil_id)
    logo_orig = (client_dir / facts.logo_arquivo) if facts.logo_arquivo else None
    analise = analisar_bordas_logo_cielab(logo_orig)

    nichos_dir = (base_dir / "nichos") if (base_dir / "nichos").is_dir() else (BASE_DIR / "nichos")
    blocos_dir = (base_dir / "blocos") if (base_dir / "blocos").is_dir() else (BASE_DIR / "blocos")
    niche_config, niche_dir = carregar_config_nicho(facts.nicho, nichos_dir)

    dist_dir = base_dir / "dist" / GALERIA_LOGOS_DIST_SUBDIR / dna.id / perfil_id / modo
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
        logo_modo_override=modo,
        sem_ia=True,
        usar_rembg=usar_rembg,
        copy_override=copy,
        css_compiler=css_compiler,
    )
    rotulo = ROTULOS_MODOS_LOGO[modo]
    diag = {
        "ok": True,
        "pronto": True,
        "perfil": perfil_id,
        "dna": dna.id,
        "modo": modo,
        "modo_efetivo": res.header_style,
        "modo_titulo": rotulo["titulo"],
        "modo_recomendado": analise.modo_recomendado,
        "eh_recomendado": modo == analise.modo_recomendado,
        "cor_borda_hex": analise.cor_borda_hex,
        "delta_e_medio": analise.delta_e_medio,
        "motivo_auto": analise.motivo,
        "css_bytes": res.css_bytes,
        "css_kb": f"{res.css_bytes / 1024:.1f} KB".replace(".", ","),
        "url": f"/galeria-teste/logo-preview/{dna.id}/{perfil_id}/{modo}/",
    }
    (dist_dir / "diag.json").write_text(
        json.dumps(diag, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return diag


def construir_bancada_logo(
    base_dir: Path = BASE_DIR,
    *,
    dna_id: str = "clean",
    force_fixtures: bool = False,
    perfis: Optional[list[str]] = None,
    modos: Optional[list[str]] = None,
    usar_rembg: bool = False,
    css_compiler: Optional[Callable[..., int]] = None,
) -> list[dict[str, Any]]:
    """Compila a Bancada de Logo (3 perfis × 4 modos = 12 telas, 0 tokens de IA)."""
    lista_perfis = [p for p in (perfis or list(ORDEM_PERFIS_GALERIA)) if p in PERFIS_GALERIA]
    lista_modos = [m for m in (modos or list(ORDEM_MODOS_LOGO_V3)) if m in ORDEM_MODOS_LOGO_V3]

    resultados: list[dict[str, Any]] = []
    for perfil_id in lista_perfis:
        for modo in lista_modos:
            resultados.append(
                construir_celula_logo_galeria(
                    perfil_id,
                    modo,  # type: ignore[arg-type]
                    dna_id=dna_id,
                    base_dir=base_dir,
                    force_fixtures=force_fixtures,
                    usar_rembg=usar_rembg,
                    css_compiler=css_compiler,
                )
            )
    return resultados


def ler_estado_bancada_logo(
    base_dir: Path = BASE_DIR,
    dna_id: str = "clean",
) -> dict[str, dict[str, dict[str, Any]]]:
    """Lê o estado em disco da Bancada de Logo (3 perfis × 4 modos)."""
    dna = obter_dna(dna_id)
    estado: dict[str, dict[str, dict[str, Any]]] = {}
    for perfil_id in ORDEM_PERFIS_GALERIA:
        estado[perfil_id] = {}
        for modo in ORDEM_MODOS_LOGO_V3:
            dist_dir = base_dir / "dist" / GALERIA_LOGOS_DIST_SUBDIR / dna.id / perfil_id / modo
            diag_path = dist_dir / "diag.json"
            pronto = (dist_dir / "index.html").is_file() and (dist_dir / "styles.css").is_file()
            if pronto and diag_path.is_file():
                try:
                    info = json.loads(diag_path.read_text(encoding="utf-8"))
                    info["pronto"] = True
                    estado[perfil_id][modo] = info
                    continue
                except (OSError, json.JSONDecodeError):
                    pass
            rotulo = ROTULOS_MODOS_LOGO[modo]
            estado[perfil_id][modo] = {
                "ok": False,
                "pronto": False,
                "perfil": perfil_id,
                "dna": dna.id,
                "modo": modo,
                "modo_efetivo": modo,
                "modo_titulo": rotulo["titulo"],
                "modo_recomendado": None,
                "eh_recomendado": False,
                "cor_borda_hex": None,
                "delta_e_medio": 0.0,
                "url": f"/galeria-teste/logo-preview/{dna.id}/{perfil_id}/{modo}/",
            }
    return estado

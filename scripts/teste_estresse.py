"""Teste de estresse da Microfase 12: gera e audita 3 perfis reais distintos.

Perfis avaliados (custo zero de API, prontos para deploy estático no Cloudflare Pages):
1. `estresse-pobre`    : sem logo, sem fotos horizontais válidas e sem reviews (Wordmark + ocultações).
2. `estresse-completo` : logo colorida, 7 fotos (6 na galeria + 1 Hero), 4 reviews reais e cor extraída.
3. `estresse-dark`     : `hero_dark`, `forcar_wordmark=True` e paleta alternativa `grafite_amarelo`.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from PIL import Image, ImageDraw

from core.builder import BuildResult, construir_site
from core.schemas import SiteCopyAI
from scripts.demo_data import criar_copy_demo

BASE_DIR = Path(__file__).resolve().parent.parent
CSS_MAX_BYTES = 30_720


@dataclass(frozen=True)
class StressAudit:
    """Resultado da auditoria automatizada (Checklist de 60s + integridade estática)."""

    perfil: str
    build: BuildResult
    arquivos_locais_ok: bool
    warnings: list[str]


def _criar_foto(destino: Path, largura: int, altura: int, bg: tuple[int, int, int], accent: tuple[int, int, int]) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (largura, altura), bg)
    draw = ImageDraw.Draw(img)
    draw.rectangle([largura // 10, altura // 8, largura - largura // 10, altura - altura // 8], outline=accent, width=8)
    for i in range(1, 6):
        x = (largura * i) // 6
        draw.line([(x, altura // 8), (x, altura - altura // 8)], fill=(148, 163, 184), width=4)
    img.save(destino, format="JPEG", quality=88)


def _criar_logo_colorida(destino: Path, cor_marca: tuple[int, int, int]) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (400, 140), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.rectangle([28, 22, 130, 118], fill=cor_marca)
    draw.rectangle([148, 42, 370, 68], fill=cor_marca)
    draw.rectangle([148, 82, 310, 102], fill=(30, 41, 59))
    img.save(destino, format="PNG")


def _copy_para_perfil(
    *,
    hero_variant: str,
    services_variant: str,
    paleta_preferida: str,
    empresa: str,
    cidade: str,
    sem_numeros: bool = False,
) -> SiteCopyAI:
    data = criar_copy_demo().model_dump(mode="json")
    data["layout"] = {
        "hero_variant": hero_variant,
        "services_variant": services_variant,
        "paleta_preferida": paleta_preferida,
    }
    data["seo"]["title"] = f"{empresa} | Serralheria em {cidade}"[:60]
    if sem_numeros:
        data["barra_confianca"] = [
            {"valor": "Sob Medida", "rotulo": "Medição Técnica Local", "icone": "ruler"},
            {"valor": "100%", "rotulo": "Fabricação Própria", "icone": "wrench"},
            {"valor": "Garantia", "rotulo": "Estrutura e Solda", "icone": "shield-check"},
        ]
    return SiteCopyAI.model_validate(data)


def _preparar_perfis(entrada_dir: Path) -> list[tuple[str, SiteCopyAI]]:
    base_dados = json.loads(
        (BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8")
    )

    # 1) Cenário Pobre: sem logo, só 1 miniatura inválida (< 320px), sem nota/reviews
    pobre_dir = entrada_dir / "estresse-pobre"
    pobre_dir.mkdir(parents=True, exist_ok=True)
    _criar_foto(pobre_dir / "fotos" / "thumb_invalida.jpg", 200, 300, (30, 41, 59), (194, 65, 12))
    d_pobre = copy.deepcopy(base_dados)
    d_pobre.update(
        {
            "slug": "estresse-pobre",
            "nome_empresa": "Serralheria São Jorge",
            "cidade": "Sumaré",
            "uf": "SP",
            "bairro": "Centro",
            "endereco_completo": "Rua Dom Barreto, 210 - Centro, Sumaré - SP",
            "nota_google": None,
            "total_avaliacoes": None,
            "anos_experiencia": None,
            "avaliacoes_reais": [],
            "logo_arquivo": None,
            "fotos_arquivos": ["fotos/thumb_invalida.jpg"],
            "forcar_wordmark": False,
        }
    )
    (pobre_dir / "dados.json").write_text(json.dumps(d_pobre, ensure_ascii=False, indent=2), encoding="utf-8")
    copy_pobre = _copy_para_perfil(
        hero_variant="hero_central",
        services_variant="services_grid",
        paleta_preferida="aco_laranja",
        empresa="Serralheria São Jorge",
        cidade="Sumaré",
        sem_numeros=True,
    )

    # 2) Cenário Completo: logo colorida + 7 fotos (1 hero + 6 galeria) + 4 reviews reais
    comp_dir = entrada_dir / "estresse-completo"
    comp_dir.mkdir(parents=True, exist_ok=True)
    _criar_logo_colorida(comp_dir / "logo.png", (14, 116, 144))
    fotos_comp = ["fotos/fachada_hero.jpg"]
    _criar_foto(comp_dir / "fotos" / "fachada_hero.jpg", 1440, 900, (15, 23, 42), (14, 165, 233))
    especificacoes_galeria = [
        (1200, 800, (30, 41, 59), (249, 115, 22)),
        (720, 1080, (23, 37, 84), (56, 189, 248)),
        (960, 960, (39, 39, 42), (245, 158, 11)),
        (1280, 853, (17, 24, 39), (34, 197, 94)),
        (800, 1000, (41, 37, 36), (251, 146, 60)),
        (1100, 825, (15, 23, 42), (168, 85, 247)),
    ]
    for idx, (w, h, bg, accent) in enumerate(especificacoes_galeria, start=1):
        rel = f"fotos/obra_{idx:02d}.jpg"
        _criar_foto(comp_dir / rel, w, h, bg, accent)
        fotos_comp.append(rel)

    d_comp = copy.deepcopy(base_dados)
    d_comp["avaliacoes_reais"].append(
        {
            "autor": "Marcos Vinícius",
            "nota": 5,
            "texto": "Instalaram cobertura em policarbonato no quintal e ficou muito firme na chuva forte.",
            "data_relativa": "há 2 semanas",
        }
    )
    d_comp.update(
        {
            "slug": "estresse-completo",
            "nome_empresa": "Aço Forte Coberturas",
            "cidade": "Indaiatuba",
            "uf": "SP",
            "bairro": "Cidade Nova",
            "endereco_completo": "Av. Presidente Vargas, 1520 - Cidade Nova, Indaiatuba - SP",
            "nota_google": 4.8,
            "total_avaliacoes": 62,
            "anos_experiencia": 15,
            "logo_arquivo": "logo.png",
            "fotos_arquivos": fotos_comp,
            "forcar_wordmark": False,
        }
    )
    (comp_dir / "dados.json").write_text(json.dumps(d_comp, ensure_ascii=False, indent=2), encoding="utf-8")
    copy_comp = _copy_para_perfil(
        hero_variant="hero_split",
        services_variant="services_cards_photo",
        paleta_preferida="naval_cobre",
        empresa="Aço Forte Coberturas",
        cidade="Indaiatuba",
    )

    # 3) Cenário Paleta Alternativa: hero_dark + grafite_amarelo + forcar_wordmark=True
    dark_dir = entrada_dir / "estresse-dark"
    dark_dir.mkdir(parents=True, exist_ok=True)
    _criar_logo_colorida(dark_dir / "logo_ruim.png", (200, 50, 50))
    _criar_foto(dark_dir / "fotos" / "portao_hero.jpg", 1360, 860, (24, 24, 27), (245, 158, 11))
    _criar_foto(dark_dir / "fotos" / "cobertura.jpg", 1000, 750, (39, 39, 42), (245, 158, 11))
    d_dark = copy.deepcopy(base_dados)
    d_dark.update(
        {
            "slug": "estresse-dark",
            "nome_empresa": "Metalúrgica Alvorada",
            "cidade": "Valinhos",
            "uf": "SP",
            "bairro": "Vila Santana",
            "endereco_completo": "Rua Itália, 415 - Vila Santana, Valinhos - SP",
            "logo_arquivo": "logo_ruim.png",
            "fotos_arquivos": ["fotos/portao_hero.jpg", "fotos/cobertura.jpg"],
            "forcar_wordmark": True,
        }
    )
    (dark_dir / "dados.json").write_text(json.dumps(d_dark, ensure_ascii=False, indent=2), encoding="utf-8")
    copy_dark = _copy_para_perfil(
        hero_variant="hero_dark",
        services_variant="services_grid",
        paleta_preferida="grafite_amarelo",
        empresa="Metalúrgica Alvorada",
        cidade="Valinhos",
    )

    return [
        ("estresse-pobre", copy_pobre),
        ("estresse-completo", copy_comp),
        ("estresse-dark", copy_dark),
    ]


def _auditar_build(res: BuildResult) -> StressAudit:
    html = res.index_path.read_text(encoding="utf-8")
    warnings: list[str] = []

    if res.ctas_count != 3:
        warnings.append(f"Esperados 3 CTAs, encontrados {res.ctas_count}.")
    if res.css_bytes >= CSS_MAX_BYTES:
        warnings.append(f"CSS excedeu 30 KB ({res.css_bytes} bytes).")
    if res.theme.contraste_botao < 4.5:
        warnings.append(f"Contraste WCAG abaixo de 4.5:1 ({res.theme.contraste_botao}).")
    if "cdn.tailwindcss.com" in html:
        warnings.append("Play CDN encontrado no HTML final.")
    if "{{" in html or "{%" in html:
        warnings.append("Marcação Jinja não renderizada no HTML.")

    referencias = re.findall(r'(?:src|href)="(assets/[^"]+|styles\.css)"', html)
    arquivos_ok = all(
        (res.dist_dir / rel).is_file() and (res.dist_dir / rel).stat().st_size > 0
        for rel in referencias
    )
    if not arquivos_ok:
        warnings.append("Há assets ou CSS referenciados no HTML ausentes ou vazios em dist/.")

    obras_em_disco = sorted(p.name for p in (res.dist_dir / "assets").glob("obra_*.webp"))
    esperadas = [Path(rel).name for rel in res.assets.galeria_rel_paths]
    if obras_em_disco != esperadas:
        warnings.append(f"Divergência na galeria em disco: esperado={esperadas}, disco={obras_em_disco}.")

    return StressAudit(
        perfil=res.slug,
        build=res,
        arquivos_locais_ok=arquivos_ok,
        warnings=warnings,
    )


def executar_teste_estresse(
    *,
    entrada_root: Optional[Path] = None,
    dist_root: Optional[Path] = None,
    cache_dir: Optional[Path] = None,
    usar_rembg: bool = False,
) -> list[StressAudit]:
    """Gera e audita os 3 perfis de estresse sem gastar cota de IA."""
    pasta_entrada = entrada_root or (BASE_DIR / "cache" / "estresse_entrada")
    pasta_dist = dist_root or (BASE_DIR / "dist")
    pasta_cache = cache_dir or (BASE_DIR / "cache" / "estresse_cache")

    if pasta_entrada.exists():
        shutil.rmtree(pasta_entrada)
    perfis = _preparar_perfis(pasta_entrada)

    auditorias: list[StressAudit] = []
    for slug, copy_obj in perfis:
        res = construir_site(
            slug,
            usar_rembg=usar_rembg,
            base_dir=BASE_DIR,
            entrada_dir=pasta_entrada,
            nichos_dir=BASE_DIR / "nichos",
            cache_dir=pasta_cache,
            dist_root=pasta_dist,
            blocos_dir=BASE_DIR / "blocos",
            copy_override=copy_obj,
        )
        auditorias.append(_auditar_build(res))
    return auditorias


def _cli() -> int:
    parser = argparse.ArgumentParser(description="Executa teste de estresse com 3 perfis (M12).")
    parser.add_argument("--rembg", action="store_true", help="Ativa rembg se necessário")
    args = parser.parse_args()

    auditorias = executar_teste_estresse(usar_rembg=args.rembg)
    houve_falha = False

    print("\n=== TESTE DE ESTRESSE (MICROFASE 12 — 3 PERFIS) ===")
    for item in auditorias:
        b = item.build
        status = "OK" if not item.warnings else "FALHA"
        if item.warnings:
            houve_falha = True
        print(
            f"[{status}] {b.slug:18s} | {b.hero_template:15s} | "
            f"wordmark={str(b.assets.usar_wordmark):5s} | galeria={len(b.assets.galeria_rel_paths)} | "
            f"cor={b.theme.brand} ({b.theme.contraste_botao}:1) | "
            f"css={b.css_bytes / 1024:.1f}KB | ctas={b.ctas_count}/3"
        )
        for aviso in item.warnings:
            print(f"       -> AVISO: {aviso}")

    print("\nPara inspecionar os 3 perfis no navegador (390px e 1440px):")
    print("  python -m http.server -d dist/estresse-pobre 8081")
    print("  python -m http.server -d dist/estresse-completo 8082")
    print("  python -m http.server -d dist/estresse-dark 8083")
    print("\nPara publicar grátis no Cloudflare Pages:")
    print("  Cloudflare Dashboard -> Workers & Pages -> Create -> Pages -> Upload assets -> arraste dist/estresse-completo/\n")
    return 1 if houve_falha else 0


if __name__ == "__main__":
    raise SystemExit(_cli())

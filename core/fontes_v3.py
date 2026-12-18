"""Catálogo curado de tipografias (fontes) e equilíbrio de 4 cards na Barra de Confiança (Motor v3).

Mantido em módulo próprio para manter `core/dna.py` e `core/builder_v3.py` abaixo de 500 linhas
e garantir total retrocompatibilidade com clientes legados (`fonte_preset='auto'`).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Optional
import unicodedata

from core.dna import DNAS_V3, preparar_fontes_dna
from core.melhorias_v3 import calcular_ano_fundacao
from core.schemas import ClientFacts, NicheConfig, TrustMetric

FontePresetId = Literal[
    "auto",
    "moderna_clean",
    "industrial_forte",
    "editorial_classica",
    "tecnica_precisa",
    "elegante_luxo",
    "impacto_urbano",
    "contemporanea_studio",
]


@dataclass(frozen=True)
class FontePresetSpec:
    """Par tipográfico curado (display + corpo) com parâmetros óticos seguros."""

    id: FontePresetId
    nome: str
    categoria: str
    resumo: str
    amostra_display: str
    font_display: str
    font_body: str
    font_display_stack: str
    font_body_stack: str
    google_fonts_url: str
    heading_transform: str
    heading_weight: str
    heading_tracking: str
    dna_woff2_ref: Optional[str] = None


FONTES_V3: dict[str, FontePresetSpec] = {
    "moderna_clean": FontePresetSpec(
        id="moderna_clean",
        nome="Moderna Clean",
        categoria="Geométrica atual",
        resumo="Plus Jakarta Sans — limpa, moderna e muito legível no celular.",
        amostra_display="Plus Jakarta Sans",
        font_display="Plus Jakarta Sans",
        font_body="Plus Jakarta Sans",
        font_display_stack='"Plus Jakarta Sans", ui-sans-serif, system-ui, sans-serif',
        font_body_stack='"Plus Jakarta Sans", ui-sans-serif, system-ui, sans-serif',
        google_fonts_url=(
            "https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap"
        ),
        heading_transform="none",
        heading_weight="700",
        heading_tracking="-0.025em",
        dna_woff2_ref="clean",
    ),
    "industrial_forte": FontePresetSpec(
        id="industrial_forte",
        nome="Industrial Robusta",
        categoria="Condensada forte",
        resumo="Barlow Condensed + Barlow — títulos firmes em caixa alta para oficinas.",
        amostra_display="Barlow Condensed",
        font_display="Barlow Condensed",
        font_body="Barlow",
        font_display_stack='"Barlow Condensed", ui-sans-serif, system-ui, sans-serif',
        font_body_stack='"Barlow", ui-sans-serif, system-ui, sans-serif',
        google_fonts_url=(
            "https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700"
            "&family=Barlow:wght@400;500;600&display=swap"
        ),
        heading_transform="uppercase",
        heading_weight="700",
        heading_tracking="0.02em",
        dna_woff2_ref="industrial",
    ),
    "editorial_classica": FontePresetSpec(
        id="editorial_classica",
        nome="Editorial Clássica",
        categoria="Serifa tradicional",
        resumo="Playfair Display + DM Sans — estilo jornal/revista sofisticado.",
        amostra_display="Playfair Display",
        font_display="Playfair Display",
        font_body="DM Sans",
        font_display_stack='"Playfair Display", Georgia, ui-serif, serif',
        font_body_stack='"DM Sans", ui-sans-serif, system-ui, sans-serif',
        google_fonts_url=(
            "https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700"
            "&family=DM+Sans:wght@400;500;600&display=swap"
        ),
        heading_transform="none",
        heading_weight="600",
        heading_tracking="-0.015em",
        dna_woff2_ref="editorial",
    ),
    "tecnica_precisa": FontePresetSpec(
        id="tecnica_precisa",
        nome="Técnica Precisa",
        categoria="Engenharia e catálogo",
        resumo="IBM Plex Sans — traço arquitetônico nítido com números alinhados.",
        amostra_display="IBM Plex Sans",
        font_display="IBM Plex Sans",
        font_body="IBM Plex Sans",
        font_display_stack='"IBM Plex Sans", ui-sans-serif, system-ui, sans-serif',
        font_body_stack='"IBM Plex Sans", ui-sans-serif, system-ui, sans-serif',
        google_fonts_url=(
            "https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&display=swap"
        ),
        heading_transform="none",
        heading_weight="600",
        heading_tracking="-0.02em",
        dna_woff2_ref="grade_tecnica",
    ),
    "elegante_luxo": FontePresetSpec(
        id="elegante_luxo",
        nome="Elegante Alto Padrão",
        categoria="Serifa fina + moderna",
        resumo="Cormorant Garamond + Manrope — requinte para marmorarias e arquitetura.",
        amostra_display="Cormorant Garamond",
        font_display="Cormorant Garamond",
        font_body="Manrope",
        font_display_stack='"Cormorant Garamond", Georgia, ui-serif, serif',
        font_body_stack='"Manrope", ui-sans-serif, system-ui, sans-serif',
        google_fonts_url=(
            "https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@600;700"
            "&family=Manrope:wght@400;500;600&display=swap"
        ),
        heading_transform="none",
        heading_weight="600",
        heading_tracking="-0.01em",
    ),
    "impacto_urbano": FontePresetSpec(
        id="impacto_urbano",
        nome="Impacto Comercial",
        categoria="Alta presença",
        resumo="Oswald + Public Sans — chamadas fortes que chamam atenção de longe.",
        amostra_display="Oswald",
        font_display="Oswald",
        font_body="Public Sans",
        font_display_stack='"Oswald", ui-sans-serif, system-ui, sans-serif',
        font_body_stack='"Public Sans", ui-sans-serif, system-ui, sans-serif',
        google_fonts_url=(
            "https://fonts.googleapis.com/css2?family=Oswald:wght@500;600;700"
            "&family=Public+Sans:wght@400;500;600&display=swap"
        ),
        heading_transform="uppercase",
        heading_weight="600",
        heading_tracking="0.015em",
    ),
    "contemporanea_studio": FontePresetSpec(
        id="contemporanea_studio",
        nome="Contemporânea Studio",
        categoria="Geométrica suave",
        resumo="Outfit + DM Sans — visual leve, atual e muito agradável de ler.",
        amostra_display="Outfit",
        font_display="Outfit",
        font_body="DM Sans",
        font_display_stack='"Outfit", ui-sans-serif, system-ui, sans-serif',
        font_body_stack='"DM Sans", ui-sans-serif, system-ui, sans-serif',
        google_fonts_url=(
            "https://fonts.googleapis.com/css2?family=Outfit:wght@500;600;700"
            "&family=DM+Sans:wght@400;500;600&display=swap"
        ),
        heading_transform="none",
        heading_weight="600",
        heading_tracking="-0.02em",
    ),
}

ORDEM_FONTES_V3: tuple[str, ...] = (
    "auto",
    "moderna_clean",
    "industrial_forte",
    "editorial_classica",
    "tecnica_precisa",
    "elegante_luxo",
    "impacto_urbano",
    "contemporanea_studio",
)

FONTES_VALIDAS_V3: frozenset[str] = frozenset(ORDEM_FONTES_V3)

# URL única leve usada apenas dentro do Estúdio para renderizar a prévia "Aa Bb" de cada fonte.
FONTES_PREVIEW_PAINEL_URL = (
    "https://fonts.googleapis.com/css2?"
    "family=Barlow+Condensed:wght@700&"
    "family=Cormorant+Garamond:wght@600&"
    "family=IBM+Plex+Sans:wght@600&"
    "family=Oswald:wght@600&"
    "family=Outfit:wght@600&"
    "family=Playfair+Display:wght@600&"
    "family=Plus+Jakarta+Sans:wght@700&"
    "display=swap"
)


def listar_fontes_v3_para_painel() -> list[dict[str, str]]:
    """Retorna a lista ordenada de opções de tipografia para Estúdio e Wizard."""
    itens: list[dict[str, str]] = [
        {
            "id": "auto",
            "nome": "Padrão do Estilo (DNA)",
            "categoria": "Automática",
            "resumo": "Segue automaticamente a fonte nativa do estilo visual escolhido.",
            "font_family": "inherit",
            "transform": "none",
        }
    ]
    for chave in ORDEM_FONTES_V3:
        if chave == "auto":
            continue
        spec = FONTES_V3[chave]
        itens.append(
            {
                "id": spec.id,
                "nome": spec.nome,
                "categoria": spec.categoria,
                "resumo": spec.resumo,
                "font_family": spec.font_display_stack,
                "transform": spec.heading_transform,
            }
        )
    return itens


def exportar_mapa_fontes_v3_js() -> dict[str, dict[str, dict[str, str]]]:
    """Exporta stacks tipográficos e Google Fonts URLs para prévia instantânea no Estúdio."""
    presets: dict[str, dict[str, str]] = {}
    for chave, spec in FONTES_V3.items():
        presets[chave] = {
            "display": spec.font_display_stack,
            "body": spec.font_body_stack,
            "google_fonts_url": spec.google_fonts_url,
            "heading_transform": spec.heading_transform,
            "heading_weight": spec.heading_weight,
            "heading_tracking": spec.heading_tracking,
        }
    dnas: dict[str, dict[str, str]] = {}
    for dna_id, dna in DNAS_V3.items():
        dnas[dna_id] = {
            "display": dna.font_display_stack,
            "body": dna.font_body_stack,
            "google_fonts_url": dna.google_fonts_url,
            "heading_transform": dna.heading_transform,
            "heading_weight": dna.heading_weight,
            "heading_tracking": dna.heading_tracking,
        }
    return {"presets": presets, "dnas": dnas}


def aplicar_fonte_preset_v3(
    fonte_preset: Optional[str],
    theme_css_vars: dict[str, str],
    fonts_root: Path,
    dist_assets_dir: Path,
) -> Optional[tuple[str, Optional[str]]]:
    """Sobrescreve os tokens tipográficos quando o operador escolhe uma fonte manual.

    Retorna `(font_face_css, google_fonts_url)` se um preset manual foi aplicado, ou `None`
    quando estiver em `'auto'` (mantendo integralmente as fontes do DNA).
    """
    chave = (fonte_preset or "auto").strip().lower()
    if not chave or chave == "auto" or chave not in FONTES_V3:
        return None

    spec = FONTES_V3[chave]
    theme_css_vars["--font-display"] = spec.font_display_stack
    theme_css_vars["--font-body"] = spec.font_body_stack
    theme_css_vars["--default-font-family"] = spec.font_body_stack
    theme_css_vars["--heading-transform"] = spec.heading_transform
    theme_css_vars["--heading-weight"] = spec.heading_weight
    theme_css_vars["--heading-tracking"] = spec.heading_tracking

    if spec.dna_woff2_ref and spec.dna_woff2_ref in DNAS_V3:
        return preparar_fontes_dna(DNAS_V3[spec.dna_woff2_ref], fonts_root, dist_assets_dir)
    return "", spec.google_fonts_url


def _norm_txt(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto or "")
    sem_acento = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return " ".join(sem_acento.lower().split())


_PLACEHOLDER_CIDADES = {"", "a definir", "cidade", "n/a", "-", "sp", "rj", "mg"}


def _ja_existe_tema(assinaturas: list[str], palavras_chave: tuple[str, ...]) -> bool:
    for sig in assinaturas:
        if any(p in sig for p in palavras_chave):
            return True
    return False


def garantir_quatro_itens_confianca(
    barra_atual: list[Any],
    facts: ClientFacts,
    niche_config: Optional[NicheConfig] = None,
) -> list[TrustMetric]:
    """Garante exatamente 4 cards equilibrados na Barra de Confiança sem inventar números.

    Se a copy salva (ou gerada pela IA) tiver apenas 3 itens, completa a 4ª posição com
    um destaque factual e coerente que ainda não apareça nos cards existentes, evitando
    espaço vazio na grade de 4 colunas no desktop e no celular.
    """
    itens: list[TrustMetric] = []
    for raw in barra_atual[:4]:
        if isinstance(raw, TrustMetric):
            itens.append(raw)
        elif isinstance(raw, dict):
            try:
                itens.append(TrustMetric.model_validate(raw))
            except Exception:
                continue

    if facts.anos_experiencia is not None:
        ano_fund = calcular_ano_fundacao(facts.anos_experiencia)
        rotulo_exp = f"De experiência (desde {ano_fund})" if ano_fund else "Experiência Comprovada"
        item_exp = TrustMetric(
            valor=f"+{facts.anos_experiencia} anos",
            rotulo=rotulo_exp,
            icone="award",
        )
        idx_exp = next(
            (
                idx
                for idx, it in enumerate(itens)
                if any(tok in _norm_txt(f"{it.valor} {it.rotulo}") for tok in ("ano", "experienc", "tradic", "mercado"))
            ),
            None,
        )
        if idx_exp is not None:
            itens[idx_exp] = item_exp
        elif len(itens) >= 4:
            itens[-1] = item_exp

    if len(itens) >= 4:
        return itens[:4]

    assinaturas = [_norm_txt(f"{it.valor} {it.rotulo}") for it in itens]
    candidatos: list[tuple[tuple[str, ...], TrustMetric]] = []

    if facts.anos_experiencia is not None:
        ano_fund = calcular_ano_fundacao(facts.anos_experiencia)
        rotulo_exp = f"De experiência (desde {ano_fund})" if ano_fund else "Experiência Comprovada"
        candidatos.append(
            (
                ("ano", "experienc", "mercado", str(facts.anos_experiencia)),
                TrustMetric(
                    valor=f"+{facts.anos_experiencia} anos",
                    rotulo=rotulo_exp,
                    icone="award",
                ),
            )
        )

    if facts.nota_google is not None:
        rotulo_google = (
            f"Google ({facts.total_avaliacoes} avaliações)"
            if facts.total_avaliacoes
            else "Avaliação no Google"
        )
        candidatos.append(
            (
                ("google", "estrela", "avaliac", f"{facts.nota_google:.1f}"),
                TrustMetric(
                    valor=f"{facts.nota_google:.1f} ★",
                    rotulo=rotulo_google[:28],
                    icone="award",
                ),
            )
        )

    cidade_limpa = (facts.cidade or "").strip()
    if cidade_limpa and _norm_txt(cidade_limpa) not in _PLACEHOLDER_CIDADES and len(cidade_limpa) <= 14:
        candidatos.append(
            (
                (_norm_txt(cidade_limpa), "regiao", "atendimento local"),
                TrustMetric(
                    valor=cidade_limpa,
                    rotulo="Atendimento na Região",
                    icone="truck",
                ),
            )
        )

    candidatos.extend(
        [
            (
                ("garantia", "estrutur", "acabamento"),
                TrustMetric(valor="Garantia", rotulo="Estrutura e Instalação", icone="shield-check"),
            ),
            (
                ("fabricacao", "propria", "oficina", "100%"),
                TrustMetric(valor="100%", rotulo="Fabricação Própria", icone="wrench"),
            ),
            (
                ("orcamento", "whatsapp", "rapido", "agil"),
                TrustMetric(valor="Orçamento", rotulo="Rápido pelo WhatsApp", icone="clock"),
            ),
            (
                ("medida", "sob medida", "projeto"),
                TrustMetric(valor="Sob Medida", rotulo="Projeto Personalizado", icone="ruler"),
            ),
            (
                ("visita", "medicao", "local"),
                TrustMetric(valor="Visita", rotulo="Medição Técnica Local", icone="home"),
            ),
        ]
    )

    for chaves, metrica in candidatos:
        if len(itens) >= 4:
            break
        if _ja_existe_tema(assinaturas, chaves):
            continue
        itens.append(metrica)
        assinaturas.append(_norm_txt(f"{metrica.valor} {metrica.rotulo}"))

    return itens[:4]

"""Contratos Pydantic retrocompatíveis do Motor v3 (DNAs, Blocos e Receita Travada).

Mantido em módulo próprio para manter `core/schemas.py` abaixo de 500 linhas e
preservar 100% de retrocompatibilidade com clientes legados (`motor_visual='v2_preset'`).
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

MotorVisual = Literal["v3_modular"]
DNAId = Literal["industrial", "editorial", "clean", "grade_tecnica"]
LogoModoV3 = Literal["auto", "recortar", "integrar_fundo", "selo", "wordmark"]
LogoTamanhoV3 = Literal["P", "M", "G"]
FontePresetV3 = Literal[
    "auto",
    "moderna_clean",
    "industrial_forte",
    "editorial_classica",
    "tecnica_precisa",
    "elegante_luxo",
    "impacto_urbano",
    "contemporanea_studio",
]
OrdemSecoesV3 = Literal["A", "B", "C"]
TravaKeyV3 = Literal[
    "dna",
    "logo_modo",
    "header",
    "hero",
    "servicos",
    "galeria",
    "avaliacoes",
    "qualificador",
    "rodape",
    "ordem",
]

PRESET_LEGADO_PARA_DNA_V3: dict[str, DNAId] = {
    "industrial_forte": "industrial",
    "marca_forte": "industrial",
    "editorial_claro": "editorial",
    "tecnico_direto": "grade_tecnica",
    "vitrine_primeiro": "clean",
}

_DNAS_VALIDOS: frozenset[str] = frozenset({"industrial", "editorial", "clean", "grade_tecnica"})


def mapear_preset_legado_para_dna(valor: Optional[str]) -> Optional[DNAId]:
    """Converte um identificador de DNA v3 ou preset legado v2 para o DNA v3 equivalente."""
    if not valor:
        return None
    limpo = valor.strip().lower()
    if limpo.startswith("v3:"):
        limpo = limpo[3:].strip()
    if limpo in _DNAS_VALIDOS:
        return limpo  # type: ignore[return-value]
    return PRESET_LEGADO_PARA_DNA_V3.get(limpo)


ORDENS_V3: dict[str, tuple[str, ...]] = {
    "A": (
        "hero",
        "trust_bar",
        "services",
        "process",
        "gallery",
        "qualifier",
        "reviews",
        "faq",
        "location_footer",
    ),
    "B": (
        "hero",
        "trust_bar",
        "reviews",
        "gallery",
        "services",
        "process",
        "qualifier",
        "faq",
        "location_footer",
    ),
    "C": (
        "hero",
        "qualifier",
        "services",
        "trust_bar",
        "gallery",
        "process",
        "reviews",
        "faq",
        "location_footer",
    ),
}


class AjustesV3(BaseModel):
    """Micro-variações de layout aplicadas por cima dos blocos sem quebrar contraste."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    imagem_lado: Literal["esquerda", "direita"] = "direita"
    alinhamento_titulo: Literal["esquerda", "centro"] = "esquerda"
    densidade: Literal["compacta", "normal"] = "normal"


class SecoesVisiveisV3(BaseModel):
    """Chaves seguras de ligar/desligar seções opcionais no Estúdio Pós-Venda."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    galeria: bool = True
    qualificador_orcamento: bool = True
    mapa: bool = True
    avaliacoes: bool = True


class BlocosV3(BaseModel):
    """Mapa nomeado de variantes estruturais escolhidas para o cliente no Motor v3."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    header: str = Field(default="header_v3", max_length=40)
    hero: str = Field(default="hero_v3", max_length=40)
    servicos: str = Field(default="services_v3", max_length=40)
    galeria: str = Field(default="gallery_v3", max_length=40)
    avaliacoes: str = Field(default="reviews_v3", max_length=40)
    qualificador: str = Field(default="qualifier_v3", max_length=40)
    rodape: str = Field(default="footer_v3", max_length=40)


class DesignV3Config(BaseModel):
    """Receita determinística do Motor v3 salva no JSON do cliente.

    Ao escolher um modelo no Cardápio de 30, esta receita fica gravada e
    edições comerciais (logo, cor, WhatsApp, textos) nunca alteram o layout.
    """

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    dna: DNAId = "clean"
    seed: int = Field(default=101, ge=0, le=999_999_999)
    logo_modo: LogoModoV3 = "auto"
    tamanho_logo: LogoTamanhoV3 = "M"
    fonte_preset: FontePresetV3 = "auto"
    cor_header_override: Optional[str] = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    secoes_visiveis: SecoesVisiveisV3 = Field(default_factory=SecoesVisiveisV3)
    blocos: BlocosV3 = Field(default_factory=BlocosV3)
    ordem: OrdemSecoesV3 = "A"
    ajustes: AjustesV3 = Field(default_factory=AjustesV3)
    travas: list[TravaKeyV3] = Field(default_factory=list, max_length=10)

    @field_validator("fonte_preset", mode="before")
    @classmethod
    def _normalizar_fonte_preset(cls, value: Optional[str]) -> str:
        if value is None:
            return "auto"
        if isinstance(value, str):
            limpo = value.strip().lower()
            return limpo or "auto"
        return value

    @field_validator("cor_header_override", mode="before")
    @classmethod
    def _normalizar_cor_header(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        if isinstance(value, str):
            limpo = value.strip()
            return limpo.upper() if limpo else None
        return value


class DirecaoArteV3AI(BaseModel):
    """Sugestão opcional de direção de arte retornada pelo Gemini na chamada única de copy."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    dna: Optional[DNAId] = None
    header: Optional[str] = Field(default=None, max_length=40)
    hero: Optional[str] = Field(default=None, max_length=40)
    servicos: Optional[str] = Field(default=None, max_length=40)
    galeria: Optional[str] = Field(default=None, max_length=40)
    avaliacoes: Optional[str] = Field(default=None, max_length=40)
    qualificador: Optional[str] = Field(default=None, max_length=40)
    rodape: Optional[str] = Field(default=None, max_length=40)
    ordem: Optional[OrdemSecoesV3] = None
    justificativa: Optional[str] = Field(default=None, max_length=180)

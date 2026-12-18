"""Contrato de dados Pydantic da Fábrica de Sites Comerciais (JSON-First).

Separa estritamente:
- ClientFacts: dados fatuais determinísticos do cliente (nunca gerados pela IA).
- NicheConfig: configuração plug-and-play de cada nicho em nichos/<nicho>/config.json.
- SiteCopyAI: saída estruturada do Gemini (com limites rígidos de caracteres).
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from core.melhorias_v3 import normalizar_cep, normalizar_cnpj
from core.schemas_v3 import DesignV3Config, DirecaoArteV3AI, MotorVisual

HEX_COLOR_REGEX = re.compile(r"^#[0-9A-Fa-f]{6}$")

IconName = Literal[
    "shield-check",
    "wrench",
    "hammer",
    "ruler",
    "clock",
    "award",
    "truck",
    "home",
    "building-2",
    "sun",
    "lock",
    "sparkles",
]


class GoogleReview(BaseModel):
    """Avaliação real do Google (somente 4 ou 5 estrelas)."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    autor: str = Field(min_length=2, max_length=60)
    nota: int = Field(ge=4, le=5)
    texto: str = Field(min_length=10, max_length=240)
    data_relativa: Optional[str] = Field(default=None, max_length=30)


class ClientFacts(BaseModel):
    """Fatos determinísticos de entrada (entrada/<slug>/dados.json)."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    slug: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=64)
    nicho: str = Field(default="serralheria", pattern=r"^[a-z0-9_-]+$", max_length=40)
    nome_empresa: str = Field(min_length=2, max_length=60)
    whatsapp_e164: str = Field(pattern=r"^55\d{10,11}$")
    telefone_exibicao: str = Field(min_length=8, max_length=20)
    cidade: str = Field(min_length=2, max_length=50)
    uf: str = Field(min_length=2, max_length=2, pattern=r"^[A-Za-z]{2}$")
    bairro: str = Field(min_length=2, max_length=50)
    endereco_completo: str = Field(min_length=8, max_length=140)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    horario_funcionamento: str = Field(min_length=5, max_length=80)
    nota_google: Optional[float] = Field(default=None, ge=1.0, le=5.0)
    total_avaliacoes: Optional[int] = Field(default=None, ge=0)
    anos_experiencia: Optional[int] = Field(default=None, ge=1, le=80)
    servicos_brutos: list[str] = Field(min_length=1, max_length=12)
    observacoes_dono: Optional[str] = Field(default=None, max_length=400)
    avaliacoes_reais: list[GoogleReview] = Field(default_factory=list, max_length=6)
    logo_arquivo: Optional[str] = Field(default=None, max_length=120)
    fotos_arquivos: list[str] = Field(default_factory=list, max_length=60)
    cnpj: Optional[str] = Field(default=None, max_length=24)
    cep: Optional[str] = Field(default=None, max_length=16)
    map_query_override: Optional[str] = Field(default=None, max_length=180)
    cidades_atendidas: list[str] = Field(default_factory=list, max_length=8)
    forcar_wordmark: bool = False
    manter_fundo_logo: bool = False
    modo_demonstracao: bool = False
    cor_primaria: Optional[str] = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    cor_secundaria: Optional[str] = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    preset: Optional[str] = Field(default=None, max_length=40)
    motor_visual: MotorVisual = "v3_modular"
    design_v3: Optional[DesignV3Config] = None
    link_maps: Optional[str] = Field(default=None, max_length=320)
    instagram_url: Optional[str] = Field(default=None, max_length=240)
    facebook_url: Optional[str] = Field(default=None, max_length=240)
    email_contato: Optional[str] = Field(default=None, max_length=120)
    lead_source_id: Optional[str] = Field(default=None, max_length=120)

    @field_validator("instagram_url", mode="before")
    @classmethod
    def _normalizar_instagram(cls, value: Optional[str]) -> Optional[str]:
        from core.seo_producao import normalizar_url_instagram

        return normalizar_url_instagram(value)

    @field_validator("facebook_url", mode="before")
    @classmethod
    def _normalizar_facebook(cls, value: Optional[str]) -> Optional[str]:
        from core.seo_producao import normalizar_url_facebook

        return normalizar_url_facebook(value)

    @field_validator("email_contato", mode="before")
    @classmethod
    def _normalizar_email(cls, value: Optional[str]) -> Optional[str]:
        from core.seo_producao import normalizar_email_contato

        return normalizar_email_contato(value)

    @field_validator("motor_visual", mode="before")
    @classmethod
    def _normalizar_motor_visual(cls, value: Optional[str]) -> str:
        if value is None:
            return "v3_modular"
        if isinstance(value, str):
            limpo = value.strip().lower()
            if not limpo or limpo in ("v2_preset", "v3_modular"):
                return "v3_modular"
        return value

    @field_validator("preset", mode="before")
    @classmethod
    def _normalizar_preset(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        if isinstance(value, str):
            limpo = value.strip().lower()
            return limpo or None
        return value

    @field_validator("cor_primaria", "cor_secundaria", mode="before")
    @classmethod
    def _normalizar_cor_hex(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        if isinstance(value, str):
            limpo = value.strip()
            if not limpo:
                return None
            return limpo.upper()
        return value

    @field_validator("uf")
    @classmethod
    def _normalizar_uf(cls, value: str) -> str:
        return value.upper()

    @field_validator("servicos_brutos")
    @classmethod
    def _validar_servicos_nao_vazios(cls, items: list[str]) -> list[str]:
        limpos = [item.strip() for item in items if item and item.strip()]
        if not limpos:
            raise ValueError("servicos_brutos deve conter ao menos 1 serviço não vazio.")
        return limpos

    @field_validator("cnpj", mode="before")
    @classmethod
    def _normalizar_cnpj_campo(cls, valor: Optional[str]) -> Optional[str]:
        return normalizar_cnpj(valor)

    @field_validator("cep", mode="before")
    @classmethod
    def _normalizar_cep_campo(cls, valor: Optional[str]) -> Optional[str]:
        return normalizar_cep(valor)

    @field_validator("fotos_arquivos", mode="before")
    @classmethod
    def _higienizar_fotos_arquivos(cls, valor: object) -> list[str]:
        if not isinstance(valor, list):
            return []
        return [str(item).strip() for item in valor if str(item).strip()][:60]


def _agora_iso_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ClientMeta(BaseModel):
    """Metadados operacionais por cliente armazenados em inputs/<slug>/meta.json."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    slug: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=64)
    nicho: str = Field(default="serralheria", pattern=r"^[a-z0-9_-]+$", max_length=40)
    status: Literal["rascunho", "gerado", "publicado"] = "rascunho"
    preset: Optional[str] = Field(default=None, max_length=40)
    criado_em: str = Field(default_factory=_agora_iso_utc)
    atualizado_em: str = Field(default_factory=_agora_iso_utc)
    ultimo_build_em: Optional[str] = None
    ultimo_build_css_bytes: Optional[int] = Field(default=None, ge=0)
    deploy_url: Optional[str] = None
    status_venda: Literal[
        "a_prospectar",
        "enviado",
        "respondeu_bem",
        "negociando",
        "vendido",
        "sem_resposta",
    ] = "a_prospectar"
    valor_venda: Optional[float] = Field(default=None, ge=0.0)
    notas_comerciais: Optional[str] = Field(default=None, max_length=600)
    lead_source_id: Optional[str] = Field(default=None, max_length=120)
    cloudflare_project_name: Optional[str] = Field(default=None, max_length=64)
    custom_domain: Optional[str] = Field(default=None, max_length=120)
    enviado_em: Optional[str] = None


class NichePalette(BaseModel):
    """Paleta de cores pré-aprovada seguindo a regra 60-30-10."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    nome: str = Field(min_length=3, max_length=40)
    brand: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    brand_ink: Literal["#FFFFFF", "#111827"]
    accent: Optional[str] = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    accent_ink: Optional[Literal["#FFFFFF", "#111827"]] = None
    surface: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    surface_alt: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    ink: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    muted: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    border: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")


class NicheFonts(BaseModel):
    """Par tipográfico (Google Fonts) definido para o nicho."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    display: str = Field(min_length=2, max_length=60)
    body: str = Field(min_length=2, max_length=60)
    google_fonts_url: str = Field(pattern=r"^https://fonts\.googleapis\.com/.+$")


class NicheQualifierDefaults(BaseModel):
    """Opções padrão de fallback do qualificador para o nicho."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    etapa1_opcoes: list[str] = Field(min_length=4, max_length=6)
    etapa1_opcao_indeciso: str = Field(min_length=10, max_length=40)
    etapa2_opcoes: list[str] = Field(min_length=3, max_length=4)
    etapa2_opcao_indeciso: str = Field(min_length=10, max_length=40)


class NicheLabels(BaseModel):
    """Rótulos de navegação e seção dirigidos pelo nicho (retrocompatível)."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    nav_servicos: str = Field(default="Serviços", min_length=2, max_length=24)
    nav_galeria: str = Field(default="Obras", min_length=2, max_length=24)
    nav_orcamento: str = Field(default="Orçamento", min_length=2, max_length=24)
    nav_faq: str = Field(default="Dúvidas", min_length=2, max_length=24)

    servicos_eyebrow: str = Field(default="Especialidades da oficina", min_length=4, max_length=48)
    servicos_subtitulo_grid: str = Field(
        default="Fabricação própria e instalação técnica para residências, comércios e galpões em {cidade} - {uf}.",
        min_length=10,
        max_length=140,
    )
    servicos_subtitulo_editorial: str = Field(
        default="Projetos sob medida para casas, condomínios e empresas em {cidade} - {uf}, com acabamento reforçado.",
        min_length=10,
        max_length=140,
    )
    servicos_card_sem_foto_titulo: str = Field(
        default="Atendimento direto com a oficina", min_length=5, max_length=60
    )
    servicos_card_sem_foto_desc: str = Field(
        default="Medição técnica no local e especificação correta do material antes de fechar o pedido.",
        min_length=10,
        max_length=150,
    )

    process_eyebrow: str = Field(default="Processo de atendimento", min_length=4, max_length=48)
    process_titulo: str = Field(
        default="Do pedido organizado à instalação na obra", min_length=8, max_length=80
    )

    galeria_eyebrow: str = Field(default="Obras realizadas", min_length=3, max_length=48)
    galeria_titulo: str = Field(
        default="Serviços entregues em {cidade} e região", min_length=6, max_length=80
    )
    galeria_unidade: str = Field(default="da oficina", min_length=3, max_length=40)
    galeria_alt_prefixo: str = Field(default="Obra executada por", min_length=4, max_length=48)

    reviews_eyebrow: str = Field(default="Avaliações verificadas", min_length=4, max_length=48)
    reviews_titulo: str = Field(
        default="O que clientes de {cidade} dizem sobre o serviço", min_length=10, max_length=90
    )

    faq_eyebrow: str = Field(default="Dúvidas frequentes", min_length=4, max_length=48)
    faq_titulo: str = Field(default="Antes de pedir seu orçamento", min_length=6, max_length=70)
    faq_subtitulo: str = Field(
        default="Respostas diretas sobre prazos, medição no local, garantia e funcionamento do atendimento em {cidade}.",
        min_length=10,
        max_length=150,
    )

    cta_whatsapp_padrao: str = Field(
        default="Olá, {empresa}! Vim pelo site e gostaria de solicitar um orçamento.",
        min_length=10,
        max_length=140,
    )
    cta_whatsapp_footer: str = Field(
        default="Olá, {empresa}! Vim pelo site e gostaria de falar com a oficina.",
        min_length=10,
        max_length=140,
    )


class NicheConfig(BaseModel):
    """Configuração plug-and-play em nichos/<nicho>/config.json."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    nicho: str = Field(pattern=r"^[a-z0-9_-]+$", max_length=40)
    nome_exibicao: str = Field(min_length=3, max_length=60)
    schema_org_type: str = Field(default="HomeAndConstructionBusiness", max_length=60)
    icone_wordmark: IconName = "wrench"
    paleta_padrao: str = Field(min_length=2, max_length=32)
    paletas: dict[str, NichePalette] = Field(min_length=1)
    fontes: NicheFonts
    radius: str = Field(default="0.5rem", max_length=16)
    preset_padrao: str = Field(default="editorial_claro", min_length=2, max_length=40)
    blocos_ativos: list[str] = Field(min_length=5, max_length=15)
    qualificador_padrao: NicheQualifierDefaults
    labels: NicheLabels = Field(default_factory=NicheLabels)

    @model_validator(mode="after")
    def _validar_paleta_padrao_existe(self) -> NicheConfig:
        if self.paleta_padrao not in self.paletas:
            raise ValueError(
                f"paleta_padrao '{self.paleta_padrao}' não encontrada em paletas."
            )
        return self


class LayoutChoice(BaseModel):
    """Escolhas estruturais da IA dentro dos blocos pré-aprovados."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    hero_variant: Literal["hero_split", "hero_dark", "hero_central"] = Field(
        description="Variação visual do Hero conforme disponibilidade de foto forte."
    )
    services_variant: Literal["services_grid", "services_cards_photo"] = Field(
        description="Layout da grade de serviços."
    )
    paleta_preferida: str = Field(
        min_length=2,
        max_length=32,
        description="Chave de paleta existente em nichos/<nicho>/config.json.",
    )


class HeroCopy(BaseModel):
    """Textos da primeira dobra (Hero) + CTA #1."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    eyebrow: str = Field(
        min_length=10,
        max_length=90,
        description="Linha curta acima do título com nicho + cidade e autoridade.",
    )
    headline: str = Field(
        min_length=20,
        max_length=48,
        description="Título principal forte. Máximo 48 caracteres (2 linhas no celular).",
    )
    subheadline: str = Field(
        min_length=55,
        max_length=220,
        description="Promessa objetiva com benefício real e atendimento organizado.",
    )
    cta_label: str = Field(
        min_length=12,
        max_length=26,
        description="CTA #1 (rola para #orcamento). Ex: 'Simular Orçamento Grátis'.",
    )


class TrustMetric(BaseModel):
    """Item objetivo da barra de credibilidade."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    valor: str = Field(min_length=2, max_length=14)
    rotulo: str = Field(min_length=5, max_length=40)
    icone: IconName


class ServiceItem(BaseModel):
    """Serviço exibido na grade de serviços."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    titulo: str = Field(min_length=6, max_length=34)
    descricao: str = Field(min_length=40, max_length=115)
    destaque_tecnico: str = Field(min_length=8, max_length=32)
    icone: IconName


class ProcessStep(BaseModel):
    """Passo do fluxo de atendimento (Como Trabalhamos)."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    titulo: str = Field(min_length=6, max_length=28)
    descricao: str = Field(min_length=30, max_length=95)


class QualifierConfig(BaseModel):
    """Configuração das 3 etapas do Qualificador de Orçamento + CTA #2."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    titulo: str = Field(min_length=15, max_length=44)
    subtitulo: str = Field(min_length=35, max_length=105)
    etapa1_pergunta: str = Field(min_length=8, max_length=42)
    etapa1_opcoes: list[str] = Field(min_length=4, max_length=6)
    etapa1_opcao_indeciso: str = Field(min_length=10, max_length=40)
    etapa2_pergunta: str = Field(min_length=8, max_length=42)
    etapa2_opcoes: list[str] = Field(min_length=3, max_length=4)
    etapa2_opcao_indeciso: str = Field(min_length=10, max_length=40)
    etapa3_pergunta: str = Field(min_length=8, max_length=42)
    cta_label: str = Field(min_length=12, max_length=28)

    @field_validator("etapa1_opcoes", "etapa2_opcoes")
    @classmethod
    def _validar_tamanho_opcoes(cls, opcoes: list[str]) -> list[str]:
        for opcao in opcoes:
            if not (3 <= len(opcao) <= 28):
                raise ValueError(
                    f"Opção '{opcao}' deve ter entre 3 e 28 caracteres."
                )
        return opcoes


class FaqItem(BaseModel):
    """Pergunta e resposta objetiva do FAQ."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    pergunta: str = Field(min_length=15, max_length=75)
    resposta: str = Field(min_length=45, max_length=220)


class FinalCtaCopy(BaseModel):
    """Chamada final antes do rodapé + CTA #3."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    headline: str = Field(min_length=16, max_length=46)
    subtext: str = Field(min_length=40, max_length=110)
    cta_label: str = Field(min_length=12, max_length=26)


class SeoMeta(BaseModel):
    """Metadados SEO locais (title + description)."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    title: str = Field(min_length=25, max_length=60)
    description: str = Field(min_length=80, max_length=155)


class SiteCopyAI(BaseModel):
    """Saída estruturada completa gerada pelo Gemini (cache/<slug>_copy.json)."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    layout: LayoutChoice
    seo: SeoMeta
    hero: HeroCopy
    barra_confianca: list[TrustMetric] = Field(min_length=3, max_length=4)
    servicos_titulo: str = Field(min_length=12, max_length=42)
    servicos: list[ServiceItem] = Field(min_length=3, max_length=6)
    como_trabalhamos: list[ProcessStep] = Field(min_length=3, max_length=4)
    qualificador: QualifierConfig
    faq: list[FaqItem] = Field(min_length=4, max_length=6)
    cta_final: FinalCtaCopy
    direcao_arte_v3: Optional[DirecaoArteV3AI] = None

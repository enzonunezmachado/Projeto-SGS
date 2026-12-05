"""Extrator de Intake via Gemini + normalização determinística (V2 — MT 2.1).

Converte texto bruto (ficha do Google Maps, anotações ou mensagens de WhatsApp)
em `IntakeResult` compatível com `ClientFacts` e `core/workspace.py`, com trava
rígida anti-alucinação: nenhum dado ausente pode ser inventado.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from core.ai_writer import (
    _classificar_erro_api,
    _extrair_payload_resposta,
    resolver_cadeia_modelos,
)
from core.copy_sanitizer import truncar_por_palavra
from core.schemas import ClientFacts, ClientMeta, GoogleReview, HEX_COLOR_REGEX
from core.workspace import BASE_DIR, WorkspaceError, salvar_cliente, validar_slug

_UF_POR_ESTADO: dict[str, str] = {
    "acre": "AC", "alagoas": "AL", "amapa": "AP", "amazonas": "AM", "bahia": "BA",
    "ceara": "CE", "distrito federal": "DF", "espirito santo": "ES", "goias": "GO",
    "maranhao": "MA", "mato grosso": "MT", "mato grosso do sul": "MS", "minas gerais": "MG",
    "para": "PA", "paraiba": "PB", "parana": "PR", "pernambuco": "PE", "piaui": "PI",
    "rio de janeiro": "RJ", "rio grande do norte": "RN", "rio grande do sul": "RS",
    "rondonia": "RO", "roraima": "RR", "santa catarina": "SC", "sao paulo": "SP",
    "sergipe": "SE", "tocantins": "TO",
}

_VALORES_LIXO = {
    "", "-", "--", "---", "...", "n/a", "na", "none", "null", "nil", "desconhecido",
    "indisponivel", "nao informado", "nao informada", "sem informacao", "nao consta",
    "nao especificado", "nao especificada", "nao mencionado", "nao mencionada", "sem dados",
}

_CAMPOS_ESSENCIAIS = (
    "nome_empresa", "whatsapp_e164", "telefone_exibicao", "cidade", "uf",
    "bairro", "endereco_completo", "horario_funcionamento", "servicos_brutos",
)

_PHONE_CANDIDATE_RE = re.compile(r"(?:\+?55\s*)?(?:\(?\d{2}\)?\s*)?(?:9?\d{4}[-.\s]?\d{4})")

_SYSTEM_INSTRUCTION = (
    "Você é um extrator rigoroso de dados factuais para comércios locais brasileiros.\n"
    "REGRAS INVIOLÁVEIS:\n"
    "1. Extraia EXCLUSIVAMENTE fatos explícitos no texto fornecido.\n"
    "2. PROIBIDO inventar, estimar ou completar informações ausentes: se um campo não aparecer "
    "claramente no texto, retorne null (ou [] para listas). NUNCA escreva 'N/A', 'Não informado' ou ''.\n"
    "3. Nunca invente anos_experiencia, nota_google, total_avaliacoes, avaliacoes_reais, "
    "horarios ou endereço completo.\n"
    "4. Em campos_faltantes, liste os campos essenciais ausentes (nome_empresa, whatsapp_e164, "
    "telefone_exibicao, cidade, uf, bairro, endereco_completo, horario_funcionamento, servicos_brutos).\n"
    "5. Em observacoes, registre alertas curtos se houver ambiguidade real (ex.: dois telefones distintos)."
)


class IntakeParserError(RuntimeError):
    """Erro operacional ou de validação na extração de dados brutos."""


class IntakeReviewItem(BaseModel):
    """Avaliação bruta extraída do texto antes da validação estrita em GoogleReview."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    autor: Optional[str] = None
    nota: Optional[int] = None
    texto: Optional[str] = None
    data_relativa: Optional[str] = None


class IntakeDados(BaseModel):
    """Subconjunto factual compatível com ClientFacts, com campos opcionais para rascunho."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    nome_empresa: Optional[str] = None
    nicho: Optional[str] = None
    whatsapp_e164: Optional[str] = None
    telefone_exibicao: Optional[str] = None
    cidade: Optional[str] = None
    uf: Optional[str] = None
    bairro: Optional[str] = None
    endereco_completo: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    horario_funcionamento: Optional[str] = None
    nota_google: Optional[float] = None
    total_avaliacoes: Optional[int] = None
    anos_experiencia: Optional[int] = None
    servicos_brutos: list[str] = Field(default_factory=list)
    observacoes_dono: Optional[str] = None
    avaliacoes_reais: list[IntakeReviewItem] = Field(default_factory=list)
    cor_primaria: Optional[str] = None
    cor_secundaria: Optional[str] = None
    preset: Optional[str] = None

    def to_client_facts_dict(self, slug: str, nicho_padrao: str = "serralheria") -> dict[str, Any]:
        """Converte o rascunho extraído para o payload esperado por `ClientFacts`."""
        payload = self.model_dump(mode="json", exclude={"avaliacoes_reais"})
        payload.update(
            {
                "slug": slug,
                "nicho": self.nicho or nicho_padrao,
                "servicos_brutos": list(self.servicos_brutos),
                "avaliacoes_reais": [
                    rev.model_dump(mode="json")
                    for rev in _validar_avaliacoes_reais(self.avaliacoes_reais)
                ],
                "logo_arquivo": None,
                "fotos_arquivos": [],
                "forcar_wordmark": False,
            }
        )
        return payload


class IntakeResult(BaseModel):
    """Resultado estruturado da extração de intake com alertas e lacunas."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    dados: IntakeDados
    campos_faltantes: list[str] = Field(default_factory=list)
    observacoes: list[str] = Field(default_factory=list)


@dataclass(frozen=True)
class DraftCreationResult:
    """Resumo da criação e persistência de um cliente rascunho no workspace."""

    slug: str
    facts: ClientFacts
    meta: ClientMeta
    intake: IntakeResult
    dados_path: Path
    meta_path: Path


def _remover_acentos(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def _limpar_texto_ou_none(valor: Any, *, max_len: Optional[int] = None) -> Optional[str]:
    if valor is None or isinstance(valor, bool):
        return None
    limpo = " ".join((valor if isinstance(valor, str) else str(valor)).split()).strip()
    if _remover_acentos(limpo).casefold() in _VALORES_LIXO:
        return None
    if max_len is not None and len(limpo) > max_len:
        limpo = truncar_por_palavra(limpo, max_len)
    return limpo or None


def gerar_slug_seguro(nome_empresa: Optional[str], fallback: str = "cliente") -> str:
    """Gera slug kebab-case seguro e válido para `ClientFacts` e `core/workspace.py`."""
    base = _remover_acentos(nome_empresa or fallback).lower()
    slug = re.sub(r"[^a-z0-9]+", "-", base).strip("-")[:64].strip("-")
    if not slug:
        slug = re.sub(r"[^a-z0-9]+", "-", _remover_acentos(fallback).lower()).strip("-") or "cliente"
    return validar_slug(slug)


def normalizar_telefone_br(raw: Any) -> tuple[Optional[str], Optional[str]]:
    """Normaliza telefone BR em `(whatsapp_e164, telefone_exibicao)` sem inventar DDD."""
    limpo = _limpar_texto_ou_none(raw)
    if not limpo:
        return None, None
    digitos = re.sub(r"\D+", "", limpo)
    if digitos.startswith("00"):
        digitos = digitos[2:]
    if len(digitos) in (11, 12) and digitos.startswith("0") and not digitos.startswith(("0800", "0300", "0500", "0900")):
        digitos = digitos[1:]
    if len(digitos) in (10, 11) and not digitos.startswith("0"):
        digitos = f"55{digitos}"
    if not re.match(r"^55[1-9]\d{9,10}$", digitos):
        return None, None

    local = digitos[2:]
    ddd, numero = local[:2], local[2:]
    exib = f"({ddd}) {numero[:5]}-{numero[5:]}" if len(numero) == 9 else f"({ddd}) {numero[:4]}-{numero[4:]}"
    return digitos, exib


def _normalizar_uf(raw: Any) -> Optional[str]:
    limpo = _limpar_texto_ou_none(raw)
    if not limpo:
        return None
    if re.match(r"^[A-Za-z]{2}$", limpo):
        return limpo.upper()
    return _UF_POR_ESTADO.get(_remover_acentos(limpo).casefold())


def _normalizar_hex(raw: Any) -> Optional[str]:
    limpo = _limpar_texto_ou_none(raw)
    if not limpo:
        return None
    candidato = limpo if limpo.startswith("#") else f"#{limpo}"
    return candidato.upper() if HEX_COLOR_REGEX.match(candidato) else None


def _normalizar_numero(
    raw: Any,
    min_val: float,
    max_val: Optional[float] = None,
    *,
    inteiro: bool = False,
) -> Optional[int | float]:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, str):
        limpo = _limpar_texto_ou_none(raw)
        if not limpo:
            return None
        try:
            num: int | float = (
                int(limpo)
                if inteiro and re.fullmatch(r"-?\d+", limpo)
                else float(limpo.replace(",", "."))
            )
        except ValueError:
            return None
    elif isinstance(raw, (int, float)):
        num = raw
    else:
        return None
    if not math.isfinite(num):
        return None
    if inteiro and isinstance(num, float) and not num.is_integer():
        return None
    if num < min_val or (max_val is not None and num > max_val):
        return None
    return int(num) if inteiro else float(num)


def _limpar_lista_strings(itens: Any, *, max_items: int, max_len: Optional[int] = None) -> list[str]:
    if not isinstance(itens, list):
        return []
    saida: list[str] = []
    vistos: set[str] = set()
    for raw in itens:
        limpo = _limpar_texto_ou_none(raw, max_len=max_len)
        if not limpo:
            continue
        chave = _remover_acentos(limpo).casefold()
        if chave in vistos:
            continue
        vistos.add(chave)
        saida.append(limpo)
        if len(saida) >= max_items:
            break
    return saida


def _validar_avaliacoes_reais(itens: list[Any]) -> list[GoogleReview]:
    validas: list[GoogleReview] = []
    for item in itens:
        raw = item.model_dump() if isinstance(item, BaseModel) else item
        if not isinstance(raw, dict):
            continue
        autor = _limpar_texto_ou_none(raw.get("autor"), max_len=60)
        texto = _limpar_texto_ou_none(raw.get("texto"), max_len=240)
        nota = _normalizar_numero(raw.get("nota"), 4, 5, inteiro=True)
        data_rel = _limpar_texto_ou_none(raw.get("data_relativa"), max_len=30)
        if not autor or not texto or nota is None:
            continue
        try:
            validas.append(GoogleReview(autor=autor, nota=int(nota), texto=texto, data_relativa=data_rel))
        except ValidationError:
            continue
        if len(validas) >= 6:
            break
    return validas


def _sanitizar_intake_payload(payload: dict[str, Any], nicho_padrao: str, texto_bruto: str) -> IntakeResult:
    raw_dados = payload.get("dados") if isinstance(payload.get("dados"), dict) else {}

    wpp_1, exib_1 = normalizar_telefone_br(raw_dados.get("whatsapp_e164"))
    wpp_2, exib_2 = normalizar_telefone_br(raw_dados.get("telefone_exibicao"))
    whatsapp_final = wpp_1 or wpp_2
    exib_final = _limpar_texto_ou_none(raw_dados.get("telefone_exibicao"), max_len=20)
    if exib_final and normalizar_telefone_br(exib_final)[0] is None:
        exib_final = None
    if exib_final is None:
        exib_final = exib_1 or exib_2

    nicho_raw = _limpar_texto_ou_none(raw_dados.get("nicho"), max_len=40)
    nicho_final = nicho_raw.lower() if nicho_raw and re.match(r"^[a-z0-9_-]+$", nicho_raw.lower()) else nicho_padrao

    raw_reviews = raw_dados.get("avaliacoes_reais")
    reviews_validas = _validar_avaliacoes_reais(raw_reviews if isinstance(raw_reviews, list) else [])

    dados_limpos = IntakeDados(
        nome_empresa=_limpar_texto_ou_none(raw_dados.get("nome_empresa"), max_len=60),
        nicho=nicho_final,
        whatsapp_e164=whatsapp_final,
        telefone_exibicao=exib_final,
        cidade=_limpar_texto_ou_none(raw_dados.get("cidade"), max_len=50),
        uf=_normalizar_uf(raw_dados.get("uf")),
        bairro=_limpar_texto_ou_none(raw_dados.get("bairro"), max_len=50),
        endereco_completo=_limpar_texto_ou_none(raw_dados.get("endereco_completo"), max_len=140),
        latitude=_normalizar_numero(raw_dados.get("latitude"), -90.0, 90.0),
        longitude=_normalizar_numero(raw_dados.get("longitude"), -180.0, 180.0),
        horario_funcionamento=_limpar_texto_ou_none(raw_dados.get("horario_funcionamento"), max_len=80),
        nota_google=_normalizar_numero(raw_dados.get("nota_google"), 1.0, 5.0),
        total_avaliacoes=_normalizar_numero(raw_dados.get("total_avaliacoes"), 0, inteiro=True),
        anos_experiencia=_normalizar_numero(raw_dados.get("anos_experiencia"), 1, 80, inteiro=True),
        servicos_brutos=_limpar_lista_strings(raw_dados.get("servicos_brutos"), max_items=12, max_len=80),
        observacoes_dono=_limpar_texto_ou_none(raw_dados.get("observacoes_dono"), max_len=400),
        avaliacoes_reais=[IntakeReviewItem(**r.model_dump()) for r in reviews_validas],
        cor_primaria=_normalizar_hex(raw_dados.get("cor_primaria")),
        cor_secundaria=_normalizar_hex(raw_dados.get("cor_secundaria")),
        preset=_limpar_texto_ou_none(raw_dados.get("preset"), max_len=40),
    )

    preenchidos = {campo for campo in _CAMPOS_ESSENCIAIS if bool(getattr(dados_limpos, campo))}
    faltantes = [c for c in _CAMPOS_ESSENCIAIS if c not in preenchidos]
    for extra in _limpar_lista_strings(payload.get("campos_faltantes"), max_items=20):
        if extra not in preenchidos and extra not in faltantes:
            faltantes.append(extra)

    observacoes = _limpar_lista_strings(payload.get("observacoes"), max_items=10, max_len=180)
    fones_texto = {normalizar_telefone_br(m.group(0))[0] for m in _PHONE_CANDIDATE_RE.finditer(texto_bruto)}
    fones_texto.discard(None)
    if len(fones_texto) > 1 and not any("telefon" in o.lower() or "whatsapp" in o.lower() for o in observacoes):
        observacoes.append("Mais de um telefone encontrado no texto; confirme qual número é o WhatsApp principal.")

    return IntakeResult(dados=dados_limpos, campos_faltantes=faltantes, observacoes=observacoes)


def extrair_dados_brutos(
    texto_bruto: str,
    nicho: str = "serralheria",
    client: Any = None,
    *,
    modelo_principal: Optional[str] = None,
    modelos_reserva: Optional[Iterable[str]] = None,
    max_tentativas_por_modelo: int = 3,
    backoff_base_segundos: float = 1.5,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> IntakeResult:
    """Extrai dados factuais de texto bruto via Gemini com sanitização determinística."""
    texto_limpo = (texto_bruto or "").strip()
    if not texto_limpo:
        raise IntakeParserError("Texto bruto vazio. Forneça os dados do cliente para extração.")

    nicho_limpo = (nicho or "").strip().lower()
    if not re.match(r"^[a-z0-9_-]+$", nicho_limpo):
        raise IntakeParserError(f"Nicho inválido '{nicho}'. Use apenas letras minúsculas, números, _ ou -.")

    load_dotenv()
    if client is None:
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key or api_key == "MY_GEMINI_API_KEY":
            raise IntakeParserError("GEMINI_API_KEY não configurada no .env para executar a extração de intake.")
        client = genai.Client(api_key=api_key)

    modelos = resolver_cadeia_modelos(modelo_principal, modelos_reserva)
    prompt = (
        f"Nicho alvo informado pelo operador: {nicho_limpo}\n\n"
        "Extraia para JSON no schema IntakeResult os dados explicitamente presentes abaixo. "
        f"Não invente nada que não esteja escrito.\n\n### TEXTO BRUTO ###\n{texto_limpo}"
    )
    config = types.GenerateContentConfig(
        system_instruction=_SYSTEM_INSTRUCTION,
        response_mime_type="application/json",
        response_schema=IntakeResult,
        temperature=0.0,
    )

    erros: list[str] = []
    for modelo in modelos:
        for tentativa in range(max(1, max_tentativas_por_modelo)):
            try:
                response = client.models.generate_content(model=modelo, contents=prompt, config=config)
            except Exception as exc:
                tipo = _classificar_erro_api(exc)
                erros.append(f"{modelo}: {exc}")
                if tipo == "auth":
                    raise IntakeParserError("Falha de autenticação na API do Gemini. Verifique GEMINI_API_KEY no .env.") from exc
                if tipo == "not_found":
                    break
                if tipo == "transient" and tentativa + 1 < max_tentativas_por_modelo:
                    sleep_fn(backoff_base_segundos * (2 ** tentativa))
                    continue
                break

            try:
                payload, _ = _extrair_payload_resposta(response)
            except (ValueError, json.JSONDecodeError) as exc:
                erros.append(f"{modelo} (JSON inválido): {exc}")
                break

            return _sanitizar_intake_payload(payload, nicho_limpo, texto_limpo)

    detalhes = " | ".join(erros[-3:]) if erros else "Sem detalhes adicionais."
    raise IntakeParserError(f"Não foi possível extrair os dados com os modelos ({', '.join(modelos)}): {detalhes}")


def criar_rascunho_de_texto(
    texto_bruto: str,
    nicho: str = "serralheria",
    slug: Optional[str] = None,
    client: Any = None,
    *,
    base_dir: Path = BASE_DIR,
) -> DraftCreationResult:
    """Extrai dados brutos e salva o cliente como `rascunho` via `core/workspace.py`."""
    intake = extrair_dados_brutos(texto_bruto, nicho=nicho, client=client)
    slug_final = validar_slug(slug) if slug is not None else gerar_slug_seguro(intake.dados.nome_empresa, fallback=nicho)
    nicho_final = intake.dados.nicho or nicho
    payload_facts = intake.dados.to_client_facts_dict(slug_final, nicho_padrao=nicho_final)

    try:
        facts, meta = salvar_cliente(
            slug_final,
            payload_facts,
            meta={"slug": slug_final, "nicho": nicho_final, "status": "rascunho", "preset": intake.dados.preset},
            base_dir=base_dir,
        )
    except WorkspaceError as exc:
        faltando = ", ".join(intake.campos_faltantes) or "campos obrigatórios"
        raise IntakeParserError(f"Extração concluída, mas faltam campos obrigatórios do ClientFacts ({faltando}): {exc}") from exc

    pasta = base_dir / "inputs" / slug_final
    return DraftCreationResult(slug=slug_final, facts=facts, meta=meta, intake=intake, dados_path=pasta / "dados.json", meta_path=pasta / "meta.json")


def _cli(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m core.intake_parser", description="Extrai dados factuais de texto bruto via Gemini.")
    parser.add_argument("--nicho", default="serralheria", help="Nicho alvo do cliente")
    origem = parser.add_mutually_exclusive_group(required=True)
    origem.add_argument("--arquivo", help="Caminho para arquivo .txt com dados brutos")
    origem.add_argument("--texto", help="Texto bruto inline entre aspas")
    parser.add_argument("--slug", default=None, help="Slug desejado (opcional)")
    parser.add_argument("--salvar", action="store_true", help="Salva rascunho em inputs/<slug>/")
    args = parser.parse_args(argv)

    try:
        texto = Path(args.arquivo).read_text(encoding="utf-8") if args.arquivo else args.texto
        if args.salvar:
            criado = criar_rascunho_de_texto(texto, nicho=args.nicho, slug=args.slug)
            print(f"[OK] Rascunho salvo em {criado.dados_path} (status={criado.meta.status})")
            if criado.intake.campos_faltantes:
                print("Campos faltantes:", ", ".join(criado.intake.campos_faltantes))
            return 0

        resultado = extrair_dados_brutos(texto, nicho=args.nicho)
        print(json.dumps(resultado.model_dump(mode="json"), ensure_ascii=False, indent=2))
        return 0
    except (IntakeParserError, WorkspaceError, OSError) as exc:
        print(f"[ERRO] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(_cli())

"""Redator IA resiliente em 3 camadas usando o SDK oficial google-genai.

Responsável exclusivamente por gerar a copy estruturada (`SiteCopyAI`) em JSON:
- Camada 1: cache local (`cache/<slug>_copy.json`) + retry com backoff exponencial.
- Camada 2: fallback automático entre `GEMINI_MODEL` e `GEMINI_FALLBACK_MODELS`.
- Validação estrita no schema Pydantic + 1 retry corretivo + truncamento limpo via `copy_sanitizer`.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

from core.copy_sanitizer import (
    VALID_ICONS,
    limpar_cerca_markdown,
    sanitizar_payload,
    validar_copy_completa,
)
from core.schemas import ClientFacts, NicheConfig, SiteCopyAI

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_PRIMARY_MODEL = "gemini-3.5-flash-lite"
DEFAULT_FALLBACK_MODELS = ("gemini-3.1-flash-lite", "gemini-4-hydrogen")
TRANSIENT_MARKERS = (
    "429",
    "502",
    "503",
    "504",
    "RESOURCE_EXHAUSTED",
    "UNAVAILABLE",
    "RATE_LIMIT",
    "OVERLOADED",
    "TIMEOUT",
    "TRY AGAIN",
)
NOT_FOUND_MARKERS = ("404", "NOT_FOUND")
AUTH_MARKERS = (
    "401",
    "403",
    "API_KEY_INVALID",
    "API KEY NOT VALID",
    "PERMISSION_DENIED",
    "UNAUTHENTICATED",
)


class AIWriterError(RuntimeError):
    """Erro operacional do redator IA com orientação clara ao operador."""


@dataclass(frozen=True)
class WriterOutcome:
    """Resultado rastreável da geração ou leitura em cache da copy."""

    copy: SiteCopyAI
    cache_hit: bool
    modelo_usado: Optional[str]
    tentativas: int
    ajustado_por_truncamento: bool
    cache_path: Path


def resolver_cadeia_modelos(
    modelo_principal: Optional[str] = None,
    modelos_reserva: Optional[Iterable[str]] = None,
) -> list[str]:
    """Monta a lista ordenada de modelos [principal, *reservas] sem duplicatas."""
    principal = (
        modelo_principal
        or os.getenv("GEMINI_MODEL", "").strip()
        or DEFAULT_PRIMARY_MODEL
    ).strip()

    if modelos_reserva is None:
        raw_env = os.getenv("GEMINI_FALLBACK_MODELS")
        if raw_env is None:
            reservas = list(DEFAULT_FALLBACK_MODELS)
        else:
            reservas = [m.strip() for m in raw_env.split(",") if m.strip()]
    else:
        reservas = [m.strip() for m in modelos_reserva if m and m.strip()]

    cadeia: list[str] = []
    for nome in [principal, *reservas]:
        if nome and nome not in cadeia:
            cadeia.append(nome)
    return cadeia


def _classificar_erro_api(exc: Exception) -> str:
    """Classifica exceção em 'auth', 'not_found', 'transient' ou 'fatal'."""
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return "transient"

    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if code in (401, 403):
        return "auth"
    if code == 404:
        return "not_found"
    if code in (429, 502, 503, 504):
        return "transient"

    texto = f"{type(exc).__name__} {exc}".upper()
    if any(marker in texto for marker in AUTH_MARKERS):
        return "auth"
    if any(marker in texto for marker in NOT_FOUND_MARKERS):
        return "not_found"
    if any(marker in texto for marker in TRANSIENT_MARKERS):
        return "transient"
    return "fatal"


def _extrair_payload_resposta(response: Any) -> tuple[dict[str, Any], str]:
    raw_text = getattr(response, "text", None)
    if isinstance(raw_text, str) and raw_text.strip():
        limpo = limpar_cerca_markdown(raw_text)
        data = json.loads(limpo)
        if not isinstance(data, dict):
            raise ValueError("JSON retornado pelo Gemini não é um objeto.")
        return data, limpo

    parsed = getattr(response, "parsed", None)
    if isinstance(parsed, BaseModel):
        dumped = parsed.model_dump(mode="json")
        return dumped, json.dumps(dumped, ensure_ascii=False)
    if isinstance(parsed, dict):
        return parsed, json.dumps(parsed, ensure_ascii=False)

    raise ValueError("Resposta vazia do modelo Gemini (sem texto ou objeto JSON).")


def _montar_prompt(
    facts: ClientFacts,
    niche_config: NicheConfig,
    prompt_regras_path: Path,
    contexto_v3: Optional[str] = None,
) -> str:
    regras_nicho = prompt_regras_path.read_text(encoding="utf-8").strip()
    paletas_disponiveis = {
        chave: f"{paleta.nome} (brand {paleta.brand})"
        for chave, paleta in niche_config.paletas.items()
    }
    fatos_contexto = {
        "slug": facts.slug,
        "nicho": facts.nicho,
        "nome_empresa": facts.nome_empresa,
        "cidade": "" if facts.cidade.strip().lower() == "a definir" else facts.cidade,
        "uf": facts.uf,
        "bairro": "" if facts.bairro.strip().lower() == "a definir" else facts.bairro,
        "horario_funcionamento": facts.horario_funcionamento,
        "nota_google": facts.nota_google,
        "total_avaliacoes": facts.total_avaliacoes,
        "anos_experiencia": facts.anos_experiencia,
        "servicos_brutos": facts.servicos_brutos,
        "observacoes_dono": facts.observacoes_dono,
        "tem_fotos_reais": bool(facts.fotos_arquivos),
        "tem_avaliacoes_reais": bool(facts.avaliacoes_reais),
    }
    bloco_v3 = f"\n\n{contexto_v3.strip()}" if contexto_v3 and contexto_v3.strip() else ""
    return (
        f"{regras_nicho}\n\n"
        "## CONFIGURAÇÃO DO NICHO\n"
        f"- Paletas válidas para layout.paleta_preferida: {json.dumps(paletas_disponiveis, ensure_ascii=False)}\n"
        f"- Opções padrão de referência do qualificador: {niche_config.qualificador_padrao.model_dump_json()}\n"
        f"- Ícones permitidos (IconName): {', '.join(VALID_ICONS)}\n\n"
        "## DADOS REAIS DO CLIENTE (NUNCA INVENTAR DADOS NULOS)\n"
        f"{json.dumps(fatos_contexto, indent=2, ensure_ascii=False)}"
        f"{bloco_v3}\n\n"
        "Gere exclusivamente um JSON válido no schema SiteCopyAI respeitando estritamente "
        "todos os limites mínimos e máximos de caracteres de cada campo."
    )


def _chamar_modelo_com_resiliencia(
    client: Any,
    modelos: list[str],
    prompt: str,
    facts: ClientFacts,
    niche_config: NicheConfig,
    *,
    max_tentativas_por_modelo: int,
    backoff_base_segundos: float,
    sleep_fn: Callable[[float], None],
) -> tuple[SiteCopyAI, str, int, bool]:
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=SiteCopyAI,
        temperature=0.35,
    )

    total_tentativas = 0
    erros_resumo: list[str] = []

    for modelo in modelos:
        for tentativa_idx in range(max_tentativas_por_modelo):
            total_tentativas += 1
            try:
                response = client.models.generate_content(
                    model=modelo,
                    contents=prompt,
                    config=config,
                )
            except Exception as exc:
                tipo = _classificar_erro_api(exc)
                erros_resumo.append(f"{modelo} (tentativa {tentativa_idx + 1}): {exc}")

                if tipo == "auth":
                    raise AIWriterError(
                        "Falha de autenticação na API do Gemini. Verifique GEMINI_API_KEY no .env "
                        "ou use o Plano B manual em docs/PROMPT_PLANO_B_MANUAL.md."
                    ) from exc
                if tipo == "not_found":
                    break
                if tipo == "transient" and tentativa_idx + 1 < max_tentativas_por_modelo:
                    sleep_fn(backoff_base_segundos * (2 ** tentativa_idx))
                    continue
                break

            try:
                payload, raw_json_str = _extrair_payload_resposta(response)
            except (ValueError, json.JSONDecodeError) as exc:
                erros_resumo.append(f"{modelo} (JSON inválido): {exc}")
                break

            try:
                copy_valida = validar_copy_completa(payload, niche_config)
                return copy_valida, modelo, total_tentativas, False
            except (ValidationError, ValueError) as exc_val:
                total_tentativas += 1
                prompt_corretivo = (
                    f"{prompt}\n\n"
                    "## CORREÇÃO OBRIGATÓRIA DO JSON ANTERIOR\n"
                    f"Erros encontrados: {exc_val}\n"
                    f"JSON anterior:\n{raw_json_str}\n"
                    "Corrija apenas os campos apontados mantendo todos os limites exatos."
                )
                payload_retry = payload
                try:
                    resp_retry = client.models.generate_content(
                        model=modelo,
                        contents=prompt_corretivo,
                        config=config,
                    )
                    payload_retry, _ = _extrair_payload_resposta(resp_retry)
                    copy_valida = validar_copy_completa(payload_retry, niche_config)
                    return copy_valida, modelo, total_tentativas, False
                except Exception:
                    sanitizado, _ = sanitizar_payload(payload_retry, facts, niche_config)
                    copy_sanitizada = validar_copy_completa(sanitizado, niche_config)
                    return copy_sanitizada, modelo, total_tentativas, True

    detalhes = " | ".join(erros_resumo[-4:]) if erros_resumo else "Sem detalhes adicionais."
    raise AIWriterError(
        f"Nenhum modelo disponível respondeu com sucesso ({', '.join(modelos)}). "
        f"Use o Plano B manual em docs/PROMPT_PLANO_B_MANUAL.md. Detalhes: {detalhes}"
    )


def carregar_copy_cache(
    slug: str,
    cache_dir: Optional[Path] = None,
) -> Optional[SiteCopyAI]:
    """Lê `cache/<slug>_copy.json` sem chamar a API (retorna None se ausente ou inválido)."""
    pasta_cache = Path(cache_dir) if cache_dir is not None else (BASE_DIR / "cache")
    cache_path = pasta_cache / f"{slug}_copy.json"
    if not cache_path.is_file():
        return None
    try:
        raw_cache = limpar_cerca_markdown(cache_path.read_text(encoding="utf-8"))
        cached_payload = json.loads(raw_cache)
        return SiteCopyAI.model_validate(cached_payload)
    except Exception:
        return None


def gerar_copy_site(
    facts: ClientFacts,
    niche_config: NicheConfig,
    *,
    prompt_regras_path: Optional[Path] = None,
    cache_dir: Optional[Path] = None,
    force_refresh: bool = False,
    sem_ia: bool = False,
    modelo_principal: Optional[str] = None,
    modelos_reserva: Optional[Iterable[str]] = None,
    max_tentativas_por_modelo: int = 3,
    backoff_base_segundos: float = 1.5,
    sleep_fn: Callable[[float], None] = time.sleep,
    client: Any = None,
    contexto_v3: Optional[str] = None,
) -> WriterOutcome:
    """Retorna SiteCopyAI do cache local ou gera via Gemini com resiliência em 3 camadas."""
    load_dotenv()
    pasta_cache = cache_dir or (BASE_DIR / "cache")
    cache_path = pasta_cache / f"{facts.slug}_copy.json"

    if not force_refresh and cache_path.is_file():
        try:
            raw_cache = limpar_cerca_markdown(cache_path.read_text(encoding="utf-8"))
            cached_payload = json.loads(raw_cache)
            copy_cache = validar_copy_completa(cached_payload, niche_config)
        except Exception as exc:
            raise AIWriterError(
                f"Cache inválido em {cache_path}: {exc}. "
                "Corrija o arquivo (Plano B) ou rode novamente com --forcar-ia."
            ) from exc

        return WriterOutcome(
            copy=copy_cache,
            cache_hit=True,
            modelo_usado=None,
            tentativas=0,
            ajustado_por_truncamento=False,
            cache_path=cache_path,
        )

    if sem_ia:
        raise AIWriterError(
            f"Modo --sem-ia ativo, mas o cache {cache_path} não existe. "
            "Gere via API ou salve o JSON do Plano B (docs/PROMPT_PLANO_B_MANUAL.md)."
        )

    regras_path = prompt_regras_path or (BASE_DIR / "nichos" / facts.nicho / "prompt_regras.txt")
    if not regras_path.is_file():
        raise AIWriterError(f"Arquivo de regras do nicho não encontrado: {regras_path}")

    if client is None:
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key or api_key == "MY_GEMINI_API_KEY":
            raise AIWriterError(
                "GEMINI_API_KEY não configurada no .env. "
                "Preencha sua chave ou use o Plano B em docs/PROMPT_PLANO_B_MANUAL.md."
            )
        client = genai.Client(api_key=api_key)

    modelos = resolver_cadeia_modelos(modelo_principal, modelos_reserva)
    prompt = _montar_prompt(facts, niche_config, regras_path, contexto_v3=contexto_v3)
    copy_gerada, modelo_usado, tentativas, truncado = _chamar_modelo_com_resiliencia(
        client,
        modelos,
        prompt,
        facts,
        niche_config,
        max_tentativas_por_modelo=max(1, max_tentativas_por_modelo),
        backoff_base_segundos=backoff_base_segundos,
        sleep_fn=sleep_fn,
    )

    pasta_cache.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(
        json.dumps(copy_gerada.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    return WriterOutcome(
        copy=copy_gerada,
        cache_hit=False,
        modelo_usado=modelo_usado,
        tentativas=tentativas,
        ajustado_por_truncamento=truncado,
        cache_path=cache_path,
    )


def _cli() -> int:
    parser = argparse.ArgumentParser(description="Testa a geração/cache de copy via Gemini.")
    parser.add_argument("--cliente", required=True, help="Slug da pasta em entrada/<slug>/")
    parser.add_argument("--forcar", action="store_true", help="Ignora cache local e chama a API")
    args = parser.parse_args()

    dados_path = BASE_DIR / "entrada" / args.cliente / "dados.json"
    facts = ClientFacts.model_validate(json.loads(dados_path.read_text(encoding="utf-8")))
    config_path = BASE_DIR / "nichos" / facts.nicho / "config.json"
    niche_config = NicheConfig.model_validate(json.loads(config_path.read_text(encoding="utf-8")))

    outcome = gerar_copy_site(facts, niche_config, force_refresh=args.forcar)
    if outcome.cache_hit:
        print(f"CACHE HIT (0 chamadas à API) -> {outcome.cache_path}")
    else:
        ajuste = " [ajustado por truncamento]" if outcome.ajustado_por_truncamento else ""
        print(
            f"API OK (modelo={outcome.modelo_usado}, tentativas={outcome.tentativas}){ajuste} "
            f"-> {outcome.cache_path}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())

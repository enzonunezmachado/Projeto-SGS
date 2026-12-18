"""Camada unificada de Workspace e Metadados por Cliente (V2 — MT 1.4).

Centraliza:
- Resolução única de caminhos (`inputs/<slug>/`, `entrada/<slug>/`, `dist/<slug>/`).
- Leitura, escrita atômica e listagem de clientes (`dados.json` + `meta.json`).
- Descoberta e sincronização determinística de mídia (limite de 12 fotos).
- Registro de build bem-sucedido em `meta.json`.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from pydantic import ValidationError

from core.schemas import ClientFacts, ClientMeta

BASE_DIR = Path(__file__).resolve().parent.parent
SLUG_REGEX = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
EXTS_IMAGEM = {".png", ".jpg", ".jpeg", ".webp", ".svg"}
MAX_FOTOS_GALERIA = 12


class WorkspaceError(ValueError):
    """Erro de acesso, validação ou persistência no workspace de clientes."""


@dataclass(frozen=True)
class WorkspacePaths:
    """Caminhos canônicos de um cliente dentro do projeto."""

    slug: str
    inputs_dir: Path
    dados_path: Path
    meta_path: Path
    entrada_dir: Path
    entrada_dados_path: Path
    dist_dir: Path
    dist_index_path: Path


@dataclass(frozen=True)
class ClientSummary:
    """Resumo leve de cliente retornado por `listar_clientes()`."""

    slug: str
    nome_empresa: str
    nicho: str
    status: str
    preset: Optional[str]
    criado_em: str
    atualizado_em: str
    ultimo_build_em: Optional[str]
    ultimo_build_css_bytes: Optional[int]
    deploy_url: Optional[str]
    tem_dist: bool
    qtd_fotos: int
    tem_logo: bool
    status_venda: str = "a_prospectar"
    valor_venda: Optional[float] = None
    notas_comerciais: Optional[str] = None
    lead_source_id: Optional[str] = None
    cloudflare_project_name: Optional[str] = None
    enviado_em: Optional[str] = None
    aviso_fotos_excedentes: Optional[str] = None


def agora_iso_utc() -> str:
    """Retorna timestamp ISO-8601 em UTC com precisão de segundos."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def validar_slug(slug: str) -> str:
    """Valida o slug contra path traversal e padrão estrito kebab-case."""
    limpo = (slug or "").strip()
    if not SLUG_REGEX.match(limpo):
        raise WorkspaceError(
            f"Slug inválido '{slug}'. Use apenas letras minúsculas, números e hífens."
        )
    return limpo


def resolver_caminhos_cliente(slug: str, base_dir: Path = BASE_DIR) -> WorkspacePaths:
    """Resolve todos os caminhos canônicos do cliente de forma centralizada."""
    slug_limpo = validar_slug(slug)
    inputs_dir = base_dir / "inputs" / slug_limpo
    entrada_dir = base_dir / "entrada" / slug_limpo
    dist_dir = base_dir / "dist" / slug_limpo
    return WorkspacePaths(
        slug=slug_limpo,
        inputs_dir=inputs_dir,
        dados_path=inputs_dir / "dados.json",
        meta_path=inputs_dir / "meta.json",
        entrada_dir=entrada_dir,
        entrada_dados_path=entrada_dir / "dados.json",
        dist_dir=dist_dir,
        dist_index_path=dist_dir / "index.html",
    )


def _escrever_json_atomico(destino: Path, payload: dict[str, Any]) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = destino.with_suffix(destino.suffix + ".tmp")
    tmp_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(tmp_path, destino)


def descobrir_midia_cliente(
    pasta_cliente: Path,
    *,
    max_fotos: int = MAX_FOTOS_GALERIA,
    avisar_truncamento: bool = True,
) -> tuple[Optional[Path], list[Path]]:
    """Descobre logo e lista determinística de fotos (limitada a `max_fotos`)."""
    if not pasta_cliente.is_dir():
        return None, []

    arquivos = sorted(
        (p for p in pasta_cliente.iterdir() if p.is_file() and p.suffix.lower() in EXTS_IMAGEM),
        key=lambda p: p.name.lower(),
    )

    logo_arq = next((p for p in arquivos if p.stem == "logo"), None)
    candidatas: list[Path] = []
    hero_arq = next((p for p in arquivos if p.stem == "hero"), None)
    if hero_arq is not None:
        candidatas.append(hero_arq)

    candidatas.extend(p for p in arquivos if p.stem.startswith("galeria_"))

    if len(candidatas) > max_fotos:
        if avisar_truncamento:
            print(
                f"[AVISO] {len(candidatas)} fotos encontradas em {pasta_cliente}; "
                f"usando as {max_fotos} primeiras."
            )
        candidatas = candidatas[:max_fotos]

    return logo_arq, candidatas


def sincronizar_para_entrada(slug: str, base_dir: Path = BASE_DIR) -> Optional[Path]:
    """Sincroniza `inputs/<slug>/` para `entrada/<slug>/` pronto para o builder."""
    paths = resolver_caminhos_cliente(slug, base_dir=base_dir)
    if not paths.dados_path.is_file():
        return None

    fotos_dest = paths.entrada_dir / "fotos"
    paths.entrada_dir.mkdir(parents=True, exist_ok=True)
    if fotos_dest.exists():
        shutil.rmtree(fotos_dest)
    fotos_dest.mkdir(parents=True, exist_ok=True)

    try:
        dados = json.loads(paths.dados_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise WorkspaceError(f"JSON inválido em {paths.dados_path}: {exc}") from exc

    dados["slug"] = paths.slug
    logo_arq, fotos_selecionadas = descobrir_midia_cliente(paths.inputs_dir)

    if logo_arq is not None:
        shutil.copy2(logo_arq, paths.entrada_dir / logo_arq.name)
        dados["logo_arquivo"] = logo_arq.name
    else:
        dados["logo_arquivo"] = None

    fotos_rel: list[str] = []
    for arq in fotos_selecionadas:
        shutil.copy2(arq, fotos_dest / arq.name)
        fotos_rel.append(f"fotos/{arq.name}")

    dados["fotos_arquivos"] = fotos_rel
    _escrever_json_atomico(paths.entrada_dados_path, dados)
    return paths.entrada_dados_path


def _hidratar_meta_padrao(facts: ClientFacts, paths: WorkspacePaths) -> ClientMeta:
    agora = agora_iso_utc()
    status_inicial = "gerado" if paths.dist_index_path.is_file() else "rascunho"
    return ClientMeta(
        slug=facts.slug,
        nicho=facts.nicho,
        status=status_inicial,
        preset=facts.preset,
        criado_em=agora,
        atualizado_em=agora,
        lead_source_id=facts.lead_source_id,
    )


def carregar_cliente(
    slug: str,
    *,
    base_dir: Path = BASE_DIR,
) -> tuple[ClientFacts, ClientMeta]:
    """Carrega `(ClientFacts, ClientMeta)` hidratando `meta.json` legado se ausente."""
    paths = resolver_caminhos_cliente(slug, base_dir=base_dir)

    dados_origem = paths.dados_path if paths.dados_path.is_file() else paths.entrada_dados_path
    if not dados_origem.is_file():
        raise WorkspaceError(f"Cliente '{paths.slug}' não encontrado em {paths.dados_path}.")

    try:
        raw_dados = json.loads(dados_origem.read_text(encoding="utf-8"))
        facts = ClientFacts.model_validate(raw_dados)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise WorkspaceError(f"Erro ao validar {dados_origem}: {exc}") from exc

    if paths.meta_path.is_file():
        try:
            raw_meta = json.loads(paths.meta_path.read_text(encoding="utf-8"))
            meta = ClientMeta.model_validate(raw_meta)
        except (json.JSONDecodeError, ValidationError) as exc:
            raise WorkspaceError(f"Erro ao validar {paths.meta_path}: {exc}") from exc
    else:
        meta = _hidratar_meta_padrao(facts, paths)

    return facts, meta


def salvar_cliente(
    slug: str,
    facts: ClientFacts | dict[str, Any],
    meta: Optional[ClientMeta | dict[str, Any]] = None,
    *,
    base_dir: Path = BASE_DIR,
) -> tuple[ClientFacts, ClientMeta]:
    """Valida e persiste `dados.json` e `meta.json` atomicamente em `inputs/<slug>/`."""
    paths = resolver_caminhos_cliente(slug, base_dir=base_dir)

    try:
        if isinstance(facts, ClientFacts):
            facts_obj = facts.model_copy(update={"slug": paths.slug})
        else:
            payload_facts = dict(facts)
            payload_facts["slug"] = paths.slug
            facts_obj = ClientFacts.model_validate(payload_facts)
    except ValidationError as exc:
        raise WorkspaceError(f"Dados inválidos para '{paths.slug}': {exc}") from exc

    agora = agora_iso_utc()
    if meta is not None:
        try:
            if isinstance(meta, ClientMeta):
                meta_obj = meta.model_copy(
                    update={
                        "slug": paths.slug,
                        "nicho": facts_obj.nicho,
                        "preset": meta.preset if meta.preset is not None else facts_obj.preset,
                        "atualizado_em": agora,
                    }
                )
            else:
                payload_meta = dict(meta)
                payload_meta["slug"] = paths.slug
                payload_meta.setdefault("nicho", facts_obj.nicho)
                payload_meta["atualizado_em"] = agora
                meta_obj = ClientMeta.model_validate(payload_meta)
        except ValidationError as exc:
            raise WorkspaceError(f"Metadados inválidos para '{paths.slug}': {exc}") from exc
    elif paths.meta_path.is_file():
        try:
            existente = ClientMeta.model_validate(
                json.loads(paths.meta_path.read_text(encoding="utf-8"))
            )
        except (json.JSONDecodeError, ValidationError):
            existente = _hidratar_meta_padrao(facts_obj, paths)
        meta_obj = existente.model_copy(
            update={
                "slug": paths.slug,
                "nicho": facts_obj.nicho,
                "preset": facts_obj.preset if facts_obj.preset is not None else existente.preset,
                "atualizado_em": agora,
            }
        )
    else:
        meta_obj = _hidratar_meta_padrao(facts_obj, paths)

    _escrever_json_atomico(paths.dados_path, facts_obj.model_dump(mode="json"))
    _escrever_json_atomico(paths.meta_path, meta_obj.model_dump(mode="json"))
    return facts_obj, meta_obj


def registrar_build(
    slug: str,
    preset: Optional[str],
    css_bytes: int,
    *,
    base_dir: Path = BASE_DIR,
) -> ClientMeta:
    """Atualiza `meta.json` com status `gerado`, preset ativo, timestamp e peso do CSS."""
    paths = resolver_caminhos_cliente(slug, base_dir=base_dir)
    agora = agora_iso_utc()

    try:
        facts, meta_atual = carregar_cliente(paths.slug, base_dir=base_dir)
        nicho = facts.nicho
    except WorkspaceError:
        nicho = "serralheria"
        if paths.meta_path.is_file():
            meta_atual = ClientMeta.model_validate(
                json.loads(paths.meta_path.read_text(encoding="utf-8"))
            )
            nicho = meta_atual.nicho
        else:
            meta_atual = ClientMeta(slug=paths.slug, nicho=nicho, criado_em=agora, atualizado_em=agora)

    meta_atualizado = meta_atual.model_copy(
        update={
            "slug": paths.slug,
            "nicho": nicho,
            "status": "gerado",
            "preset": preset,
            "atualizado_em": agora,
            "ultimo_build_em": agora,
            "ultimo_build_css_bytes": max(0, int(css_bytes)),
        }
    )
    _escrever_json_atomico(paths.meta_path, meta_atualizado.model_dump(mode="json"))
    return meta_atualizado


def registrar_deploy(
    slug: str,
    deploy_url: str,
    *,
    cloudflare_project_name: Optional[str] = None,
    base_dir: Path = BASE_DIR,
) -> ClientMeta:
    """Atualiza `meta.json` com status `publicado`, `deploy_url` e timestamp."""
    paths = resolver_caminhos_cliente(slug, base_dir=base_dir)
    url_limpa = (deploy_url or "").strip()
    if not url_limpa:
        raise WorkspaceError("URL de publicação vazia.")

    agora = agora_iso_utc()
    facts, meta_atual = carregar_cliente(paths.slug, base_dir=base_dir)
    projeto_limpo = (cloudflare_project_name or "").strip() or meta_atual.cloudflare_project_name
    meta_atualizado = meta_atual.model_copy(
        update={
            "slug": paths.slug,
            "nicho": facts.nicho,
            "status": "publicado",
            "deploy_url": url_limpa,
            "cloudflare_project_name": projeto_limpo,
            "atualizado_em": agora,
        }
    )
    _escrever_json_atomico(paths.meta_path, meta_atualizado.model_dump(mode="json"))
    return meta_atualizado


_NAO_ALTERADO = object()


def atualizar_venda(
    slug: str,
    *,
    status_venda: Any = _NAO_ALTERADO,
    valor_venda: Any = _NAO_ALTERADO,
    notas_comerciais: Any = _NAO_ALTERADO,
    base_dir: Path = BASE_DIR,
) -> ClientMeta:
    """Atualiza status comercial, valor e notas no `meta.json` com validação Pydantic."""
    paths = resolver_caminhos_cliente(slug, base_dir=base_dir)
    facts, meta_atual = carregar_cliente(paths.slug, base_dir=base_dir)
    dados = meta_atual.model_dump(mode="json")
    if status_venda is not _NAO_ALTERADO:
        dados["status_venda"] = status_venda
        if status_venda == "enviado" and not dados.get("enviado_em"):
            dados["enviado_em"] = agora_iso_utc()
    if valor_venda is not _NAO_ALTERADO:
        dados["valor_venda"] = valor_venda
    if notas_comerciais is not _NAO_ALTERADO:
        limpo = (str(notas_comerciais).strip() if notas_comerciais is not None else "") or None
        dados["notas_comerciais"] = limpo
    dados["slug"] = paths.slug
    dados["nicho"] = facts.nicho
    dados["atualizado_em"] = agora_iso_utc()
    try:
        meta_atualizado = ClientMeta.model_validate(dados)
    except ValidationError as exc:
        raise WorkspaceError(f"Dados comerciais inválidos para '{paths.slug}': {exc}") from exc
    _escrever_json_atomico(paths.meta_path, meta_atualizado.model_dump(mode="json"))
    return meta_atualizado


def excluir_cliente(slug: str, *, base_dir: Path = BASE_DIR) -> list[str]:
    """Remove pastas do cliente (`inputs/`, `entrada/`, `dist/`) com travas de confinamento."""
    paths = resolver_caminhos_cliente(slug, base_dir=base_dir)
    alvos = (("inputs", paths.inputs_dir), ("entrada", paths.entrada_dir), ("dist", paths.dist_dir))
    if not any(pasta.exists() for _, pasta in alvos):
        raise WorkspaceError(f"Cliente '{paths.slug}' não encontrado para exclusão.")

    removidos: list[str] = []
    for raiz_nome, pasta in alvos:
        if not pasta.exists():
            continue
        raiz_resolvida = (base_dir / raiz_nome).resolve()
        pasta_resolvida = pasta.resolve()
        if pasta_resolvida == raiz_resolvida or not pasta_resolvida.is_relative_to(raiz_resolvida):
            raise WorkspaceError(f"Caminho fora da pasta permitida '{raiz_nome}/'.")
        shutil.rmtree(pasta_resolvida)
        removidos.append(raiz_nome)
    return removidos


def listar_clientes(base_dir: Path = BASE_DIR) -> list[ClientSummary]:
    """Lista ordenadamente todos os clientes válidos em `inputs/`."""
    inputs_root = base_dir / "inputs"
    if not inputs_root.is_dir():
        return []

    resumos: list[ClientSummary] = []
    for pasta in sorted(inputs_root.iterdir(), key=lambda p: p.name.lower()):
        if not pasta.is_dir() or pasta.name.startswith("."):
            continue
        if not SLUG_REGEX.match(pasta.name) or not (pasta / "dados.json").is_file():
            continue

        try:
            facts, meta = carregar_cliente(pasta.name, base_dir=base_dir)
        except WorkspaceError:
            continue

        paths = resolver_caminhos_cliente(pasta.name, base_dir=base_dir)
        logo_arq, fotos = descobrir_midia_cliente(pasta, avisar_truncamento=False)
        pasta_fotos = pasta / "fotos"
        total_disco = (
            sum(1 for p in pasta_fotos.iterdir() if p.is_file() and p.suffix.lower() in EXTENSOES_IMAGEM)
            if pasta_fotos.is_dir()
            else 0
        )
        qtd_total = max(len(fotos), len(facts.fotos_arquivos), total_disco)
        aviso_fotos = (
            f"{qtd_total} fotos encontradas (o site exibe até 12 na galeria)"
            if qtd_total > 12
            else None
        )
        resumos.append(
            ClientSummary(
                slug=facts.slug,
                nome_empresa=facts.nome_empresa,
                nicho=facts.nicho,
                status=meta.status,
                preset=meta.preset or facts.preset,
                criado_em=meta.criado_em,
                atualizado_em=meta.atualizado_em,
                ultimo_build_em=meta.ultimo_build_em,
                ultimo_build_css_bytes=meta.ultimo_build_css_bytes,
                deploy_url=meta.deploy_url,
                tem_dist=paths.dist_index_path.is_file(),
                qtd_fotos=qtd_total,
                tem_logo=logo_arq is not None,
                status_venda=meta.status_venda,
                valor_venda=meta.valor_venda,
                notas_comerciais=meta.notas_comerciais,
                lead_source_id=meta.lead_source_id or facts.lead_source_id,
                cloudflare_project_name=meta.cloudflare_project_name,
                enviado_em=meta.enviado_em,
                aviso_fotos_excedentes=aviso_fotos,
            )
        )
    return resumos

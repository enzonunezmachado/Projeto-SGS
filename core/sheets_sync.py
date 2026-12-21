"""Sincronização ao vivo com Google Sheets (CSV) e fila de leads (Fase 2).

A planilha funciona estritamente como fila de entrada somente leitura:
assim que um cliente existe em `inputs/<slug>/dados.json`, os dados locais
são a fonte da verdade e nunca são sobrescritos ao recarregar a planilha.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any, Callable, Optional

from core.localizacao_maps import LocalizacaoMaps, resolver_localizacao_maps
from core.schemas import ClientFacts
from core.sheets_parser import (
    MAX_CSV_BYTES,
    MAX_LEADS_ROWS,
    SheetLead,
    extrair_lotes_disponiveis,
    formatar_telefone_exibicao,
    gerar_slug_seguro,
    mapear_nicho,
    montar_url_whatsapp_abordagem,
    normalizar_whatsapp_br,
    parsear_csv_leads,
    sem_acento,
)
from core.workspace import BASE_DIR, listar_clientes, resolver_caminhos_cliente, salvar_cliente

SHEETS_CONFIG_REL_PATH = Path("config") / "sheets_config.json"
OFFLINE_CSV_REL_PATH = Path("config") / "leads_offline.csv"
HTTP_SHEETS_TIMEOUT_SEC = 12

_USER_AGENT = "PainelSGS-SheetsSync/1.0"
_SHEET_ID_RE = re.compile(r"/spreadsheets/d/([a-zA-Z0-9_-]{10,120})")
_PUB_SHEET_RE = re.compile(r"/spreadsheets/d/e/([a-zA-Z0-9_-]{10,160})/pub")
_GID_RE = re.compile(r"(?:gid=)(\d+)")

_SERVICOS_PADRAO_NICHO: dict[str, list[str]] = {
    "serralheria": ["Portões sob medida", "Grades e corrimãos", "Coberturas metálicas"],
    "vidracaria": ["Box para banheiro", "Portas e janelas de vidro", "Espelhos sob medida"],
    "climatizacao": ["Instalação de ar-condicionado", "Limpeza e higienização", "Manutenção preventiva"],
    "marcenaria": ["Móveis planejados", "Cozinhas sob medida", "Armários e painéis"],
    "marmoraria": ["Bancadas em granito e quartzo", "Pias e lavatórios", "Escadas e soleiras"],
    "estetica-automotiva": ["Polimento técnico", "Higienização interna", "Vitrificação de pintura"],
}

__all__ = [
    "MAX_CSV_BYTES",
    "MAX_LEADS_ROWS",
    "OFFLINE_CSV_REL_PATH",
    "SHEETS_CONFIG_REL_PATH",
    "SheetLead",
    "SheetsSyncResult",
    "carregar_config_sheets",
    "carregar_leads_sincronizados",
    "cruzar_leads_com_workspace",
    "extrair_lotes_disponiveis",
    "gerar_slug_seguro",
    "importar_lead_para_workspace",
    "mapear_nicho",
    "montar_url_whatsapp_abordagem",
    "normalizar_url_google_sheets",
    "normalizar_whatsapp_br",
    "parsear_csv_leads",
    "salvar_config_sheets",
    "salvar_csv_offline",
    "sem_acento",
]


@dataclass(frozen=True)
class SheetsSyncResult:
    """Resultado da carga/sincronização da fila de leads."""

    ok: bool
    fonte: str  # "google_sheets" | "csv_offline" | "nao_configurado"
    sheets_url: str = ""
    total_leads: int = 0
    total_ja_salvos: int = 0
    colunas_detectadas: list[str] = field(default_factory=list)
    lotes_disponiveis: list[str] = field(default_factory=list)
    leads: list[SheetLead] = field(default_factory=list)
    erro: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalizar_url_google_sheets(url: str) -> str:
    """Valida URL do Google Sheets e converte links de edição em export CSV."""
    limpa = (url or "").strip()
    if not limpa or any(ch.isspace() for ch in limpa):
        raise ValueError("URL da planilha vazia ou contém espaços inválidos.")

    parsed = urllib.parse.urlsplit(limpa)
    if parsed.scheme != "https" or (parsed.hostname or "").lower() != "docs.google.com":
        raise ValueError("Informe uma URL HTTPS válida do Google Sheets (docs.google.com/spreadsheets/...).")

    if not parsed.path.startswith("/spreadsheets/"):
        raise ValueError("O link deve apontar para /spreadsheets/ no Google Sheets.")

    m_pub = _PUB_SHEET_RE.search(parsed.path)
    if m_pub:
        qs = urllib.parse.parse_qs(parsed.query)
        gid = (qs.get("gid") or [""])[0]
        params = {"output": "csv"}
        if gid.isdigit():
            params["gid"] = gid
            params["single"] = "true"
        return f"https://docs.google.com/spreadsheets/d/e/{m_pub.group(1)}/pub?{urllib.parse.urlencode(params)}"

    m_id = _SHEET_ID_RE.search(parsed.path)
    if not m_id:
        raise ValueError("Não foi possível identificar o ID da planilha na URL informada.")

    gid_match = _GID_RE.search(parsed.query) or _GID_RE.search(parsed.fragment)
    gid = gid_match.group(1) if gid_match else "0"
    return f"https://docs.google.com/spreadsheets/d/{m_id.group(1)}/export?format=csv&gid={gid}"


def _caminho_config(base_dir: Path) -> Path:
    return Path(base_dir) / SHEETS_CONFIG_REL_PATH


def _caminho_offline_csv(base_dir: Path) -> Path:
    return Path(base_dir) / OFFLINE_CSV_REL_PATH


def carregar_config_sheets(base_dir: Path = BASE_DIR) -> dict[str, Any]:
    """Lê a configuração persistida da planilha (ou variável `SHEETS_CSV_URL`)."""
    cfg_path, url_salva = _caminho_config(base_dir), ""
    if cfg_path.is_file():
        try:
            raw = json.loads(cfg_path.read_text(encoding="utf-8"))
            url_salva = str(raw.get("sheets_url") or "").strip() if isinstance(raw, dict) else ""
        except (OSError, json.JSONDecodeError):
            url_salva = ""
    if not url_salva:
        env_url = os.getenv("SHEETS_CSV_URL", "").strip()
        if env_url:
            try:
                url_salva = normalizar_url_google_sheets(env_url)
            except ValueError:
                url_salva = ""
    return {"sheets_url": url_salva, "tem_csv_offline": _caminho_offline_csv(base_dir).is_file()}


def salvar_config_sheets(sheets_url: str, *, base_dir: Path = BASE_DIR) -> dict[str, Any]:
    """Valida e persiste atomicamente a URL de exportação CSV do Google Sheets."""
    limpa = (sheets_url or "").strip()
    url_norm = normalizar_url_google_sheets(limpa) if limpa else ""
    cfg_path = _caminho_config(base_dir)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cfg_path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"sheets_url": url_norm}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, cfg_path)
    return {"sheets_url": url_norm, "tem_csv_offline": _caminho_offline_csv(base_dir).is_file()}


def salvar_csv_offline(raw_bytes: bytes, *, base_dir: Path = BASE_DIR) -> Path:
    """Salva uma cópia CSV local para uso offline (máximo 5 MB)."""
    if not raw_bytes:
        raise ValueError("Arquivo CSV vazio.")
    if len(raw_bytes) > MAX_CSV_BYTES:
        raise ValueError("Arquivo CSV excede o limite de 5 MB.")
    destino = _caminho_offline_csv(base_dir)
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(".tmp")
    tmp.write_bytes(raw_bytes)
    os.replace(tmp, destino)
    return destino


def cruzar_leads_com_workspace(leads: list[SheetLead], *, base_dir: Path = BASE_DIR) -> list[SheetLead]:
    """Marca quais leads já possuem pasta local em `inputs/<slug>/` sem sobrescrever nada."""
    existentes = listar_clientes(base_dir=base_dir)
    por_slug = {c.slug: c for c in existentes}
    por_lead_id = {c.lead_source_id: c for c in existentes if c.lead_source_id}
    cruzados: list[SheetLead] = []
    for lead in leads:
        cli = por_lead_id.get(lead.lead_source_id) or por_slug.get(lead.slug_sugerido)
        cruzados.append(
            replace(
                lead,
                ja_salvo=True,
                slug_local=cli.slug,
                status_local=cli.status,
                status_venda_local=cli.status_venda,
            )
            if cli is not None
            else lead
        )
    return cruzados


def _baixar_csv_sheets(url: str) -> bytes:
    url_norm = normalizar_url_google_sheets(url)
    req = urllib.request.Request(url_norm, headers={"User-Agent": _USER_AGENT})
    with urllib.request.urlopen(req, timeout=HTTP_SHEETS_TIMEOUT_SEC) as resp:
        dados = resp.read(MAX_CSV_BYTES + 1)
    if len(dados) > MAX_CSV_BYTES:
        raise ValueError("Planilha excede o limite de 5 MB.")
    return dados


def carregar_leads_sincronizados(
    *,
    base_dir: Path = BASE_DIR,
    fetcher: Optional[Callable[[str], bytes]] = None,
) -> SheetsSyncResult:
    """Carrega leads do Google Sheets (ou CSV offline fallback) cruzados com clientes locais."""
    cfg = carregar_config_sheets(base_dir=base_dir)
    sheets_url = cfg["sheets_url"]
    offline_path = _caminho_offline_csv(base_dir)
    raw_bytes: Optional[bytes] = None
    fonte, erro = "nao_configurado", None

    if sheets_url:
        try:
            raw_bytes, fonte = (fetcher or _baixar_csv_sheets)(sheets_url), "google_sheets"
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            erro = f"Não foi possível baixar do Google Sheets: {exc}"
            if offline_path.is_file():
                raw_bytes, fonte = offline_path.read_bytes(), "csv_offline"
    elif offline_path.is_file():
        raw_bytes, fonte = offline_path.read_bytes(), "csv_offline"

    if raw_bytes is None:
        return SheetsSyncResult(ok=not bool(erro), fonte=fonte, sheets_url=sheets_url, erro=erro)

    leads, colunas = parsear_csv_leads(raw_bytes)
    cruzados = cruzar_leads_com_workspace(leads, base_dir=base_dir)
    return SheetsSyncResult(
        ok=True,
        fonte=fonte,
        sheets_url=sheets_url,
        total_leads=len(cruzados),
        total_ja_salvos=sum(1 for item in cruzados if item.ja_salvo),
        colunas_detectadas=colunas,
        lotes_disponiveis=extrair_lotes_disponiveis(cruzados),
        leads=cruzados,
        erro=erro,
    )


def importar_lead_para_workspace(
    lead: SheetLead,
    *,
    base_dir: Path = BASE_DIR,
    resolver_remoto: bool = True,
    cep_lookup: Optional[Callable[[str], Optional[LocalizacaoMaps]]] = None,
    coord_lookup: Optional[Callable[[float, float], Optional[LocalizacaoMaps]]] = None,
) -> tuple[str, bool]:
    """Cria pasta local `inputs/<slug>/` para o lead sem NUNCA sobrescrever cliente existente.

    Retorna `(slug, criado)` onde `criado=False` significa que o cliente já existia localmente.
    """
    existentes = listar_clientes(base_dir=base_dir)
    for cli in existentes:
        if cli.lead_source_id and cli.lead_source_id == lead.lead_source_id:
            return cli.slug, False

    slug = lead.slug_sugerido
    paths = resolver_caminhos_cliente(slug, base_dir=base_dir)
    if paths.dados_path.is_file():
        return slug, False

    loc = resolver_localizacao_maps(
        endereco=lead.endereco,
        cidade=lead.cidade,
        uf=lead.uf,
        bairro=lead.bairro,
        link_maps=lead.link_maps,
        resolver_remoto=resolver_remoto,
        cep_lookup=cep_lookup,
        coord_lookup=coord_lookup,
    )
    cidade = loc.cidade if len(loc.cidade) >= 2 else "A definir"
    uf = loc.uf if len(loc.uf) == 2 else (lead.uf if len(lead.uf) == 2 else "SP")
    bairro = loc.bairro if len(loc.bairro) >= 2 else "A definir"
    endereco = (
        lead.endereco
        if len(lead.endereco) >= 8
        else (loc.endereco if len(loc.endereco) >= 8 else f"{bairro}, {cidade} - {uf}")
    )
    whatsapp = lead.whatsapp_e164 or "5511999999999"
    servicos = list(_SERVICOS_PADRAO_NICHO.get(lead.nicho, _SERVICOS_PADRAO_NICHO["serralheria"]))
    if lead.subnicho and lead.subnicho.lower() not in ("serralheria geral", "geral"):
        servicos = [lead.subnicho, *[s for s in servicos if s.lower() != lead.subnicho.lower()]][:4]

    facts = ClientFacts(
        slug=slug,
        nicho=lead.nicho,
        nome_empresa=lead.nome[:60],
        whatsapp_e164=whatsapp,
        telefone_exibicao=formatar_telefone_exibicao(lead.whatsapp_e164, lead.telefone_bruto),
        cidade=cidade,
        uf=uf,
        bairro=bairro,
        endereco_completo=endereco,
        cep=loc.cep or None,
        latitude=loc.latitude,
        longitude=loc.longitude,
        horario_funcionamento="Seg a Sex 08h às 18h",
        nota_google=lead.nota_google,
        total_avaliacoes=lead.total_avaliacoes,
        servicos_brutos=servicos,
        observacoes_dono=lead.observacoes or None,
        modo_demonstracao=True,
        motor_visual="v3_modular",
        link_maps=lead.link_maps or None,
        lead_source_id=lead.lead_source_id,
    )
    salvar_cliente(slug, facts, base_dir=base_dir)
    return slug, True

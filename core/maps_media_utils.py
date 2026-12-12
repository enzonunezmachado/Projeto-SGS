"""Utilitários puros de URL, orientação e conversão WebP do coletor Google Maps (Fase 1)."""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Literal, Optional

from PIL import Image, ImageOps, UnidentifiedImageError

Orientation = Literal["horizontal", "vertical", "quadrada"]

DEFAULT_MAX_FOTOS = 48
MAX_FOTOS_COLETA = 60
MAX_FOTOS_SELECAO = 12
DEFAULT_HD_WIDTH = 1600
MIN_PHOTO_SIDE_PX = 200
HERO_MIN_WIDTH_PX = 1000
HERO_MAX_WIDTH_PX = 1600
GALLERY_MAX_WIDTH_PX = 1200
WEBP_QUALITY = 82

_ALLOWED_MAPS_HOSTS = frozenset(
    {
        "maps.app.goo.gl",
        "goo.gl",
        "g.page",
        "maps.google.com",
        "maps.google.com.br",
        "www.google.com",
        "google.com",
        "www.google.com.br",
        "google.com.br",
    }
)
_ALLOWED_IMAGE_HOST_SUFFIXES = (".googleusercontent.com", ".ggpht.com")
_CSS_URL_RE = re.compile(r'url\(["\']?(.*?)["\']?\)', re.IGNORECASE)
_SIZE_SUFFIX_RE = re.compile(r"=[a-zA-Z0-9_-]+$")
_TINY_SIZE_RE = re.compile(r"=[ws](\d+)", re.IGNORECASE)
_AVATAR_PATH_RE = re.compile(r"/a(?:-[^/]+)?/|default_user|no_photo", re.IGNORECASE)


@dataclass(frozen=True)
class MapsPhotoInfo:
    """Metadados de uma foto baixada do Google Maps para escolha segura no painel."""

    filename: str
    rel_path: str
    width: int
    height: int
    orientation: Orientation
    adequada_hero: bool
    sugerida_hero: bool = False
    source_url: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class MapsReviewInfo:
    """Avaliação real capturada do perfil público do Google Maps (4 ou 5 estrelas)."""

    autor: str
    nota: int
    texto: str
    data_relativa: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class MapsPlaceDetails:
    """Dados complementares extraídos em modo best-effort na mesma abertura do Maps."""

    nome: Optional[str] = None
    endereco: Optional[str] = None
    telefone: Optional[str] = None
    horario: Optional[str] = None
    nota_google: Optional[float] = None
    total_avaliacoes: Optional[int] = None
    avaliacoes: list[MapsReviewInfo] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class MapsCollectionResult:
    """Resultado completo e não-bloqueante da coleta do Google Maps."""

    ok: bool
    url_original: str
    url_final: str
    fotos: list[MapsPhotoInfo] = field(default_factory=list)
    hero_sugerido: Optional[str] = None
    dados_negocio: MapsPlaceDetails = field(default_factory=MapsPlaceDetails)
    erro: Optional[str] = None
    avisos: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class FinalizedMediaResult:
    """Arquivos finais `.webp` gravados na pasta do cliente após seleção no painel."""

    hero_arquivo: Optional[str]
    galeria_arquivos: list[str]
    descartadas: list[str] = field(default_factory=list)


def validar_url_maps(url: str) -> str:
    """Valida que a URL pertence ao Google Maps (proteção contra SSRF e entradas inválidas)."""
    limpa = (url or "").strip()
    if not limpa or any(ch.isspace() for ch in limpa):
        raise ValueError("URL do Google Maps vazia ou inválida.")

    parsed = urllib.parse.urlsplit(limpa)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Informe um link completo iniciando com https:// do Google Maps.")

    host = parsed.hostname.lower().rstrip(".")
    eh_host_google = host in _ALLOWED_MAPS_HOSTS or (
        host.startswith("maps.google.") and len(host) <= 32
    )
    if not eh_host_google:
        raise ValueError(f"Domínio não suportado para coleta do Maps: '{host}'.")

    if host in ("google.com", "www.google.com", "google.com.br", "www.google.com.br"):
        if not (parsed.path.startswith("/maps") or parsed.path.startswith("/search")):
            raise ValueError("Use um link direto do Google Maps (/maps ou maps.app.goo.gl).")

    return limpa


def extrair_url_bruta(valor: str) -> Optional[str]:
    """Extrai URL limpa de atributos `src` ou `style=\"background-image: url(...)\"`."""
    texto = (valor or "").strip()
    if not texto:
        return None
    m = _CSS_URL_RE.search(texto)
    if m:
        texto = m.group(1).strip()
    texto = texto.strip('"\' ')
    if texto.startswith("//"):
        texto = "https:" + texto
    return texto if texto.startswith(("http://", "https://")) else None


def eh_url_foto_maps_valida(url: str) -> bool:
    """Filtra apenas fotos reais de `googleusercontent.com` / `ggpht.com`, ignorando ícones e avatares."""
    limpa = extrair_url_bruta(url)
    if not limpa:
        return False
    parsed = urllib.parse.urlsplit(limpa)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False

    host = parsed.hostname.lower().rstrip(".")
    if not any(host == s.lstrip(".") or host.endswith(s) for s in _ALLOWED_IMAGE_HOST_SUFFIXES):
        return False
    if _AVATAR_PATH_RE.search(parsed.path):
        return False

    match_size = _TINY_SIZE_RE.search(parsed.path)
    if match_size and int(match_size.group(1)) <= 64:
        return False

    return len(parsed.path) > 12


def chave_deduplicacao_foto(url: str) -> str:
    """Gera chave canônica ignorando parâmetros de tamanho (`=w400-h300`) e query string."""
    limpa = extrair_url_bruta(url) or ""
    parsed = urllib.parse.urlsplit(limpa)
    caminho_base = _SIZE_SUFFIX_RE.sub("", parsed.path)
    return f"{(parsed.hostname or '').lower()}{caminho_base}"


def normalizar_url_foto_hd(url: str, largura: int = DEFAULT_HD_WIDTH) -> str:
    """Reescreve o sufixo de resolução da imagem do Google para alta definição (`=w1600`)."""
    limpa = extrair_url_bruta(url)
    if not limpa:
        raise ValueError("URL de imagem inválida.")
    parsed = urllib.parse.urlsplit(limpa)
    caminho_sem_tam = _SIZE_SUFFIX_RE.sub("", parsed.path)
    novo_caminho = f"{caminho_sem_tam}=w{max(400, int(largura))}"
    return urllib.parse.urlunsplit(("https", parsed.netloc, novo_caminho, "", ""))


def deduplicar_e_normalizar_urls(
    urls: Iterable[str],
    *,
    limite: int = DEFAULT_MAX_FOTOS,
    largura: int = DEFAULT_HD_WIDTH,
) -> list[str]:
    """Filtra URLs válidas de fotos do Maps, remove duplicatas e normaliza para `=w1600`."""
    vistas: set[str] = set()
    resultado: list[str] = []
    teto = max(1, min(MAX_FOTOS_COLETA, int(limite)))
    for raw in urls:
        limpa = extrair_url_bruta(raw)
        if not limpa or not eh_url_foto_maps_valida(limpa):
            continue
        chave = chave_deduplicacao_foto(limpa)
        if chave in vistas:
            continue
        vistas.add(chave)
        resultado.append(normalizar_url_foto_hd(limpa, largura=largura))
        if len(resultado) >= teto:
            break
    return resultado


def classificar_orientacao(width: int, height: int) -> Orientation:
    """Classifica imagem em `horizontal`, `vertical` ou `quadrada`."""
    if width <= 0 or height <= 0:
        raise ValueError("Dimensões da imagem devem ser positivas.")
    proporcao = width / float(height)
    if proporcao >= 1.10:
        return "horizontal"
    if proporcao <= 0.90:
        return "vertical"
    return "quadrada"


def analisar_foto_local(
    caminho: Path,
    *,
    rel_prefix: str = "raw_maps",
    source_url: str = "",
) -> Optional[MapsPhotoInfo]:
    """Lê dimensões reais (com EXIF) de uma foto baixada e avalia aptidão para Capa (Hero)."""
    if not caminho.is_file():
        return None
    try:
        with Image.open(caminho) as img:
            corrigida = ImageOps.exif_transpose(img)
            w, h = int(corrigida.width), int(corrigida.height)
    except (UnidentifiedImageError, OSError):
        return None

    if min(w, h) < MIN_PHOTO_SIDE_PX:
        return None

    orientacao = classificar_orientacao(w, h)
    proporcao = w / float(h)
    adequada_hero = orientacao == "horizontal" and w >= HERO_MIN_WIDTH_PX and (1.15 <= proporcao <= 2.5)
    rel = f"{rel_prefix.strip('/')}/{caminho.name}" if rel_prefix else caminho.name
    return MapsPhotoInfo(
        filename=caminho.name,
        rel_path=rel,
        width=w,
        height=h,
        orientation=orientacao,
        adequada_hero=adequada_hero,
        sugerida_hero=False,
        source_url=source_url,
    )


def marcar_melhor_hero(fotos: list[MapsPhotoInfo]) -> tuple[list[MapsPhotoInfo], Optional[str]]:
    """Marca automaticamente a foto horizontal de maior resolução como sugestão de Capa."""
    if not fotos:
        return [], None

    candidatas = [f for f in fotos if f.adequada_hero] or [f for f in fotos if f.orientation == "horizontal"]
    if not candidatas:
        return list(fotos), None

    vencedora = max(candidatas, key=lambda item: (item.width * item.height, item.width))
    atualizadas = [
        MapsPhotoInfo(
            filename=f.filename,
            rel_path=f.rel_path,
            width=f.width,
            height=f.height,
            orientation=f.orientation,
            adequada_hero=f.adequada_hero,
            sugerida_hero=(f.filename == vencedora.filename),
            source_url=f.source_url,
        )
        for f in fotos
    ]
    return atualizadas, vencedora.filename


def _resolver_arquivo_seguro(base_dir: Path, filename: str) -> Optional[Path]:
    limpo = (filename or "").strip()
    if not limpo or "/" in limpo or "\\" in limpo or ".." in limpo:
        return None
    base_res = base_dir.resolve()
    alvo = (base_res / limpo).resolve()
    if not alvo.is_relative_to(base_res) or not alvo.is_file():
        return None
    return alvo


def _converter_para_webp(origem: Path, destino: Path, *, max_width: int) -> bool:
    try:
        with Image.open(origem) as img:
            corrigida = ImageOps.exif_transpose(img).convert("RGB")
            if corrigida.width > max_width:
                proporcao = max_width / float(corrigida.width)
                nova_altura = max(1, round(corrigida.height * proporcao))
                corrigida = corrigida.resize((max_width, nova_altura), Image.Resampling.LANCZOS)
            destino.parent.mkdir(parents=True, exist_ok=True)
            corrigida.save(destino, format="WEBP", quality=WEBP_QUALITY, method=6)
        return destino.is_file() and destino.stat().st_size > 0
    except (UnidentifiedImageError, OSError):
        return False


def finalizar_fotos_selecionadas(
    raw_dir: Path,
    destino_dir: Path,
    *,
    hero_filename: Optional[str] = None,
    gallery_filenames: Optional[list[str]] = None,
    max_galeria: int = 12,
) -> FinalizedMediaResult:
    """Converte apenas as fotos escolhidas pelo operador para `.webp` otimizado na pasta do cliente."""
    destino_dir.mkdir(parents=True, exist_ok=True)
    descartadas: list[str] = []
    hero_salvo: Optional[str] = None

    if hero_filename:
        origem_hero = _resolver_arquivo_seguro(raw_dir, hero_filename)
        if origem_hero is not None:
            for antigo in destino_dir.glob("hero.*"):
                antigo.unlink(missing_ok=True)
            destino_hero = destino_dir / "hero.webp"
            if _converter_para_webp(origem_hero, destino_hero, max_width=HERO_MAX_WIDTH_PX):
                hero_salvo = destino_hero.name
            else:
                descartadas.append(hero_filename)
        else:
            descartadas.append(hero_filename)

    selecionadas_unicas: list[str] = []
    for nome in gallery_filenames or []:
        if nome and nome not in selecionadas_unicas:
            selecionadas_unicas.append(nome)
    if hero_filename and len(selecionadas_unicas) > 1:
        selecionadas_unicas = [n for n in selecionadas_unicas if n != hero_filename]

    limite = max(1, min(12, int(max_galeria)))
    galeria_salva: list[str] = []
    proximo_idx = 1
    for nome in selecionadas_unicas[:limite]:
        origem = _resolver_arquivo_seguro(raw_dir, nome)
        if origem is None:
            descartadas.append(nome)
            continue
        destino_gal = destino_dir / f"galeria_{proximo_idx:02d}.webp"
        if _converter_para_webp(origem, destino_gal, max_width=GALLERY_MAX_WIDTH_PX):
            galeria_salva.append(destino_gal.name)
            proximo_idx += 1
        else:
            descartadas.append(nome)

    return FinalizedMediaResult(
        hero_arquivo=hero_salvo,
        galeria_arquivos=galeria_salva,
        descartadas=descartadas,
    )

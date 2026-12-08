"""Compositor determinístico do Motor v3 (Seed, Cadeados, Anti-Frankenstein e Proibidos).

Sorteia receitas completas `DesignV3Config` 100% localmente (0 tokens de IA),
garantindo:
- Reprodutibilidade exata pelo `seed`.
- Respeito estrito aos cadeados (`travas`) escolhidos pelo operador.
- Trava técnica de resolução/fotos (`resolver_hero_v3`, ex.: >= 1200px para Hero Tela Cheia).
- Regras anti-Frankenstein (sem famílias repetidas em sequência nem excesso de blocos escuros).
- Filtro pela lista persistida de combinações banidas (`config/combinacoes_proibidas_v3.json`).
"""

from __future__ import annotations

import hashlib
import json
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from core.builder import BASE_DIR
from core.catalogo_v3 import (
    AVALIACOES_V3,
    GALERIAS_V3,
    HEADERS_V3,
    HEROES_V3,
    ORDEM_AVALIACOES_V3,
    ORDEM_GALERIAS_V3,
    ORDEM_HEADERS_V3,
    ORDEM_HEROES_V3,
    ORDEM_QUALIFICADORES_V3,
    ORDEM_RODAPES_V3,
    ORDEM_SERVICOS_V3,
    QUALIFICADORES_V3,
    RODAPES_V3,
    SERVICOS_V3,
    obter_avaliacoes_v3,
    obter_galeria_v3,
    obter_header_v3,
    obter_hero_v3,
    obter_qualificador_v3,
    obter_rodape_v3,
    obter_servicos_v3,
    resolver_hero_v3,
)
from core.dna import DNAS_V3, ORDEM_DNAS_V3
from core.schemas_v3 import (
    ORDENS_V3,
    AjustesV3,
    BlocosV3,
    DNAId,
    DesignV3Config,
    OrdemSecoesV3,
    TravaKeyV3,
)

PROIBIDOS_REL_PATH = Path("config") / "combinacoes_proibidas_v3.json"
ORDENS_VALIDAS_V3: tuple[OrdemSecoesV3, ...] = ("A", "B", "C")
_BLOCOS_SUPERFICIE_PROFUNDA = frozenset(
    {"hero_tela_cheia", "hero_cartao_flutuante", "avaliacoes_faixa_citacao"}
)
_FAMILIAS_CARROSSEL = frozenset({"carrossel_servicos", "carrossel_horizontal", "faixa_cinema"})
_CAMPOS_REGRA_PROIBIDA = (
    "dna",
    "header",
    "hero",
    "servicos",
    "galeria",
    "avaliacoes",
    "qualificador",
    "rodape",
    "ordem",
)


def _caminho_proibidos(base_dir: Path = BASE_DIR) -> Path:
    return Path(base_dir) / PROIBIDOS_REL_PATH


def carregar_proibidos_v3(base_dir: Path = BASE_DIR) -> list[dict[str, Any]]:
    """Carrega a lista de combinações banidas no QA (retorna [] se ausente)."""
    path = _caminho_proibidos(base_dir)
    if not path.is_file():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if isinstance(raw, dict) and isinstance(raw.get("proibidos"), list):
        return [item for item in raw["proibidos"] if isinstance(item, dict)]
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, dict)]
    return []


def _salvar_proibidos_v3(itens: list[dict[str, Any]], base_dir: Path = BASE_DIR) -> None:
    path = _caminho_proibidos(base_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    payload = {"versao": 1, "proibidos": itens}
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def banir_combinacao_v3(
    regra: dict[str, Any],
    *,
    base_dir: Path = BASE_DIR,
    motivo: str = "",
) -> dict[str, Any]:
    """Registra uma tupla/combinação banida para nunca mais aparecer nos sorteios."""
    limpa: dict[str, Any] = {}
    for campo in _CAMPOS_REGRA_PROIBIDA:
        val = str(regra.get(campo) or "").strip()
        if val:
            limpa[campo] = val
    if not limpa:
        raise ValueError("Informe ao menos um critério (DNA ou bloco) para banir a combinação.")

    assinatura = json.dumps(limpa, sort_keys=True, ensure_ascii=False)
    regra_id = hashlib.sha256(assinatura.encode("utf-8")).hexdigest()[:12]

    existentes = carregar_proibidos_v3(base_dir)
    for item in existentes:
        if item.get("id") == regra_id:
            return item

    registro = {
        "id": regra_id,
        **limpa,
        "motivo": (motivo or "").strip()[:160],
        "criado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    existentes.append(registro)
    _salvar_proibidos_v3(existentes, base_dir=base_dir)
    return registro


def remover_proibido_v3(regra_id: str, *, base_dir: Path = BASE_DIR) -> bool:
    """Remove uma regra da lista de combinações proibidas pelo ID."""
    existentes = carregar_proibidos_v3(base_dir)
    filtrados = [item for item in existentes if item.get("id") != regra_id]
    if len(filtrados) == len(existentes):
        return False
    _salvar_proibidos_v3(filtrados, base_dir=base_dir)
    return True


def _valores_design(design: DesignV3Config) -> dict[str, str]:
    return {
        "dna": design.dna,
        "ordem": design.ordem,
        "header": obter_header_v3(design.blocos.header).id,
        "hero": obter_hero_v3(design.blocos.hero).id,
        "servicos": obter_servicos_v3(design.blocos.servicos).id,
        "galeria": obter_galeria_v3(design.blocos.galeria).id,
        "avaliacoes": obter_avaliacoes_v3(design.blocos.avaliacoes).id,
        "qualificador": obter_qualificador_v3(design.blocos.qualificador).id,
        "rodape": obter_rodape_v3(design.blocos.rodape).id,
    }


def combinacao_eh_proibida(
    design: DesignV3Config,
    proibidos: list[dict[str, Any]],
) -> bool:
    """Retorna True se o design casar com qualquer regra banida."""
    if not proibidos:
        return False
    vals = _valores_design(design)
    for regra in proibidos:
        chaves = [c for c in _CAMPOS_REGRA_PROIBIDA if regra.get(c)]
        if chaves and all(vals.get(c) == str(regra[c]).strip() for c in chaves):
            return True
    return False


def _familia_por_secao(design: DesignV3Config, secao: str) -> Optional[str]:
    if secao == "hero":
        return obter_hero_v3(design.blocos.hero).familia_layout
    if secao == "services":
        return obter_servicos_v3(design.blocos.servicos).familia_layout
    if secao == "gallery":
        return obter_galeria_v3(design.blocos.galeria).familia_layout
    if secao == "reviews":
        return obter_avaliacoes_v3(design.blocos.avaliacoes).familia_layout
    if secao == "qualifier":
        return obter_qualificador_v3(design.blocos.qualificador).familia_layout
    if secao == "location_footer":
        return obter_rodape_v3(design.blocos.rodape).familia_layout
    return None


def validar_anti_frankenstein(
    design: DesignV3Config,
    *,
    hero_image_abs: Optional[Path] = None,
    qtd_fotos_galeria: int = 0,
    validar_midia_hero: bool = True,
) -> tuple[bool, Optional[str]]:
    """Valida harmonia estrutural e travas de mídia da composição v3."""
    hero_spec = obter_hero_v3(design.blocos.hero)
    if validar_midia_hero:
        hres = resolver_hero_v3(
            hero_spec.id,
            hero_image_abs=hero_image_abs,
            qtd_fotos_galeria=qtd_fotos_galeria,
            dna_id=design.dna,
        )
        if hres.rebaixado:
            return False, f"hero_incompativel:{hres.motivo_rebaixamento}"

    # Evita duplicar família mosaico entre Hero e Galeria na mesma página
    gal_spec = obter_galeria_v3(design.blocos.galeria)
    if hero_spec.familia_layout == "mosaico_obra" and gal_spec.familia_layout == "mosaico_obra":
        return False, "duplo_mosaico_hero_galeria"

    # Verifica blocos consecutivos na ordem ativa (família igual ou duplo carrossel)
    ordem_secs = ORDENS_V3.get(design.ordem, ORDENS_V3["A"])
    familias_visiveis = [
        (sec, _familia_por_secao(design, sec))
        for sec in ordem_secs
        if _familia_por_secao(design, sec) is not None
    ]
    for idx in range(len(familias_visiveis) - 1):
        _, fam_a = familias_visiveis[idx]
        _, fam_b = familias_visiveis[idx + 1]
        if fam_a == fam_b:
            return False, f"familia_consecutiva:{fam_a}"
        if fam_a in _FAMILIAS_CARROSSEL and fam_b in _FAMILIAS_CARROSSEL:
            return False, "duplo_carrossel_consecutivo"

    # Evita excesso de blocos de superfície profunda juntos (Hero profundo + Bento + Citação profunda)
    profundos = 0
    if hero_spec.id in _BLOCOS_SUPERFICIE_PROFUNDA:
        profundos += 1
    if obter_avaliacoes_v3(design.blocos.avaliacoes).id in _BLOCOS_SUPERFICIE_PROFUNDA:
        profundos += 1
    if obter_servicos_v3(design.blocos.servicos).id == "servicos_bento":
        profundos += 1
    if profundos >= 3:
        return False, "excesso_superficie_profunda"

    return True, None


def _heroes_elegiveis(
    dna_id: str,
    hero_image_abs: Optional[Path],
    qtd_fotos_galeria: int,
    validar_midia: bool,
) -> list[str]:
    if not validar_midia:
        return list(ORDEM_HEROES_V3)
    ok: list[str] = []
    for hid in ORDEM_HEROES_V3:
        hres = resolver_hero_v3(
            hid,
            hero_image_abs=hero_image_abs,
            qtd_fotos_galeria=qtd_fotos_galeria,
            dna_id=dna_id,
        )
        if not hres.rebaixado:
            ok.append(hid)
    return ok or ["hero_dividido", "hero_tipografico"]


def sortear_design_v3(
    *,
    seed: int,
    design_atual: Optional[DesignV3Config] = None,
    travas: Optional[list[TravaKeyV3]] = None,
    hero_image_abs: Optional[Path] = None,
    qtd_fotos_galeria: int = 0,
    proibidos: Optional[list[dict[str, Any]]] = None,
    dna_forcado: Optional[DNAId] = None,
    validar_midia_hero: bool = True,
) -> DesignV3Config:
    """Sorteia uma receita completa determinística respeitando travas, mídia e regras."""
    base = design_atual or DesignV3Config()
    travas_set = set(travas if travas is not None else base.travas)
    lista_proibidos = proibidos or []
    seed_limpo = max(0, min(999_999_999, int(seed)))

    melhor_fallback: Optional[DesignV3Config] = None

    for tentativa in range(48):
        rng = random.Random(seed_limpo + tentativa * 7919)

        dna_id: DNAId = (
            base.dna
            if "dna" in travas_set
            else (dna_forcado if dna_forcado in DNAS_V3 else rng.choice(ORDEM_DNAS_V3))  # type: ignore[assignment]
        )
        ordem_sel: OrdemSecoesV3 = (
            base.ordem if "ordem" in travas_set else rng.choice(ORDENS_VALIDAS_V3)
        )
        header_id = (
            obter_header_v3(base.blocos.header).id
            if "header" in travas_set
            else rng.choice(ORDEM_HEADERS_V3)
        )
        heroes_ok = _heroes_elegiveis(dna_id, hero_image_abs, qtd_fotos_galeria, validar_midia_hero)
        hero_id = (
            obter_hero_v3(base.blocos.hero).id
            if "hero" in travas_set
            else rng.choice(heroes_ok)
        )
        servicos_id = (
            obter_servicos_v3(base.blocos.servicos).id
            if "servicos" in travas_set
            else rng.choice(ORDEM_SERVICOS_V3)
        )
        galeria_id = (
            obter_galeria_v3(base.blocos.galeria).id
            if "galeria" in travas_set
            else rng.choice(ORDEM_GALERIAS_V3)
        )
        avaliacoes_id = (
            obter_avaliacoes_v3(base.blocos.avaliacoes).id
            if "avaliacoes" in travas_set
            else rng.choice(ORDEM_AVALIACOES_V3)
        )
        qualificador_id = (
            obter_qualificador_v3(base.blocos.qualificador).id
            if "qualificador" in travas_set
            else rng.choice(ORDEM_QUALIFICADORES_V3)
        )
        rodape_id = (
            obter_rodape_v3(base.blocos.rodape).id
            if "rodape" in travas_set
            else rng.choice(ORDEM_RODAPES_V3)
        )

        candidato = DesignV3Config(
            dna=dna_id,
            seed=seed_limpo,
            logo_modo=base.logo_modo,
            blocos=BlocosV3(
                header=header_id,
                hero=hero_id,
                servicos=servicos_id,
                galeria=galeria_id,
                avaliacoes=avaliacoes_id,
                qualificador=qualificador_id,
                rodape=rodape_id,
            ),
            ordem=ordem_sel,
            ajustes=AjustesV3(
                imagem_lado=rng.choice(("direita", "esquerda")),
                alinhamento_titulo=rng.choice(("esquerda", "centro")),
                densidade=rng.choice(("normal", "compacta")),
            ),
            travas=sorted(travas_set),  # type: ignore[arg-type]
        )

        if melhor_fallback is None:
            melhor_fallback = candidato

        if combinacao_eh_proibida(candidato, lista_proibidos):
            continue
        ok_af, _ = validar_anti_frankenstein(
            candidato,
            hero_image_abs=hero_image_abs,
            qtd_fotos_galeria=qtd_fotos_galeria,
            validar_midia_hero=validar_midia_hero and ("hero" not in travas_set),
        )
        if ok_af:
            return candidato

    return melhor_fallback or base


def resumir_receita_v3(design: DesignV3Config) -> dict[str, Any]:
    """Serializa metadados legíveis de um `DesignV3Config` para exibição no painel."""
    dna = DNAS_V3[design.dna]
    h = obter_header_v3(design.blocos.header)
    hr = obter_hero_v3(design.blocos.hero)
    srv = obter_servicos_v3(design.blocos.servicos)
    gal = obter_galeria_v3(design.blocos.galeria)
    av = obter_avaliacoes_v3(design.blocos.avaliacoes)
    q = obter_qualificador_v3(design.blocos.qualificador)
    rod = obter_rodape_v3(design.blocos.rodape)
    return {
        "dna": dna.id,
        "dna_nome": dna.nome,
        "esquema": dna.esquema,
        "seed": design.seed,
        "ordem": design.ordem,
        "logo_modo": design.logo_modo,
        "travas": list(design.travas),
        "blocos": {
            "header": {"id": h.id, "nome": h.nome},
            "hero": {"id": hr.id, "nome": hr.nome},
            "servicos": {"id": srv.id, "nome": srv.nome},
            "galeria": {"id": gal.id, "nome": gal.nome},
            "avaliacoes": {"id": av.id, "nome": av.nome},
            "qualificador": {"id": q.id, "nome": q.nome},
            "rodape": {"id": rod.id, "nome": rod.nome},
        },
        "ajustes": design.ajustes.model_dump(mode="json"),
        "design_v3": design.model_dump(mode="json"),
    }


def gerar_cardapio_30_receitas(
    *,
    base_seed: int = 1001,
    total: int = 30,
    design_atual: Optional[DesignV3Config] = None,
    travas: Optional[list[TravaKeyV3]] = None,
    hero_image_abs: Optional[Path] = None,
    qtd_fotos_galeria: int = 0,
    proibidos: Optional[list[dict[str, Any]]] = None,
    validar_midia_hero: bool = True,
) -> list[dict[str, Any]]:
    """Sorteia `total` (30) receitas determinísticas, variadas e válidas em memória (0 tokens)."""
    seed_raiz = max(1, min(900_000_000, int(base_seed)))
    travas_set = set(travas if travas is not None else (design_atual.travas if design_atual else []))
    rng_dnas = random.Random(seed_raiz)

    # Garante distribuição equilibrada dos 4 DNAs em cada página de 6 cards
    fila_dnas: list[Optional[DNAId]] = []
    if "dna" not in travas_set:
        while len(fila_dnas) < total:
            bloco = list(ORDEM_DNAS_V3)
            rng_dnas.shuffle(bloco)
            fila_dnas.extend(bloco)
    else:
        fila_dnas = [None] * total

    vistos: set[tuple[str, ...]] = set()
    receitas: list[dict[str, Any]] = []

    for idx in range(total):
        dna_alvo = fila_dnas[idx]
        escolhido: Optional[DesignV3Config] = None
        for salto in range(16):
            seed_item = seed_raiz + (idx + 1) * 101 + salto * 3571
            cand = sortear_design_v3(
                seed=seed_item,
                design_atual=design_atual,
                travas=list(travas_set),  # type: ignore[arg-type]
                hero_image_abs=hero_image_abs,
                qtd_fotos_galeria=qtd_fotos_galeria,
                proibidos=proibidos,
                dna_forcado=dna_alvo,
                validar_midia_hero=validar_midia_hero,
            )
            chave = (
                cand.dna,
                cand.blocos.header,
                cand.blocos.hero,
                cand.blocos.servicos,
                cand.blocos.galeria,
                cand.ordem,
            )
            if chave not in vistos or salto == 15:
                vistos.add(chave)
                escolhido = cand
                break

        assert escolhido is not None
        item = resumir_receita_v3(escolhido)
        item["indice"] = idx + 1
        item["pagina"] = (idx // 6) + 1
        receitas.append(item)

    return receitas

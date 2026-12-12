"""Sanitização, validação estrita e truncamento limpo por palavra para SiteCopyAI."""

from __future__ import annotations

import copy
import re
from typing import Any

from core.schemas import ClientFacts, NicheConfig, SiteCopyAI

VALID_ICONS = (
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
)


def limpar_cerca_markdown(raw_text: str) -> str:
    """Remove cercas ```json ... ``` caso o modelo ou cópia manual as inclua."""
    texto = raw_text.strip()
    match = re.match(
        r"^```(?:json)?\s*\n?(.*?)\n?```$",
        texto,
        flags=re.DOTALL | re.IGNORECASE,
    )
    return match.group(1).strip() if match else texto


def truncar_por_palavra(texto: str, max_len: int) -> str:
    """Encurta texto no limite exato sem quebrar palavras no meio."""
    normalizado = " ".join(texto.split())
    if len(normalizado) <= max_len:
        return normalizado
    if max_len <= 0:
        return ""

    janela = normalizado[: max_len + 1]
    ultimo_espaco = janela.rfind(" ")
    if ultimo_espaco >= max(4, int(max_len * 0.55)):
        cortado = janela[:ultimo_espaco].rstrip(" ,;:-/—")
    else:
        cortado = normalizado[:max_len].rstrip(" ,;:-/—")

    return cortado if cortado else normalizado[:max_len]


def _ajustar_str(valor: Any, min_len: int, max_len: int, fallback: str) -> tuple[str, bool]:
    alterado = False
    if not isinstance(valor, str) or not valor.strip():
        texto = fallback
        alterado = True
    else:
        texto = " ".join(valor.split())

    if len(texto) > max_len:
        texto = truncar_por_palavra(texto, max_len)
        alterado = True

    if len(texto) < min_len:
        texto = truncar_por_palavra(fallback, max_len)
        alterado = True

    return texto, alterado


def _ajustar_lista_opcoes(
    valor: Any,
    min_items: int,
    max_items: int,
    fallbacks: list[str],
) -> tuple[list[str], bool]:
    alterado = False
    itens: list[str] = []
    if isinstance(valor, list):
        for raw in valor:
            if not isinstance(raw, str):
                alterado = True
                continue
            limpo = truncar_por_palavra(raw, 28)
            if limpo != raw.strip():
                alterado = True
            if 3 <= len(limpo) <= 28 and limpo not in itens:
                itens.append(limpo)
            else:
                alterado = True
    else:
        alterado = True

    for fb in fallbacks:
        if len(itens) >= min_items:
            break
        fb_limpo = truncar_por_palavra(fb, 28)
        if fb_limpo not in itens and len(fb_limpo) >= 3:
            itens.append(fb_limpo)
            alterado = True

    if len(itens) > max_items:
        itens = itens[:max_items]
        alterado = True

    return itens, alterado


def validar_copy_completa(payload: dict[str, Any], niche_config: NicheConfig) -> SiteCopyAI:
    """Valida schema Pydantic e garante que a paleta existe no nicho."""
    copy_obj = SiteCopyAI.model_validate(payload)
    if copy_obj.layout.paleta_preferida not in niche_config.paletas:
        chaves = ", ".join(niche_config.paletas.keys())
        raise ValueError(
            f"layout.paleta_preferida '{copy_obj.layout.paleta_preferida}' inválida; "
            f"use uma de: {chaves}"
        )
    return copy_obj


def sanitizar_payload(
    payload: dict[str, Any],
    facts: ClientFacts,
    niche_config: NicheConfig,
) -> tuple[dict[str, Any], bool]:
    """Garante conformidade de limites, ícones e chaves do nicho sem cortar palavras."""
    data = copy.deepcopy(payload)
    mudou = False

    def _set_str(container: dict[str, Any], key: str, min_l: int, max_l: int, fb: str) -> None:
        nonlocal mudou
        novo, chg = _ajustar_str(container.get(key), min_l, max_l, fb)
        container[key] = novo
        if chg:
            mudou = True

    layout = data.setdefault("layout", {})
    if layout.get("hero_variant") not in ("hero_split", "hero_dark", "hero_central"):
        layout["hero_variant"] = "hero_split"
        mudou = True
    if layout.get("services_variant") not in ("services_grid", "services_cards_photo"):
        layout["services_variant"] = "services_grid"
        mudou = True
    if layout.get("paleta_preferida") not in niche_config.paletas:
        layout["paleta_preferida"] = niche_config.paleta_padrao
        mudou = True

    seo = data.setdefault("seo", {})
    _set_str(seo, "title", 25, 60, f"{facts.nome_empresa} | {niche_config.nome_exibicao} em {facts.cidade}")
    _set_str(
        seo,
        "description",
        80,
        155,
        f"Orçamento organizado para {niche_config.nome_exibicao} em {facts.cidade} - {facts.uf}. "
        "Atendimento técnico sob medida com visita no local.",
    )

    hero = data.setdefault("hero", {})
    _set_str(hero, "eyebrow", 10, 38, f"Atendimento em {facts.cidade} - {facts.uf}")
    _set_str(hero, "headline", 20, 48, f"{niche_config.nome_exibicao} Sob Medida")
    _set_str(
        hero,
        "subheadline",
        55,
        135,
        f"Fabricação própria e medição técnica em {facts.cidade}. "
        "Organize seu pedido em 1 minuto antes de falar no WhatsApp.",
    )
    _set_str(hero, "cta_label", 12, 26, "Simular Orçamento Grátis")
    _set_str(data, "servicos_titulo", 12, 42, "Serviços com Fabricação Própria")

    barra = data.get("barra_confianca")
    if not isinstance(barra, list) or len(barra) < 3:
        barra = [
            {"valor": "Sob Medida", "rotulo": "Medição Técnica Local", "icone": "ruler"},
            {"valor": "100%", "rotulo": "Fabricação Própria", "icone": "wrench"},
            {"valor": "Garantia", "rotulo": "Estrutura e Acabamento", "icone": "shield-check"},
            {"valor": "Orçamento", "rotulo": "Rápido pelo WhatsApp", "icone": "clock"},
        ]
        mudou = True
    for idx, item in enumerate(barra[:4]):
        if not isinstance(item, dict):
            barra[idx] = {"valor": "Sob Medida", "rotulo": "Atendimento Técnico", "icone": "ruler"}
            item = barra[idx]
            mudou = True
        _set_str(item, "valor", 2, 14, "Sob Medida")
        _set_str(item, "rotulo", 5, 28, "Atendimento Técnico")
        if item.get("icone") not in VALID_ICONS:
            item["icone"] = "shield-check"
            mudou = True
    if len(barra) == 3:
        from core.fontes_v3 import garantir_quatro_itens_confianca

        completada = garantir_quatro_itens_confianca(barra[:3], facts, niche_config)
        barra = [m.model_dump(mode="json") for m in completada]
        mudou = True
    data["barra_confianca"] = barra[:4]

    servicos = data.get("servicos")
    if not isinstance(servicos, list) or len(servicos) < 3:
        base_srv = facts.servicos_brutos[:3]
        while len(base_srv) < 3:
            base_srv.append(f"Serviço Técnico {len(base_srv) + 1}")
        servicos = [
            {
                "titulo": s,
                "descricao": f"Execução completa de {s.lower()} com material reforçado e instalação agendada na região.",
                "destaque_tecnico": "Medição e garantia técnica",
                "icone": "wrench",
            }
            for s in base_srv
        ]
        mudou = True
    for idx, srv in enumerate(servicos[:6]):
        if not isinstance(srv, dict):
            servicos[idx] = {
                "titulo": "Projeto Sob Medida",
                "descricao": "Fabricação própria com material de alta durabilidade e instalação alinhada no local.",
                "destaque_tecnico": "Acabamento reforçado",
                "icone": "wrench",
            }
            srv = servicos[idx]
            mudou = True
        _set_str(srv, "titulo", 6, 34, "Serviço Sob Medida")
        _set_str(
            srv,
            "descricao",
            40,
            115,
            "Fabricação própria com medição técnica no local e instalação limpa com garantia.",
        )
        _set_str(srv, "destaque_tecnico", 8, 32, "Sob medida com garantia")
        if srv.get("icone") not in VALID_ICONS:
            srv["icone"] = "wrench"
            mudou = True
    data["servicos"] = servicos[:6]

    processo = data.get("como_trabalhamos")
    if not isinstance(processo, list) or len(processo) < 3:
        processo = [
            {"titulo": "1. Pedido Organizado", "descricao": "Você informa serviço, porte e bairro em poucos cliques sem perder tempo."},
            {"titulo": "2. Visita Técnica", "descricao": "Avaliamos o local e tiramos medidas exatas antes de fabricar a peça."},
            {"titulo": "3. Instalação Limpa", "descricao": "Entregamos no prazo combinado com acabamento alinhado e garantia."},
        ]
        mudou = True
    for idx, step in enumerate(processo[:4]):
        if not isinstance(step, dict):
            processo[idx] = {"titulo": f"{idx + 1}. Etapa Técnica", "descricao": "Atendimento organizado com conferência de medidas e prazo combinado."}
            step = processo[idx]
            mudou = True
        _set_str(step, "titulo", 6, 28, f"{idx + 1}. Etapa do Serviço")
        _set_str(step, "descricao", 30, 95, "Conferência técnica no local e execução conforme projeto aprovado.")
    data["como_trabalhamos"] = processo[:4]

    q = data.setdefault("qualificador", {})
    padrao_q = niche_config.qualificador_padrao
    _set_str(q, "titulo", 15, 44, "Monte seu Pedido em 1 Minuto")
    _set_str(q, "subtitulo", 35, 105, "Responda 3 passos rápidos para nossa equipe receber seu pedido já organizado.")
    _set_str(q, "etapa1_pergunta", 8, 42, "Qual serviço você precisa hoje?")
    op1, c1 = _ajustar_lista_opcoes(q.get("etapa1_opcoes"), 4, 6, padrao_q.etapa1_opcoes)
    q["etapa1_opcoes"] = op1
    _set_str(q, "etapa1_opcao_indeciso", 10, 40, padrao_q.etapa1_opcao_indeciso)
    _set_str(q, "etapa2_pergunta", 8, 42, "Qual o porte aproximado da obra?")
    op2, c2 = _ajustar_lista_opcoes(q.get("etapa2_opcoes"), 3, 4, padrao_q.etapa2_opcoes)
    q["etapa2_opcoes"] = op2
    _set_str(q, "etapa2_opcao_indeciso", 10, 40, padrao_q.etapa2_opcao_indeciso)
    _set_str(q, "etapa3_pergunta", 8, 42, "Em qual bairro será o atendimento?")
    _set_str(q, "cta_label", 12, 28, "Enviar Pedido no WhatsApp")
    mudou = mudou or c1 or c2

    faq_fb = [
        {"pergunta": "Vocês fazem visita técnica para tirar as medidas?", "resposta": "Sim. Após recebermos os dados iniciais pelo WhatsApp, agendamos a medição exata no local antes de fabricar."},
        {"pergunta": "Qual o prazo médio para entrega e instalação?", "resposta": "O prazo varia conforme o projeto e acabamento escolhidos, sendo sempre informado com clareza antes da aprovação."},
        {"pergunta": "Atendem também quando não sei a medida exata?", "resposta": "Sim. Basta marcar a opção de orientação técnica no qualificador que ajudamos a definir modelo e medidas."},
        {"pergunta": "Os serviços possuem garantia após a instalação?", "resposta": "Todos os projetos contam com garantia estrutural e de instalação conforme o material aplicado na obra."},
    ]
    faq = data.get("faq")
    if not isinstance(faq, list) or len(faq) < 4:
        faq = list(faq) if isinstance(faq, list) else []
        while len(faq) < 4:
            faq.append(faq_fb[len(faq)])
        mudou = True
    for idx, item in enumerate(faq[:6]):
        fb_item = faq_fb[idx % len(faq_fb)]
        if not isinstance(item, dict):
            faq[idx] = fb_item
            item = faq[idx]
            mudou = True
        _set_str(item, "pergunta", 15, 75, fb_item["pergunta"])
        _set_str(item, "resposta", 45, 220, fb_item["resposta"])
    data["faq"] = faq[:6]

    cta_final = data.setdefault("cta_final", {})
    _set_str(cta_final, "headline", 16, 46, "Pronto para Organizar seu Orçamento?")
    _set_str(
        cta_final,
        "subtext",
        40,
        110,
        f"Fale com a equipe de {facts.nome_empresa} e agende sua avaliação técnica em {facts.cidade}.",
    )
    _set_str(cta_final, "cta_label", 12, 26, "Falar com a Oficina")

    return data, mudou

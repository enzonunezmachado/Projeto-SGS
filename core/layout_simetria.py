"""Auditor puro (stdlib) de simetria de grades Tailwind e deduplicação de CTAs no header.

Permite validar matematicamente, direto no HTML renderizado do Motor v3, que:
1. Nenhum `<header>` possui botões/links duplicados para `#orcamento` nem rótulos repetidos.
2. Nenhuma grade marcada com `data-grid-simetrico` deixa células vazias (cards órfãos)
   em nenhum breakpoint (`base`, `sm`, `md`, `lg`), considerando inclusive `col-span-*`,
   `row-span-*` e elementos ocultos no celular (`hidden sm:block`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Optional

_BREAKPOINTS: tuple[str, ...] = ("base", "sm", "md", "lg")
_VOID_TAGS: frozenset[str] = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
)

_RE_GRID_COLS = re.compile(r"^(?:(sm|md|lg):)?grid-cols-(\d+)$")
_RE_COL_SPAN = re.compile(r"^(?:(sm|md|lg):)?col-span-(\d+)$")
_RE_ROW_SPAN = re.compile(r"^(?:(sm|md|lg):)?row-span-(\d+)$")
_RE_SHOW_BP = re.compile(r"^(sm|md|lg):(block|flex|grid|inline-block|inline-flex)$")


@dataclass(frozen=True)
class LinkHeaderInfo:
    """Representa um link `<a>` encontrado dentro de `<header>`."""

    href: str
    texto: str
    classes: tuple[str, ...]


@dataclass(frozen=True)
class RelatorioHeader:
    """Resultado da auditoria de links e CTAs dentro do primeiro `<header>`."""

    links: tuple[LinkHeaderInfo, ...]
    qtd_orcamento_href: int
    hrefs_duplicados: tuple[str, ...]
    textos_duplicados: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return (
            self.qtd_orcamento_href <= 1
            and not self.hrefs_duplicados
            and not self.textos_duplicados
        )


@dataclass(frozen=True)
class GradeCapturada:
    """Representa um container `[data-grid-simetrico]` e as classes de seus filhos diretos."""

    nome: str
    container_classes: tuple[str, ...]
    filhos_classes: tuple[tuple[str, ...], ...]


@dataclass(frozen=True)
class FalhaSimetriaGrade:
    """Descreve um buraco/célula vazia detectada em uma grade em um breakpoint."""

    nome_grade: str
    breakpoint: str
    colunas: int
    celulas_vazias: int
    detalhe: str


class _HeaderParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._in_header = False
        self._header_depth = 0
        self._current_link: Optional[tuple[str, tuple[str, ...]]] = None
        self._text_parts: list[str] = []
        self.links: list[LinkHeaderInfo] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if t == "header" and not self._in_header:
            self._in_header = True
            self._header_depth = 1
            return
        if not self._in_header:
            return
        if t not in _VOID_TAGS:
            self._header_depth += 1
        if t == "a":
            href = attr_map.get("href", "").strip()
            classes = tuple(c for c in attr_map.get("class", "").split() if c)
            self._current_link = (href, classes)
            self._text_parts = []

    def handle_data(self, data: str) -> None:
        if self._in_header and self._current_link is not None:
            self._text_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if not self._in_header:
            return
        t = tag.lower()
        if t == "a" and self._current_link is not None:
            href, classes = self._current_link
            texto = " ".join(" ".join(self._text_parts).split())
            self.links.append(LinkHeaderInfo(href=href, texto=texto, classes=classes))
            self._current_link = None
            self._text_parts = []
        if t not in _VOID_TAGS:
            self._header_depth -= 1
            if self._header_depth <= 0:
                self._in_header = False


class _GridSimetricoParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._depth = 0
        self._stack: list[tuple[int, str, tuple[str, ...], list[tuple[str, ...]]]] = []
        self.grades: list[GradeCapturada] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        classes = tuple(c for c in attr_map.get("class", "").split() if c)

        # Se este elemento é filho direto da grade ativa no topo da pilha, registra suas classes.
        if self._stack and self._depth == self._stack[-1][0]:
            self._stack[-1][3].append(classes)

        if t not in _VOID_TAGS:
            self._depth += 1
            if "data-grid-simetrico" in attr_map:
                nome = attr_map["data-grid-simetrico"].strip() or "sem_nome"
                self._stack.append((self._depth, nome, classes, []))

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in _VOID_TAGS:
            return
        if self._stack and self._depth == self._stack[-1][0]:
            _, nome, container_classes, filhos = self._stack.pop()
            self.grades.append(
                GradeCapturada(
                    nome=nome,
                    container_classes=container_classes,
                    filhos_classes=tuple(filhos),
                )
            )
        self._depth = max(0, self._depth - 1)


def auditar_header_html(html: str) -> RelatorioHeader:
    """Audita o `<header>` garantindo no máximo 1 CTA de orçamento e zero duplicidades."""
    parser = _HeaderParser()
    parser.feed(html)
    links = tuple(parser.links)

    qtd_orc = sum(1 for link in links if link.href == "#orcamento")
    hrefs_vistos: set[str] = set()
    hrefs_dup: list[str] = []
    textos_vistos: set[str] = set()
    textos_dup: list[str] = []

    for link in links:
        # Ignora link da marca (`#topo`) na checagem de texto caso seja logo só com imagem
        if link.href:
            if link.href in hrefs_vistos and link.href not in hrefs_dup:
                hrefs_dup.append(link.href)
            hrefs_vistos.add(link.href)
        chave_txt = link.texto.casefold()
        if chave_txt:
            if chave_txt in textos_vistos and link.texto not in textos_dup:
                textos_dup.append(link.texto)
            textos_vistos.add(chave_txt)

    return RelatorioHeader(
        links=links,
        qtd_orcamento_href=qtd_orc,
        hrefs_duplicados=tuple(hrefs_dup),
        textos_duplicados=tuple(textos_dup),
    )


def extrair_grades_simetricas(html: str) -> list[GradeCapturada]:
    """Extrai todas as grades marcadas com `data-grid-simetrico` do HTML."""
    parser = _GridSimetricoParser()
    parser.feed(html)
    return parser.grades


def _resolver_valor_cascata(
    classes: tuple[str, ...],
    regex: re.Pattern[str],
    breakpoint: str,
    padrao: int,
) -> int:
    valores: dict[str, int] = {}
    for cls in classes:
        m = regex.match(cls)
        if m:
            bp = m.group(1) or "base"
            valores[bp] = int(m.group(2))
    atual = padrao
    for bp in _BREAKPOINTS:
        if bp in valores:
            atual = valores[bp]
        if bp == breakpoint:
            break
    return atual


def _elemento_visivel_no_breakpoint(classes: tuple[str, ...], breakpoint: str) -> bool:
    visivel = True
    for bp in _BREAKPOINTS:
        if bp == "base" and "hidden" in classes:
            visivel = False
        for cls in classes:
            m = _RE_SHOW_BP.match(cls)
            if m and m.group(1) == bp:
                visivel = True
            elif cls == f"{bp}:hidden":
                visivel = False
        if bp == breakpoint:
            break
    return visivel


def simular_preenchimento_grade(
    colunas: int,
    spans_itens: list[tuple[int, int]],
) -> int:
    """Simula o algoritmo dense/standard de CSS Grid e retorna o total de células vazias.

    Cada item em `spans_itens` é `(col_span, row_span)`. Se todas as linhas ficarem
    100% preenchidas sem nenhum espaço sobrando, retorna `0`.
    """
    if colunas <= 1 or not spans_itens:
        return 0

    ocupado: list[list[bool]] = []

    def _garantir_linhas(qtd: int) -> None:
        while len(ocupado) < qtd:
            ocupado.append([False] * colunas)

    cursor_row = 0
    cursor_col = 0

    for raw_cspan, raw_rspan in spans_itens:
        cspan = max(1, min(raw_cspan, colunas))
        rspan = max(1, raw_rspan)

        # Encontra primeira posição (row, col) >= cursor onde o bloco (cspan x rspan) cabe
        while True:
            if cursor_col + cspan > colunas:
                cursor_row += 1
                cursor_col = 0
                continue
            _garantir_linhas(cursor_row + rspan)
            livre = True
            for dr in range(rspan):
                for dc in range(cspan):
                    if ocupado[cursor_row + dr][cursor_col + dc]:
                        livre = False
                        break
                if not livre:
                    break
            if livre:
                for dr in range(rspan):
                    for dc in range(cspan):
                        ocupado[cursor_row + dr][cursor_col + dc] = True
                cursor_col += cspan
                if cursor_col >= colunas:
                    cursor_row += 1
                    cursor_col = 0
                break
            cursor_col += 1

    # Remove linhas vazias extras no final (se houver)
    while ocupado and not any(ocupado[-1]):
        ocupado.pop()

    return sum(1 for linha in ocupado for celula in linha if not celula)


def auditar_simetria_grades_html(
    html: str,
    *,
    ignorar_mobile_swipe_base: bool = True,
) -> list[FalhaSimetriaGrade]:
    """Audita todas as grades `[data-grid-simetrico]` em todos os breakpoints (`base..lg`)."""
    falhas: list[FalhaSimetriaGrade] = []
    for grade in extrair_grades_simetricas(html):
        eh_mobile_swipe = "v3-mobile-swipe" in grade.container_classes
        for bp in _BREAKPOINTS:
            # Em `v3-mobile-swipe`, o breakpoint `base` (<640px) usa flex horizontal com scroll-snap.
            if bp == "base" and eh_mobile_swipe and ignorar_mobile_swipe_base:
                continue

            cols = _resolver_valor_cascata(grade.container_classes, _RE_GRID_COLS, bp, padrao=1)
            if cols <= 1:
                continue

            spans_visiveis: list[tuple[int, int]] = []
            for filho_cls in grade.filhos_classes:
                if not _elemento_visivel_no_breakpoint(filho_cls, bp):
                    continue
                cspan = _resolver_valor_cascata(filho_cls, _RE_COL_SPAN, bp, padrao=1)
                rspan = _resolver_valor_cascata(filho_cls, _RE_ROW_SPAN, bp, padrao=1)
                spans_visiveis.append((cspan, rspan))

            vazias = simular_preenchimento_grade(cols, spans_visiveis)
            if vazias > 0:
                falhas.append(
                    FalhaSimetriaGrade(
                        nome_grade=grade.nome,
                        breakpoint=bp,
                        colunas=cols,
                        celulas_vazias=vazias,
                        detalhe=(
                            f"Grade '{grade.nome}' em {bp} ({cols} colunas, {len(spans_visiveis)} itens, "
                            f"spans={spans_visiveis}) deixou {vazias} célula(s) vazia(s)."
                        ),
                    )
                )
    return falhas

"""Script temporário para gerar catalogo.html com todas as variações de blocos v3."""

from __future__ import annotations

import html
from pathlib import Path
from types import SimpleNamespace
from jinja2 import Environment, FileSystemLoader

BASE_DIR = Path(__file__).resolve().parent
BLOCOS_DIR = BASE_DIR / "blocos"
SAIDA_HTML = BASE_DIR / "catalogo.html"

CATEGORIAS = [
    (
        "Headers",
        [
            ("header_barra_info", "v3/headers/header_barra_info.html"),
            ("header_centralizado", "v3/headers/header_centralizado.html"),
            ("header_classico", "v3/headers/header_classico.html"),
        ],
    ),
    (
        "Heroes",
        [
            ("hero_cartao_flutuante", "v3/heroes/hero_cartao_flutuante.html"),
            ("hero_dividido", "v3/heroes/hero_dividido.html"),
            ("hero_mosaico_obra", "v3/heroes/hero_mosaico_obra.html"),
            ("hero_tela_cheia", "v3/heroes/hero_tela_cheia.html"),
            ("hero_tipografico", "v3/heroes/hero_tipografico.html"),
        ],
    ),
    (
        "Seções de Serviços",
        [
            ("servicos_abas", "v3/servicos/servicos_abas.html"),
            ("servicos_bento", "v3/servicos/servicos_bento.html"),
            ("servicos_carrossel", "v3/servicos/servicos_carrossel.html"),
            ("servicos_grade", "v3/servicos/servicos_grade.html"),
            ("servicos_lista_numerada", "v3/servicos/servicos_lista_numerada.html"),
        ],
    ),
    (
        "Footers",
        [
            ("rodape_compacto_direto", "v3/rodapes/rodape_compacto_direto.html"),
            ("rodape_mapa_dividido", "v3/rodapes/rodape_mapa_dividido.html"),
        ],
    ),
]


class _FlexLabels:
    def __init__(self, **kwargs: str) -> None:
        self.__dict__.update(kwargs)

    def __getattr__(self, name: str) -> str:
        return name.replace("_", " ").capitalize()


def _dados_ficticios() -> dict:
    facts = SimpleNamespace(
        nome_empresa="Serralheria Aço Forte",
        cidade="Campinas - SP",
        bairro="Jardim Chapadão",
        endereco="Av. Andrade Neves, 1420 - Campinas, SP",
        telefone="(19) 3241-8890",
        whatsapp="5519998765432",
        horario_atendimento="Seg a Sex: 08h às 18h · Sáb: 08h às 12h",
        nota_google=4.9,
        total_avaliacoes=148,
        anos_experiencia=15,
        instagram_url="https://instagram.com/serralheriaacoforte",
        facebook_url="https://facebook.com/serralheriaacoforte",
        google_maps_url="https://maps.google.com/?q=Campinas+SP",
        logo_modo="texto",
        logo_tamanho="medio",
    )

    copy = SimpleNamespace(
        hero_badge="Atendimento em Campinas e Região",
        hero_titulo="Portões, Estruturas Metálicas e Coberturas Sob Medida",
        hero_subtitulo="Fabricação própria com aço galvanizado, pintura eletrostática e garantia de 5 anos na instalação.",
        hero_cta_texto="Solicitar Orçamento",
        hero=SimpleNamespace(
            badge="Atendimento em Campinas e Região",
            titulo="Portões, Estruturas Metálicas e Coberturas Sob Medida",
            subtitulo="Fabricação própria com aço galvanizado, pintura eletrostática e garantia de 5 anos na instalação.",
            cta_texto="Solicitar Orçamento",
        ),
        servicos_titulo="Nossos Serviços em Serralheria",
        servicos_subtitulo="Soluções residenciais, comerciais e industriais com acabamento de alto padrão.",
        servicos=[
            SimpleNamespace(
                titulo="Portões Automáticos",
                descricao="Basculantes, deslizantes e pivotantes com motor rápido e controle anticlonagem.",
                destaque="Mais pedido",
                icone="shield",
            ),
            SimpleNamespace(
                titulo="Estruturas Metálicas",
                descricao="Mezaninos, galpões e reforços estruturais calculados para carga pesada.",
                destaque="Projeto técnico",
                icone="layers",
            ),
            SimpleNamespace(
                titulo="Coberturas e Toldos",
                descricao="Policarbonato alveolar, telha termoacústica e pergolados em aço.",
                destaque="Proteção UV",
                icone="sun",
            ),
            SimpleNamespace(
                titulo="Grades e Corrimãos",
                descricao="Guarda-corpos em aço inox ou ferro trabalhado dentro das normas de segurança.",
                destaque="Sob medida",
                icone="check",
            ),
        ],
        rodape_chamada="Precisa de um orçamento rápido para sua obra?",
        rodape_texto="Atendemos Campinas, Valinhos, Vinhedo e Paulínia com visita técnica sem compromisso.",
        cta_final=SimpleNamespace(
            titulo="Precisa de um orçamento rápido para sua obra?",
            subtitulo="Atendemos Campinas, Valinhos, Vinhedo e Paulínia com visita técnica sem compromisso.",
            texto_botao="Chamar no WhatsApp",
        ),
    )

    return {
        "facts": facts,
        "copy": copy,
        "niche": SimpleNamespace(
            slug="serralheria",
            nome_exibicao="Serralheria",
            cta_texto="Solicitar Orçamento",
            labels=_FlexLabels(
                servicos_titulo="Nossos Serviços em Serralheria",
                servicos_subtitulo="Soluções residenciais, comerciais e industriais com acabamento de alto padrão.",
                rodape_titulo="Fale com a Serralheria Aço Forte",
            ),
        ),
        "assets": SimpleNamespace(
            tem_logo=False,
            logo_webp="",
            logo_png="",
            hero_webp="https://picsum.photos/seed/serralheria-hero/1200/800",
            hero_jpg="https://picsum.photos/seed/serralheria-hero/1200/800",
            galeria=[
                "https://picsum.photos/seed/obra1/800/600",
                "https://picsum.photos/seed/obra2/800/600",
                "https://picsum.photos/seed/obra3/800/600",
                "https://picsum.photos/seed/obra4/800/600",
            ],
        ),
        "dna": "industrial",
        "tema": "claro",
        "logo_url": "",
        "hero_img_url": "https://picsum.photos/seed/serralheria-hero/1200/800",
        "galeria_urls": [
            "https://picsum.photos/seed/obra1/800/600",
            "https://picsum.photos/seed/obra2/800/600",
            "https://picsum.photos/seed/obra3/800/600",
            "https://picsum.photos/seed/obra4/800/600",
        ],
        "whatsapp_url": "https://wa.me/5519998765432?text=Ol%C3%A1%2C%20vim%20pelo%20cat%C3%A1logo!",
        "maps_embed_url": "https://maps.google.com/maps?q=Campinas%20SP&t=&z=14&ie=UTF8&iwloc=&output=embed",
        "ano_atual": 2026,
    }


def _envolver_srcdoc(fragmento_html: str) -> str:
    return f"""<!doctype html>
<html lang="pt-BR" data-dna="industrial">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <script src="https://cdn.tailwindcss.com"></script>
  <style>
    :root {{
      --cor-primaria: #1e3a8a;
      --cor-primaria-hover: #1e40af;
      --cor-secundaria: #f59e0b;
      --cor-fundo: #ffffff;
      --cor-superficie: #f8fafc;
      --cor-borda: #e2e8f0;
      --cor-texto: #0f172a;
      --cor-texto-suave: #475569;
      --cor-texto-sobre-primaria: #ffffff;
      --fonte-titulo: system-ui, -apple-system, sans-serif;
      --fonte-corpo: system-ui, -apple-system, sans-serif;
    }}
    body {{
      margin: 0;
      background: var(--cor-fundo);
      color: var(--cor-texto);
      font-family: var(--fonte-corpo);
    }}
  </style>
</head>
<body>
{fragmento_html}
</body>
</html>"""


def main() -> None:
    env = Environment(loader=FileSystemLoader(str(BLOCOS_DIR)), autoescape=False)
    ctx = _dados_ficticios()

    nav_links = []
    secoes_html = []

    for cat_nome, itens in CATEGORIAS:
        cards_html = []
        for bloco_id, tpl_path in itens:
            try:
                tpl = env.get_template(tpl_path)
                rendered = tpl.render(**ctx)
            except Exception as exc:
                rendered = f"<div style='padding:24px;color:#b91c1c;background:#fef2f2;font-family:monospace;'>Erro ao renderizar {html.escape(tpl_path)}: {html.escape(str(exc))}</div>"

            srcdoc_escaped = html.escape(_envolver_srcdoc(rendered), quote=True)
            nav_links.append(
                f'<a href="#bloco-{bloco_id}" class="nav-pill">{html.escape(bloco_id)}</a>'
            )
            cards_html.append(
                f"""
                <article class="bloco-card" id="bloco-{bloco_id}" data-bloco-id="{bloco_id}">
                  <div class="bloco-header">
                    <div>
                      <span class="bloco-cat">{html.escape(cat_nome)}</span>
                      <h3 class="bloco-id">{html.escape(bloco_id)}</h3>
                    </div>
                    <div class="veredito-grupo">
                      <button type="button" class="btn-v btn-aprovar" data-acao="Aprovar">Aprovar</button>
                      <button type="button" class="btn-v btn-ajustar" data-acao="Ajustar">Ajustar</button>
                      <input type="text" class="input-ajuste" placeholder="Nota curta de ajuste..." />
                      <button type="button" class="btn-v btn-lixo" data-acao="Lixo">Lixo</button>
                    </div>
                  </div>
                  <div class="iframe-wrap">
                    <iframe class="bloco-iframe" srcdoc="{srcdoc_escaped}" loading="lazy"></iframe>
                  </div>
                </article>
                """
            )

        secoes_html.append(
            f"""
            <section class="categoria-sec">
              <h2 class="categoria-titulo">{html.escape(cat_nome)}</h2>
              {"".join(cards_html)}
            </section>
            """
        )

    pagina = f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Catálogo de Blocos v3 — Projeto SGS</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: system-ui, -apple-system, sans-serif; background: #0f172a; color: #e2e8f0; }}
    .topbar {{
      position: sticky; top: 0; z-index: 50;
      background: #1e293b; border-bottom: 1px solid #334155;
      padding: 10px 16px; display: flex; flex-wrap: wrap; gap: 10px; align-items: center; justify-content: space-between;
    }}
    .topbar-pills {{ display: flex; flex-wrap: wrap; gap: 6px; max-width: 72vw; }}
    .nav-pill {{
      font-size: 11px; font-family: monospace; padding: 4px 8px; border-radius: 6px;
      background: #0f172a; color: #94a3b8; text-decoration: none; border: 1px solid #334155;
    }}
    .nav-pill:hover {{ color: #fff; border-color: #60a5fa; }}
    .topbar-acoes {{ display: flex; gap: 8px; align-items: center; }}
    .btn-top {{
      padding: 7px 12px; border-radius: 8px; border: 1px solid #475569;
      background: #334155; color: #fff; font-weight: 600; font-size: 13px; cursor: pointer;
    }}
    .btn-top.primary {{ background: #2563eb; border-color: #3b82f6; }}
    main {{ max-width: 1440px; margin: 0 auto; padding: 24px 16px 80px; }}
    .categoria-titulo {{ font-size: 22px; margin: 32px 0 14px; color: #f8fafc; border-bottom: 1px solid #334155; padding-bottom: 6px; }}
    .bloco-card {{ background: #1e293b; border: 1px solid #334155; border-radius: 12px; margin-bottom: 24px; overflow: hidden; }}
    .bloco-header {{
      padding: 12px 16px; display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between;
      background: #162032; border-bottom: 1px solid #334155;
    }}
    .bloco-cat {{ font-size: 11px; text-transform: uppercase; letter-spacing: .06em; color: #94a3b8; }}
    .bloco-id {{ margin: 2px 0 0; font-family: monospace; font-size: 16px; color: #38bdf8; }}
    .veredito-grupo {{ display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }}
    .btn-v {{
      padding: 6px 12px; border-radius: 6px; border: 1px solid #475569;
      background: #0f172a; color: #cbd5e1; font-size: 12px; font-weight: 600; cursor: pointer;
    }}
    .btn-v.ativo[data-acao="Aprovar"] {{ background: #16a34a; border-color: #22c55e; color: #fff; }}
    .btn-v.ativo[data-acao="Ajustar"] {{ background: #d97706; border-color: #f59e0b; color: #fff; }}
    .btn-v.ativo[data-acao="Lixo"] {{ background: #dc2626; border-color: #ef4444; color: #fff; }}
    .input-ajuste {{
      padding: 6px 10px; border-radius: 6px; border: 1px solid #475569;
      background: #0f172a; color: #f8fafc; font-size: 12px; width: 200px;
    }}
    .iframe-wrap {{ padding: 12px; background: #0b1120; display: flex; justify-content: center; }}
    .bloco-iframe {{ width: 100%; height: 520px; border: 1px solid #334155; border-radius: 8px; background: #fff; transition: width 0.2s ease; }}
    body.modo-mobile .bloco-iframe {{ width: 390px; }}
    .relatorio-box {{
      margin-top: 32px; background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 16px;
    }}
    .relatorio-box textarea {{
      width: 100%; min-height: 160px; margin-top: 10px; padding: 10px; border-radius: 8px;
      border: 1px solid #475569; background: #0f172a; color: #e2e8f0; font-family: monospace; font-size: 12px;
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-pills">{"".join(nav_links)}</div>
    <div class="topbar-acoes">
      <button type="button" id="btnViewport" class="btn-top">Modo: Desktop (100%)</button>
      <button type="button" id="btnCopiarTop" class="btn-top primary">Copiar Relatório</button>
    </div>
  </header>

  <main>
    {"".join(secoes_html)}
    <section class="relatorio-box">
      <button type="button" id="btnCopiarFim" class="btn-top primary">Copiar Relatório</button>
      <textarea id="relatorioSaida" readonly placeholder="Clique em Copiar Relatório para gerar o resumo..."></textarea>
    </section>
  </main>

  <script>
    const btnViewport = document.getElementById("btnViewport");
    btnViewport.addEventListener("click", () => {{
      const mobile = document.body.classList.toggle("modo-mobile");
      btnViewport.textContent = mobile ? "Modo: Celular (390px)" : "Modo: Desktop (100%)";
    }});

    document.querySelectorAll(".bloco-card").forEach((card) => {{
      const botoes = card.querySelectorAll(".btn-v");
      botoes.forEach((btn) => {{
        btn.addEventListener("click", () => {{
          botoes.forEach((b) => b.classList.remove("ativo"));
          btn.classList.add("ativo");
        }});
      }});
    }});

    function gerarRelatorio() {{
      const linhas = [];
      document.querySelectorAll(".bloco-card").forEach((card) => {{
        const id = card.dataset.blocoId;
        const ativo = card.querySelector(".btn-v.ativo");
        const veredito = ativo ? ativo.dataset.acao : "Sem veredito";
        const nota = card.querySelector(".input-ajuste").value.trim();
        linhas.push(nota && veredito === "Ajustar" ? `${{id}}: ${{veredito}} (${{nota}})` : `${{id}}: ${{veredito}}`);
      }});
      const texto = linhas.join("\\n");
      const out = document.getElementById("relatorioSaida");
      out.value = texto;
      if (navigator.clipboard) {{
        navigator.clipboard.writeText(texto).catch(() => {{}});
      }}
    }}

    document.getElementById("btnCopiarTop").addEventListener("click", gerarRelatorio);
    document.getElementById("btnCopiarFim").addEventListener("click", gerarRelatorio);
  </script>
</body>
</html>"""

    SAIDA_HTML.write_text(pagina, encoding="utf-8")
    print(f"Catálogo gerado em: {SAIDA_HTML}")


if __name__ == "__main__":
    main()

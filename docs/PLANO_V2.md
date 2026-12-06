# PLANO V2 — Projeto-SGS (Fábrica Modular de Sites Comerciais)

> **Status:** Roadmap oficial da V2 (aprovado após validação da V1 em produção com a Serralheria GL).
> **Regra de ouro:** Executar **uma Micro-Tarefa por vez**, mantendo **100% dos testes existentes verdes** (`python -m unittest discover -s tests`) e **todos os arquivos abaixo de 500 linhas**.

---

## Princípios Arquiteturais da V2

1. **Retrocompatibilidade total:** Todo campo novo em `ClientFacts`, `NicheConfig`, `SiteCopyAI` e `ResolvedTheme` entra como opcional com default seguro para não quebrar nenhum JSON nem nenhum dos 52 testes da V1.
2. **Zero invenção de fatos:** A IA nunca inventa telefone, endereço, nota, avaliações ou anos de experiência. O `intake_parser.py` gera apenas rascunhos revisáveis pelo operador e normaliza telefones/cores via regex determinístico em Python.
3. **CSS leve por cliente:** O Tailwind CLI escaneia exclusivamente o `index.html` renderizado de cada site (`source(none)` + `@source`), mantendo `styles.css` enxuto mesmo com dezenas de presets/templates.
4. **Simplicidade operacional (zero overengineering):** Dashboard Web local em Python (`FastAPI` + Jinja2 + HTML/Vanilla JS, sem React/Node build e sem banco SQL — metadados em `inputs/<slug>/meta.json`).

---

## Painel de Progresso V2

- [x] **MT 0.1** — Correção de bugs silenciosos da V1 + Tailwind escaneando por site
- [x] **MT 1.1** — Paleta dupla (`--brand`, `--accent`, `--brand-deep`) e extração pré-`rembg`
- [x] **MT 1.2** — Rótulos, navegação e textos 100% dirigidos pelo `nichos/<nicho>/config.json`
- [x] **MT 1.3** — Motor de Presets curados (`header_style`, `section_order` e contraste de logo)
- [x] **MT 1.4** — Unificação do Workspace (`core/workspace.py`) + metadados (`meta.json`)
- [x] **MT 2.1** — Estruturador de dados brutos com Gemini (`core/intake_parser.py`)
- [~] **MT 2.2** — Coletor oficial do Google Maps (`core/maps_fetcher.py`) *(adiada — opcional futuro)*
- [x] **MT 3.1** — Servidor local FastAPI + Dashboard de clientes (`painel_web/app.py`, `routes_clientes.py`)
- [x] **MT 3.2** — Gestão de mídia drag-and-drop com miniaturas + disparo de build no painel
- [x] **MT 3.3** — Preview 390px/1440px, Exportação ZIP e Deploy Cloudflare Pages (`wrangler`)

---

## Fase 0 — Saneamento Rápido da V1 e Folga no CSS

### MT 0.1 — Correção de bugs silenciosos + CSS compilado por site
- **Objetivo:** Corrigir 3 bugs ocultos encontrados na V1 e fazer o Tailwind CLI escanear apenas o `dist/<slug>/index.html` renderizado (reduzindo `styles.css` de ~25 KB para ~12–16 KB sem perder classes usadas por JS).
- **Arquivos alterados:**
  - `blocos/site_completo.html`: fallback seguro na mensagem do WhatsApp flutuante (não depender de `copy.cta_whatsapp_texto` inexistente).
  - `core/builder.py`: omitir `"geo"` no JSON-LD quando `latitude`/`longitude` forem `None`; gerar CSS de entrada temporário com `@import "tailwindcss" source(none);` + `@source` para o `index.html` renderizado e limpar em `finally`.
  - `painel.py`: trocar defaults de `nota_google`, `total_avaliacoes` e `anos_experiencia` em `MODELO_DADOS` para `None`.
  - `tests/test_builder.py`: cobrir JSON-LD sem coordenadas, `?text=` não vazio no WhatsApp flutuante, defaults `None` no `painel.py` e preservação de classes JS (`.hidden`, `.ring-1`, `.underline`, `.w-7`) no `styles.css`.
- **Critério de pronto:** `python -m unittest discover -s tests` 100% verde + `python gerar.py --cliente serralheria-gl --sem-ia` com `styles.css` significativamente menor e zero `"latitude": null`.

---

## Fase 1 — Identidade Real, Variedade Visual e Multi-Nicho

### MT 1.1 — Paleta Dupla (`--brand` + `--accent` + `--brand-deep`) e extração pré-`rembg`
- **Objetivo:** Preservar marcas de 2 cores (ex.: Serralheria GL `#323359` + `#D39B4B`), priorizando override manual e extraindo a paleta da logo original **antes** do `rembg` apagar o fundo.
- **Arquivos alterados:**
  - `core/schemas.py`: `cor_primaria` e `cor_secundaria` opcionais (`#RRGGBB`) em `ClientFacts`; `accent` opcional em `NichePalette`.
  - `core/color_engine.py`: extração de par `(primária, secundária)` da logo original (borda/fundo vs. miolo); prioridade `manual` → `logo original` → `paleta do nicho`; geração de `--brand`, `--brand-ink`, `--brand-hover`, `--brand-deep`, `--accent`, `--accent-ink` com contraste WCAG AA (`>= 4.5:1`).
  - `core/builder.py`: repassar caminho da logo original + cores manuais para `resolver_tema_cores`.
  - `blocos/tokens.css`, `blocos/location_footer.html`, `blocos/hero_dark.html`: eliminar `bg-[#0B1120]` chumbado usando `var(--brand-deep)` e aplicar `--accent` em destaques sobre fundos escuros.
  - `tests/test_v2_colors.py`: testar logo roxo/dourado pré-`rembg`, override manual e contraste WCAG AA.
- **Critério de pronto:** Suíte 100% verde + Serralheria GL com `#323359` e `#D39B4B` do topo ao rodapé sem azul chumbado.

### MT 1.2 — Rótulos, Navegação e Textos 100% Dirigidos pelo Nicho
- **Objetivo:** Eliminar textos fixos de serralheria nos templates HTML (`"Obras realizadas"`, `"oficina"`, etc.) para abrir novos nichos sem tocar em `blocos/`.
- **Arquivos alterados:**
  - `core/schemas.py`: `NicheLabels` opcional em `NicheConfig` (defaults compatíveis com serralheria).
  - `nichos/serralheria/config.json`: preencher bloco `labels`.
  - `blocos/header.html`, `blocos/gallery.html`, `blocos/reviews.html`, `blocos/process.html`, `blocos/faq.html`, `blocos/location_footer.html`, `blocos/services_cards_photo.html`: ler `niche.labels.*`.
  - `tests/test_v2_niche_labels.py`: renderizar nicho sintético (`climatizacao`) provando zero vazamento de `"oficina"` ou `"Obras realizadas"`.
- **Critério de pronto:** Suíte 100% verde e zero vocabulário chumbado nos templates.

### MT 1.3 — Motor de Presets Curados (`header_style`, `section_order` e contraste de logo)
- **Objetivo:** Eliminar cara de template repetido combinando 5 presets curados com proteção automática de contraste da logo no header.
- **Arquivos criados/alterados:**
  - `core/presets.py` *(novo)*: 5 presets (`industrial_classico`, `marca_forte`, `editorial_escuro`, `vitrine_primeiro`, `conversao_direta`) definindo `header_style` (`claro | marca | escuro`), `hero_variant`, `services_variant`, `trust_bar_style`, `section_order` e `radius`.
  - `core/schemas.py`: `estilo_visual: Optional[VisualOverrides]` em `ClientFacts`.
  - `core/image_processor.py`: calcular `logo_clara: Optional[bool]` em `ProcessedAssets`.
  - `blocos/header.html`: variantes `claro`, `marca` e `escuro` + placa discreta automática quando logo e fundo do header conflitam.
  - `blocos/site_completo.html`: renderizar blocos na ordem de `section_order`.
  - `core/builder.py`, `gerar.py`: suporte a `--preset <nome>` e `estilo_visual`.
  - `tests/test_v2_presets.py`: validar os 5 presets, ordem real das seções e `ctas_count <= 4`.
- **Critério de pronto:** Suíte 100% verde e 2 clientes vizinhos visualmente distintos.

### MT 1.4 — Unificação do Workspace (`core/workspace.py`) + Metadados (`meta.json`)
- **Objetivo:** Centralizar a gestão de `inputs/<slug>/`, `meta.json` e sincronização para `entrada/<slug>/` em um único módulo compartilhado por CLI e Dashboard Web.
- **Arquivos criados/alterados:**
  - `core/workspace.py` *(novo)*: listar/criar clientes, ler/salvar `dados.json` e `meta.json` (`status`, `deploy_url`, `preset`, `atualizado_em`), gerenciar imagens e sincronizar `inputs/` → `entrada/`.
  - `gerar.py`: usar `core/workspace.py` e marcar `status="gerado"` ao concluir build.
  - `tests/test_v2_workspace.py`: cobertura completa em diretório temporário.
- **Critério de pronto:** Suíte 100% verde e `gerar.py` operando via `core/workspace.py`.

---

## Fase 2 — Intake Inteligente (Gemini + Google Maps)

### MT 2.1 — Estruturador de Dados Brutos (`core/intake_parser.py`)
- **Objetivo:** Transformar texto copiado da ficha do Google Maps ou anotações soltas em rascunho de `ClientFacts` válido, sem inventar dados ausentes.
- **Arquivos criados:**
  - `core/intake_parser.py` *(novo)*: `IntakeResult` + `IntakeDados` compatíveis com `ClientFacts`, regex determinístico (WhatsApp `55`+DDD, UF, `#RRGGBB`, sanitização de `"N/A"`/`"Não informado"`/`""` para `None`), `google-genai` em `temperature=0.0` com trava anti-alucinação, `criar_rascunho_de_texto()` integrado a `core/workspace.py` e CLI (`python -m core.intake_parser`).
  - `tests/test_v2_intake_parser.py`: testes com mock garantindo texto completo, texto mínimo com `campos_faltantes`, sanitização de lixo pós-IA e persistência em `rascunho`.
- **Critério de pronto:** Suíte 100% verde + teste real estruturando texto colado do Maps.

### MT 2.2 — Coletor Oficial do Google Maps (`core/maps_fetcher.py`, **Adiada — Opcional Futuro**)
- **Decisão arquitetural:** Adiada deliberadamente como extensão opcional futura, pois o `core/intake_parser.py` já resolve o cadastro completo a partir do texto copiado do Google Maps/WhatsApp sem depender de conta de faturamento na Places API.

---

## Fase 3 — Dashboard Web Local para 20+ Clientes

### MT 3.1 — Servidor Local FastAPI + Dashboard de Clientes + Edição Base
- **Objetivo:** Dashboard web local e offline-first em `http://127.0.0.1:8000` listando clientes, cadastro rápido (texto via Gemini ou manual) e edição estruturada de `ClientFacts` + presets sem tocar em JSON cru.
- **Arquivos criados/alterados:**
  - `requirements.txt`: adicionar `fastapi`, `uvicorn[standard]`, `python-multipart` e `httpx`.
  - `painel_web/__init__.py`, `painel_web/app.py`, `painel_web/routes_clientes.py`: rotas `/`, `/novo`, `/clientes/{slug}`, `POST /api/clientes/intake` e `POST /api/clientes/{slug}` com validação Pydantic e proteção via `validar_slug`.
  - `painel_web/templates/` (`base.html`, `index.html`, `novo.html`, `cliente.html`) e `painel_web/static/painel.css`.
  - `tests/test_v2_painel_web.py`: testes com `TestClient` em workspace temporário + bloqueio de path traversal em `slug`.
- **Critério de pronto:** `python -m painel_web.app` abre em `http://127.0.0.1:8000` e suíte `unittest` 100% verde.

### MT 3.2 — Gestão de Mídia (Drag-and-Drop + Miniaturas) e Disparo de Build
- **Objetivo:** Upload visual com drag-and-drop, grade de miniaturas (`X / 12 fotos`), remoção segura e geração do site direto na tela do cliente (`Gerar rascunho (sem IA)` / `Gerar com IA`).
- **Arquivos criados/alterados:**
  - `painel_web/routes_midia.py` *(novo)*: `GET/POST/DELETE` de mídia com validação de extensão/tamanho (10 MB), trava de 12 fotos, bloqueio de path traversal e `POST /api/clientes/{slug}/gerar`.
  - `painel_web/app.py`, `painel_web/templates/cliente.html`, `painel_web/static/midia.js`, `painel_web/static/painel.css`: interface de mídia e barra de build sem `innerHTML`.
  - `tests/test_v2_painel_midia.py`: cobertura completa com `TestClient` em workspace temporário.
- **Critério de pronto:** Enviar logo/fotos, remover miniaturas e disparar build direto pelo navegador com suíte 100% verde.

### MT 3.3 — Preview 390px/1440px, Exportação ZIP e Deploy Cloudflare Pages
- **Objetivo:** Inspecionar `dist/<slug>/` em `390px` e `1440px` via `<iframe>` local, baixar `.zip` pronto ou publicar em 1 clique via `wrangler pages deploy`, registrando `status="publicado"` e `deploy_url` no `meta.json`.
- **Arquivos criados/alterados:**
  - `core/workspace.py`: helper `registrar_deploy(slug, deploy_url)`.
  - `painel_web/routes_deploy.py` *(novo)* e `painel_web/app.py`: rotas `/clientes/{slug}/preview`, `/preview/{slug}/...`, `/api/clientes/{slug}/exportar-zip` e `/api/clientes/{slug}/deploy`.
  - `painel_web/templates/preview.html`, `painel_web/static/preview.css`, `painel_web/static/preview.js` e link em `painel_web/templates/cliente.html`.
  - `tests/test_v2_painel_deploy.py`: cobertura de preview, bloqueio de path traversal, ZIP em memória e deploy mockado via `subprocess.run`.
- **Critério de pronto:** Fluxo completo funcionando no navegador local + suíte `unittest` 100% verde *(Fase 3 concluída)*.

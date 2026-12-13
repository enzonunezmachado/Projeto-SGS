# PASSAGEM DE BASTÃO — Fábrica Modular de Sites Comerciais

> **Uso obrigatório:** Toda IA (Google AI Studio, Antigravity ou outra) deve ler este arquivo + `docs/PLANO_MESTRE.md` no início da sessão e **atualizar este arquivo** ao concluir cada microfase.

---

## 1. Estado Atual do Projeto

- **Última etapa concluída:** **V2 — Fase 4 concluída (MT 4.1, MT 4.2 e MT 4.3)** — Painel SaaS responsivo + inicializador 1-clique (`ABRIR_PAINEL.bat`), Mini-CRM de vendas + entrega `og:image`/favicon/`noindex`/`[Site]`, correção do pipeline de logo/cores (extração pré-`rembg` + cabeçalho limpo sem halo) e pacote com **6 nichos prontos** (`serralheria`, `vidracaria`, `climatizacao`, `marcenaria`, `marmoraria`, `estetica-automotiva`).
- **Status operacional:** **Fase 4 (MT 4.1, 4.2 e 4.3) concluída e pronta para operação comercial.**
- **Último teste rodado:** MT 4.2 validada na VM (`102/103` OK; ajuste final aplicado em `tests/test_v2_crm_e_entrega.py` + nova suíte `tests/test_v2_nichos_pacote.py`). Validar na VM com `python -m unittest discover -s tests`.
- **Bloqueios / pendências:** Nenhum.

---

## 2. Protocolo Rápido para a Próxima IA (Leia em 30s)

1. **Uma microfase por vez:** Execute **apenas** a microfase marcada como próxima e aguarde a validação do operador antes de avançar.
2. **Limite de linhas:** Nenhum arquivo pode passar de **500 linhas**.
3. **Decisões já travadas (NÃO rediscutir nem trocar):**
   - Motor 100% **Python + Jinja2 + Tailwind CSS Standalone CLI** (zero Node.js no build final, zero Play CDN).
   - SDK oficial **`google-genai`** (nunca `google-generativeai`), modelo padrão **`gemini-3.5-flash-lite`** via `.env` (`GEMINI_MODEL`, validado em chaves novas) + modelos reserva (`GEMINI_FALLBACK_MODELS`).
   - **Separação rígida:** `ClientFacts` (fatos determinísticos) nunca são gerados nem alterados pela IA (`SiteCopyAI`).
   - **Máximo de 3 CTAs** na página inteira (Hero → `#orcamento`, Qualificador → WhatsApp, Bloco Final → WhatsApp).
   - **Qualificador inteligente:** Sempre inclui opções de *"Não sei / Preciso de orientação"* nas etapas de Serviço e Medida.
   - **Mapa no MVP:** Google Maps Embed gratuito (`https://maps.google.com/maps?q=<endereco_encoded>&t=&z=15&ie=UTF8&iwloc=&output=embed`, `loading="lazy"`, sem chave de API).
   - **Zero Tailwind legado:** Usar apenas estrutura limpa estilo HyperUI normalizada com CSS Variables (`tokens.css`).
4. **Nota sobre o ambiente inicial:** Este repositório nasceu no template padrão Vite/React do Google AI Studio (`src/`, `index.html`, `package.json`, `vite.config.ts`). Ao sincronizar no GitHub/Antigravity na Microfase 1, esses arquivos de template não fazem parte do motor Python e podem ser removidos no ambiente local/GitHub.
5. **Fim de turno obrigatório:** Ao terminar uma microfase, informe o comando exato do **Critério de Teste** ao operador e atualize a tabela abaixo.

---

## 3. Painel de Progresso

- [x] **Fase 0 — Documentação Base (`docs/`)**
- [x] **Microfase 1** — Fundação do Repositório Python e Tailwind CLI
- [x] **Microfase 2** — Contrato de Dados (`core/schemas.py`) e Cliente Fictício
- [x] **Microfase 3** — Pacote Plug-and-Play do Nicho Piloto (`nichos/serralheria/`)
- [x] **Microfase 4** — Motor de Cores e Contraste WCAG (`core/color_engine.py`)
- [x] **Microfase 5** — Processador de Imagens e Porteiro de Logo (`core/image_processor.py`)
- [x] **Microfase 6** — Shell Visual, Tokens, Header e 3 Heroes (`blocos/` Parte 1)
- [x] **Microfase 7** — Blocos de Credibilidade e Prova (`blocos/` Parte 2)
- [x] **Microfase 8** — Qualificador Inteligente em Vanilla JS (`blocos/qualifier.html`)
- [x] **Microfase 9** — Blocos de Fechamento: Reviews, FAQ e Mapa (`blocos/` Parte 3)
- [x] **Microfase 10** — Redator IA Resiliente (`core/ai_writer.py`)
- [x] **Microfase 11** — Montador Ponta a Ponta e CLI (`core/builder.py` + `gerar.py`)
- [x] **Microfase 12** — Estresse (3 Perfis) e Primeiro Deploy Cloudflare Pages
- [x] **V2 Fase 3 (MT 3.1–3.4)** — Dashboard Web Local, Intake Gemini, Upload/Dropzone, Preview, Exportação ZIP e Deploy Wrangler
- [x] **V2 Fase 4 — MT 4.1** — Redesign SaaS responsivo + inicializador 1-clique `ABRIR_PAINEL.bat`
- [x] **V2 Fase 4 — MT 4.2** — Mini-CRM de vendas, Capa Hero, manter fundo da logo, pipeline pré-`rembg` e entrega (`og:image`, favicon, `noindex`, `[Site]`)
- [x] **V2 Fase 4 — MT 4.3** — Pacote com 5 novos nichos plug-and-play (`vidracaria`, `climatizacao`, `marcenaria`, `marmoraria`, `estetica-automotiva`)
- [ ] **Extensões Opcionais Futuras** — Importador CSV (`core/import_csv.py`) e Places API (`core/maps_fetcher.py`)

---

## 4. Próxima Ação Exata (Operação Comercial)

1. Rodar `python -m unittest discover -s tests` na VM após `git pull` para validar 100% da Fase 4.
2. Iniciar prospecção e operação comercial em escala pelos 6 nichos via `ABRIR_PAINEL.bat`.
3. *(Opcional futuro)* **MT 2.2 / M13:** `core/maps_fetcher.py` e `core/import_csv.py`.

---

## 5. Registro de Ajustes Pós-Fase 4

- **2026-12-09 — `ABRIR_PAINEL.bat`:** Removida a flag `--app=` da chamada do Microsoft Edge (`start "" "%EDGE_BIN%" "%URL%"`) para que o painel abra em uma aba normal do navegador Edge em vez de janela isolada em modo aplicativo.
- **2026-12-11 — `core/maps_photos.py` (commit `2865193`):** Invertida a ordem em `coletar_midia_e_dados_maps` para coletar as URLs das fotos **antes** de `_extrair_dados_e_avaliacoes` (que troca para a aba Avaliações e escondia os seletores da aba Fotos).
- **2026-12-13 — `gerar_catalogo.py` / `catalogo.html` (temporário):** Script temporário criado na raiz para renderizar em `<iframe>`s isolados todas as variações v3 de Headers, Heroes, Serviços e Footers com alternância Desktop/390px e botões de veredito (`Aprovar`, `Ajustar`, `Lixo`) + `Copiar Relatório`.

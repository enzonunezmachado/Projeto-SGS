# PASSAGEM DE BASTÃO — Fábrica Modular de Sites Comerciais

> **Uso obrigatório:** Toda IA (Google AI Studio, Antigravity ou outra) deve ler este arquivo + `docs/PLANO_MESTRE.md` no início da sessão e **atualizar este arquivo** ao concluir cada microfase.

---

## 1. Estado Atual do Projeto

- **Última etapa concluída:** **Microfase 6 — Shell Visual, Tokens, Header e 3 Heroes (`blocos/` Parte 1)** (`tokens.css`, `icons.html`, `base.html`, `header.html`, `hero_split.html`, `hero_dark.html`, `hero_central.html`, `scripts/preview_blocos.py`, `tests/test_blocos_p1.py` + tipografia industrial `Archivo` + `Public Sans`).
- **Microfase atual (próxima a executar):** **Microfase 7 — Blocos de Credibilidade e Prova (`blocos/` Parte 2)**.
- **Último teste rodado:** Microfase 5 validada 100% pelo operador (`11/11` em `test_image_processor.py` + `test_color_engine.py`). Microfase 6 pronta para validar via `python -m unittest tests/test_blocos_p1.py` + preview visual em `1440px` e `390px`.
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
   - **Mapa no MVP:** Google Maps Embed gratuito (`output=embed`, `loading="lazy"`, sem chave de API).
   - **Zero Tailwind legado:** Usar apenas estrutura limpa estilo HyperUI normalizada com CSS Variables (`tokens.css`).
4. **Nota sobre o ambiente inicial:** Este repositório nasceu no template padrão Vite/React do Google AI Studio (`src/`, `index.html`, `package.json`, `vite.config.ts`). Ao sincronizar no GitHub/Antigravity na Microfase 1, esses arquivos de template não fazem parte do motor Python e podem ser removidos no ambiente local/GitHub.
5. **Fim de turno obrigatório:** Ao terminar uma microfase, informe o comando exato do **Critério de Teste** ao operador e atualize a tabela abaixo.

---

## 3. Painel de Progresso das 13 Microfases

- [x] **Fase 0 — Documentação Base (`docs/`)**
- [x] **Microfase 1** — Fundação do Repositório Python e Tailwind CLI
- [x] **Microfase 2** — Contrato de Dados (`core/schemas.py`) e Cliente Fictício
- [x] **Microfase 3** — Pacote Plug-and-Play do Nicho Piloto (`nichos/serralheria/`)
- [x] **Microfase 4** — Motor de Cores e Contraste WCAG (`core/color_engine.py`)
- [x] **Microfase 5** — Processador de Imagens e Porteiro de Logo (`core/image_processor.py`)
- [x] **Microfase 6** — Shell Visual, Tokens, Header e 3 Heroes (`blocos/` Parte 1)
- [ ] **Microfase 7** — Blocos de Credibilidade e Prova (`blocos/` Parte 2)
- [ ] **Microfase 8** — Qualificador Inteligente em Vanilla JS (`blocos/qualifier.html`)
- [ ] **Microfase 9** — Blocos de Fechamento: Reviews, FAQ e Mapa (`blocos/` Parte 3)
- [ ] **Microfase 10** — Redator IA Resiliente (`core/ai_writer.py`)
- [ ] **Microfase 11** — Montador Ponta a Ponta e CLI (`core/builder.py` + `gerar.py`)
- [ ] **Microfase 12** — Estresse (3 Perfis) e Primeiro Deploy Cloudflare Pages
- [ ] **Microfase 13 (Opcional/Futuro)** — Importador de CSV do Google Maps (`core/import_csv.py`)

---

## 4. Próxima Ação Exata (Microfase 7)

Criar os blocos de credibilidade e prova (`blocos/` Parte 2), mantendo o sistema de Design Tokens (60-30-10, zero pills, zero CTAs extras):
1. Criar `blocos/trust_bar.html` (3–4 métricas objetivas em barra horizontal limpa com ícones inline e `tabular-nums`).
2. Criar `blocos/services_grid.html` e `blocos/services_cards_photo.html` (2 variações limpas de grade de serviços sob `#servicos`, com destaque técnico em texto limpo sem pill badges).
3. Criar `blocos/process.html` (Como Trabalhamos em 3–4 etapas com numeração editorial limpa).
4. Criar `blocos/gallery.html` (Galeria de obras reais sob `#obras` em grid `aspect-[4/3] object-cover`, ocultando-se automaticamente se `assets.galeria_rel_paths` estiver vazio).
5. Atualizar preview e criar `tests/test_blocos_p2.py`, validar no terminal e no navegador (`1440px` e `390px`) e atualizar este arquivo.

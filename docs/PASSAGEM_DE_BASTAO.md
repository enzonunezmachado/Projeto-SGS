# PASSAGEM DE BASTÃO — Fábrica Modular de Sites Comerciais

> **Uso obrigatório:** Toda IA (Google AI Studio, Antigravity ou outra) deve ler este arquivo + `docs/PLANO_MESTRE.md` no início da sessão e **atualizar este arquivo** ao concluir cada microfase.

---

## 1. Estado Atual do Projeto

- **Última etapa concluída:** **Microfase 3 — Pacote Plug-and-Play do Nicho Piloto (`nichos/serralheria/`)** (`config.json`, `prompt_regras.txt`, `assets_fallback/README.md`, `tests/test_niche_config.py`) + atualização do modelo padrão para `gemini-3.5-flash-lite`.
- **Microfase atual (próxima a executar):** **Microfase 4 — Motor de Cores e Contraste WCAG (`core/color_engine.py`)**.
- **Último teste rodado:** Microfases 1 e 2 validadas 100% pelo operador (`verificar_ambiente.py` + 7/7 `test_schemas.py`). Microfase 3 pronta para validar via `python -m unittest tests/test_niche_config.py`.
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
- [ ] **Microfase 4** — Motor de Cores e Contraste WCAG (`core/color_engine.py`)
- [ ] **Microfase 5** — Processador de Imagens e Porteiro de Logo (`core/image_processor.py`)
- [ ] **Microfase 6** — Shell Visual, Tokens, Header e 3 Heroes (`blocos/` Parte 1)
- [ ] **Microfase 7** — Blocos de Credibilidade e Prova (`blocos/` Parte 2)
- [ ] **Microfase 8** — Qualificador Inteligente em Vanilla JS (`blocos/qualifier.html`)
- [ ] **Microfase 9** — Blocos de Fechamento: Reviews, FAQ e Mapa (`blocos/` Parte 3)
- [ ] **Microfase 10** — Redator IA Resiliente (`core/ai_writer.py`)
- [ ] **Microfase 11** — Montador Ponta a Ponta e CLI (`core/builder.py` + `gerar.py`)
- [ ] **Microfase 12** — Estresse (3 Perfis) e Primeiro Deploy Cloudflare Pages
- [ ] **Microfase 13 (Opcional/Futuro)** — Importador de CSV do Google Maps (`core/import_csv.py`)

---

## 4. Próxima Ação Exata (Microfase 4)

Implementar o motor de cores e contraste WCAG AA em `core/color_engine.py`:
1. Extrair cor dominante apenas de logos válidas (usando quantização/amostragem em Pillow, descartando neutros extremos como branco/preto/cinza puro).
2. Aplicar regra 60-30-10 e ajustar luminosidade/saturação automaticamente para garantir contraste WCAG AA (`>= 4.5:1`) entre `--brand` e `--brand-ink` (`#FFFFFF` ou `#111827`).
3. Implementar fallback automático para a paleta escolhida em `nichos/<nicho>/config.json` quando não houver logo válida ou cor utilizável.
4. Criar `tests/test_color_engine.py` provando contraste `>= 4.5:1` inclusive para cores críticas (`#FFFF00`, `#EEEEEE`, `#00FFCC`, `#111111`), rodar `python -m unittest tests/test_color_engine.py` e atualizar este arquivo.

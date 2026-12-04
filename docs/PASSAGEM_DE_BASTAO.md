# PASSAGEM DE BASTÃO — Fábrica Modular de Sites Comerciais

> **Uso obrigatório:** Toda IA (Google AI Studio, Antigravity ou outra) deve ler este arquivo + `docs/PLANO_MESTRE.md` no início da sessão e **atualizar este arquivo** ao concluir cada microfase.

---

## 1. Estado Atual do Projeto

- **Última etapa concluída:** **Microfase 9 — Blocos de Fechamento: Reviews, FAQ e Mapa (`blocos/` Parte 3)** (`reviews.html`, `faq.html`, `location_footer.html`, `site_completo.html`, `scripts/demo_data.py`, `scripts/preview_blocos.py --fase m9`, `tests/test_blocos_p3.py`).
- **Microfase atual (próxima a executar):** **Microfase 10 — Redator IA Resiliente (`core/ai_writer.py`)**.
- **Último teste rodado:** Microfase 8 validada 100% pelo operador (`4/4` em `tests/test_qualifier.py` + preview no navegador). Microfase 9 pronta para validar via `python -m unittest tests/test_blocos_p3.py` + preview completo.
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
- [x] **Microfase 7** — Blocos de Credibilidade e Prova (`blocos/` Parte 2)
- [x] **Microfase 8** — Qualificador Inteligente em Vanilla JS (`blocos/qualifier.html`)
- [x] **Microfase 9** — Blocos de Fechamento: Reviews, FAQ e Mapa (`blocos/` Parte 3)
- [ ] **Microfase 10** — Redator IA Resiliente (`core/ai_writer.py`)
- [ ] **Microfase 11** — Montador Ponta a Ponta e CLI (`core/builder.py` + `gerar.py`)
- [ ] **Microfase 12** — Estresse (3 Perfis) e Primeiro Deploy Cloudflare Pages
- [ ] **Microfase 13 (Opcional/Futuro)** — Importador de CSV do Google Maps (`core/import_csv.py`)

---

## 4. Próxima Ação Exata (Microfase 10)

Implementar o redator IA resiliente em `core/ai_writer.py`:
1. Integrar SDK oficial **`google-genai`** (`from google import genai`, `types.GenerateContentConfig`) com `response_schema=SiteCopyAI` e `response_mime_type="application/json"`, usando `GEMINI_MODEL` (`gemini-3.5-flash-lite`) e `GEMINI_FALLBACK_MODELS` do `.env`.
2. **Camada 1:** cache local em `cache/<slug>_copy.json` (com `force_refresh=False`) + retry com exponential backoff para erros `429`/`502`/`503`.
3. **Camada 2:** fallback automático de modelo percorrendo `GEMINI_FALLBACK_MODELS` quando o modelo principal esgotar as tentativas por `429`/`502`/`503`.
4. Validação Pydantic dos limites de caracteres: 1 retry corretivo automático se algum campo violar `min_length`/`max_length` + ajuste limpo por palavra em último caso.
5. Criar `tests/test_ai_writer.py` (com mocks cobrindo cache hit, backoff, troca automática para modelo reserva e truncamento limpo), validar no terminal e atualizar este arquivo.

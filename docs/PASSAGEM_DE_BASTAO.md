# PASSAGEM DE BASTÃO — Fábrica Modular de Sites Comerciais

> **Uso obrigatório:** Toda IA (Google AI Studio, Antigravity ou outra) deve ler este arquivo + `docs/PLANO_MESTRE.md` no início da sessão e **atualizar este arquivo** ao concluir cada microfase.

---

## 1. Estado Atual do Projeto

- **Última etapa concluída:** **Microfase 2 — Contrato de Dados (`core/schemas.py`) e Cliente Fictício** (`core/schemas.py`, `entrada/exemplo-serralheria/dados.json`, `tests/test_schemas.py`), além do `docs/PROMPT_PLANO_B_MANUAL.md` e da Camada 2 (`GEMINI_FALLBACK_MODELS`).
- **Microfase atual (próxima a executar):** **Microfase 3 — Pacote Plug-and-Play do Nicho Piloto (`nichos/serralheria/`)**.
- **Último teste rodado:** Validação de sintaxe Python (`py_compile`) e verificação dos 54 limites de string de `tests/test_schemas.py` ok (executar `python -m unittest tests/test_schemas.py` no `.venv` local com Pydantic).
- **Bloqueios / pendências:** Nenhum.

---

## 2. Protocolo Rápido para a Próxima IA (Leia em 30s)

1. **Uma microfase por vez:** Execute **apenas** a microfase marcada como próxima e aguarde a validação do operador antes de avançar.
2. **Limite de linhas:** Nenhum arquivo pode passar de **500 linhas**.
3. **Decisões já travadas (NÃO rediscutir nem trocar):**
   - Motor 100% **Python + Jinja2 + Tailwind CSS Standalone CLI** (zero Node.js no build final, zero Play CDN).
   - SDK oficial **`google-genai`** (nunca `google-generativeai`), modelo configurável via `.env` (`GEMINI_MODEL=gemini-2.5-flash`) + modelos reserva (`GEMINI_FALLBACK_MODELS`).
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
- [ ] **Microfase 3** — Pacote Plug-and-Play do Nicho Piloto (`nichos/serralheria/`)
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

## 4. Próxima Ação Exata (Microfase 3)

Criar o pacote plug-and-play do nicho piloto (`nichos/serralheria/`):
1. Criar `nichos/serralheria/config.json` validável por `NicheConfig` (3 paletas industriais: `aco_laranja`, `grafite_amarelo`, `naval_cobre`; par de fontes Google Fonts; blocos ativos; opções padrão do qualificador com opções explícitas de indecisão).
2. Criar `nichos/serralheria/prompt_regras.txt` com regras de copy sem clichês, foco em segurança/garantia/sob medida e no ângulo de organização e triagem de pedidos que economiza tempo no WhatsApp.
3. Criar `nichos/serralheria/assets_fallback/README.md` documentando as 3-5 fotos horizontais (>= 1200px) do nicho.
4. Criar `tests/test_niche_config.py`, rodar `python -m unittest tests/test_niche_config.py` e atualizar este arquivo.

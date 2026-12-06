# PASSAGEM DE BASTÃO — Fábrica Modular de Sites Comerciais

> **Uso obrigatório:** Toda IA (Google AI Studio, Antigravity ou outra) deve ler este arquivo + `docs/PLANO_MESTRE.md` no início da sessão e **atualizar este arquivo** ao concluir cada microfase.

---

## 1. Estado Atual do Projeto

- **Última etapa concluída:** **V2 — Fase 4 / MT 4.2 (Mini-CRM de vendas, Capa do Hero, opção manter fundo da logo e entrega `og:image`/favicon/`noindex`/`[Site]`)** (`core/schemas.py`, `core/workspace.py`, `core/image_processor.py`, `core/builder.py`, `blocos/base.html`, `blocos/site_completo.html`, `blocos/location_footer.html`, `blocos/qualifier.html`, `painel_web/routes_crm.py`, `painel_web/routes_midia.py`, `painel_web/routes_clientes.py`, `painel_web/templates/index.html`, `painel_web/templates/cliente.html`, `painel_web/static/crm.js`, `painel_web/static/crm.css`, `painel_web/static/midia.js`, `tests/test_v2_crm_e_entrega.py`). *(Anteriormente concluídas: MT 0.1–3.4 e MT 4.1; MT 2.2 `core/maps_fetcher.py` segue como extensão opcional futura.)*
- **Microfase atual (próxima a executar):** **MT 4.3** — Pacote de novos nichos plug-and-play em `nichos/<nicho>/config.json` (sem alterar templates HTML).
- **Último teste rodado:** MT 4.1 validada na VM (98/98 testes OK). MT 4.2 pronta para validação na VM (`python -m unittest discover -s tests`).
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
- [x] **Microfase 10** — Redator IA Resiliente (`core/ai_writer.py`)
- [x] **Microfase 11** — Montador Ponta a Ponta e CLI (`core/builder.py` + `gerar.py`)
- [x] **Microfase 12** — Estresse (3 Perfis) e Primeiro Deploy Cloudflare Pages
- [ ] **Microfase 13 (Opcional/Futuro)** — Importador de CSV do Google Maps (`core/import_csv.py`)

---

## 4. Próxima Ação Exata (Fase 4 em andamento)

1. **MT 4.3:** Pacote de novos nichos plug-and-play em `nichos/<nicho>/config.json` (sem alterar templates HTML).
2. *(Opcional futuro)* **MT 2.2:** `core/maps_fetcher.py` via Google Places API.

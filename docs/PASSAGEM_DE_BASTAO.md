# PASSAGEM DE BASTÃO — Fábrica Modular de Sites Comerciais

> **Uso obrigatório:** Toda IA (Google AI Studio, Antigravity ou outra) deve ler este arquivo + `docs/PLANO_MESTRE.md` no início da sessão e **atualizar este arquivo** ao concluir cada microfase.

---

## 1. Estado Atual do Projeto

- **Última etapa concluída:** **V2 — MT 1.2 (Rótulos, navegação e textos 100% dirigidos pelo `nichos/<nicho>/config.json`)** (`core/schemas.py`, `nichos/serralheria/config.json`, `blocos/header.html`, `blocos/services_grid.html`, `blocos/services_cards_photo.html`, `blocos/process.html`, `blocos/gallery.html`, `blocos/reviews.html`, `blocos/faq.html`, `blocos/location_footer.html`, `blocos/site_completo.html`, `tests/test_v2_niche_labels.py`).
- **Microfase atual (próxima a executar):** **V2 — MT 1.3 (Motor de Presets curados: `header_style`, `section_order` e contraste de logo)** conforme `docs/PLANO_V2.md`.
- **Último teste rodado:** MT 1.1 validada 58/58 na VM (`styles.css` em 28.1 KB). MT 1.2 pronta para validação na VM (`unittest`, rebuild `serralheria-gl` e `git push`).
- **Bloqueios / pendências:** Nenhum (atenção ao teto de `30 KB` do `styles.css` na MT 1.3).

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

## 4. Próxima Ação Exata (V2 — MT 1.3)

Seguir `docs/PLANO_V2.md` na ordem exata, mantendo os testes 100% verdes, `styles.css < 30 KB` por site e todos os arquivos abaixo de 500 linhas:
1. **MT 1.3:** Criar `core/presets.py` com 5 presets curados (`industrial_classico`, `marca_forte`, `editorial_escuro`, `vitrine_primeiro`, `conversao_direta`), adicionar `estilo_visual: Optional[VisualOverrides]` em `ClientFacts`, calcular `logo_clara` em `core/image_processor.py`, implementar variantes `claro | marca | escuro` + proteção de contraste da logo em `blocos/header.html`, renderizar seções na ordem de `section_order` em `blocos/site_completo.html`, adicionar `--preset` em `gerar.py`/`core/builder.py` e cobrir tudo em `tests/test_v2_presets.py`.

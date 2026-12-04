# PLANO MESTRE — Fábrica Modular de Sites Comerciais (JSON-First + OaaS)

> **Status:** Verdade absoluta da arquitetura do projeto.
> **Público deste documento:** Qualquer IA (Google AI Studio, Antigravity ou equivalente) e o operador do projeto.
> **Regra de ouro:** Leia este arquivo inteiro antes de alterar código. Execute **apenas uma microfase por vez** e valide o critério de teste antes de avançar.

---

## 1. Objetivo do Produto e Modelo Operacional

Construir uma fábrica local em **Python** (custo R$ 0 de infraestrutura) capaz de gerar sites estáticos de nível de agência para negócios locais, prontos para deploy no **Cloudflare Pages**.

- **Nicho piloto:** Toldos, Coberturas e Serralheria (Portões Automáticos).
- **Diferencial comercial (OaaS):** O site não é um folheto estático morto; ele entrega um **Qualificador de Orçamento em 3 etapas (Vanilla JS)** que **organiza e filtra pedidos**, entregando ao WhatsApp do dono uma mensagem estruturada (inclusive sinalizando quando o cliente precisa de orientação técnica). Isso atende tanto oficinas que querem mais clientes quanto oficinas já cheias que não querem perder tempo respondendo curiosos no WhatsApp.
- **Desacoplamento total por nicho:** Todo o motor (`core/`) é 100% agnóstico de nicho. Adicionar novos nichos (ex.: Redes de Proteção, Desentupidora) exige apenas criar uma nova pasta em `nichos/`.

---

## 2. Regras Invioláveis de Engenharia e Design

Qualquer IA trabalhando neste repositório **DEVE** obedecer a todas as regras abaixo sem exceção:

1. **Proibido gerar HTML/CSS via IA:** Em tempo de geração de cliente, o Gemini atua exclusivamente como redator e montador JSON (`SiteCopyAI`). Todo HTML/Tailwind vive em templates fixos Jinja2 (`blocos/`).
2. **Separação rígida Fatos vs. Copy:** A IA **NUNCA** gera nem reescreve telefone, WhatsApp, endereço, coordenadas, nota do Google, quantidade de avaliações ou textos de reviews reais. Esses dados vêm exclusivamente de `entrada/<slug>/dados.json` (`ClientFacts`) e são injetados diretamente pelo `builder.py`.
3. **Limite de tamanho por arquivo:** Nenhum arquivo de código ou template pode ultrapassar **500 linhas**. Quebre em módulos coesos antes de chegar perto desse limite.
4. **Regra Anti-Spam Visual (Máximo 3 CTAs):** A página inteira tem exatamente **3 CTAs**:
   - **CTA #1 (Hero):** Rola suavemente para `#orcamento` (o Qualificador). Não joga curioso direto no WhatsApp.
   - **CTA #2 (Qualificador — Meio):** Abre `https://wa.me/<whatsapp_e164>?text=...` com a mensagem estruturada das 3 etapas.
   - **CTA #3 (Bloco Final / Rodapé):** Botão direto de WhatsApp para quem já leu toda a página.
   - *Navbar:* Apenas logo/Wordmark + 3 links de âncora (`Serviços`, `Obras`, `Dúvidas`). Sem botão extra competindo.
5. **Zero Tailwind Play CDN em produção:** Nunca incluir `<script src="https://cdn.tailwindcss.com">`. O CSS final é compilado e minificado localmente via **Tailwind CSS Standalone CLI** (`--minify`), sem necessidade de Node.js.
6. **Sistema Único de Design Tokens:** Blocos inspirados em estruturas limpas (HyperUI) devem ser normalizados para usar exclusivamente CSS Variables (`--brand`, `--brand-ink`, `--surface`, `--surface-alt`, `--ink`, `--muted`, `--border`, `--radius`, `--font-display`, `--font-body`). Nunca misturar blocos legados (ex.: Tailblocks).
7. **Regra 60-30-10 e Contraste WCAG AA:** A cor da marca só é extraída de **logos válidas** (nunca da foto da fachada) e ocupa no máximo 10% da interface (botões, acentos e ícones). `color_engine.py` valida contraste ≥ `4.5:1` e define automaticamente `--brand-ink` (`#FFFFFF` ou `#111827`).
8. **Qualidade Visual Garantida (Porteiro de Mídia):**
   - **Logo:** Se não houver logo, se largura < `200px`, ou se o recorte falhar → ativa automaticamente **Wordmark tipográfica + ícone SVG Lucide**. Se houver fundo complexo, usa `rembg` com modelo `isnet-general-use` + `alpha_matting=True`.
   - **Hero:** Só usa foto real do cliente se for horizontal (`largura > altura`) e `largura >= 1000px`. Caso contrário, usa foto fallback curada de `nichos/<nicho>/assets_fallback/`.
   - **Galeria:** Todas as fotos reais do cliente são convertidas para `.webp` e exibidas em moldura uniforme `aspect-[4/3] object-cover`.
9. **Qualificador com Diagnóstico de Clareza e Filtro de Pedidos:** A copy do site e do Qualificador deve posicionar o atendimento como organizado e objetivo — **filtrando curiosos e organizando o pedido** (útil tanto para atrair clientes qualificados quanto para oficinas com agenda cheia economizarem tempo no WhatsApp). Nas etapas de **Tipo de Serviço** e **Medida/Porte**, incluir obrigatoriamente opções explícitas de *"Não sei / Preciso de orientação"* (ex.: `"Não sei qual modelo é ideal"`, `"Não sei a medida exata"`). A mensagem enviada ao WhatsApp deve marcar claramente o que o cliente sabe e o que precisa de ajuda técnica.
10. **Mapa no MVP:** Google Maps Embed gratuito (`https://maps.google.com/maps?q=<endereco_encoded>&t=&z=15&ie=UTF8&iwloc=&output=embed`, `loading="lazy"`, zero API key, zero cartão) + link direto `"Abrir rotas no Google Maps"`.
11. **SDK Oficial do Gemini + Resiliência em 3 Camadas:** Usar o pacote Python **`google-genai`** (`from google import genai`), nunca o legado `google-generativeai`. Modelo configurável via `.env` (`GEMINI_MODEL=gemini-3.5-flash-lite`, validado em chaves novas). Obrigatório:
   - **Camada 1 (Cache + Backoff):** Cache local em `cache/<slug>_copy.json` + retry com exponential backoff para erros `429`/`502`/`503` + 1 retry corretivo para limites de caracteres.
   - **Camada 2 (Fallback Automático de Modelo):** Lista configurável via `GEMINI_FALLBACK_MODELS` no `.env` (ex.: `gemini-3.1-flash-lite,gemini-4-hydrogen`). Se o modelo principal continuar falhando com `429`/`502`/`503` após os retries, o `ai_writer.py` alterna automaticamente para os modelos reserva em sequência.
   - **Camada 3 (Plano B Manual):** Caso a API inteira esteja fora do ar, o operador usa `docs/PROMPT_PLANO_B_MANUAL.md` em qualquer chat web, salva em `cache/<slug>_copy.json` e roda `python gerar.py --cliente <slug> --sem-ia`.

---

## 3. Arquitetura de Pastas Oficial

```text
fabrica-sites/
├── docs/
│   ├── PLANO_MESTRE.md             # Este arquivo (verdade absoluta)
│   ├── PASSAGEM_DE_BASTAO.md       # Estado dinâmico para revezamento de IAs
│   ├── GUIA_MANUTENCAO.md          # Manual prático do operador
│   └── PROMPT_PLANO_B_MANUAL.md    # Prompt pronto para gerar copy via chat se a API cair
├── core/
│   ├── __init__.py
│   ├── schemas.py                  # Modelos Pydantic: ClientFacts, NicheConfig, SiteCopyAI
│   ├── color_engine.py             # Extração de cor de logo + ajuste WCAG AA (>= 4.5:1)
│   ├── image_processor.py          # WebP, porteiro de Hero, limpeza/rembg de logo, fallback
│   ├── ai_writer.py                # Gemini (google-genai) + cache + backoff + validação
│   ├── builder.py                  # Jinja2 + JSON-LD + merge Fatos/Copy + Tailwind CLI
│   └── import_csv.py               # (Microfase 13 - Opcional) Importa CSV do Maps -> entrada/
├── blocos/
│   ├── tokens.css                  # CSS Variables + entrada @import "tailwindcss"
│   ├── base.html                   # Shell HTML5, SEO, OG, JSON-LD, fontes, ícones SVG
│   ├── header.html                 # Logo ou Wordmark + 3 âncoras (0 botões extras)
│   ├── hero_split.html             # Variante 1: texto à esquerda + foto à direita
│   ├── hero_dark.html              # Variante 2: fundo grafite industrial + foto com overlay
│   ├── hero_central.html           # Variante 3: centralizado limpo (ideal sem foto Hero forte)
│   ├── trust_bar.html              # 3-4 provas objetivas (nota Google, garantia, sob medida)
│   ├── services_grid.html          # Variante 1 de serviços: cards limpos com ícone Lucide
│   ├── services_cards_photo.html   # Variante 2 de serviços: cards com destaque técnico
│   ├── process.html                # Como trabalhamos em 3-4 passos
│   ├── gallery.html                # Fotos reais de obras em grid aspect-[4/3]
│   ├── qualifier.html              # Qualificador em 3 etapas (Vanilla JS -> WhatsApp)
│   ├── reviews.html                # Avaliações reais 4-5★ do Google (oculta se vazio)
│   ├── faq.html                    # Perguntas frequentes com <details>/<summary> nativo
│   └── location_footer.html        # Mapa Embed gratuito + CTA #3 + rodapé
├── nichos/
│   └── serralheria/
│       ├── config.json             # 3 paletas, fontes, opções padrão do qualificador
│       ├── prompt_regras.txt       # Tom de voz, proibições de clichês e regras do nicho
│       └── assets_fallback/        # 3-5 fotos horizontais (>=1200px) curadas do nicho
├── entrada/
│   └── exemplo-serralheria/
│       ├── dados.json              # Dados fatuais de teste (ClientFacts)
│       └── fotos/                  # Imagens de teste
├── tests/                          # Testes automatizados (unittest) dos módulos core/
├── cache/                          # (gitignored) Respostas da IA em JSON por slug
├── dist/                           # (gitignored) Sites estáticos prontos p/ Cloudflare Pages
├── gerar.py                        # CLI principal do operador
├── requirements.txt                # Dependências Python fixadas
└── .env.example                    # GEMINI_API_KEY, GEMINI_MODEL e GEMINI_FALLBACK_MODELS
```

---

## 4. Contrato de Dados (Pydantic / JSON)

### 4.1 `ClientFacts` — Entrada Determinística (`entrada/<slug>/dados.json`)
A IA lê este JSON como contexto, mas **nunca** gera nem altera esses campos.

```python
class GoogleReview(BaseModel):
    autor: str = Field(max_length=60)
    nota: int = Field(ge=4, le=5)
    texto: str = Field(max_length=240)
    data_relativa: Optional[str] = Field(default=None, max_length=30)

class ClientFacts(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9-]+$")
    nicho: str = Field(default="serralheria")
    nome_empresa: str = Field(min_length=2, max_length=60)
    whatsapp_e164: str = Field(pattern=r"^55\d{10,11}$")
    telefone_exibicao: str = Field(max_length=20)
    cidade: str = Field(max_length=50)
    uf: str = Field(min_length=2, max_length=2)
    bairro: str = Field(max_length=50)
    endereco_completo: str = Field(max_length=140)
    latitude: float
    longitude: float
    horario_funcionamento: str = Field(max_length=80)
    nota_google: Optional[float] = Field(default=None, ge=1.0, le=5.0)
    total_avaliacoes: Optional[int] = Field(default=None, ge=0)
    anos_experiencia: Optional[int] = Field(default=None, ge=1, le=80)
    servicos_brutos: list[str] = Field(min_length=1, max_length=12)
    observacoes_dono: Optional[str] = Field(default=None, max_length=400)
    avaliacoes_reais: list[GoogleReview] = Field(default_factory=list, max_length=6)
    logo_arquivo: Optional[str] = None
    fotos_arquivos: list[str] = Field(default_factory=list, max_length=12)
    forcar_wordmark: bool = False
```

### 4.2 `SiteCopyAI` — Saída Estruturada da IA (`cache/<slug>_copy.json`)
Limites rígidos calibrados para tela mobile (`390px`) e desktop (`1440px`).

```python
IconName = Literal[
    "shield-check", "wrench", "hammer", "ruler", "clock",
    "award", "truck", "home", "building-2", "sun", "lock", "sparkles"
]

class LayoutChoice(BaseModel):
    hero_variant: Literal["hero_split", "hero_dark", "hero_central"]
    services_variant: Literal["services_grid", "services_cards_photo"]
    paleta_preferida: str = Field(max_length=32)  # chave de nichos/<nicho>/config.json

class HeroCopy(BaseModel):
    eyebrow: str = Field(min_length=10, max_length=38)
    headline: str = Field(min_length=20, max_length=48)
    subheadline: str = Field(min_length=55, max_length=135)
    cta_label: str = Field(min_length=12, max_length=26)          # CTA #1 -> #orcamento

class TrustMetric(BaseModel):
    valor: str = Field(min_length=2, max_length=14)
    rotulo: str = Field(min_length=5, max_length=28)
    icone: IconName

class ServiceItem(BaseModel):
    titulo: str = Field(min_length=6, max_length=34)
    descricao: str = Field(min_length=40, max_length=115)
    destaque_tecnico: str = Field(min_length=8, max_length=32)
    icone: IconName

class ProcessStep(BaseModel):
    titulo: str = Field(min_length=6, max_length=28)
    descricao: str = Field(min_length=30, max_length=95)

class QualifierConfig(BaseModel):
    titulo: str = Field(min_length=15, max_length=44)
    subtitulo: str = Field(min_length=35, max_length=105)
    etapa1_pergunta: str = Field(max_length=42)
    etapa1_opcoes: list[str] = Field(min_length=4, max_length=6)  # + opção fixa "Não sei / Preciso de orientação"
    etapa1_opcao_indeciso: str = Field(max_length=40)             # ex: "Não sei qual modelo é melhor"
    etapa2_pergunta: str = Field(max_length=42)
    etapa2_opcoes: list[str] = Field(min_length=3, max_length=4)
    etapa2_opcao_indeciso: str = Field(max_length=40)             # ex: "Não sei a medida exata"
    etapa3_pergunta: str = Field(max_length=42)
    cta_label: str = Field(min_length=12, max_length=28)          # CTA #2 -> WhatsApp

class FaqItem(BaseModel):
    pergunta: str = Field(min_length=15, max_length=75)
    resposta: str = Field(min_length=45, max_length=220)

class FinalCtaCopy(BaseModel):
    headline: str = Field(min_length=16, max_length=46)
    subtext: str = Field(min_length=40, max_length=110)
    cta_label: str = Field(min_length=12, max_length=26)          # CTA #3 -> WhatsApp

class SeoMeta(BaseModel):
    title: str = Field(min_length=25, max_length=60)
    description: str = Field(min_length=80, max_length=155)

class SiteCopyAI(BaseModel):
    layout: LayoutChoice
    seo: SeoMeta
    hero: HeroCopy
    barra_confianca: list[TrustMetric] = Field(min_length=3, max_length=4)
    servicos_titulo: str = Field(min_length=12, max_length=42)
    servicos: list[ServiceItem] = Field(min_length=3, max_length=6)
    como_trabalhamos: list[ProcessStep] = Field(min_length=3, max_length=4)
    qualificador: QualifierConfig
    faq: list[FaqItem] = Field(min_length=4, max_length=6)
    cta_final: FinalCtaCopy
```

### 4.3 Formato da Mensagem Gerada pelo Qualificador (`qualifier.html`)
Quando o visitante escolhe opções normais ou opções de indecisão, o JS monta automaticamente um resumo claro para o serralheiro:

```text
Olá, Serralheria Silva! Vim pelo site e gostaria de um orçamento:
- Serviço: Portão Basculante Automático  (ou: "Não sei qual modelo é melhor [Preciso de orientação]")
- Medida/Porte: Não sei a medida exata [Preciso de visita/orientação]
- Bairro/Região: Taquaral, Campinas
- Nível de definição: Precisa de orientação técnica (ou: "Pedido já definido")
Podem me ajudar com os próximos passos?
```

---

## 5. Plano de Execução em 13 Microfases Testáveis

**Regra:** Nunca iniciar a Microfase `N+1` antes do operador validar o **Critério de Teste** da Microfase `N`.

### Microfase 1 — Fundação do Repositório Python e Tailwind CLI
- **Escopo:** Limpar/isolar boilerplate antigo (quando rodando no repositório Python/Antigravity), criar estrutura de pastas, `requirements.txt` (`google-genai`, `pydantic`, `jinja2`, `pillow`, `rembg`, `onnxruntime`, `python-dotenv`), `.env.example`, `.gitignore` e script/instrução de obtenção do executável **Tailwind CSS Standalone CLI** (ou `pytailwindcss`).
- **Critério de teste:** Rodar `pip install -r requirements.txt` e `./tailwindcss --help` (ou `tailwindcss --help`) no terminal com código de saída `0`.

### Microfase 2 — Contrato de Dados (`core/schemas.py`) e Cliente Fictício
- **Escopo:** Implementar `ClientFacts`, `NicheConfig` e `SiteCopyAI` em `core/schemas.py` com validadores de formato (WhatsApp E.164, slug, limites de caracteres). Criar `entrada/exemplo-serralheria/dados.json` e `tests/test_schemas.py`.
- **Critério de teste:** Rodar `python -m unittest tests/test_schemas.py` e confirmar que: (a) o cliente de exemplo passa 100%, (b) WhatsApp sem `55` falha, (c) `headline` com 60 caracteres falha.

### Microfase 3 — Pacote Plug-and-Play do Nicho Piloto (`nichos/serralheria/`)
- **Escopo:** Criar `nichos/serralheria/config.json` (3 paletas industriais: `aco_laranja`, `grafite_amarelo`, `naval_cobre`; par de fontes Google Fonts; blocos ativos; opções padrão do qualificador com opções de indecisão) e `nichos/serralheria/prompt_regras.txt` (regras de copy sem clichês, foco em segurança, garantia, trabalho sob medida e **organização/triagem de pedidos que poupa tempo de atendimento no WhatsApp**, servindo tanto para quem quer mais volume quanto para oficinas já cheias). Documentar o padrão das imagens em `assets_fallback/README.md`.
- **Critério de teste:** Rodar `python -m unittest tests/test_niche_config.py` validando `nichos/serralheria/config.json` contra `NicheConfig` e conferindo existência de `prompt_regras.txt`.

### Microfase 4 — Motor de Cores e Contraste WCAG (`core/color_engine.py`)
- **Escopo:** Extrair cor dominante apenas de logos aprovadas (Pillow quantização/agrupamento sem depender de pacote abandonado), aplicar regra 60-30-10, ajustar luminosidade/saturação se necessário, garantir contraste WCAG AA (`>= 4.5:1`) e escolher `--brand-ink` (`#FFFFFF` ou `#111827`). Fallback automático para a paleta do nicho quando não houver logo válida. Criar `tests/test_color_engine.py`.
- **Critério de teste:** Rodar `python -m unittest tests/test_color_engine.py` comprovando contraste `>= 4.5:1` mesmo ao receber cores problemáticas (`#FFFF00`, `#EEEEEE`, `#00FFCC`, `#111111`).

### Microfase 5 — Processador de Imagens e Porteiro de Logo (`core/image_processor.py`)
- **Escopo:** Converter imagens para `.webp` otimizado; avaliar fotos para Hero (`largura >= 1000px` e `largura > altura`, senão usar fallback do nicho); processar logo em 3 estágios (1: já é RGBA transparente → mantém; 2: fundo branco sólido → recorte limpo via Pillow; 3: fundo complexo → `rembg` com `isnet-general-use` e `alpha_matting=True`); ativar `usar_wordmark = True` se largura `< 200px` ou falha. Criar `tests/test_image_processor.py`.
- **Critério de teste:** Rodar `python -m unittest tests/test_image_processor.py` gerando imagens sintéticas de teste (foto vertical pequena → rejeitada para Hero; foto horizontal grande → aceita e convertida em `.webp`; logo pequena → ativa Wordmark).

### Microfase 6 — Shell Visual, Design Tokens, Header e 3 Heroes (`blocos/` Parte 1)
- **Escopo:** Criar `blocos/tokens.css`, `blocos/base.html` (incluindo macro de ícones SVG inline da whitelist Lucide + JSON-LD `HomeAndConstructionBusiness`), `blocos/header.html` (logo/Wordmark + 3 links de âncora) e `hero_split.html`, `hero_dark.html`, `hero_central.html` (com CTA #1 levando para `#orcamento`). Criar um mini script temporário ou modo preview para renderizar as 3 variantes.
- **Critério de teste:** Abrir no navegador os 3 previews em desktop (`1440px`) e celular (`390px`). Confirmar: zero scroll horizontal, 1 único CTA no Hero, Wordmark limpa e contraste legível.

### Microfase 7 — Blocos de Credibilidade e Prova (`blocos/` Parte 2)
- **Escopo:** Criar `trust_bar.html`, `services_grid.html`, `services_cards_photo.html`, `process.html` e `gallery.html` (`aspect-[4/3] object-cover`, ocultando automaticamente se não houver fotos de obra).
- **Critério de teste:** Abrir preview no navegador em `1440px` e `390px` conferindo alinhamento de cards, ícones SVG nítidos e galeria sem distorcer fotos verticais nem horizontais.

### Microfase 8 — O Qualificador Inteligente (`blocos/qualifier.html`)
- **Escopo:** Construir o componente interativo em Vanilla JS puro (sem bibliotecas externas): barra de progresso 1/2/3, seleção visual acessível (`<button>` com `aria-pressed`), opções explícitas de *"Não sei / Preciso de orientação"* nas etapas 1 e 2, input de bairro/cidade na etapa 3, pré-visualização da mensagem montada e **CTA #2** gerando o link `https://wa.me/...` codificado corretamente (`encodeURIComponent`).
- **Critério de teste:** Abrir no navegador e testar 2 fluxos completos: (1) cliente sabe serviço + medida; (2) cliente marca "Não sei" nas duas etapas. Conferir a prévia e a URL `wa.me` no inspetor confirmando mensagem clara, sem `undefined` e com indicação de orientação técnica.

### Microfase 9 — Blocos de Fechamento (`blocos/` Parte 3)
- **Escopo:** Criar `reviews.html` (renderiza apenas se houver avaliações reais em `ClientFacts`, exibindo nota e autor reais), `faq.html` (`<details>/<summary>` nativo estilizado, zero JS) e `location_footer.html` (Google Maps `output=embed` lazy + link "Abrir rotas no Google Maps" + **CTA #3** + endereço/horário/rodapé).
- **Critério de teste:** Abrir página completa montada com mock no navegador. Contar todos os CTAs (deve ser **exatamente 3**), testar abrir/fechar todas as perguntas do FAQ e verificar renderização do mapa sem pedir API key.

### Microfase 10 — Redator IA Resiliente (`core/ai_writer.py`)
- **Escopo:** Integrar `google-genai` com `response_schema=SiteCopyAI` e `response_mime_type="application/json"`. Implementar: (a) leitura/gravação de cache em `cache/<slug>_copy.json` (com parâmetro `force_refresh=False`); (b) **Camada 1:** retry com exponential backoff para erros `429`/`502`/`503`; (c) **Camada 2:** fallback automático de modelo percorrendo `GEMINI_FALLBACK_MODELS` quando o modelo principal esgotar as tentativas com `429`/`502`/`503`; (d) 1 retry corretivo automático quando algum campo violar `max_length`, com truncamento limpo por palavra em último caso. Criar `tests/test_ai_writer.py` (com mocks para não gastar cota nos testes, incluindo teste da troca automática para modelo reserva).
- **Critério de teste:** (1) `python -m unittest tests/test_ai_writer.py` passa (inclusive cenário simulado de `429`/`503` alternando para o modelo reserva); (2) teste real com `entrada/exemplo-serralheria/dados.json` gera `cache/exemplo-serralheria_copy.json` na 1ª execução e retorna `CACHE HIT` (0 chamadas à API) na 2ª execução.

### Microfase 11 — Montador Ponta a Ponta e CLI (`core/builder.py` + `gerar.py`)
- **Escopo:** Orquestrar todo o fluxo em `core/builder.py` e expor CLI amigável em `gerar.py`:
  - `python gerar.py --cliente exemplo-serralheria` (pipeline completo)
  - `python gerar.py --cliente exemplo-serralheria --sem-ia` (usa cache existente ou mock local para iterar layout sem gastar token)
  - `python gerar.py --cliente exemplo-serralheria --forcar-ia` (ignora cache)
  - Compila Tailwind Standalone CLI com `--minify` em `dist/<slug>/styles.css` e gera `dist/<slug>/index.html` + `dist/<slug>/assets/`.
- **Critério de teste:** Rodar `python gerar.py --cliente exemplo-serralheria`, confirmar `dist/exemplo-serralheria/styles.css` com menos de `25 KB`, servir com `python -m http.server -d dist/exemplo-serralheria 8080` e validar todos os blocos no navegador (desktop e mobile).

### Microfase 12 — Teste de Estresse (3 Perfis Reais) e Deploy no Cloudflare Pages
- **Escopo:** Gerar 3 clientes de estresse para provar robustez da fábrica:
  1. **Cenário Pobre:** Sem logo, sem fotos horizontais boas, sem avaliações do Google (ativa Wordmark + foto fallback + oculta reviews).
  2. **Cenário Completo:** Com logo colorida, 6 fotos de obras e 4 avaliações reais.
  3. **Cenário Paleta Alternativa:** Variante `hero_dark` + `forcar_wordmark: true`.
  Passar os 3 pelo Checklist de 60 Segundos (`docs/GUIA_MANUTENCAO.md`) e publicar 1 no **Cloudflare Pages**.
- **Critério de teste:** Site publicado em URL `*.pages.dev`, PageSpeed Insights Mobile ≥ 90 e teste real no celular abrindo o WhatsApp pelo Qualificador.

### Microfase 13 (Opcional / Futuro) — Importador de CSV do Google Maps (`core/import_csv.py`)
- **Escopo:** Script auxiliar para escalar a operação após o MVP validado. Lê planilhas `.csv` exportadas do Google Maps, aplica filtros automáticos (**descarta empresas que já possuem site** e **descarta telefones fixos**, mantendo apenas celulares válidos normalizados em `55` + DDD para WhatsApp), gera `slug` único sem acentos e cria automaticamente os esqueletos `entrada/<slug>/dados.json` válidos no schema `ClientFacts` (sem sobrescrever pastas já existentes).
- **Critério de teste:** Rodar `python -m unittest tests/test_import_csv.py` validando com um CSV misto (com fixo, sem WhatsApp, com site e sem site) que apenas os leads elegíveis geram `entrada/<slug>/dados.json` válidos no Pydantic.

---

## 6. Critérios de Aceitação Global (Definição de Pronto)

O MVP da fábrica só é considerado concluído quando:
- [ ] Todos os arquivos de código têm menos de **500 linhas**.
- [ ] Nenhum dado factual (WhatsApp, endereço, reviews) passa pela geração da IA.
- [ ] O site gerado funciona 100% estático no Cloudflare Pages com custo R$ 0 e PageSpeed Mobile ≥ 90.
- [ ] O operador consegue gerar um cliente novo em menos de 3 minutos seguindo apenas `docs/GUIA_MANUTENCAO.md`.

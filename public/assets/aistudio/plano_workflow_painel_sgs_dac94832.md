# Plano de Arquitetura e Workflow — Painel SGS (Site Factory)

Este documento reúne todas as decisões de produto, proteções contra falhas ("pontas soltas") e o plano em micro-fases para transformar o **Painel SGS** em uma plataforma intuitiva de criação (~3 minutos por site) e manutenção pós-venda, sem precisar editar HTML/CSS na mão ou depender de ferramentas externas.

## 1. Regras Invioláveis de Escopo (Guardrails)

Qualquer IA ou desenvolvedor trabalhando neste projeto deve obedecer rigorosamente a estas restrições:

1. **Preservar o motor atual:** Não reescrever nem quebrar a lógica central de geração (`gerar.py`, blocos modulares `blocos/`, contratos Pydantic e `NicheConfig`).
2. **Limites técnicos da V2:**
   - Todos os arquivos novos ou editados devem permanecer modulares e abaixo de **500 linhas**.
   - O arquivo final `styles.css` gerado para o cliente deve continuar abaixo de **30 KB (`30_720` bytes)**.
   - Contraste mínimo **WCAG AA**, zero cores fixas hardcoded nos blocos e preservação do tema dark aprovado em `painel_web/static/`.
3. **100% Gratuito e Local:** Nenhuma API paga ou serviço que exija cartão de crédito (sem Google Places API paga). Usar apenas bibliotecas locais/gratuitas (`playwright`, `Pillow`, `urllib`/`requests`, Gemini API Free Tier, Cloudflare Pages/Wrangler).
4. **Regra do Editor Seguro (Anti-Wix):** Não construir um editor livre de arrastar blocos ou alterar CSS arbitrário. Toda personalização visual deve acontecer via **controles seguros** (variáveis de tema, presets, chaves de ligar/desligar seções e textos estruturados) salvos no `meta.json` do cliente.
5. **Execução em Micro-Fases:** Implementar **uma fase por vez**, sempre com testes unitários (`unittest`) e validação local antes de avançar. Antes de iniciar cada fase, fazer um `git commit` de segurança.

## 2. Mapa de Riscos e Pontas Soltas Blindadas

Todos os problemas abaixo devem ser resolvidos diretamente na arquitetura para evitar retrabalho durante vendas e manutenção:

| Área | Problema / Risco Real | Proteção Obrigatória na Arquitetura |
| :--- | :--- | :--- |
| **Google Maps (Playwright)** | Links encurtados (`maps.app.goo.gl`), popup de cookies, bloqueio do Google ou mudança de seletores CSS. | Rodar sob demanda (1 lead por vez), seguir redirecionamentos, isolar seletores em um dicionário no topo do arquivo, timeout curto (30s) e **nunca bloquear o fluxo** se falhar. |
| **Qualidade das Fotos** | Maps mistura Street View borrado, prints e fotos verticais de celular que cortam mal no banner principal (Hero). | Exibir miniatura com selo de orientação (`Horizontal` / `Vertical`) e resolução; permitir marcar exatamente **1 foto como Capa (Hero)** e as demais como **Galeria**. |
| **Fotos do Cliente (WhatsApp)** | Negócio sem fotos no Maps ou cliente que envia fotos melhores pelo WhatsApp. | A Etapa de Fotos sempre permite **arrastar e soltar (drag & drop)** fotos do PC para misturar com (ou substituir) as fotos do Maps. |
| **Peso do Site no 4G** | Baixar fotos em `=w1600` direto pode gerar páginas pesadas (5–10 MB). | Converter e otimizar automaticamente as fotos selecionadas para `.webp` redimensionado (via Pillow) ao confirmar a seleção. |
| **Planilha Dinâmica (Google Sheets)** | Adicionar, remover ou renomear colunas na planilha de prospecção, ou CSV com `;` em vez de `,`. | Sincronização online via link de exportação CSV do Google Sheets com botão **"Recarregar"** (e atualização automática ao abrir o servidor). Auto-detectar delimitador e mapear colunas por palavras-chave flexíveis, ignorando colunas extras sem quebrar. |
| **Sobrescrita de Dados** | Recarregar a planilha online apagar edições manuais feitas num cliente já salvo. | A planilha é **somente leitura / fila de entrada**. Assim que um cliente ganha pasta local (`clientes/<slug>/meta.json`), os dados locais são a fonte da verdade e nunca são sobrescritos pela planilha. |
| **Manutenção Pós-Venda** | Cliente antigo pede para remover uma frase ou trocar 2 fotos semanas depois. | Tela inicial com lista de **"Clientes Salvos"**. Ao abrir um cliente existente, o painel carrega o `meta.json` e permite pular direto para qualquer aba/etapa sem rodar a IA novamente. |
| **Cliente sem Logo** | Comércios locais frequentemente não possuem logo (ou só têm foto da fachada). | A etapa de Logo permite avançar sem upload usando o modo `wordmark` + seletores manuais de cor primária e secundária. |
| **Falha ou Erro da IA (Gemini)** | Erro de cota (429), API fora do ar ou IA inventando serviço que o cliente não faz. | Todos os campos de texto são editáveis manualmente no painel e podem ser salvos/gerados **sem depender de nova chamada ao Gemini**. |
| **Deploy no Cloudflare Pages** | Risco de criar projetos duplicados ou sobrescrever o site do cliente errado na hora de atualizar. | Gravar `cloudflare_project_name` e `custom_domain` fixos dentro do `meta.json` de cada cliente para que o deploy sempre atualize o destino correto. |

## 3. Contrato Local do Cliente (`clientes/<slug>/meta.json`)

Cada cliente criado ou importado passa a ter sua própria pasta isolada (`clientes/<slug>/`) contendo `meta.json`, a pasta `raw_photos/` (fotos baixadas/enviadas) e `assets/` (fotos otimizadas em `.webp` e logo tratada).

```json
{
  "slug": "serralheria-boa-esperanca",
  "lead_source_id": "url-ou-hash-da-linha-da-planilha",
  "nicho": "serralheria",
  "cloudflare_project_name": "serralheria-boa-esperanca",
  "custom_domain": "",
  "dados_negocio": {
    "nome": "Serralheria Boa Esperança",
    "telefone_whatsapp": "5511999999999",
    "cidade_bairro": "Embu-Guaçu - SP",
    "endereco": "",
    "link_maps": "https://maps.app.goo.gl/..."
  },
  "visual": {
    "preset": "industrial_escuro",
    "estilo_logo_header": "integrar_fundo",
    "tamanho_logo": "M",
    "cor_primaria": "#323359",
    "cor_secundaria": "#D39B4B",
    "cor_header_override": "",
    "secoes_visiveis": {
      "galeria": true,
      "qualificador_orcamento": true,
      "mapa": true,
      "avaliacoes": true
    }
  },
  "midia": {
    "logo_path": "assets/logo.png",
    "hero_photo": "assets/foto_01.webp",
    "gallery_photos": [
      "assets/foto_02.webp",
      "assets/foto_03.webp"
    ]
  },
  "copy_aprovada": {
    "headline": "",
    "subheadline": "",
    "servicos": [],
    "sobre": ""
  }
}
```

## 4. Plano de Implementação em 4 Micro-Fases

### Fase 1 — Coletor de Fotos do Google Maps em HD (`core/maps_photos.py`)

**Objetivo:** Eliminar sites externos para baixar fotos em alta definição do Google Maps, já entregando metadados de orientação para escolha segura no painel.

- Criar módulo isolado `core/maps_photos.py` usando `playwright` (Chromium em modo síncrono para maior estabilidade no Windows).
- Fluxo do coletor:
  1. Receber a URL do negócio (aceitando links curtos `maps.app.goo.gl` com redirecionamento automático).
  2. Tratar eventual banner de consentimento de cookies do Google.
  3. Abrir a aba de **Fotos**, rolar o painel com pequenos intervalos humanos e coletar até 20 URLs válidas de `googleusercontent.com` (filtrando duplicatas e ícones pequenos).
  4. Substituir o parâmetro final de resolução (`=w...`, `=s...`) por `=w1600` para baixar em alta definição em `clientes/<slug>/raw_photos/`.
  5. Ler largura e altura com `Pillow` e retornar uma lista estruturada com `filename`, `width`, `height` e `orientation` (`horizontal`, `vertical` ou `quadrada`).
- Criar função auxiliar de finalização de mídia que converte apenas as fotos selecionadas pelo usuário para `.webp` otimizado na pasta `assets/`.
- Isolar todos os seletores CSS/`aria-label` em um dicionário `SELECTORS` no topo do arquivo.
- Adicionar testes unitários em `tests/test_maps_photos.py` cobrindo normalização de URLs (`=w1600`), deduplicação e detecção de orientação (mockando o navegador).

### Fase 2 — Sincronização ao Vivo com Google Sheets + Workspace Local (`core/sheets_sync.py` e `core/workspace.py`)

**Objetivo:** Ler a planilha de prospecção direto da nuvem (com botão "Recarregar" e carga automática ao iniciar o servidor) e gerenciar as pastas locais dos clientes sem risco de sobrescrita.

- Criar configuração persistente (ex: `config_painel.json` ou `.env`) para salvar a URL de exportação CSV do Google Sheets (`https://docs.google.com/spreadsheets/d/<ID>/export?format=csv&gid=<GID>`), mantendo também a opção de subir um `.csv` local como fallback offline.
- Implementar `core/sheets_sync.py`:
  - Baixar o CSV com timeout curto e detecção automática de encoding (`utf-8-sig`) e delimitador (`,` ou `;`).
  - Mapear colunas dinamicamente por sinônimos no cabeçalho (nome/empresa, nicho/categoria, telefone/whatsapp, link/maps, status/etapa). Colunas extras adicionadas futuramente pelo usuário são preservadas em um campo `extras` sem causar erro.
  - Cruzar os leads da planilha com a pasta `clientes/` para indicar na interface quais leads **já possuem site local salvo**.
- Implementar `core/workspace.py`:
  - CRUD simples para listar clientes salvos, criar nova pasta `clientes/<slug>/`, ler/atualizar `meta.json` e garantir que `Recarregar Planilha` nunca sobrescreva um `meta.json` já existente.
- Adicionar testes unitários simulando CSVs com colunas renomeadas, colunas extras, delimitador `;` e proteção contra sobrescrita.

### Fase 3 — Wizard de Criação em 4 Etapas (Fluxo de ~3 Minutos)

**Objetivo:** Substituir a tela gigante de edição por um passo a passo enxuto no tema dark aprovado, com navegação livre entre etapas para clientes já salvos.

- **Tela Inicial do Painel:** Duas abas limpas no topo:
  1. **Fila da Planilha (Leads):** Lista sincronizada do Google Sheets com busca, filtro por nicho/status, botão **"Recarregar Planilha"** e botão **"Criar / Abrir Site"** em cada linha.
  2. **Clientes Salvos:** Lista das pastas locais existentes para acesso rápido de manutenção.
- **Wizard de 4 Etapas (com barra de progresso clicável quando o cliente já existe):**
  - **Etapa 1 — Dados & Fotos:** Formulário pré-preenchido com os dados do lead + botão **"Buscar Fotos do Maps"** (opcional, não-bloqueante) + área de **Drag & Drop** para subir fotos do WhatsApp/PC. Grade visual com badge `Horizontal`/`Vertical`, seleção de **1 foto de Capa (Hero)** e checkboxes para **Galeria**.
  - **Etapa 2 — Logo & Identidade Visual:** Upload da logo (com botão de trocar na hora) + seletor visual das 4 opções de header (`integrar_fundo`, `limpo`, `adesivo`, `wordmark`) + seletor de tamanho (`P / M / G`). Se não houver logo, libera `wordmark` + seletores manuais de cor primária e secundária.
  - **Etapa 3 — Textos (IA + Edição Direta):** Botão **"Gerar Copy com Gemini"** preenchendo os campos estruturados, com edição manual livre em todos os textos e botão **"Salvar sem rodar IA"** (proteção contra cota 429 ou ajustes pontuais).
  - **Etapa 4 — Gerar & Publicar:** Confirmação do `cloudflare_project_name`, geração do site via `gerar.py`, botão de abrir prévia local e botão de deploy no Cloudflare Pages.

### Fase 4 — Estúdio de Edição Pós-Venda (Controles Seguros + Preview ao Vivo)

**Objetivo:** Permitir ajustar aparência, textos e fotos de qualquer cliente salvo em segundos, sem abrir HTML/CSS.

- Layout em **duas colunas** (responsivo, mantendo o tema dark):
  - **Coluna Esquerda (Controles Seguros em 3 sub-abas):**
    - *Visual & Estrutura:* Color pickers para Cor Primária, Cor de Destaque e **Cor do Header (`cor_header_override`)**, seletor de Preset, modo/tamanho da Logo e switches (**Ligar/Desligar**) para seções opcionais (`galeria`, `qualificador_orcamento`, `mapa`, `avaliacoes`).
    - *Textos:* Edição direta de headline, subtítulo, lista de serviços, sobre e dados de contato/WhatsApp.
    - *Fotos:* Trocar a Capa (Hero), reordenar, remover ou adicionar novas fotos via upload/Maps.
  - **Coluna Direita (Preview ao Vivo):**
    - `iframe` renderizando o `index.html` gerado localmente para o cliente, com alternador **Celular (390px) / Computador (100%)**.
    - Botão **"Salvar e Atualizar Preview"** (grava no `meta.json`, roda `gerar.py` sem chamar Gemini e recarrega o `iframe`).
    - Botão **"Publicar Alterações"** (dispara o deploy para o `cloudflare_project_name` travado no `meta.json`).

## 5. Prompt Pronto para Iniciar com a IA de Código

Copie e cole o bloco abaixo junto com este arquivo `.md` ao iniciar a sessão no Google AI Studio ou Antigravity:

```text
Leia o documento PLANO_WORKFLOW_PAINEL_SGS.md em anexo.
Vamos implementar esse plano estritamente uma micro-fase por vez, respeitando todas as Regras Invioláveis da Seção 1 e as proteções da Seção 2.

Comece APENAS pela Fase 1 (`core/maps_photos.py` + função de otimização `.webp` + testes unitários em `tests/test_maps_photos.py`).
Não altere `gerar.py` nem a interface web ainda.
Ao finalizar a Fase 1, liste os comandos exatos de instalação (ex: `pip install playwright` e `playwright install chromium`) e como rodar os testes locais para eu validar antes de seguirmos para a Fase 2.
```

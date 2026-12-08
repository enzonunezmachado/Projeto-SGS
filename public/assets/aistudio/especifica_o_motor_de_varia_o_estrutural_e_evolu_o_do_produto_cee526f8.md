# Especificação de Evolução: Motor de Variação Estrutural ("Aleatorizar") e Acabamento do Produto

Este documento complementa a visão geral da ferramenta (`explicacao_ferramenta_sgs.md`) e define o **principal desafio atual do produto** e a **arquitetura exata para resolvê-lo**. O objetivo é servir de guia direto para outra IA projetar e implementar a nova versão da ferramenta.

---

## 1. O Problema Atual (Dor Real do Negócio)

Hoje, o gerador já entrega sites leves, responsivos e funcionais, mas sofre de um problema crítico para escala comercial: **os sites gerados parecem "o mesmo site com outra cor"**.

- **O que acontece hoje:** existe basicamente uma única estrutura visual para os blocos (Hero, Serviços, Galeria, Avaliações). Mesmo mudando cores ou a ordem das seções, o esqueleto visual é idêntico.
- **O impacto na venda:** ao vender sites para negócios locais diferentes (ex.: uma marcenaria de um lado e uma serralheria do outro), se um cliente olhar o site do outro, ele não pode achar que é o mesmo template pintado com outra tinta. Ele precisa sentir que recebeu um **site único e diferente**.
- **A restrição obrigatória:** a operação precisa continuar **100% automatizada e simples**, sem exigir nenhum conhecimento de programação ou edição manual arrasta-e-solta. O operador quer cadastrar os dados básicos do cliente e apertar um botão de **"Aleatorizar"** para gerar sites genuinamente diferentes entre si.

---

## 2. A Solução: Arquitetura em 2 Camadas (DNA Visual + Variantes Estruturais)

Para permitir combinações aleatórias que **nunca fiquem com "cara de Frankenstein"** (blocos que não combinam entre si), o sistema visual deve ser dividido em duas camadas independentes que se conectam por **Design Tokens (variáveis CSS)**.

### Camada 1 — DNA Visual (O "Clima" Global do Site)
O DNA define a identidade visual inteira da página. **Nenhum bloco pode ter fonte, cor ou arredondamento fixos (hardcoded)** — todos os blocos herdam obrigatoriamente as variáveis do DNA sorteado:

1. **Par Tipográfico (Fontes):**
   - *Industrial:* títulos em caixa alta, fonte grossa/condensada + corpo geométrico limpo.
   - *Editorial:* títulos com fonte serifada elegante + corpo sans-serif leve.
   - *Moderno/Tech:* fonte geométrica limpa com espaçamento amplo.
   - *Técnico/Direto:* sans-serif robusta de alta legibilidade.
2. **Geometria (Bordas e Botões):**
   - *Reto (`0px` a `4px`):* passa robustez, obra, serralheria, indústria.
   - *Suave (`8px` a `12px`):* equilíbrio comercial universal.
   - *Arredondado (`16px` a `24px` / botões pílula):* passa modernidade, estética, acolhimento.
3. **Estilo de Superfície (Fundo e Contraste):**
   - *Claro Limpo:* fundo branco/off-white com sombras suaves.
   - *Dark Mode (Escuro):* fundo grafite/preto com textos claros e destaque vibrante.
   - *Editorial Quente:* fundo creme/areia claro com linhas finas divisórias.
   - *Grade Técnica:* bordas marcadas (`1px solid`) separando blocos sem uso de sombras.
4. **Paleta de Cores:**
   - Mantém a lógica atual (Manual → Extração da Logo → Paleta do Nicho), respeitando a regra 60-30-10 e o contraste mínimo WCAG AA (4.5:1).

---

### Camada 2 — Biblioteca de Variantes Estruturais por Bloco
Todos os blocos leem **exatamente o mesmo JSON de dados do cliente**, mas desenham o layout de formas completamente diferentes.

O sistema deve nascer com múltiplas variantes reais para cada seção principal:

- **Cabeçalho (3+ variantes):**
  - `v1`: Clássico (logo à esquerda, menu no centro, botão WhatsApp à direita).
  - `v2`: Centralizado editorial (logo no centro, contato discreto nas laterais).
  - `v3`: Flutuante em barra arredondada (estilo pílula com sombra).
- **Hero / Capa (5+ variantes):**
  - `v1`: Tela dividida 50/50 (texto e CTA à esquerda, foto sangrada à direita).
  - `v2`: Foto em tela cheia com overlay escuro e texto alinhado embaixo à esquerda.
  - `v3`: Centralizado limpo (título forte no topo + foto larga em card logo abaixo).
  - `v4`: Assimétrico com card de prova social (nota do Google e selos) sobreposto à foto.
  - `v5`: Minimalista tipográfico (título gigante + botão de ação + faixa de fotos logo abaixo).
- **Serviços (5+ variantes):**
  - `v1`: Grade clássica de cards (2 ou 3 colunas).
  - `v2`: **Bento Grid** (caixas de tamanhos assimétricos, destacando o serviço principal).
  - `v3`: **Lista Editorial Numerada** (`01`, `02`, `03` em destaque na esquerda, título e descrição em linhas largas).
  - `v4`: **Abas Interativas (Tabs)** (o usuário clica no serviço e vê detalhes/CTA sem alongar a página).
  - `v5`: Carrossel horizontal deslizável (excelente no celular).
- **Galeria de Obras (4+ variantes):**
  - `v1`: Mosaico estilo Pinterest (alturas variadas).
  - `v2`: Carrossel largo com setas grandes e legenda técnica abaixo.
  - `v3`: Grade simétrica 2x3 limpa com abertura em lightbox.
  - `v4`: Foto principal grande em destaque + miniaturas clicáveis embaixo.
- **Avaliações / Prova Social (4+ variantes):**
  - `v1`: Grade de cards de depoimentos.
  - `v2`: Depoimento principal em destaque gigante com aspas + barra de nota do Google.
  - `v3`: Bloco dividido (resumo da nota do Google gigante na esquerda + lista de comentários na direita).
  - `v4`: Faixa horizontal deslizante.
- **Qualificador Interativo de Orçamento (3+ variantes):**
  - `v1`: Card centralizado estilo "calculadora de orçamento" passo a passo.
  - `v2`: Bloco dividido (chamada persuasiva à esquerda + botões de seleção à direita).
  - `v3`: Faixa compacta em linha com chips clicáveis (zero digitação).

> **Escalabilidade Plug-and-Play:** Como todos os blocos seguem o mesmo contrato de dados (JSON do cliente) e o mesmo contrato visual (variáveis CSS do DNA), adicionar novas variantes no futuro (ex.: `servicos_v6`) deve ser tão simples quanto criar um novo arquivo de componente/template e registrá-lo no catálogo — o aleatorizador passa a usá-lo automaticamente.

---

## 3. Experiência no Painel: O Motor "Aleatorizar" com Cadeado

No painel web, a criação continua sem código e em poucos cliques, inspirada na mecânica de geradores de paleta:

1. **Botão `🎲 Aleatorizar Tudo`:** sorteia automaticamente um DNA Visual + uma variante de cada bloco e atualiza o preview instantaneamente.
2. **Trava Individual (`🔒 Cadeado`) por Item:** o operador pode travar qualquer peça que gostou (ex.: travar o DNA Visual e o Hero `v3`) e clicar em **Aleatorizar** novamente para sortear apenas os blocos destravados (Serviços, Galeria, Avaliações).
3. **Arquétipos Rápidos (Opcional):** além do aleatório puro, oferecer 3 ou 4 botões de partida rápida (ex.: *Editorial Premium*, *Industrial Pesado*, *Moderno Clean*) que já pré-selecionam um DNA coerente, permitindo aleatorizar os blocos dentro daquela linha.

---

## 4. Melhorias de Alto Impacto no Produto Final Gerado

Além da variedade visual, o site entregue ao cliente final deve incorporar melhorias focadas em **conversão local, autoridade no WhatsApp e performance real no 4G**:

### Conversão e Confiança Local
- **Indicador Dinâmico de "Aberto Agora":** usar o horário de funcionamento já cadastrado para exibir em tempo real no site se a empresa está aberta agora ou quando abre novamente.
- **Área de Cobertura Explícita:** faixa discreta informando a cidade e os bairros/regiões atendidas (filtra curiosos de longe e gera identificação imediata).
- **Formas de Pagamento:** selo simples próximo ao CTA de orçamento (ex.: *Pix, Cartão em até Xx*).
- **Qualificador Fricção Zero:** 100% operável por toque (botões/chips, sem obrigar o visitante a digitar no celular), sempre acompanhado de um link discreto *"Prefiro chamar direto no WhatsApp"*.

### SEO Local e Compartilhamento no WhatsApp
- **OpenGraph (Card de Preview no WhatsApp):** gerar automaticamente as meta tags `og:title`, `og:description` e `og:image` bem enquadradas, para que o link enviado no WhatsApp tenha aparência profissional e aumente os cliques.
- **Schema Markup (`LocalBusiness` em JSON-LD):** injetar dados estruturados invisíveis no `<head>` (nome, endereço, coordenadas, telefone, horário e nota do Google) para ajudar no ranqueamento local.
- **Atributos `alt` Semânticos:** preencher automaticamente as descrições das imagens com base no serviço, nome da empresa e cidade.

### Proteção Visual e Performance no 4G
- **Fallback Inteligente para Fotos Ruins no Hero:** se a foto de capa enviada pelo cliente tiver resolução muito baixa (ex.: miniatura do Google Maps), o motor deve evitar layouts de foto em tela cheia (`v2`) e priorizar layouts onde a imagem fica contida em um card menor (`v1` ou `v3`), evitando imagem estourada/pixelada.
- **Lazy Load no Mapa:** não carregar o iframe do mapa na abertura da página. Carregar apenas quando o usuário rolar até o rodapé (ou exibir um placeholder leve clicável) acompanhado de um botão direto **"Abrir rota no Google Maps"**.
- **Prioridade de Carregamento:** aplicar `fetchpriority="high"` na imagem do Hero e `loading="lazy"` em todas as imagens da galeria.

---

## 5. Diretriz para Implementação (Para a IA Desenvolvedora)

Ao projetar ou codificar a próxima versão desta plataforma:
1. Utilize este documento em conjunto com o `explicacao_ferramenta_sgs.md`.
2. Priorize uma arquitetura de **Design Tokens (CSS Variables)** estrita para que o motor de **DNA Visual + Variantes Estruturais** funcione sem conflitos visuais.
3. Garanta que o site final continue sendo compilado como **HTML + CSS + imagens WebP estáticos e ultraleves**, independente de quão rico seja o painel de geração.
# Fábrica de Sites — Plano de Construção v2

Dec 8, 2026 · @Enzo Nuñez

A ferramenta nova nasce em 6 etapas pequenas, em cima do dashboard que já existe; cada etapa termina com algo que você aprova olhando, antes de a próxima começar.

## Ponto de partida

O dashboard atual já faz o que importa: gera o preview quantas vezes você quiser e só publica no Cloudflare Pages quando você aprova. Esse fluxo não muda. O que falta são três peças por baixo dele: o motor de variação, o tratamento de logo e a entrada rápida de dados.

A regra que evita refazer tudo: nenhuma peça nova entra no dashboard sem passar pela **Galeria de teste**, uma página que mostra os mesmos 3 clientes de teste renderizados com a peça nova. Os 3 clientes são fixos: logo limpa com 6 fotos, logo com fundo texturizado feita por IA com 12 fotos, e sem logo com 6 fotos. Você olha, aprova ou reprova, e só então a próxima etapa começa. É assim que você valida DNA por DNA e bloco por bloco, sem precisar confiar que a automação "deve estar certa".

## As 6 etapas

Cada etapa tem um teste que você faz com os olhos e um critério de pronto; só a última mede tempo. A ordem importa: logo e DNA primeiro, porque tudo que vem depois depende deles.

| Etapa | O que se constrói | Como você valida | Pronta quando |
| --- | --- | --- | --- |
| 1. DNA e tokens | Um arquivo de tokens CSS por DNA (fonte, borda, fundo, sombra, espaçamento). Os blocos atuais passam a ler só variáveis, sem cor ou fonte fixa. | Galeria de teste: 3 clientes × 4 DNAs = 12 telas lado a lado. | Cada DNA parece outro mundo e você aprovou os 4. |
| 2. Logo | Árvore de decisão com 4 modos e troca em 1 toque. | Os 3 clientes de teste no cabeçalho, nos 4 modos. | A logo texturizada fica no cabeçalho sem retângulo visível. |
| 3. Cabeçalho e Hero | 3 cabeçalhos e 5 heroes, cada um em arquivo próprio. | Folha com cada variante em 1 DNA, depois em todos. | Toda variante foi aprovada ou apagada. |
| 4. Demais blocos | 4 serviços, 3 galerias, 3 avaliações, 2 qualificadores, 2 rodapés/mapas. | Mesma folha, bloco a bloco. | Idem etapa 3. |
| 5. Aleatorizar | Seed, cadeados, ordens de seção permitidas, lista de combinações proibidas. | Folha de contato com 30 sites sorteados do cliente de teste. | 30 de 30 sem combinação feia. |
| 6. Entrada e publicação | Formulário enxuto, 1 chamada ao Gemini com cache, botão publicar. | Cadastrar 1 cliente real com cronômetro. | Do cadastro ao link em até 5 min (15 min na primeira semana). |

## Dados do cliente

Um único arquivo JSON por cliente guarda tudo: os dados do negócio e também o que o sorteio escolheu. Exemplo com valores inventados:

```json
{
  "id": "serralheria-exemplo-embu",
  "nicho": "serralheria",
  "nome": "Serralheria Exemplo",
  "whatsapp": "5511900000000",
  "cidade": "Embu das Artes",
  "bairro": "Centro",
  "horario": "Seg-Sex 8h-17h",
  "nota_google": 4.8,
  "n_avaliacoes": 37,
  "servicos": ["Portão automático", "Grades", "Estrutura metálica"],
  "logo": "logo.png",
  "logo_modo": "auto",
  "fotos": ["f01.jpg", "f02.jpg"],
  "cor_manual": null,
  "seed": 48213,
  "dna": "industrial",
  "blocos": {"header": "v2", "hero": "v4", "servicos": "v3",
             "galeria": "v1", "avaliacoes": "v2", "qualificador": "v1"},
  "ordem": "B",
  "ajustes": {"imagem_lado": "direita", "densidade": "normal", "titulo": "esquerda"},
  "travas": ["dna", "hero"]
}
```

Quatro regras fazem esse arquivo funcionar:

1. Tudo que o sorteio escolhe fica gravado aqui. Trocar a cor muda só `cor_manual`, e o layout não se mexe.
2. Regerar sorteia um novo `seed` apenas para o que não está em `travas`.
3. Os textos do Gemini ficam em cache ligado ao nicho, serviços e cidade. Mudar layout ou cor nunca chama a IA.
4. `ajustes` são micro-variações (lado da imagem, densidade, alinhamento do título). Elas multiplicam a diferença entre dois sites sem exigir nenhum bloco novo.

## DNA visual

O DNA é um arquivo de variáveis CSS que decide o "clima" do site inteiro; nenhum bloco pode ter fonte, cor de fundo ou arredondamento escrito direto no código. As variáveis são: `--fonte-titulo`, `--fonte-corpo`, `--caixa-titulo` (caixa alta ou normal), `--peso-titulo`, `--raio-card`, `--raio-botao`, `--sombra`, `--borda`, `--bg`, `--superficie`, `--texto`, `--texto-suave`, `--espaco-secao` e `--largura-max`.

A cor da marca continua vindo do motor atual (manual, depois logo, depois paleta do nicho, com contraste mínimo 4.5:1) e entra em `--cor-marca`. O DNA define só as superfícies e a forma, então qualquer cor funciona em qualquer DNA.

| DNA | Títulos | Corpo | Forma | Superfície |
| --- | --- | --- | --- | --- |
| Industrial | Barlow Condensed, caixa alta, peso 700 | Barlow | Raio 2px, botão reto | Grafite escuro, texto claro |
| Editorial | Playfair Display, peso 600 | DM Sans | Raio 4px, linhas finas de 1px | Creme/areia claro |
| Clean | Plus Jakarta Sans, peso 700 | Plus Jakarta Sans | Raio 16px, botão pílula | Branco/off-white com sombra suave |
| Grade técnica | IBM Plex Sans, peso 600 | IBM Plex Sans | Raio 0, borda 1px entre blocos, sem sombra | Branco com grade marcada |

Três decisões práticas. Primeiro, as fontes entram no site como arquivos WOFF2 junto das imagens, não por link do Google Fonts, para o 4G não esperar um servidor externo. Segundo, o sorteio de DNA pode ter peso por nicho (marmoraria cai mais em Editorial e Clean), mas todos os DNAs seguem possíveis em todos os nichos, senão duas serralherias vizinhas caem sempre no mesmo grupo. Terceiro, um quinto DNA só entra depois que os 4 estiverem aprovados na Galeria de teste.

## Blocos e variantes

São 22 variantes de bloco e 4 DNAs, não 90 de cada: a multiplicação faz o resto. Cada variante é um arquivo de template que lê só o JSON do cliente e as variáveis do DNA, então serve para qualquer nicho.

| Bloco | Variantes na v1 | Como se diferenciam |
| --- | --- | --- |
| Cabeçalho | 3 | Clássico (logo à esquerda), centralizado editorial, barra flutuante em pílula |
| Hero | 5 | Dividido 50/50, foto cheia com texto embaixo, centralizado com card de foto, assimétrico com selo de nota do Google, tipográfico com faixa de fotos |
| Serviços | 4 | Grade de cards, bento grid, lista numerada, abas |
| Galeria | 3 | Mosaico, grade 2×3 com lightbox, foto principal com miniaturas (todas aceitam de 6 a 12 fotos) |
| Avaliações | 3 | Grade de cards, depoimento gigante com nota, bloco dividido com nota à esquerda |
| Qualificador | 2 | Card passo a passo, faixa de chips em linha |
| Rodapé e mapa | 2 | Mapa com botão "abrir rota" carregado só ao rolar, bloco dividido com contato e horário |

A conta de sites diferentes, com os números da v1:

```latex
4 \times 3 \times 5 \times 4 \times 3 \times 3 \times 2 \times 2 = 8640
```

Multiplicando por 3 ordens de seção e por 8 combinações de ajustes (lado da imagem, alinhamento do título, densidade), passa de 200 mil. Mesmo que metade seja proibida por ficar feia, duas serralherias vizinhas nunca caem no mesmo site por acaso. O que o cliente percebe como "outro site" é a soma de DNA, Hero, cabeçalho e serviços; os blocos de baixo variam menos à vista, mas ajudam.

As 3 ordens de seção são fixas e testadas, não uma mistura livre, porque algumas ordens não fazem sentido. O Hero é sempre o primeiro bloco, o mapa e o rodapé são sempre os últimos, e o botão flutuante de WhatsApp fica em todas.

1. Ordem A: Hero, faixa de confiança, serviços, galeria, qualificador, avaliações, FAQ, mapa.
2. Ordem B: Hero, serviços, avaliações, galeria, qualificador, FAQ, mapa.
3. Ordem C: Hero, qualificador, serviços, galeria, avaliações, FAQ, mapa.

## Regras contra site Frankenstein

Combinação feia é evitada por regras que cada variante declara, e encontrada por uma folha de contato com 30 sites sorteados. As regras são:

1. Cada variante abre com tags: família de layout (grade, dividido, lista, carrossel ou tela cheia), mínimo e máximo de fotos, se exige foto larga e quais DNAs não aceita.
2. Dois blocos seguidos não podem ter a mesma família de layout, o que evita três grades de cards em fila.
3. Hero em tela cheia só entra com foto de pelo menos 1200 px de largura (valor ajustável); abaixo disso o motor escolhe o hero dividido ou o centralizado com card.
4. Variantes que pedem mais fotos do que o cliente enviou ficam fora do sorteio daquele cliente.
5. O Gemini respeita um limite de caracteres por campo, e cada variante é testada com o texto mais longo permitido, para nada estourar.
6. Texto sobre foto sempre leva overlay, e todo botão passa no contraste 4.5:1.
7. No máximo 3 botões de ação visíveis por tela.

A **folha de contato** é um botão na Galeria de teste que gera 30 sites aleatórios do cliente de teste e mostra cada um em miniatura, numerado pelo seed, no formato de celular e de desktop. Você marca os que ficaram feios. Cada marcado vira uma linha no arquivo de combinações proibidas (por exemplo, hero v2 com DNA Clean e galeria v1), e o Antigravity pode escrever essa linha a partir do seed. Você repete até 30 de 30 aprovados.

Junto com a folha, rodam checagens automáticas por Playwright: texto vazando da caixa, imagem quebrada, contraste abaixo de 4.5:1 e rolagem horizontal no celular. Quem falha nessas checagens nem aparece na folha.

## Tratamento de logo

O motor escolhe um modo de logo sozinho, sem IA e sem custo, e você troca em 1 toque olhando 4 miniaturas. A decisão testa as linhas nesta ordem, mas o fundo claro chapado é checado antes do fundo uniforme escuro ou colorido:

| Situação detectada | Modo escolhido | O que acontece |
| --- | --- | --- |
| Largura menor que 300 px ou arquivo ilegível | Só texto (wordmark) | Ícone do nicho mais o nome da empresa, em fonte do DNA |
| Bordas com cor quase uniforme, mesmo com textura leve | Integrar fundo | O cabeçalho recebe a cor média das bordas e a logo ganha bordas esmaecidas por máscara CSS, então o retângulo some |
| Fundo branco ou claro chapado | Recortar fundo | Remoção local de fundo com rembg (grátis, alguns segundos), sobre cabeçalho claro |
| Bordas com cores variadas ou textura forte | Selo arredondado | Logo inteira, sem mexer, dentro de um card de cantos arredondados |

O teste de uniformidade é simples: o motor separa uma faixa de 4% em cada lado da imagem, calcula a cor média e o desvio-padrão em Lab. Desvio abaixo de um limite (comece com 8 e ajuste olhando os 3 clientes de teste) conta como fundo uniforme.

O limite real é a textura. Uma logo de IA com fundo de metal escovado ou gradiente complexo provavelmente não integra sem deixar borda visível; nesses casos o selo ou o recorte ficam melhores, e a tela de 4 miniaturas existe exatamente para você decidir em 3 segundos. Quando o modo é integrar, a mesma cor média vira a base das faixas escuras do site (`--cor-marca-escura`), o que deixa o topo e as faixas harmônicos entre si.

## Entrada rápida e publicação

Cinco minutos do cadastro ao link são possíveis se o formulário for enxuto e a IA for chamada uma única vez por site. O orçamento de tempo:

| Passo | Tempo | O que você faz |
| --- | --- | --- |
| Cadastro | 2 min | Nome, WhatsApp, cidade e bairro; escolhe o nicho (os serviços do nicho já vêm marcados e você desmarca); nota e nº de avaliações; cola a logo; seleciona as fotos (6 a 12) de uma vez |
| Geração | 20 a 40 s | Uma chamada ao Gemini, conversão das imagens para WebP e build do site |
| Revisão | 1 a 2 min | Olha o preview em celular e desktop, troca o modo da logo, a cor ou aperta Aleatorizar com cadeados |
| Publicação | 30 s | Botão publicar no Cloudflare Pages e copia o link com a mensagem pronta |
| Envio | 30 s | Cola o link na planilha e manda no WhatsApp |

O Gemini escreve os textos em saída estruturada (título do hero, descrição de cada serviço, perguntas frequentes, mensagem do WhatsApp) e o resultado fica em cache. Regerar layout, cor ou logo faz zero chamadas. A trava anti-invenção continua: nada de anos de experiência, prêmios ou números que não estejam nos dados reais do cliente. Teste 2 ou 3 modelos do Gemini com os mesmos 3 clientes de teste e fique com o mais barato que escreve bem em português.

Para os dados do Google Maps, a extensão que você já usa para copiar as fotos continua sendo o caminho. Ler o Maps por script costuma quebrar, e os termos do Google restringem isso.

Sobre tablet e celular: o painel roda no notebook, então a geração acontece na janela das 12h às 17h. Fora dela, o celular serve para ligar, anotar nome, WhatsApp e serviços de cada lead e salvar logo e fotos numa pasta por cliente, que você arrasta para o painel quando o notebook estiver livre. Hospedar o painel na nuvem para gerar de qualquer aparelho exige um servidor com Python e fica para depois da etapa 6; ele não é necessário para começar a vender.

## Fluxo completo

&#91;embedded content: fluxo do cadastro ao link · 6 passos e 1 ciclo de ajuste\]

O ciclo de ajuste volta direto ao passo 3, sem repetir a chamada ao Gemini, porque os textos ficam em cache. O destaque marca os dois passos que têm efeito fora da ferramenta: a única chamada de IA e a publicação do link público.

## Como passar cada etapa ao Antigravity

Uma etapa por conversa, sempre com os mesmos cinco itens: objetivo em uma frase, o que não pode ser mexido, arquivos que nascem ou mudam (com nome exato), teste de aceite na Galeria de teste, e limites de código. Na primeira conversa, anexe os dois documentos originais, esta página e o código do dashboard atual. Exemplo pronto para a etapa 1:

```text
Etapa 1 - DNA e tokens.
Objetivo: cada bloco atual passa a ler só variáveis CSS, e existem 4 DNAs (industrial, editorial, clean, grade-tecnica) com as variáveis do plano.
Não mexer: o botão de preview e a publicação no Cloudflare Pages do dashboard atual.
Criar: dna/industrial.css, dna/editorial.css, dna/clean.css, dna/grade-tecnica.css e a página Galeria de teste com 3 clientes fixos.
Aceite: a Galeria mostra 3 clientes x 4 DNAs, e uma busca por cor hexadecimal ou font-family dentro dos blocos não acha nada fixo.
Limites: nenhum arquivo acima de 500 linhas; textos só do JSON do cliente.
```

Pedidos extras de cliente seguem uma regra: nunca se edita o HTML gerado, porque o próximo regerar apaga a mudança. O ajuste vai em `clientes/<id>/custom/` (CSS e blocos extras), e o build soma essa pasta por cima do site. Isso vale também para o pós-processamento com IA que você pretende fazer: peça ao Antigravity para alterar a pasta `custom` ou criar uma variante nova, nunca o HTML final.

Se o pedido servir para vários clientes (uma nova seção de serviços, por exemplo), ele vira uma variante nova no catálogo, como `servicos_v5`, e entra sozinha no sorteio depois de passar pela folha de contato.

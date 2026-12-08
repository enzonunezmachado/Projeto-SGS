# Como Funciona a Nossa Ferramenta de Criação de Sites (Visão Funcional e Tecnológica)

Este documento explica, em linguagem natural e sem foco em código específico, **como a nossa ferramenta atual funciona por dentro**, quais tecnologias e regras de negócio ela usa, e **como ela pode ser recriada de forma mais polida** como um aplicativo ou plataforma web com banco de dados acessível de qualquer lugar.

---

## 1. Visão Geral: O Que a Ferramenta Faz

A ferramenta é uma **fábrica modular de sites comerciais para negócios locais** (como serralherias, marcenarias, marmorarias, vidraçarias, climatização e estética automotiva).

Em vez de criar um site do zero para cada empresa ou usar um construtor visual lento, o sistema recebe os **dados básicos de um negócio** (nome, WhatsApp, cidade, bairro, serviços, nota/avaliações, logo e fotos) e transforma isso automaticamente em um **site estático completo, leve, responsivo e pronto para publicar**, focado em gerar pedidos de orçamento no WhatsApp.

Além do gerador em si, a ferramenta conta com um **painel web de operação e mini-CRM** onde o operador cadastra clientes, escolhe o estilo visual, visualiza a prévia, acompanha o funil de vendas e publica ou baixa o site pronto.

---

## 2. Como Funciona o Fluxo Ponta a Ponta

Quando um novo cliente é cadastrado e o site é gerado, os dados passam por **6 etapas automáticas**:

### Etapa 1 — Entrada e Organização dos Dados
Cada cliente tem uma ficha estruturada com:
- **Identificação e contato:** nome da empresa, nicho de atuação, telefone/WhatsApp formatado, endereço completo, bairro, cidade, estado, coordenadas (latitude/longitude) e horário de funcionamento.
- **Prova social e oferta:** lista de serviços prestados, observações do dono, nota no Google, quantidade de avaliações e depoimentos reais.
- **Preferências visuais:** escolha do preset de layout, cores manuais (opcional) e comportamento da logo no cabeçalho.
- **Mídia:** arquivo da logo e fotos de serviços/obras realizadas.

> **Como funciona hoje vs. como evoluir:** hoje essa ficha e as imagens ficam guardadas em pastas locais no computador. Para virar um sistema acessível de qualquer lugar (site ou app), essa ficha deve ir para um **banco de dados na nuvem** e as imagens para um **serviço de armazenamento de arquivos (Object Storage)**.

---

### Etapa 2 — Processamento Inteligente de Imagens (Logo, Capa e Galeria)
O sistema trata a **logo** e as **fotos** de forma separada para evitar que o site quebre ou fique feio quando o cliente manda arquivos ruins:

1. **Pipeline de Logo (múltiplos modos):**
   - **Modo Selo Arredondado (manter fundo):** mantém a logo inteira como foi enviada (ideal para logos com textura ou fundo estilizado) e aplica apenas cantos arredondados no cabeçalho.
   - **Modo Integrar Fundo:** se a logo tem um fundo escuro uniforme, o sistema detecta a cor exata das bordas e pinta o cabeçalho inteiro com a mesma cor, fazendo a logo parecer parte natural do topo.
   - **Remoção Automática de Fundo:** se a logo tiver fundo branco chapado ou fundo complexo e o operador quiser recortar, o sistema remove o fundo preservando o símbolo.
   - **Modo Wordmark (fallback):** se a empresa não tiver logo ou o arquivo for inválido/pequeno demais, o sistema gera um emblema tipográfico limpo com ícone do nicho + nome da empresa.

2. **Processamento de Foto de Capa (Hero) e Galeria:**
   - O sistema corrige orientação automática (EXIF), remove eventuais bordas pretas/brancas de prints e aplica recorte inteligente mantendo a proporção.
   - Converte todas as imagens para formato moderno leve (**WebP**) em alta qualidade.
   - Quando o cliente envia fotos pequenas (como miniaturas salvas do Google Maps), o sistema faz um **redimensionamento suave com realce de nitidez e contraste** para evitar que a imagem fique borrada ou quadriculada na tela.
   - Limita a galeria a até **6 fotos** em carrossel com visualização ampliada (lightbox) ao clicar.

---

### Etapa 3 — Motor de Cores e Acessibilidade (Contraste Garantido)
O site nunca aplica cores aleatórias que deixam botões ilegíveis. O motor de cores segue uma **hierarquia clara de decisão**:

1. **Prioridade 1 (Manual):** se o operador escolheu uma cor primária e/ou secundária, o sistema usa exatamente essas cores.
2. **Prioridade 2 (Extração da Logo):** se não houver cor manual, o sistema analisa a logo original, ignora branco, preto e cinza neutro, e extrai a cor predominante e a secundária.
3. **Prioridade 3 (Paleta do Nicho):** se a logo for monocromática (só preto/cinza/branco) ou se não houver logo, o sistema aplica uma das **paletas curadas do nicho** (ex.: *Aço Grafite e Laranja Industrial*, *Azul Naval*, *Preto Fosco e Amarelo*, *Cinza Chumbo, Aço e Branco*).

Depois de escolher as cores, o sistema aplica:
- **Regra 60-30-10:** 90% da página fica em fundos neutros limpos (branco e off-white) com texto escuro legível, e apenas 10% nos botões e faixas de destaque da marca.
- **Derivação de Fundo Escuro:** calcula automaticamente um tom escuro harmônico derivado da cor da marca para cabeçalhos e faixas de alto impacto.
- **Validação Matemática de Contraste (WCAG AA):** ajusta automaticamente a luminosidade até garantir contraste mínimo de **4.5:1** entre o fundo do botão e o texto (branco ou grafite), impedindo botões ilegíveis.

---

### Etapa 4 — Motor de Copywriting com IA + Filtro Anti-Alucinação
Os textos do site (títulos, subtítulos, descrição dos serviços, etapas do atendimento, perguntas frequentes e mensagens prontas de WhatsApp) são gerados por **Inteligência Artificial generativa**, com três proteções importantes:

1. **Contexto por Nicho:** cada segmento tem um conjunto de regras de linguagem, termos técnicos reais e estrutura de perguntas frequentes própria.
2. **Saída Estruturada + Cache:** a IA devolve os textos já organizados em blocos exatos para o layout, e o resultado fica salvo em cache para não gastar requisições repetidas quando o operador apenas muda uma cor ou foto.
3. **Higienização / Trava Anti-Invenção:** o sistema proíbe a IA de inventar anos de experiência, prêmios, números de clientes atendidos ou avaliações que não existam nos dados reais do cliente.

---

### Etapa 5 — Arquitetura Modular de Blocos e Presets Visuais
Em vez de ter um único modelo engessado, o site é montado como um **quebra-cabeça de blocos independentes**:

- **Blocos disponíveis:** Cabeçalho, Hero (capa), Faixa de Confiança/Destaques, Serviços, Como Funciona (processo), Galeria de Obras, **Qualificador Interativo de Orçamento**, Avaliações Reais, Perguntas Frequentes (FAQ), Mapa/Localização + Rodapé e Botão Flutuante de WhatsApp.
- **Presets Visuais:** cada preset reorganiza a **ordem dos blocos** e troca o estilo do cabeçalho, do Hero e dos cards de serviço (por exemplo: *Industrial Forte* com topo e hero escuros + grade de serviços; *Editorial Claro* com hero dividido e vitrine; *Técnico Direto* focado em orçamento rápido).
- **Qualificador Interativo de Orçamento:** um diferencial importante do site gerado é um mini-formulário em etapas (ex.: escolha do serviço + faixa de medida ou bairro). Quando o visitante clica para chamar no WhatsApp, a mensagem já vai **montada com o serviço e o detalhe escolhido**, filtrando curiosos.
- **Compilação Final Leve:** o sistema gera apenas o CSS estritamente usado naquela página (compilado sob demanda, ficando super leve, abaixo de ~30 KB) e entrega uma pasta estática pura (HTML + CSS + imagens WebP) que abre instantaneamente em qualquer celular sem precisar de servidor ou banco de dados no site final.

---

### Etapa 6 — Painel de Operação, CRM e Publicação
O operador usa um painel web local para:
- **Cadastrar e editar clientes** com upload de logo e fotos em lote.
- **Trocar preset visual, paleta de cores e modo da logo** com regeneração em 1 clique.
- **Gerenciar o Funil Comercial (CRM):** acompanhar o status de cada empresa (*A prospectar*, *Enviado*, *Respondeu bem*, *Negociando*, *Vendido*), registrar valor de venda, anotações e ver os totais de conversão e faturamento.
- **Preview Responsivo e Entrega:** testar o site em tela de celular e desktop, copiar a mensagem de abordagem para WhatsApp, **baixar o site em ZIP** ou **publicar diretamente na hospedagem estática** (Cloudflare Pages).

---

## 3. Como Recriar Isso de Forma Mais Polida (Recomendações para a Próxima Versão)

Se outra IA for reconstruir essa ferramenta do zero como um **Web App na nuvem ou Aplicativo acessível de qualquer dispositivo**, a arquitetura recomendada mantém exatamente os mesmos motores conceituais acima, mas com estas evoluções:

1. **Banco de Dados na Nuvem + Storage de Mídia:**
   - Substituir pastas locais por um banco relacional na nuvem (para fichas de clientes, textos gerados, histórico de builds e funil CRM) e um bucket de armazenamento (para logos, fotos originais e sites gerados).
2. **Autenticação e Multi-dispositivo:**
   - Login simples para acessar a mesma carteira de clientes e previews tanto pelo computador quanto pelo celular.
3. **Processamento Assíncrono em Segundo Plano:**
   - Ao subir fotos e clicar em "Gerar Site", rodar o processamento de imagem, geração de textos com IA e compilação em fila assíncrona, mostrando o progresso em tempo real na tela.
4. **Publicação Automática via API:**
   - Em vez de depender de linha de comando instalada na máquina do usuário, integrar a publicação direto com a API do provedor de hospedagem estática (como Cloudflare Pages ou similar) usando token de conta, gerando o link público automático em segundos.
5. **Melhorias de Experiência (UX) no Painel:**
   - Pré-visualização ao vivo (live preview) ao trocar cor ou preset antes mesmo de publicar.
   - Alerta visual quando o usuário sobe fotos muito pequenas (ex.: miniaturas de mapa), mas com tratamento automático de nitidez já embutido.
   - Seletor de modo da logo visual (*Selo arredondado*, *Integrar fundo*, *Recortar fundo*, *Somente texto*) com prévia instantânea.
   - Copiloto de WhatsApp integrado ao CRM para gerar mensagens personalizadas de abordagem e quebra de objeções com base nos dados do cliente.

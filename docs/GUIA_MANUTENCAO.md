# GUIA DE MANUTENÇÃO E OPERAÇÃO (Manual do Operador)

> **Para quem é este guia:** Para você, operador da fábrica. Escrito em português direto, sem exigir que você saiba CSS ou programação tradicional. Use este manual sempre que for gerar um cliente novo, conferir o visual ou abrir um novo nicho.

---

## 1. Como Gerar o Site de um Cliente Novo (Passo a Passo)

### Passo 1 — Criar a pastinha do cliente
Dentro da pasta `entrada/`, crie uma pasta usando **apenas letras minúsculas e hífens** (sem acento e sem espaço).
- Exemplo: `entrada/serralheria-silva-campinas/`
*(Quando a Microfase 13 opcional estiver concluída, o script `core/import_csv.py` também poderá criar essas pastas em lote direto de uma planilha do Google Maps, já filtrando fixos e empresas com site.)*

### Passo 2 — Colocar a logo e as fotos (se o cliente tiver)
- Se o cliente tiver logo, salve dentro da pasta dele (ex.: `logo.png` ou `logo.jpg`).
- Se não tiver logo — ou se a logo for horrorosa/pixelada — **não coloque nada**. O sistema cria automaticamente uma **Wordmark limpa** (nome da empresa em tipografia profissional + ícone).
- Salve as melhores fotos de obras reais em `entrada/serralheria-silva-campinas/fotos/` (de preferência fotos de portões, toldos e coberturas já prontos).

### Passo 3 — Preencher o `dados.json`
Copie o arquivo `entrada/exemplo-serralheria/dados.json` para a pasta do novo cliente e troque os dados com o que você coletou no Google Maps:

| Campo | O que colocar | Atenção |
| :--- | :--- | :--- |
| `slug` | Mesmo nome da pasta | Ex.: `"serralheria-silva-campinas"` |
| `nicho` | Pasta do nicho | Ex.: `"serralheria"` |
| `nome_empresa` | Nome comercial curto | Ex.: `"Serralheria Silva"` |
| `whatsapp_e164` | Só números com `55` + DDD | Ex.: `"5519999998888"` (sem traço nem espaço) |
| `telefone_exibicao` | Como aparece escrito no site | Ex.: `"(19) 99999-8888"` |
| `cidade` / `uf` / `bairro` | Localização real | Usado na copy e no SEO local |
| `latitude` / `longitude` | Coordenadas do Google Maps | Clique direito no pino do Maps → copiar números |
| `servicos_brutos` | Lista do que eles fazem | Ex.: `["Portão basculante", "Toldo policarbonato"]` |
| `avaliacoes_reais` | 3 a 6 reviews reais (4 ou 5★) | Se não tiver, deixe `[]` (o bloco some sozinho) |
| `forcar_wordmark` | `false` ou `true` | Mude para `true` se a logo do cliente ficou feia no teste |

### Passo 4 — Rodar o gerador
No terminal, rode apenas 1 comando:

```bash
python gerar.py --cliente serralheria-silva-campinas
```

*Dicas de comandos úteis:*
- **Testar ajustes visuais sem gastar cota do Gemini:** `python gerar.py --cliente serralheria-silva-campinas --sem-ia`
- **Pedir para a IA reescrever a copy do zero (ignorando cache):** `python gerar.py --cliente serralheria-silva-campinas --forcar-ia`

### Passo 5 — Ver o site antes de publicar
Rode no terminal:

```bash
python -m http.server -d dist/serralheria-silva-campinas 8080
```

Abra `http://localhost:8080` no navegador. Aperte `F12` → clique no ícone de celular (barra superior) e escolha largura **`390px`** (iPhone) para ver como o cliente real vai enxergar no celular.

### Passo 6 — Publicar grátis no Cloudflare Pages
1. Acesse o painel do **Cloudflare Pages** → *Create application* → *Pages* → *Upload assets*.
2. Arraste a pasta **`dist/serralheria-silva-campinas/`** inteira.
3. Em 20 segundos o site está no ar com HTTPS grátis.

---

## 2. Inspeção Visual de 60 Segundos (Sem Precisar Ser Designer)

Antes de mandar o link para o dono da serralheria, faça **estas 5 checagens binárias (Sim / Não)**. Se qualquer uma der **Não**, aplique a correção indicada abaixo.

### 1. Teste da Dobra no Celular (`390px`)
- **Pergunta:** Título, subtítulo e botão principal cabem bem na primeira tela do celular, sem texto cortado e sem a página "sambar" para os lados (scroll horizontal)?
- **Se der NÃO:** Abra `cache/<slug>_copy.json` e encurte `hero.headline` para menos de 42 caracteres, ou peça à IA: *"O bloco X está gerando scroll horizontal em 390px, corrija o overflow no template"*.

### 2. Teste dos 3 CTAs (Zero Cara de Spam)
- **Pergunta:** Contando do topo até o rodapé, existem no máximo **3 botões de ação** na página inteira (Hero, Qualificador e Final)?
- **Se der NÃO:** Peça à IA: *"Remova botões extras; o projeto só permite 3 CTAs conforme docs/PLANO_MESTRE.md"*.

### 3. Teste da Logo e Contraste
- **Pergunta:** A logo aparece limpa (sem quadrado branco feio em volta) ou a Wordmark está nítida? E o texto dentro dos botões coloridos dá para ler facilmente sem forçar a vista?
- **Se a logo ficou feia:** Não perca tempo tentando consertar a imagem. Coloque `"forcar_wordmark": true` no `dados.json` e rode com `--sem-ia`.
- **Se o contraste ficou ruim:** Peça à IA: *"O contraste do botão falhou visualmente; audite o cálculo WCAG em core/color_engine.py"*.

### 4. Teste Real do Qualificador (O Coração da Venda)
- **Pergunta:** Ao clicar nas 3 etapas (testando uma vez sabendo tudo e outra marcando *"Não sei / Preciso de orientação"*), o botão abre o WhatsApp com o número certo e a mensagem organizada?
- **Se der NÃO:** Verifique se `whatsapp_e164` começa com `55` + DDD. Se o texto veio estranho ou com `undefined`, peça à IA para corrigir `blocos/qualifier.html`.

### 5. Teste da Verdade (Zero Alucinação)
- **Pergunta:** Telefone, bairro, horário, avaliações e pino do mapa batem 100% com o Google Maps real do cliente?
- **Se der NÃO:** Corrija diretamente em `entrada/<slug>/dados.json` e rode novamente com `--sem-ia`.

---

## 3. Como Trocar o Visual de um Cliente Sem Saber CSS

Se dois clientes da mesma cidade ficarem parecidos demais, você muda o visual em 15 segundos editando **apenas 1 ou 2 palavras** no arquivo `cache/<slug>_copy.json` e rodando `--sem-ia`:

- **Trocar o estilo do topo (`layout.hero_variant`):**
  - `"hero_split"` → texto de um lado, foto do outro (clássico moderno).
  - `"hero_dark"` → fundo grafite escuro industrial (passa peso e sofisticação).
  - `"hero_central"` → texto centralizado limpo (ótimo quando o cliente não tem foto boa).
- **Trocar a paleta de cores (`layout.paleta_preferida`):**
  - `"aco_laranja"` | `"grafite_amarelo"` | `"naval_cobre"` (para o nicho `serralheria`).
- **Trocar o layout dos serviços (`layout.services_variant`):**
  - `"services_grid"` ou `"services_cards_photo"`.

Depois de salvar o JSON, rode:
```bash
python gerar.py --cliente <slug> --sem-ia
```

---

## 4. Como Adicionar um Novo Nicho (Plug-and-Play)

Quando quiser testar outro nicho (ex.: `redes_protecao`, `desentupidora`, `vidracaria`), você **NÃO mexe no motor `core/`**:

1. Duplique a pasta `nichos/serralheria/` e renomeie para `nichos/redes_protecao/`.
2. Edite `nichos/redes_protecao/config.json`:
   - Ajuste as 3 paletas de cores que combinam com o novo nicho (ex.: azul confiança + cinza claro para redes de proteção).
   - Troque as opções padrão do qualificador (ex.: *Apartamento / Varanda / Janela / Piscina* + opção *"Não sei qual malha escolher"*).
3. Edite `nichos/redes_protecao/prompt_regras.txt` com os termos técnicos, dores e garantias reais do novo nicho — mantendo sempre o ângulo de **organizar e filtrar pedidos** (mostrando que o Qualificador poupa o tempo do dono no WhatsApp, seja para fechar mais serviços ou para atender melhor quando a agenda já está cheia).
4. Coloque **3 a 5 fotos horizontais de alta qualidade** (mínimo `1200px` de largura, sem marca d'água) em `nichos/redes_protecao/assets_fallback/`.
5. No `dados.json` do novo cliente, coloque `"nicho": "redes_protecao"` e rode `python gerar.py --cliente <slug>`.

---

## 5. Plano B: O que fazer se a API do Gemini cair

Mesmo que a API do Gemini esteja fora do ar no mundo inteiro, **sua produção não para**. O motor já tenta automaticamente modelos reserva (`GEMINI_FALLBACK_MODELS`), mas se todos falharem, siga estes 4 passos simples:

### (a) Como saber que a API caiu
Ao rodar `python gerar.py --cliente <slug>`, o terminal vai avisar algo como:
- `Erro 429 (RESOURCE_EXHAUSTED)` ou `Erro 502/503 (Service Unavailable)` em **todos** os modelos (principal e reservas), interrompendo antes de montar a página.

### (b) Como gerar o texto usando um chat comum (de graça)
1. Abra o arquivo `docs/PROMPT_PLANO_B_MANUAL.md` e **copie todo o texto** abaixo da linha tracejada.
2. Abra o arquivo `entrada/<slug>/dados.json` do cliente e copie todo o conteúdo dele.
3. No prompt que você copiou, substitua a marcação `[COLE O dados.json AQUI]` pelo `dados.json` do cliente.
4. Cole tudo no chat web do **Gemini**, **Google AI Studio** ou **Claude** e envie. A IA vai devolver um bloco de JSON puro.

### (c) Onde e com qual nome salvar a resposta
1. Copie o JSON inteiro que a IA respondeu (começando em `{` e terminando em `}`).
2. Salve dentro da pasta **`cache/`** (na raiz do projeto) com o nome exato:
   - **`cache/<slug>_copy.json`**
   - *Exemplo:* se a pasta do cliente for `entrada/serralheria-silva-campinas/`, salve como **`cache/serralheria-silva-campinas_copy.json`**.

### (d) Qual comando rodar para montar o site sem chamar a API
Agora rode no terminal com a flag `--sem-ia`:

```bash
python gerar.py --cliente <slug> --sem-ia
```

O `builder.py` vai ler o seu `cache/<slug>_copy.json` automaticamente, validar todos os limites, processar fotos/cores e gerar o site final pronto em `dist/<slug>/` **sem gastar nada e sem tocar na API**.

---

## 6. Primeiros Socorros (Erros Comuns e Troca de IA)

### Erro `429`, `502` ou `503` na API do Gemini
Significa horário de pico ou instabilidade na API. O `ai_writer.py` tenta de novo com espera crescente e alterna sozinho para os modelos reserva configurados no `.env` (`GEMINI_FALLBACK_MODELS`). Se ainda assim todos falharem, aguarde 2 minutos ou use o **Plano B (Seção 5 acima)**.

### "Quero trocar de IA agora (AI Studio ↔ Antigravity)"
Sempre que abrir uma sessão nova em outra IA, cole apenas este prompt curto:

> *"Leia `docs/PLANO_MESTRE.md` e `docs/PASSAGEM_DE_BASTAO.md`. Confirme qual é a próxima microfase pendente e execute somente ela, respeitando todas as regras (máximo 500 linhas por arquivo, máximo 3 CTAs, zero CSS inline/CDN). Ao terminar, me dê o comando de teste e atualize o `PASSAGEM_DE_BASTAO.md`."*

### O site mudou no JSON, mas o visual não atualizou no navegador
1. Confira se rodou `python gerar.py --cliente <slug> --sem-ia` depois de salvar o arquivo.
2. No navegador, dê **Ctrl + Shift + R** (recarregamento forçado sem cache).

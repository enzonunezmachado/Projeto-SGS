# SPEC: Combinador Visual Real de Templates (SGS)

## Problema atual
O `catalogo.html` gerado anteriormente renderizou blocos isolados sem o CSS compilado completo e sem as variáveis de tema/nicho, ficando preto e branco e impossível de avaliar visualmente.

## Objetivo
Criar/substituir o script `gerar_catalogo.py` para gerar um **Combinador Visual Real** (`preview_combinador.html`) que renderize os templates **com o visual real de produção** (cores, fontes, Tailwind CLI compilado e imagens reais de placeholder).

## Requisitos Obrigatórios

1. **Usar o Pipeline Real de Estilo (Proibido HTML preto e branco):**
   - Ler o sistema real de temas/nichos do projeto (ex.: Serralheria / Industrial, Clínica / Clean, Climatização / Técnico) com todas as variáveis CSS (`:root`), Google Fonts e classes de tema aplicadas.
   - Compilar um CSS real via Tailwind CLI cobrindo **todos** os 15 blocos de uma vez (sem estourar ou omitir classes por causa do teste de 30 KB, pois este arquivo é apenas ferramenta local de auditoria).
   - Embutir o CSS compilado diretamente dentro da página/preview gerado (inline ou caminho garantido) para funcionar abrindo o arquivo direto no Chrome com dois cliques, sem precisar de servidor ou perder estilo.

2. **Visualização de Site Completo (em vez de blocos soltos):**
   - Mostrar **1 site inteiro montado** dentro do preview (Header + Hero + Serviços + Footer juntos) usando dados completos e realistas do nicho selecionado.
   - Barra fixa e compacta no topo da tela com seletores rápidos (setas `Anterior / Próximo` e dropdown com o ID exato de cada bloco):
     - **Nicho / Paleta:** alterna cores, textos e fotos entre pelo menos 3 nichos reais do SGS.
     - **Header:** alterna entre os 3 headers.
     - **Hero:** alterna entre os 5 heroes.
     - **Serviços:** alterna entre os 5 seções de serviços.
     - **Footer:** alterna entre os 2 footers.
     - **Tela:** alterna entre **Desktop (100%)** e **Celular (390px centralizado)**.

3. **Sistema de Triagem Rápida (para decidir o que fica e o que vai pro lixo):**
   - Ao lado de cada seletor (Header, Hero, Serviços, Footer), colocar botões de status para o bloco atualmente exibido: **Aprovar**, **Ajustar** (abre campo curto de nota) e **Lixo**.
   - Salvar as marcações no `localStorage` para não perder se recarregar a página.
   - Botão **"Copiar Relatório"** que copia uma lista limpa agrupada por categoria com o ID de cada bloco, veredito e observações.

4. **Segurança do Projeto:**
   - **Não alterar** nenhum template de produção nem os testes existentes (inclusive manter a regra de 30 KB intocada por enquanto).
   - Garantir que `python gerar_catalogo.py` rode sem erro e já deixe o `preview_combinador.html` pronto para abrir no navegador.

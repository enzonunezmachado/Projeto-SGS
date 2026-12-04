# Imagens Fallback — Nicho: Serralheria, Toldos e Coberturas

Esta pasta guarda de **3 a 5 fotos horizontais de alta qualidade** usadas automaticamente pelo `core/image_processor.py` como imagem do **Hero** sempre que o cliente não possuir uma foto horizontal boa (largura mínima `1000px`, sem tremido e sem print de celular).

## Padrão Obrigatório das Fotos
- **Orientação:** Sempre **horizontal (paisagem)**, proporção recomendada `16:9` ou `3:2`.
- **Resolução mínima:** `1200 x 800 px` (ideal `1600 x 1000 px`).
- **Formato:** `.jpg`, `.jpeg`, `.png` ou `.webp` (o motor converte automaticamente para `.webp` otimizado na hora do build).
- **Sem marca d'água** e sem texto/telefone colado na imagem.

## Sugestão dos 5 Arquivos Ideais
Salve nesta pasta com nomes simples (sem acento nem espaço):
1. `hero_01_portao_basculante.jpg` — Portão residencial moderno em aço/metalon (fachada limpa, luz do dia).
2. `hero_02_cobertura_garagem.jpg` — Cobertura metálica ou pergolado com policarbonato bem acabado.
3. `hero_03_toldo_fachada.jpg` — Toldo em policarbonato ou estrutura metálica instalada em casa/comércio.
4. `hero_04_oficina_solda.jpg` — Serralheiro trabalhando em estrutura metálica / solda profissional (ótimo para `hero_dark`).
5. `hero_05_portao_deslizante.jpg` — Portão automático deslizante contemporâneo em tom grafite/preto fosco.

> **Dica de custo R$ 0:** Você pode usar fotos livres de direitos comerciais (Pexels / Unsplash) ou boas fotos autorizadas de obras limpas. Se a pasta estiver vazia durante testes locais, o `image_processor.py` sinaliza ausência de foto de Hero para que o template ative o modo visual limpo sem imagem quebrada.

"""Dados determinísticos (fatos + copy) dos 3 perfis fixos da Galeria de Teste.

Mantido separado de `core/galeria_teste.py` para respeitar o limite de 500 linhas
e garantir 0 chamadas à API de IA durante a validação visual.
"""

from __future__ import annotations

from core.schemas import ClientFacts, GoogleReview, SiteCopyAI
from core.schemas_v3 import DesignV3Config


def obter_facts_e_copy_perfil(perfil_id: str) -> tuple[ClientFacts, SiteCopyAI]:
    """Retorna `(ClientFacts, SiteCopyAI)` determinísticos para o perfil de teste."""
    if perfil_id == "teste-ideal":
        return _perfil_ideal()
    if perfil_id == "teste-texturizado":
        return _perfil_texturizado()
    if perfil_id == "teste-pobre":
        return _perfil_pobre()
    raise ValueError(f"Perfil de teste desconhecido: '{perfil_id}'")


def _perfil_ideal() -> tuple[ClientFacts, SiteCopyAI]:
    facts = ClientFacts(
        slug="teste-ideal",
        nicho="serralheria",
        nome_empresa="Aço Forte Serralheria",
        whatsapp_e164="5511998123456",
        telefone_exibicao="(11) 99812-3456",
        cidade="São Bernardo do Campo",
        uf="SP",
        bairro="Rudge Ramos",
        endereco_completo="Av. Caminho do Mar, 1420 - Rudge Ramos, São Bernardo do Campo - SP",
        horario_funcionamento="Seg a Sex 08h às 18h · Sáb 08h às 13h",
        nota_google=4.9,
        total_avaliacoes=64,
        anos_experiencia=14,
        servicos_brutos=[
            "Portões basculantes e deslizantes automatizados",
            "Grades de segurança sob medida",
            "Coberturas metálicas e pergolados",
            "Escadas e corrimãos em ferro e inox",
        ],
        avaliacoes_reais=[
            GoogleReview(
                autor="Carlos Eduardo M.",
                nota=5,
                texto="Entregaram o portão basculante no prazo combinado, solda limpa e pintura eletrostática impecável.",
                data_relativa="há 2 semanas",
            ),
            GoogleReview(
                autor="Fernanda Oliveira",
                nota=5,
                texto="Fizeram a medição aqui em Rudge Ramos no mesmo dia e o corrimão da escada ficou muito firme.",
                data_relativa="há 1 mês",
            ),
            GoogleReview(
                autor="Roberto Almeida",
                nota=5,
                texto="Preço justo, equipe pontual e acabamento reforçado na cobertura da garagem.",
                data_relativa="há 2 meses",
            ),
        ],
        logo_arquivo="logo.png",
        fotos_arquivos=[f"fotos/galeria_{i:02d}.jpg" for i in range(1, 7)],
        motor_visual="v3_modular",
        design_v3=DesignV3Config(dna="industrial", seed=101),
    )
    copy = SiteCopyAI.model_validate(
        {
            "layout": {
                "hero_variant": "hero_split",
                "services_variant": "services_grid",
                "paleta_preferida": "naval_cobre",
            },
            "seo": {
                "title": "Aço Forte Serralheria | São Bernardo do Campo - SP",
                "description": "Portões automáticos, grades, corrimãos e coberturas metálicas sob medida em São Bernardo do Campo com medição técnica no local.",
            },
            "hero": {
                "eyebrow": "Serralheria em São Bernardo - SP",
                "headline": "Portões e estruturas em aço sob medida",
                "subheadline": "Fabricação própria com medição técnica no local, solda reforçada e instalação limpa para casas e empresas.",
                "cta_label": "Simular Orçamento Grátis",
            },
            "barra_confianca": [
                {"valor": "14 anos", "rotulo": "Fabricação própria", "icone": "award"},
                {"valor": "4,9 ★", "rotulo": "64 avaliações Google", "icone": "shield-check"},
                {"valor": "Sob medida", "rotulo": "Medição técnica local", "icone": "ruler"},
                {"valor": "Garantia", "rotulo": "Estrutura e instalação", "icone": "wrench"},
            ],
            "servicos_titulo": "Soluções metálicas sob medida",
            "servicos": [
                {
                    "titulo": "Portões Automáticos",
                    "descricao": "Modelos basculantes e deslizantes com chapa reforçada, trilhos alinhados e preparação para motor rápido.",
                    "destaque_tecnico": "Chapa galvanizada reforçada",
                    "icone": "lock",
                },
                {
                    "titulo": "Grades de Proteção",
                    "descricao": "Grades sob medida para janelas, fachadas e corredores com solda limpa e fundo anticorrosivo.",
                    "destaque_tecnico": "Acabamento anticorrosivo",
                    "icone": "shield-check",
                },
                {
                    "titulo": "Coberturas e Pergolados",
                    "descricao": "Estruturas metálicas para garagens e áreas externas com calhas dimensionadas e vedação segura.",
                    "destaque_tecnico": "Projeto estrutural sob medida",
                    "icone": "home",
                },
                {
                    "titulo": "Escadas e Corrimãos",
                    "descricao": "Escadas retas ou em L com degraus firmes, corrimãos ergonômicos e fixação segura na alvenaria.",
                    "destaque_tecnico": "Fixação técnica certificada",
                    "icone": "ruler",
                },
            ],
            "como_trabalhamos": [
                {"titulo": "Briefing rápido", "descricao": "Você envia o tipo de peça e a região pelo qualificador do WhatsApp."},
                {"titulo": "Medição no local", "descricao": "Visitamos o imóvel para conferir vãos, prumo e especificação do aço."},
                {"titulo": "Fabricação própria", "descricao": "Corte, solda e pintura executados na oficina com controle de prazo."},
                {"titulo": "Instalação limpa", "descricao": "Montagem final ajustada, testes completos e entrega organizada."},
            ],
            "qualificador": {
                "titulo": "Monte seu pedido em 1 minuto",
                "subtitulo": "Escolha o serviço e a medida aproximada para agilizar o retorno da oficina pelo WhatsApp.",
                "etapa1_pergunta": "Qual serviço você precisa?",
                "etapa1_opcoes": ["Portão Basculante", "Portão Deslizante", "Cobertura Metálica", "Grades e Corrimão"],
                "etapa1_opcao_indeciso": "Não sei qual modelo é melhor",
                "etapa2_pergunta": "Qual a medida aproximada?",
                "etapa2_opcoes": ["Até 3 metros", "De 3m a 6 metros", "Acima de 6 metros"],
                "etapa2_opcao_indeciso": "Não sei a medida exata",
                "etapa3_pergunta": "Em qual bairro será o serviço?",
                "cta_label": "Enviar Pedido no WhatsApp",
            },
            "faq": [
                {"pergunta": "Vocês fazem medição no local antes do orçamento final?", "resposta": "Sim. Após um pré-orçamento pelo WhatsApp, agendamos a visita técnica para conferir medidas exatas e estrutura."},
                {"pergunta": "O portão já pode ser entregue pronto para automatização?", "resposta": "Sim, fabricamos a folha balanceada e preparada para motor basculante ou deslizante conforme a largura do vão."},
                {"pergunta": "Qual o prazo médio de fabricação e instalação?", "resposta": "O prazo varia conforme a complexidade da peça e fica combinado por escrito no fechamento do pedido."},
                {"pergunta": "Vocês atendem residências e estabelecimentos comerciais?", "resposta": "Atendemos casas, condomínios, lojas e galpões em São Bernardo do Campo e cidades vizinhas do ABC."},
            ],
            "cta_final": {
                "headline": "Peça seu orçamento direto com a oficina",
                "subtext": "Envie sua ideia pelo WhatsApp e receba orientação técnica clara sobre material, prazo e instalação.",
                "cta_label": "Falar no WhatsApp Agora",
            },
        }
    )
    return facts, copy


def _perfil_texturizado() -> tuple[ClientFacts, SiteCopyAI]:
    facts = ClientFacts(
        slug="teste-texturizado",
        nicho="marmoraria",
        nome_empresa="Pedra Nobre Marmoraria",
        whatsapp_e164="5511997654321",
        telefone_exibicao="(11) 99765-4321",
        cidade="Barueri",
        uf="SP",
        bairro="Alphaville Industrial",
        endereco_completo="Al. Araguaia, 815 - Alphaville Industrial, Barueri - SP",
        horario_funcionamento="Seg a Sex 08h30 às 17h30 · Sáb 09h às 13h",
        nota_google=5.0,
        total_avaliacoes=42,
        anos_experiencia=11,
        servicos_brutos=[
            "Bancadas de cozinha em quartzo e granito",
            "Lavatórios esculpidos em mármore",
            "Ilhas e áreas gourmet sob medida",
            "Escadas, soleiras e nichos em meia-esquadria",
        ],
        avaliacoes_reais=[
            GoogleReview(
                autor="Mariana Costa",
                nota=5,
                texto="O acabamento em meia-esquadria da ilha da cozinha ficou perfeito, sem emenda aparente.",
                data_relativa="há 3 semanas",
            ),
            GoogleReview(
                autor="Lucas Ferreira",
                nota=5,
                texto="Ajudaram a escolher a pedra ideal para área gourmet e instalaram sem sujeira no apartamento.",
                data_relativa="há 1 mês",
            ),
            GoogleReview(
                autor="Patrícia Nunes",
                nota=5,
                texto="Lavatórios esculpidos entregues exatamente na medida da marcenaria. Recomendo muito.",
                data_relativa="há 2 meses",
            ),
        ],
        logo_arquivo="logo.png",
        fotos_arquivos=[f"fotos/galeria_{i:02d}.jpg" for i in range(1, 13)],
        motor_visual="v3_modular",
        design_v3=DesignV3Config(dna="editorial", seed=202),
    )
    copy = SiteCopyAI.model_validate(
        {
            "layout": {
                "hero_variant": "hero_split",
                "services_variant": "services_grid",
                "paleta_preferida": "ardosia_bronze",
            },
            "seo": {
                "title": "Pedra Nobre Marmoraria | Bancadas em Barueri - SP",
                "description": "Bancadas em quartzo, granito e mármore com corte em meia-esquadria e instalação limpa em Barueri e Alphaville.",
            },
            "hero": {
                "eyebrow": "Marmoraria em Barueri - SP",
                "headline": "Bancadas e lavatórios com corte preciso",
                "subheadline": "Mármores, granitos e quartzos executados em meia-esquadria com conferência técnica na obra e entrega no prazo.",
                "cta_label": "Solicitar Orçamento Grátis",
            },
            "barra_confianca": [
                {"valor": "11 anos", "rotulo": "Corte e polimento fino", "icone": "award"},
                {"valor": "5,0 ★", "rotulo": "42 avaliações Google", "icone": "shield-check"},
                {"valor": "45°", "rotulo": "Acabamento meia-esquadria", "icone": "ruler"},
                {"valor": "Na obra", "rotulo": "Medição e assentamento", "icone": "building-2"},
            ],
            "servicos_titulo": "Peças sob medida em pedra natural e quartzo",
            "servicos": [
                {
                    "titulo": "Bancadas de Cozinha",
                    "descricao": "Corte preciso para cooktop e cuba com reforço estrutural e impermeabilização profissional.",
                    "destaque_tecnico": "Impermeabilização inclusa",
                    "icone": "sparkles",
                },
                {
                    "titulo": "Lavatórios Esculpidos",
                    "descricao": "Cubas esculpidas com rampa removível para limpeza prática e encaixe exato no gabinete.",
                    "destaque_tecnico": "Rampa removível oculta",
                    "icone": "building-2",
                },
                {
                    "titulo": "Áreas Gourmet e Ilhas",
                    "descricao": "Pedras resistentes ao calor e uso diário com acabamento polido ou escovado sob medida.",
                    "destaque_tecnico": "Alta resistência térmica",
                    "icone": "home",
                },
                {
                    "titulo": "Escadas e Soleiras",
                    "descricao": "Degraus, espelhos, soleiras e pingadeiras recortados em lote uniforme da mesma chapa.",
                    "destaque_tecnico": "Veios alinhados na chapa",
                    "icone": "ruler",
                },
            ],
            "como_trabalhamos": [
                {"titulo": "Escolha da pedra", "descricao": "Orientamos entre granito, mármore e quartzo conforme o uso do ambiente."},
                {"titulo": "Medição na obra", "descricao": "Conferimos esquadro, cubas e pontos hidráulicos antes de cortar."},
                {"titulo": "Corte e polimento", "descricao": "Produção com acabamento em 45 graus e revisão minuciosa das juntas."},
                {"titulo": "Assentamento limpo", "descricao": "Instalação nivelada, vedação correta e entrega pronta para uso."},
            ],
            "qualificador": {
                "titulo": "Orce sua bancada em 3 passos",
                "subtitulo": "Informe o ambiente e o porte da obra para receber uma estimativa rápida pelo WhatsApp.",
                "etapa1_pergunta": "Qual peça você quer orçar?",
                "etapa1_opcoes": ["Bancada de Cozinha", "Lavatório Esculpido", "Área Gourmet / Ilha", "Escada e Soleiras"],
                "etapa1_opcao_indeciso": "Não sei qual pedra escolher",
                "etapa2_pergunta": "Quantas peças tem o projeto?",
                "etapa2_opcoes": ["Peça única (até 2,5m)", "2 a 3 peças", "Obra completa"],
                "etapa2_opcao_indeciso": "Preciso de medição no local",
                "etapa3_pergunta": "Em qual bairro fica o imóvel?",
                "cta_label": "Enviar Medidas no WhatsApp",
            },
            "faq": [
                {"pergunta": "Qual a diferença prática entre granito e quartzo na cozinha?", "resposta": "O quartzo oferece visual uniforme e baixa porosidade; já o granito natural resiste muito bem ao calor direto."},
                {"pergunta": "Vocês fazem a furação da cuba e do cooktop?", "resposta": "Sim, realizamos todos os recortes técnicos com base no gabarito da cuba e dos eletros antes da entrega."},
                {"pergunta": "Quando devo agendar a medição das bancadas?", "resposta": "O ideal é medir quando os revestimentos e a base de alvenaria ou marcenaria já estiverem definidos."},
                {"pergunta": "Atendem apartamentos em condomínios de Alphaville e Barueri?", "resposta": "Sim, seguimos todas as normas de horário, proteção de elevador e limpeza exigidas pelos condomínios."},
            ],
            "cta_final": {
                "headline": "Traga seu projeto para a marmoraria",
                "subtext": "Envie a planta ou uma foto do espaço no WhatsApp e receba orientação sobre pedra e acabamento.",
                "cta_label": "Orçar pelo WhatsApp",
            },
        }
    )
    return facts, copy


def _perfil_pobre() -> tuple[ClientFacts, SiteCopyAI]:
    facts = ClientFacts(
        slug="teste-pobre",
        nicho="marcenaria",
        nome_empresa="Marcenaria Silva & Filhos",
        whatsapp_e164="5511991112233",
        telefone_exibicao="(11) 99111-2233",
        cidade="Embu das Artes",
        uf="SP",
        bairro="Centro",
        endereco_completo="Rua da Matriz, 240 - Centro, Embu das Artes - SP",
        horario_funcionamento="Seg a Sex 08h às 17h30 · Sáb 08h às 12h",
        nota_google=4.8,
        total_avaliacoes=19,
        anos_experiencia=None,
        servicos_brutos=[
            "Cozinhas planejadas em MDF",
            "Guarda-roupas e closets sob medida",
            "Painéis ripados e racks de sala",
        ],
        avaliacoes_reais=[
            GoogleReview(
                autor="Ana Paula Ribeiro",
                nota=5,
                texto="Fizeram os armários da cozinha e área de serviço com ótimo aproveitamento do espaço pequeno.",
                data_relativa="há 1 mês",
            ),
            GoogleReview(
                autor="Marcos Vinícius",
                nota=5,
                texto="Atendimento direto com o marceneiro, ferragens com amortecimento e montagem muito caprichada.",
                data_relativa="há 3 meses",
            ),
        ],
        logo_arquivo=None,
        fotos_arquivos=[f"fotos/galeria_{i:02d}.jpg" for i in range(1, 5)],
        motor_visual="v3_modular",
        design_v3=DesignV3Config(dna="clean", seed=303),
    )
    copy = SiteCopyAI.model_validate(
        {
            "layout": {
                "hero_variant": "hero_split",
                "services_variant": "services_grid",
                "paleta_preferida": "nogueira_carvalho",
            },
            "seo": {
                "title": "Marcenaria Silva & Filhos | Móveis em Embu das Artes",
                "description": "Cozinhas planejadas, guarda-roupas e painéis sob medida em Embu das Artes com MDF resistente e montagem cuidadosa.",
            },
            "hero": {
                "eyebrow": "Marcenaria em Embu das Artes",
                "headline": "Móveis planejados sob medida para sua casa",
                "subheadline": "Atendimento direto com o marceneiro, chapas de MDF selecionadas e aproveitamento inteligente de cada ambiente.",
                "cta_label": "Pedir Orçamento Grátis",
            },
            "barra_confianca": [
                {"valor": "4,8 ★", "rotulo": "19 avaliações Google", "icone": "shield-check"},
                {"valor": "MDF 18mm", "rotulo": "Estrutura reforçada", "icone": "ruler"},
                {"valor": "Direto", "rotulo": "Sem intermediários", "icone": "home"},
                {"valor": "Prazo", "rotulo": "Combinado em contrato", "icone": "clock"},
            ],
            "servicos_titulo": "Ambientes planejados sob medida",
            "servicos": [
                {
                    "titulo": "Cozinhas Planejadas",
                    "descricao": "Armários inferiores e aéreos com dobradiças suaves e proteção reforçada contra umidade na área da pia.",
                    "destaque_tecnico": "Ferragens com amortecimento",
                    "icone": "home",
                },
                {
                    "titulo": "Guarda-Roupas e Closets",
                    "descricao": "Divisórias pensadas para sua rotina, gavetas com corrediças telescópicas e portas alinhadas.",
                    "destaque_tecnico": "Aproveitamento até o teto",
                    "icone": "ruler",
                },
                {
                    "titulo": "Painéis e Racks de Sala",
                    "descricao": "Painéis ripados com passagem oculta de fios e acabamento limpo para TV e eletrônicos.",
                    "destaque_tecnico": "Fiação oculta integrada",
                    "icone": "sparkles",
                },
            ],
            "como_trabalhamos": [
                {"titulo": "Conversa inicial", "descricao": "Você conta quais ambientes deseja mobiliar e envia medidas ou fotos."},
                {"titulo": "Visita e medição", "descricao": "Conferimos paredes, tomadas e padrões de MDF diretamente no imóvel."},
                {"titulo": "Produção própria", "descricao": "Corte, fitamento e pré-montagem feitos com atenção aos detalhes."},
                {"titulo": "Montagem final", "descricao": "Instalação nivelada, regulagem das portas e limpeza do ambiente."},
            ],
            "qualificador": {
                "titulo": "Comece seu projeto sob medida",
                "subtitulo": "Escolha os ambientes desejados para conversar direto com a marcenaria no WhatsApp.",
                "etapa1_pergunta": "Qual ambiente você quer mobiliar?",
                "etapa1_opcoes": ["Cozinha Planejada", "Guarda-Roupa / Closet", "Painel e Rack", "Escritório / Loja"],
                "etapa1_opcao_indeciso": "Quero ajuda para planejar",
                "etapa2_pergunta": "Qual o porte do projeto?",
                "etapa2_opcoes": ["1 ambiente", "2 a 3 ambientes", "Imóvel completo"],
                "etapa2_opcao_indeciso": "Ainda não tenho as medidas",
                "etapa3_pergunta": "Em qual bairro fica o imóvel?",
                "cta_label": "Chamar no WhatsApp",
            },
            "faq": [
                {"pergunta": "Vocês fazem móveis para apartamentos pequenos?", "resposta": "Sim, projetamos soluções sob medida para aproveitar cada canto sem comprometer a circulação."},
                {"pergunta": "Posso escolher a cor do MDF e o modelo dos puxadores?", "resposta": "Sim, levamos catálogo de amostras na visita técnica para você comparar tons sob a luz real do ambiente."},
                {"pergunta": "As ferragens têm amortecimento nas portas e gavetas?", "resposta": "Trabalhamos com dobradiças e corrediças de boa procedência com fechamento suave."},
                {"pergunta": "Como funciona o pagamento e o prazo de entrega?", "resposta": "Tudo fica detalhado em proposta clara com datas de fabricação e montagem definidas antes do início."},
            ],
            "cta_final": {
                "headline": "Converse direto com quem fabrica",
                "subtext": "Envie os ambientes que você quer planejar e agende a medição sem complicação em Embu das Artes.",
                "cta_label": "Falar com a Marcenaria",
            },
        }
    )
    return facts, copy

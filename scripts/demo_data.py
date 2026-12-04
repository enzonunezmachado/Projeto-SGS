"""Dados demo compartilhados para scripts de preview dos blocos (sem custo de IA)."""

from __future__ import annotations

from core.schemas import SiteCopyAI


def criar_copy_demo() -> SiteCopyAI:
    """Retorna um SiteCopyAI válido e completo para previews estáticos locais."""
    return SiteCopyAI.model_validate(
        {
            "layout": {
                "hero_variant": "hero_split",
                "services_variant": "services_grid",
                "paleta_preferida": "aco_laranja",
            },
            "seo": {
                "title": "Serralheria Horizonte | Portões e Toldos em Campinas",
                "description": (
                    "Fabricação própria de portões automáticos, toldos e coberturas "
                    "sob medida em Campinas. Organize seu pedido em 1 minuto."
                ),
            },
            "hero": {
                "eyebrow": "Serralheria e Toldos em Campinas",
                "headline": "Portões e Coberturas Sob Medida",
                "subheadline": (
                    "Fabricação própria em aço galvanizado e instalação agendada. "
                    "Organize seu pedido em 1 minuto e receba orientação técnica."
                ),
                "cta_label": "Simular Orçamento Grátis",
            },
            "barra_confianca": [
                {"valor": "4.9 ★", "rotulo": "Avaliação no Google", "icone": "award"},
                {"valor": "12 anos", "rotulo": "De Oficina Própria", "icone": "shield-check"},
                {"valor": "Sob Medida", "rotulo": "Medição Técnica Local", "icone": "ruler"},
            ],
            "servicos_titulo": "Serviços com Fabricação Própria",
            "servicos": [
                {
                    "titulo": "Portão Basculante Automático",
                    "descricao": "Estrutura reforçada com contrapeso balanceado e motor rápido para garagens residenciais.",
                    "destaque_tecnico": "Aço galvanizado + pintura",
                    "icone": "lock",
                },
                {
                    "titulo": "Toldos em Policarbonato",
                    "descricao": "Proteção contra sol e chuva para corredores, janelas e fachadas com vedação completa.",
                    "destaque_tecnico": "Proteção UV + calha alumínio",
                    "icone": "sun",
                },
                {
                    "titulo": "Coberturas para Garagem",
                    "descricao": "Projetos estruturais calculados para cobrir vagas e áreas gourmet sem colunas no meio.",
                    "destaque_tecnico": "Solda MIG + garantia estrutural",
                    "icone": "home",
                },
            ],
            "como_trabalhamos": [
                {
                    "titulo": "1. Pedido Organizado",
                    "descricao": "Você informa serviço, porte e bairro em 3 cliques sem perder tempo.",
                },
                {
                    "titulo": "2. Visita Técnica",
                    "descricao": "Vamos até o local tirar medidas exatas e indicar o melhor material.",
                },
                {
                    "titulo": "3. Instalação Garantida",
                    "descricao": "Fabricamos na oficina própria e instalamos com acabamento limpo.",
                },
            ],
            "qualificador": {
                "titulo": "Monte seu Pedido em 1 Minuto",
                "subtitulo": "Nosso atendimento já recebe seu pedido organizado para responder com agilidade.",
                "etapa1_pergunta": "Qual serviço você precisa hoje?",
                "etapa1_opcoes": [
                    "Portão Basculante",
                    "Portão Deslizante",
                    "Toldo Policarbonato",
                    "Cobertura Metálica",
                ],
                "etapa1_opcao_indeciso": "Não sei qual modelo é melhor",
                "etapa2_pergunta": "Qual é a largura ou porte aproximado?",
                "etapa2_opcoes": ["Até 3 metros", "De 3m a 6 metros", "Acima de 6 metros"],
                "etapa2_opcao_indeciso": "Não sei a medida exata",
                "etapa3_pergunta": "Em qual bairro ou cidade será a obra?",
                "cta_label": "Enviar Pedido no WhatsApp",
            },
            "faq": [
                {
                    "pergunta": "Vocês fazem visita técnica para tirar as medidas?",
                    "resposta": "Sim. Após o pré-orçamento organizado pelo WhatsApp, agendamos a medição exata no local antes da fabricação.",
                },
                {
                    "pergunta": "Qual o prazo médio de entrega e instalação?",
                    "resposta": "Portões e coberturas padrão levam de 10 a 18 dias úteis após aprovação, variando conforme acabamento e automação.",
                },
                {
                    "pergunta": "O portão já acompanha motor e controles?",
                    "resposta": "Podemos entregar completo com automatizador dimensionado para o peso do portão e controles codificados.",
                },
                {
                    "pergunta": "Como funciona a garantia dos serviços?",
                    "resposta": "Oferecemos garantia estrutural de solda e pintura, além da garantia de fábrica para motores instalados por nossa equipe.",
                },
            ],
            "cta_final": {
                "headline": "Pronto para Orçar com Quem Entende?",
                "subtext": "Fale direto com a oficina pelo WhatsApp e agende sua avaliação técnica em Campinas.",
                "cta_label": "Falar com a Oficina",
            },
        }
    )

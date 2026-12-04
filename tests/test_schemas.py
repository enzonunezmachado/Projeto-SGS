"""Testes unitários do contrato Pydantic (Microfase 2)."""

import json
import unittest
from pathlib import Path

from pydantic import ValidationError

from core.schemas import ClientFacts, NicheConfig, SiteCopyAI

BASE_DIR = Path(__file__).resolve().parent.parent


def _payload_site_copy_valido() -> dict:
    return {
        "layout": {
            "hero_variant": "hero_split",
            "services_variant": "services_grid",
            "paleta_preferida": "aco_laranja",
        },
        "seo": {
            "title": "Serralheria Horizonte | Portões e Toldos em Campinas",
            "description": (
                "Fabricação própria de portões automáticos, toldos e coberturas "
                "sob medida em Campinas. Solicite seu orçamento organizado."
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
            "etapa2_opcoes": [
                "Até 3 metros",
                "De 3m a 6 metros",
                "Acima de 6 metros",
            ],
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


def _payload_niche_config_valido() -> dict:
    return {
        "nicho": "serralheria",
        "nome_exibicao": "Serralheria, Portões e Coberturas",
        "schema_org_type": "HomeAndConstructionBusiness",
        "icone_wordmark": "wrench",
        "paleta_padrao": "aco_laranja",
        "paletas": {
            "aco_laranja": {
                "nome": "Aço e Laranja Industrial",
                "brand": "#D95D16",
                "brand_ink": "#FFFFFF",
                "surface": "#F8FAFC",
                "surface_alt": "#FFFFFF",
                "ink": "#0F172A",
                "muted": "#475569",
                "border": "#E2E8F0",
            }
        },
        "fontes": {
            "display": "Space Grotesk",
            "body": "Inter",
            "google_fonts_url": "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Space+Grotesk:wght@600;700&display=swap",
        },
        "radius": "0.5rem",
        "blocos_ativos": ["header", "hero", "trust_bar", "services", "qualifier", "location_footer"],
        "qualificador_padrao": {
            "etapa1_opcoes": ["Portão Basculante", "Portão Deslizante", "Toldo", "Cobertura"],
            "etapa1_opcao_indeciso": "Não sei qual modelo é melhor",
            "etapa2_opcoes": ["Até 3 metros", "3m a 6 metros", "Acima de 6 metros"],
            "etapa2_opcao_indeciso": "Não sei a medida exata",
        },
    }


class TestSchemas(unittest.TestCase):
    def test_cliente_exemplo_valido(self) -> None:
        dados_path = BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json"
        raw = json.loads(dados_path.read_text(encoding="utf-8"))
        cliente = ClientFacts.model_validate(raw)
        self.assertEqual(cliente.slug, "exemplo-serralheria")
        self.assertEqual(cliente.uf, "SP")
        self.assertTrue(cliente.whatsapp_e164.startswith("55"))

    def test_whatsapp_sem_55_falha(self) -> None:
        dados_path = BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json"
        raw = json.loads(dados_path.read_text(encoding="utf-8"))
        raw["whatsapp_e164"] = "19998765432"
        with self.assertRaises(ValidationError):
            ClientFacts.model_validate(raw)

    def test_slug_com_espaco_ou_maiuscula_falha(self) -> None:
        dados_path = BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json"
        raw = json.loads(dados_path.read_text(encoding="utf-8"))
        raw["slug"] = "Serralheria Horizonte"
        with self.assertRaises(ValidationError):
            ClientFacts.model_validate(raw)

    def test_site_copy_ai_valido(self) -> None:
        copy = SiteCopyAI.model_validate(_payload_site_copy_valido())
        self.assertEqual(copy.layout.hero_variant, "hero_split")
        self.assertEqual(len(copy.servicos), 3)

    def test_headline_com_60_caracteres_falha(self) -> None:
        payload = _payload_site_copy_valido()
        payload["hero"]["headline"] = "A" * 60
        with self.assertRaises(ValidationError):
            SiteCopyAI.model_validate(payload)

    def test_icone_fora_da_whitelist_falha(self) -> None:
        payload = _payload_site_copy_valido()
        payload["servicos"][0]["icone"] = "rocket-invalido"
        with self.assertRaises(ValidationError):
            SiteCopyAI.model_validate(payload)

    def test_niche_config_valido_e_paleta_invalida_falha(self) -> None:
        cfg = NicheConfig.model_validate(_payload_niche_config_valido())
        self.assertEqual(cfg.paleta_padrao, "aco_laranja")

        invalido = _payload_niche_config_valido()
        invalido["paleta_padrao"] = "nao_existe"
        with self.assertRaises(ValidationError):
            NicheConfig.model_validate(invalido)


if __name__ == "__main__":
    unittest.main()

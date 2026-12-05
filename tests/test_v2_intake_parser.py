"""Testes automatizados da V2 — MT 2.1: Extrator de Intake via Gemini."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from core.intake_parser import (
    IntakeParserError,
    IntakeResult,
    _normalizar_numero,
    criar_rascunho_de_texto,
    extrair_dados_brutos,
    normalizar_telefone_br,
)
from core.schemas import ClientFacts
from core.workspace import carregar_cliente

BASE_DIR = Path(__file__).resolve().parent.parent


class _MockModels:
    def __init__(self, payloads: list[dict | str]) -> None:
        self._payloads = list(payloads)
        self.calls: list[dict] = []

    def generate_content(self, *, model: str, contents: str, config: object) -> SimpleNamespace:
        self.calls.append({"model": model, "contents": contents, "config": config})
        atual = self._payloads.pop(0) if self._payloads else {}
        if isinstance(atual, dict):
            return SimpleNamespace(text=json.dumps(atual, ensure_ascii=False))
        return SimpleNamespace(text=atual)


class _MockGeminiClient:
    def __init__(self, payloads: list[dict | str]) -> None:
        self.models = _MockModels(payloads)


class TestV2IntakeParser(unittest.TestCase):
    def test_extracao_texto_completo_normaliza_whatsapp_uf_e_servicos(self) -> None:
        texto = (
            "Serralheria Aço Forte\n"
            "4,9 ★ (38 avaliações)\n"
            "Av. Brasil, 1200 - Centro, Campinas - São Paulo\n"
            "Horário: Seg a Sex 8h às 18h\n"
            "WhatsApp: (19) 99123-4567\n"
            "Fazemos portão basculante, portão deslizante, coberturas metálicas.\n"
            "Atendimento com medição gratuita na região."
        )
        resposta_mock = {
            "dados": {
                "nome_empresa": "  Serralheria Aço Forte  ",
                "nicho": "serralheria",
                "whatsapp_e164": "(19) 99123-4567",
                "telefone_exibicao": None,
                "cidade": "Campinas",
                "uf": "São Paulo",
                "bairro": "Centro",
                "endereco_completo": "Av. Brasil, 1200 - Centro, Campinas - SP",
                "horario_funcionamento": "Seg a Sex: 8h às 18h",
                "nota_google": "4,9",
                "total_avaliacoes": "38",
                "anos_experiencia": None,
                "servicos_brutos": [
                    "Portão basculante",
                    "portão basculante",
                    "Portão deslizante",
                    "Coberturas metálicas",
                ],
                "observacoes_dono": "Atendimento com medição gratuita na região.",
                "avaliacoes_reais": [
                    {
                        "autor": "Marcos Silva",
                        "nota": 5,
                        "texto": "Excelente acabamento no portão automático e entrega no prazo.",
                        "data_relativa": "há 2 semanas",
                    }
                ],
            },
            "campos_faltantes": [],
            "observacoes": [],
        }
        client = _MockGeminiClient([resposta_mock])

        res = extrair_dados_brutos(texto, nicho="serralheria", client=client)

        self.assertIsInstance(res, IntakeResult)
        self.assertEqual(res.dados.nome_empresa, "Serralheria Aço Forte")
        self.assertEqual(res.dados.whatsapp_e164, "5519991234567")
        self.assertEqual(res.dados.telefone_exibicao, "(19) 99123-4567")
        self.assertEqual(res.dados.uf, "SP")
        self.assertEqual(res.dados.nota_google, 4.9)
        self.assertEqual(res.dados.total_avaliacoes, 38)
        self.assertIsNone(res.dados.anos_experiencia)
        self.assertEqual(
            res.dados.servicos_brutos,
            ["Portão basculante", "Portão deslizante", "Coberturas metálicas"],
        )
        self.assertEqual(len(res.dados.avaliacoes_reais), 1)
        self.assertEqual(res.campos_faltantes, [])
        self.assertEqual(client.models.calls[0]["config"].temperature, 0.0)

    def test_texto_minimo_mantem_ausentes_como_none_e_lista_campos_faltantes(self) -> None:
        texto = "Vidraçaria Cristal - WhatsApp 11 98888-7766"
        resposta_mock = {
            "dados": {
                "nome_empresa": "Vidraçaria Cristal",
                "nicho": "vidracaria",
                "whatsapp_e164": "11 98888-7766",
                "telefone_exibicao": None,
                "cidade": None,
                "uf": None,
                "bairro": None,
                "endereco_completo": None,
                "horario_funcionamento": None,
                "nota_google": None,
                "total_avaliacoes": None,
                "anos_experiencia": None,
                "servicos_brutos": [],
                "observacoes_dono": None,
                "avaliacoes_reais": [],
            },
            "campos_faltantes": ["cidade", "servicos_brutos"],
            "observacoes": [],
        }
        client = _MockGeminiClient([resposta_mock])

        res = extrair_dados_brutos(texto, nicho="vidracaria", client=client)

        self.assertEqual(res.dados.nome_empresa, "Vidraçaria Cristal")
        self.assertEqual(res.dados.whatsapp_e164, "5511988887766")
        self.assertEqual(res.dados.telefone_exibicao, "(11) 98888-7766")
        self.assertIsNone(res.dados.cidade)
        self.assertIsNone(res.dados.uf)
        self.assertIsNone(res.dados.endereco_completo)
        self.assertIsNone(res.dados.anos_experiencia)
        self.assertEqual(res.dados.servicos_brutos, [])
        for campo in ("cidade", "uf", "bairro", "endereco_completo", "horario_funcionamento", "servicos_brutos"):
            self.assertIn(campo, res.campos_faltantes)
        self.assertNotIn("whatsapp_e164", res.campos_faltantes)

    def test_sanitizacao_pos_ia_converte_lixo_em_none_sem_quebrar_client_facts(self) -> None:
        resposta_mock = {
            "dados": {
                "nome_empresa": "Clima Sul Ar-Condicionado",
                "nicho": "ar_condicionado",
                "whatsapp_e164": "+55 (41) 3344-5566",
                "telefone_exibicao": "Não informado",
                "cidade": "Curitiba",
                "uf": "pr",
                "bairro": "Água Verde",
                "endereco_completo": "Av. República Argentina, 900 - Água Verde, Curitiba - PR",
                "horario_funcionamento": "Seg a Sex: 8h30 às 18h",
                "nota_google": "N/A",
                "total_avaliacoes": "",
                "anos_experiencia": "Não informado",
                "servicos_brutos": ["Instalação de split", "N/A", "", "Limpeza e higienização", "Não informado"],
                "observacoes_dono": "N/A",
                "avaliacoes_reais": [{"autor": "N/A", "nota": 5, "texto": ""}],
                "cor_primaria": "Não informado",
                "cor_secundaria": "1a2b3c",
                "preset": "",
            },
            "campos_faltantes": [],
            "observacoes": ["N/A", ""],
        }
        # Testa também remoção de cerca ```json ... ```
        raw_com_cerca = f"```json\n{json.dumps(resposta_mock, ensure_ascii=False)}\n```"
        client = _MockGeminiClient([raw_com_cerca])

        res = extrair_dados_brutos(
            "Clima Sul Ar-Condicionado (41) 3344-5566 (41) 99911-2233 Curitiba PR",
            nicho="ar_condicionado",
            client=client,
        )

        self.assertEqual(res.dados.whatsapp_e164, "554133445566")
        self.assertEqual(res.dados.telefone_exibicao, "(41) 3344-5566")
        self.assertEqual(res.dados.uf, "PR")
        self.assertIsNone(res.dados.nota_google)
        self.assertIsNone(res.dados.total_avaliacoes)
        self.assertIsNone(res.dados.anos_experiencia)
        self.assertIsNone(res.dados.observacoes_dono)
        self.assertIsNone(res.dados.cor_primaria)
        self.assertEqual(res.dados.cor_secundaria, "#1A2B3C")
        self.assertIsNone(res.dados.preset)
        self.assertEqual(res.dados.avaliacoes_reais, [])
        self.assertEqual(res.dados.servicos_brutos, ["Instalação de split", "Limpeza e higienização"])
        self.assertTrue(any("Mais de um telefone" in obs for obs in res.observacoes))

        # Deve validar perfeitamente em ClientFacts sem quebrar
        facts = ClientFacts.model_validate(res.dados.to_client_facts_dict("clima-sul"))
        self.assertEqual(facts.slug, "clima-sul")
        self.assertIsNone(facts.cor_primaria)
        self.assertEqual(facts.cor_secundaria, "#1A2B3C")

    def test_criar_rascunho_de_texto_salva_dados_e_meta_via_workspace(self) -> None:
        resposta_mock = {
            "dados": {
                "nome_empresa": "Serralheria São João",
                "nicho": "serralheria",
                "whatsapp_e164": "11 97777-1234",
                "telefone_exibicao": "(11) 97777-1234",
                "cidade": "Osasco",
                "uf": "SP",
                "bairro": "Vila Yara",
                "endereco_completo": "Av. dos Autonomistas, 1500 - Vila Yara, Osasco - SP",
                "horario_funcionamento": "Seg a Sex: 8h às 17h",
                "nota_google": None,
                "total_avaliacoes": None,
                "anos_experiencia": None,
                "servicos_brutos": ["Portão automático", "Grades de proteção"],
                "observacoes_dono": None,
                "avaliacoes_reais": [],
            },
            "campos_faltantes": [],
            "observacoes": [],
        }
        client = _MockGeminiClient([resposta_mock])

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            criado = criar_rascunho_de_texto(
                "Serralheria São João Osasco SP",
                nicho="serralheria",
                client=client,
                base_dir=root,
            )
            self.assertEqual(criado.slug, "serralheria-sao-joao")
            self.assertTrue(criado.dados_path.is_file())
            self.assertTrue(criado.meta_path.is_file())
            self.assertEqual(criado.meta.status, "rascunho")

            facts_lido, meta_lido = carregar_cliente("serralheria-sao-joao", base_dir=root)
            self.assertEqual(facts_lido.nome_empresa, "Serralheria São João")
            self.assertEqual(facts_lido.whatsapp_e164, "5511977771234")
            self.assertEqual(meta_lido.status, "rascunho")

    def test_erros_e_normalizador_telefone(self) -> None:
        self.assertEqual(normalizar_telefone_br("011 91234-5678"), ("5511912345678", "(11) 91234-5678"))
        self.assertEqual(normalizar_telefone_br("0800-123-4567"), (None, None))
        self.assertEqual(normalizar_telefone_br("123"), (None, None))
        self.assertEqual(_normalizar_numero("38", 0, inteiro=True), 38)
        self.assertEqual(_normalizar_numero("38.0", 0, inteiro=True), 38)
        self.assertIsNone(_normalizar_numero("38.5", 0, inteiro=True))
        self.assertIsNone(_normalizar_numero(4.7, 0, inteiro=True))
        self.assertEqual(_normalizar_numero("4,9", 1.0, 5.0), 4.9)
        with self.assertRaises(IntakeParserError):
            extrair_dados_brutos("   ", nicho="serralheria", client=_MockGeminiClient([]))

    def test_arquivos_mt21_abaixo_de_500_linhas(self) -> None:
        for rel in ("core/intake_parser.py", "tests/test_v2_intake_parser.py"):
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


if __name__ == "__main__":
    unittest.main()

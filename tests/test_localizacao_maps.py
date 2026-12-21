"""Testes puros (stdlib) da resolução de localização via Google Maps, CEP e planilha."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from core.localizacao_maps import (
    LocalizacaoMaps,
    eh_bairro_padrao_suspeito,
    eh_cidade_padrao_suspeita,
    extrair_cep,
    extrair_coordenadas_url_maps,
    extrair_localizacao_endereco,
    montar_atualizacoes_localizacao_maps,
    resolver_localizacao_maps,
)
from core.melhorias_v3 import sincronizar_cache_copy_ao_editar
from core.sheets_parser import parsear_csv_leads

BASE_DIR = Path(__file__).resolve().parent.parent


class TestLocalizacaoMaps(unittest.TestCase):
    """Garante que nenhum lead/site receba 'Centro, São Paulo - SP' hardcoded no lugar da região do Maps."""

    def test_extrair_coordenadas_url_maps_todos_formatos(self) -> None:
        url_sousa = (
            "https://www.google.com/maps/place/Serralheria+Sousa/data="
            "!4m7!3m6!1s0x94ce5356bcf0b835:0xd30f98b9f6e96c1"
            "!8m2!3d-23.6726424!4d-46.7570196!16s%2Fg%2F11xd4skxr2!19sChIJNbjwvFZTzpQRwZZun4v5MA0"
        )
        self.assertEqual(extrair_coordenadas_url_maps(url_sousa), (-23.6726424, -46.7570196))

        url_at = "https://www.google.com/maps/place/Teste/@-23.6351749,-46.752402,17z/data=!3m1!4b1"
        self.assertEqual(extrair_coordenadas_url_maps(url_at), (-23.6351749, -46.752402))

        url_q = "https://maps.google.com/?q=-23.8530761,-46.8357121"
        self.assertEqual(extrair_coordenadas_url_maps(url_q), (-23.8530761, -46.8357121))

        self.assertEqual(extrair_coordenadas_url_maps("https://www.google.com/maps/place/SemCoord"), (None, None))

    def test_extrair_localizacao_endereco_formatos_reais_br(self) -> None:
        # Formato Google Maps com ", Brasil" e CEP no final
        loc_boa = extrair_localizacao_endereco(
            "Endereço: R. Beta - Cipó-Guaçu, Embu-Guaçu - SP, 06900-000, Brasil"
        )
        self.assertEqual(loc_boa.bairro, "Cipó-Guaçu")
        self.assertEqual(loc_boa.cidade, "Embu-Guaçu")
        self.assertEqual(loc_boa.uf, "SP")
        self.assertEqual(loc_boa.cep, "06900-000")

        # Bairro separado por vírgula (sem " - ")
        loc_virg = extrair_localizacao_endereco(
            "Av. Cristiano Clemente da Silva, 335, Capão Redondo, São Paulo - SP, 05833-000, Brasil"
        )
        self.assertEqual(loc_virg.bairro, "Capão Redondo")
        self.assertEqual(loc_virg.cidade, "São Paulo")
        self.assertEqual(loc_virg.uf, "SP")
        self.assertEqual(loc_virg.cep, "05833-000")

        # Rua com complemento sem bairro/cidade (caso real da Serralheria Sousa e ForjaSul na planilha)
        loc_sousa = extrair_localizacao_endereco("Av Cristiano Clemente da Silva, 335")
        self.assertEqual(loc_sousa.cidade, "")
        self.assertEqual(loc_sousa.bairro, "")
        self.assertEqual(loc_sousa.endereco, "Av Cristiano Clemente da Silva, 335")

        loc_bloco = extrair_localizacao_endereco("Rua Açucena-Branca, 32 - Bl c")
        self.assertEqual(loc_bloco.cidade, "")
        self.assertEqual(loc_bloco.bairro, "")

        # Apenas cidade-UF
        loc_cid = extrair_localizacao_endereco("Embu-Guaçu - SP")
        self.assertEqual(loc_cid.cidade, "Embu-Guaçu")
        self.assertEqual(loc_cid.uf, "SP")
        self.assertEqual(loc_cid.bairro, "")

        self.assertEqual(extrair_cep("Av Cristiano Clemente da Silva, 335 · CEP 05833000"), "05833-000")

    def test_resolver_e_atualizar_serralheria_sousa_sem_centro(self) -> None:
        url_sousa = (
            "https://www.google.com/maps/place/Serralheria+Sousa/data="
            "!4m7!3m6!1s0x94ce5356bcf0b835:0xd30f98b9f6e96c1"
            "!8m2!3d-23.6726424!4d-46.7570196"
        )
        # Simula registro antigo salvo com o bug ("Centro", "São Paulo")
        facts_antigo = SimpleNamespace(
            nome_empresa="Serralheria Sousa",
            cidade="São Paulo",
            uf="SP",
            bairro="Centro",
            endereco_completo="Av Cristiano Clemente da Silva, 335",
            cep="05833-000",
            link_maps=url_sousa,
            latitude=None,
            longitude=None,
        )
        self.assertTrue(eh_bairro_padrao_suspeito(facts_antigo))
        self.assertTrue(eh_cidade_padrao_suspeita(facts_antigo))

        # Cliente realmente no Centro (onde "Centro" consta no endereço) NÃO é alterado
        facts_centro_real = SimpleNamespace(
            nome_empresa="Serralheria Centro Real",
            cidade="Embu das Artes",
            uf="SP",
            bairro="Centro",
            endereco_completo="Av. Elias Yazbek, 1200 - Centro, Embu das Artes - SP",
            cep="06803-000",
            link_maps="https://maps.google.com/?q=-23.649,-46.852",
            latitude=None,
            longitude=None,
        )
        self.assertFalse(eh_bairro_padrao_suspeito(facts_centro_real))
        self.assertFalse(eh_cidade_padrao_suspeita(facts_centro_real))

        def fake_cep(cep: str) -> LocalizacaoMaps | None:
            if cep == "05833-000":
                return LocalizacaoMaps(
                    cidade="São Paulo",
                    uf="SP",
                    bairro="Capão Redondo",
                    endereco="Avenida Cristiano Clemente da Silva - Capão Redondo, São Paulo - SP",
                    cep="05833-000",
                )
            return None

        updates = montar_atualizacoes_localizacao_maps(
            facts_antigo,
            resolver_remoto=True,
            cep_lookup=fake_cep,
        )
        self.assertEqual(updates["bairro"], "Capão Redondo")
        self.assertAlmostEqual(updates["latitude"], -23.6726424, places=5)
        self.assertAlmostEqual(updates["longitude"], -46.7570196, places=5)

        # Sem CEP e com coord_lookup -> usa Nominatim
        loc_coord = resolver_localizacao_maps(
            endereco="Av Cristiano Clemente da Silva, 335",
            link_maps=url_sousa,
            coord_lookup=lambda lat, lng: LocalizacaoMaps(
                cidade="São Paulo",
                uf="SP",
                bairro="Capão Redondo",
                cep="05833-000",
                latitude=lat,
                longitude=lng,
            ),
        )
        self.assertEqual(loc_coord.bairro, "Capão Redondo")
        self.assertEqual(loc_coord.cep, "05833-000")

    def test_sincronizar_cache_copy_propaga_troca_de_centro_em_todo_texto(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache_path = root / "cache" / "serralheria-sousa_copy.json"
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(
                json.dumps(
                    {
                        "seo": {
                            "title": "Serralheria Sousa | Centro, São Paulo - SP",
                            "description": "Toldos e serralheria no Centro, São Paulo - SP.",
                        },
                        "hero": {
                            "eyebrow": "Desde 2010 no Centro, São Paulo - SP",
                            "subheadline": "Atendemos residências e comércios no Centro com medição no local.",
                        },
                        "sobre": {
                            "texto": "Oficina localizada no Centro com entrega rápida.",
                        },
                        "faq": [
                            {"pergunta": "Vocês atendem o Centro?", "resposta": "Sim, atendemos todo o Centro e região."}
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            ant = SimpleNamespace(nome_empresa="Serralheria Sousa", cidade="São Paulo", uf="SP", bairro="Centro")
            nov = SimpleNamespace(nome_empresa="Serralheria Sousa", cidade="São Paulo", uf="SP", bairro="Capão Redondo")
            self.assertTrue(sincronizar_cache_copy_ao_editar("serralheria-sousa", ant, nov, base_dir=root))

            atualizado = json.loads(cache_path.read_text(encoding="utf-8"))
            texto_todo = json.dumps(atualizado, ensure_ascii=False)
            self.assertNotIn("Centro", texto_todo)
            self.assertIn("Capão Redondo", atualizado["seo"]["title"])
            self.assertIn("Capão Redondo", atualizado["hero"]["eyebrow"])
            self.assertIn("Capão Redondo", atualizado["hero"]["subheadline"])
            self.assertIn("Capão Redondo", atualizado["sobre"]["texto"])
            self.assertIn("Capão Redondo", atualizado["faq"][0]["resposta"])

    def test_csv_parser_nao_inventa_centro_e_arquivos_abaixo_de_500_linhas(self) -> None:
        csv_sousa = (
            "ID,Empresa,Cidade / Bairro,Nicho,URL Google Maps\n"
            '51,Serralheria Sousa,"Av Cristiano Clemente da Silva, 335",Serralheria,'
            "https://www.google.com/maps/place/Serralheria+Sousa/data=!8m2!3d-23.6726424!4d-46.7570196\n"
        ).encode("utf-8")
        leads, _ = parsear_csv_leads(csv_sousa)
        self.assertEqual(len(leads), 1)
        self.assertEqual(leads[0].bairro, "")
        self.assertEqual(leads[0].cidade, "")
        self.assertEqual(leads[0].endereco, "Av Cristiano Clemente da Silva, 335")

        # Confirma que nenhum fallback hardcoded para "Centro" permanece em core/sheets_sync.py
        sync_src = (BASE_DIR / "core" / "sheets_sync.py").read_text(encoding="utf-8")
        self.assertNotIn('else "Centro"', sync_src)
        self.assertNotIn('else "São Paulo"', sync_src)

        for rel in (
            "core/localizacao_maps.py",
            "core/sheets_parser.py",
            "core/sheets_sync.py",
            "core/melhorias_v3.py",
            "core/ai_writer.py",
            "painel_web/routes_wizard.py",
            "painel_web/routes_avaliacoes.py",
            "painel_web/routes_midia.py",
            "tests/test_localizacao_maps.py",
        ):
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


if __name__ == "__main__":
    unittest.main()

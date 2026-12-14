"""Testes unitários da Fase 2: Sincronização Google Sheets, CSV flexível e proteção contra sobrescrita."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from core.sheets_sync import (
    carregar_config_sheets,
    carregar_leads_sincronizados,
    importar_lead_para_workspace,
    normalizar_url_google_sheets,
    parsear_csv_leads,
    salvar_config_sheets,
    salvar_csv_offline,
)
from core.workspace import carregar_cliente, registrar_deploy, salvar_cliente
from painel_web.app import criar_app

BASE_DIR = Path(__file__).resolve().parent.parent


class TestSheetsSyncFase2(unittest.TestCase):
    """Cobre normalização de URL, CSV com ';' e colunas renomeadas, API REST e não-sobrescrita."""

    def test_normalizar_url_google_sheets_converte_edit_e_bloqueia_ssrf(self) -> None:
        url_edit = "https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit?usp=sharing#gid=987654"
        self.assertEqual(
            normalizar_url_google_sheets(url_edit),
            "https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/export?format=csv&gid=987654",
        )

        url_pub = "https://docs.google.com/spreadsheets/d/e/2PACX-1vTestSheetId123456/pub?gid=42&single=true&output=csv"
        self.assertEqual(
            normalizar_url_google_sheets(url_pub),
            "https://docs.google.com/spreadsheets/d/e/2PACX-1vTestSheetId123456/pub?output=csv&gid=42&single=true",
        )

        for ruim in (
            "http://127.0.0.1:8000/export?format=csv",
            "https://169.254.169.254/latest/meta-data",
            "http://docs.google.com/spreadsheets/d/123456789012/edit",
            "https://evil.example.com/spreadsheets/d/123456789012/edit",
            "https://docs.google.com/document/d/123456789012/edit",
        ):
            with self.assertRaises(ValueError, msg=f"Deveria rejeitar: {ruim}"):
                normalizar_url_google_sheets(ruim)

    def test_parsear_csv_ponto_e_virgula_bom_colunas_renomeadas_e_extras(self) -> None:
        csv_br = (
            "\ufeffEstabelecimento;Ramo;Zap Contato;Local;Link Maps;Etapa;Responsavel Extra;Prioridade\n"
            "Serralheria Boa Esperança;Metalúrgica e Portões;(11) 99876-5432;Embu-Guaçu - SP;"
            "https://maps.app.goo.gl/boa123;Novo;João;Alta\n"
            "Vidraçaria Cristal Azul;Box e Vidros;11988776655;Campinas - SP;"
            "https://maps.app.goo.gl/cristal;Contatado;Maria;Média\n"
        ).encode("utf-8")

        leads, colunas = parsear_csv_leads(csv_br)
        self.assertEqual(len(colunas), 8)
        self.assertEqual(len(leads), 2)

        l1, l2 = leads
        self.assertEqual(l1.nome, "Serralheria Boa Esperança")
        self.assertEqual(l1.nicho, "serralheria")
        self.assertEqual(l1.whatsapp_e164, "5511998765432")
        self.assertEqual(l1.cidade, "Embu-Guaçu")
        self.assertEqual(l1.uf, "SP")
        self.assertEqual(l1.slug_sugerido, "serralheria-boa-esperanca")
        self.assertEqual(l1.extras, {"Responsavel Extra": "João", "Prioridade": "Alta"})
        self.assertIn("https://wa.me/5511998765432?text=", l1.whatsapp_abordagem_url or "")

        self.assertEqual(l2.nicho, "vidracaria")
        self.assertEqual(l2.whatsapp_e164, "5511988776655")
        self.assertEqual(l2.cidade, "Campinas")

    def test_recarregar_planilha_e_importar_nunca_sobrescrevem_cliente_salvo(self) -> None:
        csv_bytes = (
            "Empresa,Nicho,WhatsApp,Cidade,UF,Google Maps\n"
            "Oficina do Aço,Serralheria,(11) 97777-1111,Sorocaba,SP,https://maps.app.goo.gl/oficina1\n"
        ).encode("utf-8")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_csv_offline(csv_bytes, base_dir=root)

            res1 = carregar_leads_sincronizados(base_dir=root)
            self.assertTrue(res1.ok)
            self.assertEqual(res1.fonte, "csv_offline")
            self.assertEqual(res1.total_leads, 1)
            self.assertFalse(res1.leads[0].ja_salvo)

            # Importa o lead pela primeira vez
            slug, criado = importar_lead_para_workspace(res1.leads[0], base_dir=root)
            self.assertTrue(criado)
            self.assertEqual(slug, "oficina-do-aco")

            # Operador edita manualmente nome e observações no cliente salvo
            facts_orig, _ = carregar_cliente(slug, base_dir=root)
            facts_edit = facts_orig.model_copy(
                update={
                    "nome_empresa": "Oficina do Aço EDITADA MANUALMENTE",
                    "observacoes_dono": "Texto salvo pelo operador não pode sumir",
                }
            )
            salvar_cliente(slug, facts_edit, base_dir=root)
            registrar_deploy(
                slug,
                "https://oficina-do-aco.pages.dev",
                cloudflare_project_name="oficina-do-aco-prod",
                base_dir=root,
            )

            # Planilha atualizada muda o nome e telefone na nuvem
            csv_v2 = (
                "Empresa,Nicho,WhatsApp,Cidade,UF,Google Maps\n"
                "Oficina do Aço NOVO NOME PLANILHA,Serralheria,(11) 90000-0000,Sorocaba,SP,https://maps.app.goo.gl/oficina1\n"
            ).encode("utf-8")
            salvar_csv_offline(csv_v2, base_dir=root)

            res2 = carregar_leads_sincronizados(base_dir=root)
            self.assertEqual(res2.total_ja_salvos, 1)
            self.assertTrue(res2.leads[0].ja_salvo)
            self.assertEqual(res2.leads[0].slug_local, slug)

            # Tentar importar de novo deve retornar criado=False e manter dados locais intactos
            slug2, criado2 = importar_lead_para_workspace(res2.leads[0], base_dir=root)
            self.assertFalse(criado2)
            self.assertEqual(slug2, slug)

            facts_final, meta_final = carregar_cliente(slug, base_dir=root)
            self.assertEqual(facts_final.nome_empresa, "Oficina do Aço EDITADA MANUALMENTE")
            self.assertEqual(facts_final.observacoes_dono, "Texto salvo pelo operador não pode sumir")
            self.assertEqual(meta_final.cloudflare_project_name, "oficina-do-aco-prod")

    def test_rotas_api_sheets_config_leads_upload_e_importar(self) -> None:
        csv_online = (
            "Nome,Categoria,Telefone,Cidade,UF,Link Maps,Status\n"
            "Marcenaria Pinheiro,Marcenaria,(11) 96655-4433,Jundiaí,SP,https://maps.app.goo.gl/pin1,Novo\n"
            "Marmoraria Pedra Viva,Marmoraria,(19) 95544-3322,Campinas,SP,https://maps.app.goo.gl/pedra2,Enviado\n"
        ).encode("utf-8")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = TestClient(criar_app(base_dir=root))

            # URL inválida é rejeitada com 422
            bad_cfg = client.post("/api/sheets/config", json={"sheets_url": "http://localhost:8000/bad"})
            self.assertEqual(bad_cfg.status_code, 422)

            # Configura URL válida do Google Sheets
            ok_cfg = client.post(
                "/api/sheets/config",
                json={"sheets_url": "https://docs.google.com/spreadsheets/d/1TestSheetId12345678/edit#gid=7"},
            )
            self.assertEqual(ok_cfg.status_code, 200)
            self.assertIn("export?format=csv&gid=7", ok_cfg.json()["sheets_url"])
            self.assertEqual(carregar_config_sheets(base_dir=root)["sheets_url"], ok_cfg.json()["sheets_url"])

            # Lista leads simulando download online com filtro por nicho
            with patch("core.sheets_sync._baixar_csv_sheets", return_value=csv_online):
                resp_all = client.get("/api/sheets/leads")
                self.assertEqual(resp_all.status_code, 200)
                body_all = resp_all.json()
                self.assertTrue(body_all["ok"])
                self.assertEqual(body_all["fonte"], "google_sheets")
                self.assertEqual(body_all["total_leads"], 2)

                resp_filtro = client.get("/api/sheets/leads?nicho=marmoraria&q=Campinas")
                self.assertEqual(resp_filtro.status_code, 200)
                self.assertEqual(resp_filtro.json()["total_filtrados"], 1)
                lead_marm = resp_filtro.json()["leads"][0]

                # Importa via API
                resp_imp = client.post(
                    "/api/sheets/importar",
                    json={"lead_source_id": lead_marm["lead_source_id"]},
                )
                self.assertEqual(resp_imp.status_code, 200)
                self.assertTrue(resp_imp.json()["criado"])
                self.assertEqual(resp_imp.json()["slug"], "marmoraria-pedra-viva")

                # Segunda chamada não sobrescreve
                resp_imp2 = client.post(
                    "/api/sheets/importar",
                    json={"lead_source_id": lead_marm["lead_source_id"]},
                )
                self.assertEqual(resp_imp2.status_code, 200)
                self.assertFalse(resp_imp2.json()["criado"])
                self.assertTrue(resp_imp2.json()["ja_existia"])

            # Limpa URL online e testa upload CSV offline
            salvar_config_sheets("", base_dir=root)
            resp_up = client.post(
                "/api/sheets/upload",
                files={"arquivo": ("leads.csv", csv_online, "text/csv")},
            )
            self.assertEqual(resp_up.status_code, 200)
            self.assertEqual(resp_up.json()["fonte"], "csv_offline")
            self.assertEqual(resp_up.json()["total_leads"], 2)

    def test_planilha_real_22_colunas_hyperlinks_maps_e_whatsapp_dono(self) -> None:
        csv_real = (
            "ID,Empresa,Cidade / Bairro,Nicho,Subnicho,Nota Google,Avaliações,Tem Site?,Telefone Maps,"
            "Link Google Maps,Quem Atendeu,Nome do Dono,WhatsApp do Dono,Status,Link da Prévia,"
            "Último Contato,Próximo Follow-up,Alerta Follow-up,Valor Proposta (R$),Observações,"
            "Abrir WhatsApp,URL Google Maps\n"
            "10,Serralheria Boa Esperança,\"R. Beta - Cipó-Guaçu, Embu-Guaçu - SP, 06900-000\","
            "Serralheria,Serralheria Geral,5.0,16,Não,(11) 93730-2466,Serralheria Boa Esperança,"
            "Ivan,Ivan,(11) 99999-8888,Aguardando pagamento,https://previa.example.workers.dev/,"
            "2026-12-08,2026-12-15,NO PRAZO,,Dono interessado,Abrir WhatsApp,"
            "https://www.google.com/maps/place/Serralheria+Boa+Esperanca\n"
            "4,Serralheria Muniz,R. dos Piemonteses,Serralheria,Estruturas Metálicas,5.0,24,Site Ruim,"
            "(11) 98301-5294,Serralheria Muniz,,,,Em negociação,,,,ATRASADO,,,Abrir WhatsApp,"
            "https://www.google.com/maps/place/Serralheria+Muniz\n"
        ).encode("utf-8")

        leads, colunas = parsear_csv_leads(csv_real)
        self.assertEqual(len(colunas), 22)
        self.assertEqual(len(leads), 2)

        l_boa, l_muniz = leads
        # URL real do Maps (ignora rótulo de fórmula em 'Link Google Maps')
        self.assertEqual(l_boa.link_maps, "https://www.google.com/maps/place/Serralheria+Boa+Esperanca")
        # Prioriza WhatsApp do Dono sobre Telefone Maps e ignora 'Abrir WhatsApp'
        self.assertEqual(l_boa.whatsapp_e164, "5511999998888")
        self.assertEqual(l_boa.nome_dono, "Ivan")
        self.assertEqual(l_boa.cidade, "Embu-Guaçu")
        self.assertEqual(l_boa.bairro, "Cipó-Guaçu")
        self.assertEqual(l_boa.uf, "SP")
        self.assertIn("R. Beta", l_boa.endereco)
        self.assertEqual(l_boa.nota_google, 5.0)
        self.assertEqual(l_boa.total_avaliacoes, 16)
        self.assertEqual(l_boa.tem_site, "Não")
        self.assertEqual(l_boa.alerta_followup, "NO PRAZO")
        self.assertEqual(l_boa.link_previa, "https://previa.example.workers.dev/")
        self.assertNotIn("Abrir WhatsApp", l_boa.extras)

        # Rua sem número vai para endereco (nunca para cidade)
        self.assertEqual(l_muniz.cidade, "")
        self.assertEqual(l_muniz.endereco, "R. dos Piemonteses")
        self.assertEqual(l_muniz.alerta_followup, "ATRASADO")
        self.assertEqual(l_muniz.tem_site, "Site Ruim")

        # Importação pré-preenche nota Google, avaliações, link Maps e subnicho específico
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            slug, criado = importar_lead_para_workspace(l_muniz, base_dir=root)
            self.assertTrue(criado)
            facts, _ = carregar_cliente(slug, base_dir=root)
            self.assertEqual(facts.nota_google, 5.0)
            self.assertEqual(facts.total_avaliacoes, 24)
            self.assertEqual(facts.link_maps, "https://www.google.com/maps/place/Serralheria+Muniz")
            self.assertEqual(facts.servicos_brutos[0], "Estruturas Metálicas")

            # Filtro tem_site funciona na API REST
            salvar_csv_offline(csv_real, base_dir=root)
            client = TestClient(criar_app(base_dir=root))
            r_ruim = client.get("/api/sheets/leads?tem_site=Site%20Ruim")
            self.assertEqual(r_ruim.status_code, 200)
            self.assertEqual(r_ruim.json()["total_filtrados"], 1)
            self.assertEqual(r_ruim.json()["leads"][0]["nome"], "Serralheria Muniz")

    def test_layout_dinamico_embaralhado_url_whatsapp_e_filtro_lote(self) -> None:
        csv_dinamico = (
            "  URL   WhatsApp , Coluna Futura Nova ,   Lote de Prospecção  , Link Google Maps , "
            "Empresa , ID , Status , Link da Prévia , Próximo Follow-up , Alerta Follow-up , "
            "Último Contato , Nome do Dono , WhatsApp do Dono , Telefone Maps , Valor Proposta (R$) , "
            "Observações , Quem Atendeu , Tem Site? , Nota Google , Avaliações , Cidade / Bairro , "
            "Nicho , Subnicho , URL Google Maps\n"
            "https://wa.me/5511999998888?text=Ola%20Serralheria%20Alpha,ValorExtra1,"
            "Hoje (14/12) - Bloco 1 (09h),Abrir no Maps,Serralheria Alpha,101,Novo,"
            "https://alpha.pages.dev,14/12/2026,NO PRAZO,10/12/2026,Carlos,(11) 99999-8888,"
            "(11) 3333-2222,\"R$ 1.200,00\",Curtiu a ideia,Recepção,Não,4.9,42,Osasco - SP,"
            "Serralheria,Portões Automáticos,https://www.google.com/maps/place/Alpha\n"
            ",ValorExtra2,Retomar Hoje (Atrasado),Texto Clicavel,Serralheria Beta,102,Em negociação,"
            ",14/12/2026,ATRASADO,09/12/2026,Marcos,(11) 98888-7777,,\"R$ 950,00\",Retornar às 14h,"
            "Marcos,Site Ruim,4.8,19,Barueri - SP,Serralheria,Grades,https://www.google.com/maps/place/Beta\n"
            "https://wa.me/5511977776666?text=Followup,ValorExtra3,Follow-up Amanhã (15/12),"
            "Maps Texto,Serralheria Gama,103,Aguardando pagamento,https://gama.pages.dev,"
            "15/12/2026,NO PRAZO,14/12/2026,Ana,(11) 97777-6666,,\"R$ 1.500,00\",Pix amanhã,"
            "Ana,Não,5.0,31,Cotia - SP,Serralheria,Coberturas,https://www.google.com/maps/place/Gama\n"
        ).encode("utf-8")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_csv_offline(csv_dinamico, base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            resp_all = client.get("/api/sheets/leads")
            self.assertEqual(resp_all.status_code, 200)
            body = resp_all.json()
            self.assertEqual(body["total_leads"], 3)
            self.assertEqual(
                body["lotes_disponiveis"],
                [
                    "Retomar Hoje (Atrasado)",
                    "Hoje (14/12) - Bloco 1 (09h)",
                    "Follow-up Amanhã (15/12)",
                ],
            )

            por_nome = {item["nome"]: item for item in body["leads"]}
            alpha = por_nome["Serralheria Alpha"]
            self.assertEqual(alpha["planilha_id"], "101")
            self.assertEqual(alpha["lote_prospeccao"], "Hoje (14/12) - Bloco 1 (09h)")
            self.assertEqual(
                alpha["whatsapp_abordagem_url"],
                "https://wa.me/5511999998888?text=Ola%20Serralheria%20Alpha",
            )
            self.assertEqual(alpha["link_maps"], "https://www.google.com/maps/place/Alpha")
            self.assertEqual(alpha["quem_atendeu"], "Recepção")
            self.assertEqual(alpha["valor_proposta"], "R$ 1.200,00")
            self.assertEqual(alpha["proximo_followup"], "14/12/2026")
            self.assertEqual(alpha["ultimo_contato"], "10/12/2026")

            # Quando URL WhatsApp está vazia, monta link manualmente pelo telefone
            beta = por_nome["Serralheria Beta"]
            self.assertTrue((beta["whatsapp_abordagem_url"] or "").startswith("https://wa.me/5511988887777?text="))

            # Filtro por Lote de Prospecção
            resp_lote = client.get("/api/sheets/leads", params={"lote": "Hoje (14/12) - Bloco 1 (09h)"})
            self.assertEqual(resp_lote.status_code, 200)
            self.assertEqual(resp_lote.json()["total_filtrados"], 1)
            self.assertEqual(resp_lote.json()["leads"][0]["nome"], "Serralheria Alpha")
            self.assertEqual(len(resp_lote.json()["lotes_disponiveis"]), 3)

    def test_arquivos_fase2_abaixo_de_500_linhas(self) -> None:
        for rel in (
            "core/schemas.py",
            "core/workspace.py",
            "core/sheets_parser.py",
            "core/sheets_sync.py",
            "painel_web/routes_sheets.py",
            "painel_web/routes_deploy.py",
            "painel_web/app.py",
            "tests/test_sheets_sync.py",
        ):
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


if __name__ == "__main__":
    unittest.main()

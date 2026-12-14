"""Testes puros (stdlib) da leitura dinâmica por cabeçalho da aba Leads e filtro de Lote."""

from __future__ import annotations

import csv
import io
import unittest
from pathlib import Path

from core.sheets_parser import extrair_lotes_disponiveis, parsear_csv_leads

BASE_DIR = Path(__file__).resolve().parent.parent


def _csv_bytes(headers: list[str], rows: list[list[str]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


class TestSheetsLayoutDinamico(unittest.TestCase):
    """Valida leitura 100% por nome de cabeçalho, prioridade de URLs técnicas e filtro de Lote."""

    def test_mapeamento_dinamico_em_qualquer_ordem_com_colunas_extras_e_espacos(self) -> None:
        headers = [
            "  Coluna Nova 1 ",
            "  URL   WhatsApp ",
            "URL Google Maps",
            "Link Google Maps",
            "Abrir WhatsApp",
            "  lote de prospecção ",
            "empresa",
            "id",
            "STATUS",
            "Link da Prévia",
            "Próximo Follow-up",
            "Alerta Follow-up",
            "Último Contato",
            "Nome do Dono",
            "WhatsApp do Dono",
            "Telefone Maps",
            "Valor Proposta (R$)",
            "Observações",
            "Quem Atendeu",
            "Tem Site?",
            "Nota Google",
            "Avaliações",
            "Cidade / Bairro",
            "Nicho",
            "Subnicho",
            "Outra Aba/Coluna Futura",
        ]
        row = [
            "Ignorar sem quebrar",
            "https://wa.me/5511999998888?text=Oi%20Forjasul%20mensagem%20dinamica",
            "https://www.google.com/maps/place/Forjasul",
            "Ver no Google Maps (texto clicavel)",
            "Abrir WhatsApp (texto clicavel)",
            "Hoje (14/12) - Bloco 1 (09h)",
            "Serralheria Forjasul",
            "42",
            "Em negociação",
            "https://forjasul.pages.dev",
            "15/12/2026",
            "NO PRAZO",
            "14/12/2026",
            "Roberto",
            "(11) 99999-8888",
            "(11) 3456-7890",
            "R$ 1.400,00",
            "Pediu prévia no WhatsApp",
            "Carla",
            "Não",
            "4,9",
            "57",
            "R. das Flores, 100 - Santo Amaro, São Paulo - SP",
            "Serralheria",
            "Portões Basculantes",
            "Campo futuro 2027",
        ]

        leads, cols = parsear_csv_leads(_csv_bytes(headers, [row]))
        self.assertEqual(len(cols), len(headers))
        self.assertEqual(len(leads), 1)

        lead = leads[0]
        self.assertEqual(lead.planilha_id, "42")
        self.assertEqual(lead.nome, "Serralheria Forjasul")
        self.assertEqual(lead.status_planilha, "Em negociação")
        self.assertEqual(lead.lote_prospeccao, "Hoje (14/12) - Bloco 1 (09h)")
        self.assertEqual(lead.link_previa, "https://forjasul.pages.dev")
        self.assertEqual(lead.proximo_followup, "15/12/2026")
        self.assertEqual(lead.alerta_followup, "NO PRAZO")
        self.assertEqual(lead.ultimo_contato, "14/12/2026")
        self.assertEqual(lead.nome_dono, "Roberto")
        self.assertEqual(lead.whatsapp_e164, "5511999998888")
        self.assertEqual(lead.valor_proposta, "R$ 1.400,00")
        self.assertEqual(lead.observacoes, "Pediu prévia no WhatsApp")
        self.assertEqual(lead.quem_atendeu, "Carla")
        self.assertEqual(lead.tem_site, "Não")
        self.assertEqual(lead.nota_google, 4.9)
        self.assertEqual(lead.total_avaliacoes, 57)
        self.assertEqual(lead.cidade, "São Paulo")
        self.assertEqual(lead.bairro, "Santo Amaro")
        self.assertEqual(lead.nicho, "serralheria")
        self.assertEqual(lead.subnicho, "Portões Basculantes")
        self.assertEqual(
            lead.whatsapp_abordagem_url,
            "https://wa.me/5511999998888?text=Oi%20Forjasul%20mensagem%20dinamica",
        )
        self.assertEqual(lead.link_maps, "https://www.google.com/maps/place/Forjasul")
        self.assertNotIn("Link Google Maps", lead.extras)
        self.assertNotIn("Abrir WhatsApp", lead.extras)

    def test_url_whatsapp_fallback_quando_vazia_ou_insegura_e_nunca_usa_indice_fixo(self) -> None:
        headers = ["ID", "Empresa", "WhatsApp do Dono", "Telefone Maps", "URL WhatsApp", "Link Google Maps", "URL Google Maps"]
        rows = [
            # Linha com ID preenchido mas Empresa vazia NÃO deve ler ID (row[0]) como nome da empresa
            ["999", "", "(11) 91111-2222", "", "", "Texto Maps", ""],
            # URL WhatsApp vazia -> monta manualmente pelo telefone
            ["1", "Serralheria Manual", "(11) 98765-4321", "", "", "Link clicável texto", ""],
            # URL WhatsApp maliciosa -> bloqueada e cai no fallback manual pelo Telefone Maps
            ["2", "Serralheria Segura", "", "(11) 97654-3210", "javascript:alert(1)", "https://nao-usar.example", "https://maps.google.com/?q=segura"],
            # URL WhatsApp válida mesmo sem telefone preenchido -> funciona direto
            ["3", "Serralheria Direta", "", "", "https://wa.me/5511900001111?text=Direto", "Texto", "https://maps.google.com/?q=direta"],
        ]

        leads, _ = parsear_csv_leads(_csv_bytes(headers, rows))
        self.assertEqual([item.nome for item in leads], ["Serralheria Manual", "Serralheria Segura", "Serralheria Direta"])

        l_manual, l_segura, l_direta = leads
        self.assertTrue((l_manual.whatsapp_abordagem_url or "").startswith("https://wa.me/5511987654321?text="))
        self.assertEqual(l_manual.link_maps, "")

        self.assertEqual(l_segura.url_whatsapp_planilha, "")
        self.assertTrue((l_segura.whatsapp_abordagem_url or "").startswith("https://wa.me/5511976543210?text="))
        self.assertEqual(l_segura.link_maps, "https://maps.google.com/?q=segura")

        self.assertEqual(l_direta.whatsapp_abordagem_url, "https://wa.me/5511900001111?text=Direto")
        self.assertEqual(l_direta.link_maps, "https://maps.google.com/?q=direta")

    def test_extrair_lotes_disponiveis_ordena_prioridade_diaria_sem_duplicar(self) -> None:
        headers = ["Empresa", "Lote de Prospecção"]
        rows = [
            ["Emp A", "Follow-up Amanhã (15/12)"],
            ["Emp B", "Hoje (14/12) - Bloco 1 (09h)"],
            ["Emp C", "Hoje (14/12) - Bloco 2 (10h)"],
            ["Emp D", "Retomar Hoje (Atrasado)"],
            ["Emp E", "Hoje (14/12) - Bloco 1 (09h)"],
            ["Emp F", "Backlog Semana"],
            ["Emp G", ""],
        ]
        leads, _ = parsear_csv_leads(_csv_bytes(headers, rows))
        lotes = extrair_lotes_disponiveis(leads)
        self.assertEqual(
            lotes,
            [
                "Retomar Hoje (Atrasado)",
                "Hoje (14/12) - Bloco 1 (09h)",
                "Hoje (14/12) - Bloco 2 (10h)",
                "Follow-up Amanhã (15/12)",
                "Backlog Semana",
            ],
        )

    def test_url_web_whatsapp_preservada_exata_e_status_mensagem_enviada(self) -> None:
        headers = [
            "ID",
            "Empresa",
            "Status",
            "WhatsApp do Dono",
            "Abrir WhatsApp",
            "URL WhatsApp",
        ]
        url_web_1 = "https://web.whatsapp.com/send?phone=5511999998888&text=Ol%C3%A1%20Forjasul"
        url_web_2 = "https://web.whatsapp.com/send?phone=5511977776666&text=Oi%20Metal"
        rows = [
            ["10", "Serralheria Forjasul", "Mensagem enviada", "(11) 99999-8888", "Abrir WhatsApp", url_web_1],
            ["11", "Serralheria Metal", "Novo", "(11) 97777-6666", url_web_2, ""],
            ["12", "Serralheria Texto", "Retornar pro dono", "(11) 96666-5555", "Abrir WhatsApp", ""],
        ]
        leads, _ = parsear_csv_leads(_csv_bytes(headers, rows))
        self.assertEqual(len(leads), 3)
        l1, l2, l3 = leads
        self.assertEqual(l1.status_planilha, "Mensagem enviada")
        self.assertEqual(l1.whatsapp_abordagem_url, url_web_1)
        self.assertNotIn("wa.me", l1.whatsapp_abordagem_url or "")
        self.assertEqual(l2.whatsapp_abordagem_url, url_web_2)
        self.assertNotIn("wa.me", l2.whatsapp_abordagem_url or "")
        self.assertTrue((l3.whatsapp_abordagem_url or "").startswith("https://wa.me/5511966665555?text="))

        filtros_js = (BASE_DIR / "painel_web" / "static" / "fila_leads_filtros.js").read_text(encoding="utf-8")
        funil_esperado = [
            '"Novo"',
            '"Mensagem enviada"',
            '"Não atendeu"',
            '"Retornar pro dono"',
            '"Prévia enviada"',
            '"Em negociação"',
            '"Aguardando pagamento"',
            '"Fechado"',
            '"Sem interesse"',
        ]
        posicoes = [filtros_js.index(rotulo) for rotulo in funil_esperado]
        self.assertEqual(posicoes, sorted(posicoes))

    def test_guardrails_ui_e_arquivos_abaixo_de_500_linhas(self) -> None:
        template_html = (BASE_DIR / "painel_web" / "templates" / "_home_fila_leads.html").read_text(encoding="utf-8")
        self.assertIn('id="filtro-lote-sheets"', template_html)
        self.assertIn('id="btn-status-popover"', template_html)
        self.assertIn('id="btn-limpar-filtros-sheets"', template_html)
        self.assertIn('id="status-checklist"', template_html)

        fila_js = (BASE_DIR / "painel_web" / "static" / "fila_leads.js").read_text(encoding="utf-8")
        filtros_js = (BASE_DIR / "painel_web" / "static" / "fila_leads_filtros.js").read_text(encoding="utf-8")
        self.assertIn("filtro-lote-sheets", fila_js)
        self.assertIn("btn-status-popover", fila_js)
        self.assertIn('"Abrir WhatsApp"', fila_js)
        self.assertIn('"Google Maps"', fila_js)
        for proibido in ("innerHTML", "outerHTML", "document.write"):
            self.assertNotIn(proibido, fila_js)
            self.assertNotIn(proibido, filtros_js)

        for rel in (
            "core/sheets_parser.py",
            "core/sheets_sync.py",
            "painel_web/routes_sheets.py",
            "painel_web/templates/_home_fila_leads.html",
            "painel_web/static/crm.css",
            "painel_web/static/fila_leads.js",
            "painel_web/static/fila_leads_filtros.js",
            "painel_web/static/wizard_home.css",
            "tests/test_sheets_sync.py",
            "tests/test_sheets_layout_dinamico.py",
        ):
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


if __name__ == "__main__":
    unittest.main()

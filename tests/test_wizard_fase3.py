"""Testes unitários da Fase 3: Home em 2 abas, Follow-up, Wizard 4 etapas, Maps HD e Checklist."""

from __future__ import annotations

import asyncio
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from core.maps_media_utils import MapsCollectionResult, MapsPlaceDetails
from core.workspace import carregar_cliente, registrar_deploy, salvar_cliente
from painel_web.app import criar_app
from painel_web.routes_wizard import calcular_alerta_followup, montar_whatsapp_previa

BASE_DIR = Path(__file__).resolve().parent.parent


def _dados_base(slug: str = "oficina-fase3", nome: str = "Oficina Fase 3") -> dict:
    raw = json.loads(
        (BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8")
    )
    raw["slug"] = slug
    raw["nome_empresa"] = nome
    return raw


class TestWizardFase3(unittest.TestCase):
    """Valida as entregas de interface e API da Fase 3 sem depender de rede ou Chromium real."""

    def test_home_duas_abas_e_alerta_followup_2_dias(self) -> None:
        agora = datetime.now(timezone.utc)
        self.assertEqual(calcular_alerta_followup("enviado", agora.isoformat()), (False, 0))
        precisa, dias = calcular_alerta_followup("enviado", (agora - timedelta(days=3, hours=2)).isoformat())
        self.assertTrue(precisa)
        self.assertEqual(dias, 3)
        self.assertEqual(calcular_alerta_followup("vendido", (agora - timedelta(days=5)).isoformat()), (False, None))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _, meta = salvar_cliente("oficina-fup", _dados_base("oficina-fup", "Oficina Followup"), base_dir=root)
            meta_env = meta.model_copy(
                update={
                    "status_venda": "enviado",
                    "enviado_em": (agora - timedelta(days=3, hours=1)).isoformat(),
                }
            )
            facts, _ = carregar_cliente("oficina-fup", base_dir=root)
            salvar_cliente("oficina-fup", facts, meta=meta_env, base_dir=root)

            client = TestClient(criar_app(base_dir=root))
            resp = client.get("/")
            self.assertEqual(resp.status_code, 200)
            self.assertIn("Clientes Salvos", resp.text)
            self.assertIn("Fila da Planilha", resp.text)
            self.assertIn('id="aba-fila-planilha"', resp.text)
            self.assertIn('id="form-sheets-config"', resp.text)
            self.assertIn("/static/fila_leads.js", resp.text)
            self.assertIn("Follow-up pendente (enviado há 3d)", resp.text)

    def test_pagina_cliente_wizard_4_etapas_e_salvar_link_maps(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-wiz", _dados_base("oficina-wiz", "Oficina Wizard"), base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            resp_save = client.post(
                "/api/clientes/oficina-wiz",
                json={"link_maps": "https://maps.app.goo.gl/oficinaWiz123"},
            )
            self.assertEqual(resp_save.status_code, 200)
            facts, _ = carregar_cliente("oficina-wiz", base_dir=root)
            self.assertEqual(facts.link_maps, "https://maps.app.goo.gl/oficinaWiz123")

            resp = client.get("/clientes/oficina-wiz")
            self.assertEqual(resp.status_code, 200)
            self.assertIn('id="wizard-cliente-bar"', resp.text)
            for etapa in ("1", "2", "3", "4"):
                self.assertIn(f'data-wizard-step="{etapa}"', resp.text)
            self.assertIn('id="btn-buscar-maps-hd"', resp.text)
            self.assertIn("Salvar sem rodar IA", resp.text)
            self.assertIn('id="painel-etapa4-checklist"', resp.text)
            self.assertIn('id="etapa4-cf-project"', resp.text)
            self.assertIn('id="btn-etapa4-wpp-abrir"', resp.text)
            self.assertIn("/static/wizard_cliente.js", resp.text)

    def test_maps_fotos_coletar_aplicar_webp_falha_nao_bloqueante_e_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dados = _dados_base("oficina-maps", "Oficina Maps HD")
            dados["nota_google"] = None
            dados["total_avaliacoes"] = None
            salvar_cliente("oficina-maps", dados, base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            # Link inválido -> 422
            r_bad = client.post(
                "/api/clientes/oficina-maps/maps-fotos/coletar",
                json={"link_maps": "https://evil.example.com/place"},
            )
            self.assertEqual(r_bad.status_code, 422)

            # Simula coletor baixando 1 foto horizontal + 1 foto vertical
            def _fake_coletar(url: str, destino_raw_dir: Path, **_kwargs) -> MapsCollectionResult:
                # Garante execução fora do asyncio loop (exigência do Playwright Sync API)
                with self.assertRaises(RuntimeError):
                    asyncio.get_running_loop()
                destino_raw_dir.mkdir(parents=True, exist_ok=True)
                Image.new("RGB", (1600, 1000), (40, 90, 160)).save(destino_raw_dir / "maps_01.jpg")
                Image.new("RGB", (900, 1400), (160, 80, 40)).save(destino_raw_dir / "maps_02.jpg")
                return MapsCollectionResult(
                    ok=True,
                    url_original=url,
                    url_final=url,
                    dados_negocio=MapsPlaceDetails(nota_google=4.9, total_avaliacoes=42),
                )

            with patch("painel_web.routes_wizard.coletar_midia_e_dados_maps", side_effect=_fake_coletar):
                r_col = client.post(
                    "/api/clientes/oficina-maps/maps-fotos/coletar",
                    json={"link_maps": "https://maps.app.goo.gl/testeOk123"},
                )
            self.assertEqual(r_col.status_code, 200)
            body = r_col.json()
            self.assertTrue(body["ok"])
            self.assertEqual(body["total"], 2)
            self.assertEqual(body["hero_sugerido"], "maps_01.jpg")
            orientacoes = {f["filename"]: f["orientation"] for f in body["fotos"]}
            self.assertEqual(orientacoes, {"maps_01.jpg": "horizontal", "maps_02.jpg": "vertical"})

            # Preencheu nota e avaliações faltantes
            facts_pos, _ = carregar_cliente("oficina-maps", base_dir=root)
            self.assertEqual(facts_pos.nota_google, 4.9)
            self.assertEqual(facts_pos.total_avaliacoes, 42)

            # Servir miniatura segura + bloqueio de traversal
            self.assertEqual(client.get("/api/clientes/oficina-maps/maps-fotos/maps_01.jpg").status_code, 200)
            self.assertIn(
                client.get("/api/clientes/oficina-maps/maps-fotos/..%2Fdados.json").status_code,
                (400, 404),
            )

            # Aplica selecionadas -> gera .webp otimizados na pasta do cliente
            r_app = client.post(
                "/api/clientes/oficina-maps/maps-fotos/aplicar",
                json={"hero": "maps_01.jpg", "galeria": ["maps_02.jpg"]},
            )
            self.assertEqual(r_app.status_code, 200)
            app_body = r_app.json()
            self.assertTrue(app_body["ok"])
            self.assertEqual(app_body["hero_arquivo"], "hero.webp")
            self.assertEqual(app_body["galeria_arquivos"], ["galeria_01.webp"])
            self.assertTrue((root / "inputs" / "oficina-maps" / "hero.webp").is_file())
            self.assertTrue((root / "inputs" / "oficina-maps" / "galeria_01.webp").is_file())

            # Falha do Maps nunca retorna 500 nem bloqueia o fluxo
            falha_res = MapsCollectionResult(
                ok=False,
                url_original="https://maps.app.goo.gl/falha",
                url_final="",
                erro="Timeout ao abrir Google Maps.",
            )
            with patch("painel_web.routes_wizard.coletar_midia_e_dados_maps", return_value=falha_res):
                r_fail = client.post(
                    "/api/clientes/oficina-maps/maps-fotos/coletar",
                    json={"link_maps": "https://maps.app.goo.gl/falha"},
                )
            self.assertEqual(r_fail.status_code, 200)
            self.assertFalse(r_fail.json()["ok"])
            self.assertIn("Timeout", r_fail.json()["erro"])

    def test_checklist_anti_erro_capa_vertical_e_whatsapp_previa(self) -> None:
        wpp_url, msg = montar_whatsapp_previa("Serralheria Boa", "5511937302466", "https://boa.pages.dev")
        self.assertIsNotNone(wpp_url)
        self.assertTrue((wpp_url or "").startswith("https://wa.me/5511937302466?text="))
        self.assertIn("https://boa.pages.dev", msg)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-chk", _dados_base("oficina-chk", "Oficina Check"), base_dir=root)
            pasta = root / "inputs" / "oficina-chk"
            # Capa vertical dispara aviso no checklist
            Image.new("RGB", (800, 1300), (120, 60, 60)).save(pasta / "hero.jpg")

            client = TestClient(criar_app(base_dir=root))
            r1 = client.get("/api/clientes/oficina-chk/checklist")
            self.assertEqual(r1.status_code, 200)
            itens1 = {it["id"]: it for it in r1.json()["itens"]}
            self.assertFalse(itens1["capa"]["ok"])
            self.assertIn("vertical", itens1["capa"]["detalhe"].lower())

            # Troca para capa horizontal + 2 fotos + deploy -> checklist positivo e link WhatsApp pronto
            Image.new("RGB", (1400, 900), (40, 120, 80)).save(pasta / "hero.jpg")
            Image.new("RGB", (1200, 900), (60, 60, 140)).save(pasta / "galeria_01.jpg")
            Image.new("RGB", (1200, 900), (80, 90, 120)).save(pasta / "galeria_02.jpg")
            registrar_deploy(
                "oficina-chk",
                "https://oficina-chk.pages.dev",
                cloudflare_project_name="oficina-chk-prod",
                base_dir=root,
            )

            r2 = client.get("/api/clientes/oficina-chk/checklist")
            self.assertEqual(r2.status_code, 200)
            body2 = r2.json()
            itens2 = {it["id"]: it for it in body2["itens"]}
            self.assertTrue(itens2["capa"]["ok"])
            self.assertTrue(itens2["galeria"]["ok"])
            self.assertEqual(body2["cloudflare_project_name"], "oficina-chk-prod")
            self.assertIn("https://wa.me/55", body2["whatsapp_previa_url"] or "")
            self.assertIn("https://oficina-chk.pages.dev", body2["mensagem_previa"])

    def test_ux_e_responsividade_mobile_landscape_e_divulgacao_progressiva(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-ux", _dados_base("oficina-ux", "Oficina UX"), base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            resp = client.get("/clientes/oficina-ux")
            self.assertEqual(resp.status_code, 200)
            self.assertIn('class="wizard-flow"', resp.text)
            self.assertIn('class="ux-accordion"', resp.text)
            self.assertIn("ux-order-1", resp.text)
            self.assertIn("ux-order-2", resp.text)
            self.assertIn("ux-order-3", resp.text)

        mobile_css = (BASE_DIR / "painel_web" / "static" / "painel_mobile.css").read_text(encoding="utf-8")
        self.assertIn("max-width: 860px", mobile_css)
        self.assertIn("max-width: 640px", mobile_css)
        self.assertIn("orientation: landscape", mobile_css)

        fila_js = (BASE_DIR / "painel_web" / "static" / "fila_leads.js").read_text(encoding="utf-8")
        self.assertIn('dataset.label = "Google / Site"', fila_js)
        self.assertIn('dataset.label = "Status"', fila_js)

    def test_arquivos_fase3_abaixo_de_500_linhas_e_sem_innerhtml(self) -> None:
        arquivos = (
            "painel_web/app.py",
            "painel_web/routes_clientes.py",
            "painel_web/routes_wizard.py",
            "painel_web/templates/index.html",
            "painel_web/templates/_home_fila_leads.html",
            "painel_web/templates/cliente.html",
            "painel_web/templates/_cliente_wizard_bar.html",
            "painel_web/templates/_cliente_maps_hd.html",
            "painel_web/templates/_cliente_etapa4_publicar.html",
            "painel_web/static/painel.css",
            "painel_web/static/painel_mobile.css",
            "painel_web/static/preview.css",
            "painel_web/static/wizard_home.css",
            "painel_web/static/fila_leads.js",
            "painel_web/static/wizard_cliente.js",
            "tests/test_wizard_fase3.py",
        )
        for rel in arquivos:
            txt = (BASE_DIR / rel).read_text(encoding="utf-8")
            linhas = len(txt.splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")
            if rel.endswith(".js"):
                for proibido in ("innerHTML", "outerHTML", "document.write"):
                    self.assertNotIn(proibido, txt, f"{rel} contém '{proibido}'.")
            if rel.endswith(".py") and not rel.startswith("tests/"):
                self.assertNotIn("shell=True", txt, f"{rel} contém 'shell=True'.")


if __name__ == "__main__":
    unittest.main()

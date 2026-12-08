"""Testes da Etapa 6 do Motor v3: IA Diretora de Arte, Anti-Repetição, custom/, Preencher IA e Subpasta."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from core.builder import BASE_DIR, carregar_config_nicho
from core.builder_v3 import construir_site_v3
from core.custom_overrides import (
    MAX_CUSTOM_BYTES,
    carregar_custom_cliente,
    montar_hub_previas_subpasta,
    salvar_custom_cliente,
)
from core.direcao_arte_v3 import (
    MEMORIA_REL_PATH,
    carregar_memoria_v3,
    listar_composicoes_recentes,
    montar_bloco_direcao_arte_prompt,
    resolver_design_inicial_v3,
)
from core.galeria_fixtures_data import obter_facts_e_copy_perfil
from core.intake_parser import IntakeDados, IntakeResult
from core.schemas import ClientFacts
from core.schemas_v3 import DirecaoArteV3AI
from core.workspace import WorkspaceError, carregar_cliente, salvar_cliente
from painel_web.app import criar_app


def _fake_css_compiler(_tokens: Path, out_css: Path, **_kwargs) -> int:
    out_css.write_text(
        "/* stub etapa 6 */\nbody{background:var(--surface);color:var(--ink);}\n",
        encoding="utf-8",
    )
    return out_css.stat().st_size


class _FakeModelsAPI:
    def __init__(self, payload_dict: dict) -> None:
        self._payload = payload_dict
        self.chamadas: int = 0
        self.prompts: list[str] = []

    def generate_content(self, *, model: str, contents: str, config: object) -> SimpleNamespace:
        self.chamadas += 1
        self.prompts.append(contents)
        return SimpleNamespace(text=json.dumps(self._payload, ensure_ascii=False))


class _FakeGeminiClient:
    def __init__(self, payload_dict: dict) -> None:
        self.models = _FakeModelsAPI(payload_dict)


def _criar_midias_basicas(client_dir: Path, *, hero_largo: bool = True) -> None:
    fotos_dir = client_dir / "fotos"
    fotos_dir.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", (360, 120), (30, 58, 138, 255)).save(client_dir / "logo.png")
    tam_hero = (1400, 900) if hero_largo else (700, 500)
    Image.new("RGB", tam_hero, (42, 54, 72)).save(fotos_dir / "hero.jpg", quality=85)
    for idx in range(1, 5):
        Image.new("RGB", (900, 650), (35 + idx * 18, 48 + idx * 12, 66)).save(
            fotos_dir / f"obra_{idx:02d}.jpg",
            quality=85,
        )


def _facts_concorrente(slug: str, nome: str, cidade: str = "Campinas") -> ClientFacts:
    base_facts, _ = obter_facts_e_copy_perfil("teste-ideal")
    return base_facts.model_copy(
        update={
            "slug": slug,
            "nicho": "serralheria",
            "nome_empresa": nome,
            "cidade": cidade,
            "uf": "SP",
            "bairro": "Taquaral",
            "motor_visual": "v3_modular",
            "design_v3": None,
        }
    )


class TestMotorV3Etapa6(unittest.TestCase):
    """Valida todos os entregáveis da Etapa 6 sem depender de API externa."""

    def test_direcao_arte_e_antirepeticao_dois_concorrentes_mesma_cidade(self) -> None:
        _, copy_base = obter_facts_e_copy_perfil("teste-ideal")
        sugestao_repetida = DirecaoArteV3AI(
            dna="industrial",
            header="header_faixa_utilidade",
            hero="hero_foto_cheia",
            servicos="servicos_carrossel",
            galeria="galeria_destaque_miniaturas",
            avaliacoes="avaliacoes_grade",
            qualificador="qualificador_chips_toque",
            rodape="rodape_mapa_dividido",
            ordem="A",
            justificativa="Oficina com foto ampla e linguagem técnica.",
        )
        copy_com_direcao = copy_base.model_copy(update={"direcao_arte_v3": sugestao_repetida})
        payload_json = copy_com_direcao.model_dump(mode="json")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            niche_dir = BASE_DIR / "nichos" / "serralheria"
            niche_cfg = carregar_config_nicho(niche_dir)

            f1 = _facts_concorrente("serralheria-alpha-campinas", "Serralheria Alpha Campinas")
            f2 = _facts_concorrente("serralheria-beta-campinas", "Serralheria Beta Campinas")
            salvar_cliente(f1.slug, f1, base_dir=root)
            salvar_cliente(f2.slug, f2, base_dir=root)
            _criar_midias_basicas(root / "inputs" / f1.slug, hero_largo=True)
            _criar_midias_basicas(root / "inputs" / f2.slug, hero_largo=True)

            ai1 = _FakeGeminiClient(payload_json)
            res1 = construir_site_v3(
                f1,
                niche_cfg,
                client_dir=root / "inputs" / f1.slug,
                niche_dir=niche_dir,
                base_dir=root,
                pasta_entrada=root / "inputs",
                pasta_cache=root / "cache",
                pasta_blocos=BASE_DIR / "blocos",
                dist_dir=root / "dist" / f1.slug,
                sem_ia=False,
                usar_rembg=False,
                ai_client=ai1,
                css_compiler=_fake_css_compiler,
            )
            self.assertEqual(ai1.models.chamadas, 1)
            self.assertFalse(res1.cache_hit)
            self.assertIn("direcao_arte_v3", ai1.models.prompts[0])

            f1_salvo, _ = carregar_cliente(f1.slug, base_dir=root)
            self.assertIsNotNone(f1_salvo.design_v3)
            self.assertEqual(f1_salvo.design_v3.dna, "industrial")

            memoria = carregar_memoria_v3(base_dir=root)
            self.assertTrue((root / MEMORIA_REL_PATH).is_file())
            self.assertEqual(len(memoria), 1)
            self.assertEqual(memoria[0]["slug"], f1.slug)

            # Rebuild do concorrente 1 deve usar cache (0 chamadas extras)
            ai1_cache = _FakeGeminiClient(payload_json)
            res1_cache = construir_site_v3(
                f1_salvo,
                niche_cfg,
                client_dir=root / "inputs" / f1.slug,
                niche_dir=niche_dir,
                base_dir=root,
                pasta_entrada=root / "inputs",
                pasta_cache=root / "cache",
                pasta_blocos=BASE_DIR / "blocos",
                dist_dir=root / "dist" / f1.slug,
                sem_ia=False,
                usar_rembg=False,
                ai_client=ai1_cache,
                css_compiler=_fake_css_compiler,
            )
            self.assertTrue(res1_cache.cache_hit)
            self.assertEqual(ai1_cache.models.chamadas, 0)

            # Concorrente 2 na mesma cidade+nicho: prompt cita f1 e resolver bloqueia repetição de DNA
            bloco_f2 = montar_bloco_direcao_arte_prompt(f2, qtd_fotos=5, base_dir=root)
            self.assertIn("industrial", bloco_f2)
            self.assertIn("Campinas", bloco_f2)
            self.assertEqual(len(listar_composicoes_recentes("serralheria", "Campinas", base_dir=root)), 1)

            ai2 = _FakeGeminiClient(payload_json)
            construir_site_v3(
                f2,
                niche_cfg,
                client_dir=root / "inputs" / f2.slug,
                niche_dir=niche_dir,
                base_dir=root,
                pasta_entrada=root / "inputs",
                pasta_cache=root / "cache",
                pasta_blocos=BASE_DIR / "blocos",
                dist_dir=root / "dist" / f2.slug,
                sem_ia=False,
                usar_rembg=False,
                ai_client=ai2,
                css_compiler=_fake_css_compiler,
            )
            self.assertEqual(ai2.models.chamadas, 1)
            self.assertIn("industrial", ai2.models.prompts[0])

            f2_salvo, _ = carregar_cliente(f2.slug, base_dir=root)
            self.assertIsNotNone(f2_salvo.design_v3)
            self.assertNotEqual(
                f2_salvo.design_v3.dna,
                f1_salvo.design_v3.dna,
                "Dois concorrentes na mesma cidade/nicho não podem receber o mesmo DNA.",
            )

    def test_resolver_design_inicial_respeita_guarda_hero_estreito(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            img_estreita = root / "hero_estreito.jpg"
            Image.new("RGB", (640, 480), (40, 50, 60)).save(img_estreita, quality=85)
            facts = _facts_concorrente("serralheria-estreita", "Serralheria Estreita")
            sugestao = DirecaoArteV3AI(dna="industrial", hero="hero_foto_cheia")

            design = resolver_design_inicial_v3(
                facts,
                sugestao,
                hero_image_abs=img_estreita,
                qtd_fotos_galeria=4,
                base_dir=root,
            )
            self.assertNotEqual(design.blocos.hero, "hero_foto_cheia")

    def test_custom_overrides_sobrevive_rebuilds_e_respeita_limites(self) -> None:
        _, copy_base = obter_facts_e_copy_perfil("teste-ideal")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            niche_dir = BASE_DIR / "nichos" / "serralheria"
            niche_cfg = carregar_config_nicho(niche_dir)

            facts = _facts_concorrente("oficina-custom-campinas", "Oficina Custom")
            salvar_cliente(facts.slug, facts, base_dir=root)
            _criar_midias_basicas(root / "inputs" / facts.slug, hero_largo=True)

            # Rejeita arquivo acima de 64 KB
            with self.assertRaises(WorkspaceError):
                salvar_custom_cliente(
                    facts.slug,
                    css_text="a" * (MAX_CUSTOM_BYTES + 10),
                    base_dir=root,
                )

            ov = salvar_custom_cliente(
                facts.slug,
                css_text=".v3-custom-mark { border-width: 2px; }",
                head_html='<meta name="x-sgs-custom" content="ok">',
                body_html='<div id="selo-extra-cliente">Atendimento Premium</div>',
                base_dir=root,
            )
            self.assertTrue(ov.ativo)
            self.assertTrue(ov.tem_css)

            # Build 1 e Rebuild 2 preservam custom.css e snippets
            for _ in range(2):
                res = construir_site_v3(
                    facts,
                    niche_cfg,
                    client_dir=root / "inputs" / facts.slug,
                    niche_dir=niche_dir,
                    base_dir=root,
                    pasta_entrada=root / "inputs",
                    pasta_cache=root / "cache",
                    pasta_blocos=BASE_DIR / "blocos",
                    dist_dir=root / "dist" / facts.slug,
                    copy_override=copy_base,
                    usar_rembg=False,
                    css_compiler=_fake_css_compiler,
                )
                html = res.index_path.read_text(encoding="utf-8")
                self.assertIn('href="custom.css"', html)
                self.assertIn('<meta name="x-sgs-custom" content="ok">', html)
                self.assertIn('<div id="selo-extra-cliente">Atendimento Premium</div>', html)
                self.assertLess(html.index("x-sgs-custom"), html.index("</head>"))
                self.assertLess(html.index("selo-extra-cliente"), html.index("</body>"))
                css_dist = root / "dist" / facts.slug / "custom.css"
                self.assertTrue(css_dist.is_file())
                self.assertIn(".v3-custom-mark", css_dist.read_text(encoding="utf-8"))

            # Limpar custom/ remove dist/<slug>/custom.css no próximo build
            ov_vazio = salvar_custom_cliente(facts.slug, css_text="", head_html="", body_html="", base_dir=root)
            self.assertFalse(ov_vazio.ativo)
            res3 = construir_site_v3(
                facts,
                niche_cfg,
                client_dir=root / "inputs" / facts.slug,
                niche_dir=niche_dir,
                base_dir=root,
                pasta_entrada=root / "inputs",
                pasta_cache=root / "cache",
                pasta_blocos=BASE_DIR / "blocos",
                dist_dir=root / "dist" / facts.slug,
                copy_override=copy_base,
                usar_rembg=False,
                css_compiler=_fake_css_compiler,
            )
            self.assertNotIn('href="custom.css"', res3.index_path.read_text(encoding="utf-8"))
            self.assertFalse((root / "dist" / facts.slug / "custom.css").exists())

    def test_rotas_etapa6_preencher_ia_custom_e_paginas_html(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = criar_app(base_dir=root)
            client = TestClient(app)

            # GET /novo tem a nova entrada "Preencher com IA" e seletor motor_visual=v3_modular
            resp_novo = client.get("/novo")
            self.assertEqual(resp_novo.status_code, 200)
            self.assertIn("btn-preencher-ia", resp_novo.text)
            self.assertIn("novo_preencher_ia.js", resp_novo.text)
            self.assertIn('value="v3_modular" selected', resp_novo.text)

            # POST /api/clientes/preencher-ia com dados parciais (sem WhatsApp) retorna HTTP 200
            parcial = IntakeResult(
                dados=IntakeDados(
                    nome_empresa="Marmoraria Pedra Nobre",
                    nicho="serralheria",
                    cidade="Sorocaba",
                    uf="SP",
                    bairro="Campolim",
                    endereco_completo="Av. Antônio Carlos Comitre, 500",
                    nota_google=4.9,
                    total_avaliacoes=64,
                    servicos_brutos=["Bancadas em quartzo", "Escadas em granito"],
                ),
                campos_faltantes=["whatsapp_e164", "horario_funcionamento"],
                observacoes=["WhatsApp não constava na ficha do Google Maps."],
            )
            with patch("painel_web.routes_etapa6_v3.intake_parser.extrair_dados_brutos", return_value=parcial):
                resp_ia = client.post(
                    "/api/clientes/preencher-ia",
                    json={"nicho": "serralheria", "texto_bruto": "Marmoraria Pedra Nobre - Sorocaba SP"},
                )
            self.assertEqual(resp_ia.status_code, 200)
            body_ia = resp_ia.json()
            self.assertTrue(body_ia["ok"])
            self.assertEqual(body_ia["slug_sugerido"], "marmoraria-pedra-nobre")
            self.assertIn("whatsapp_e164", body_ia["campos_faltantes"])
            self.assertEqual(body_ia["dados"]["nota_google"], 4.9)

            # Cadastro de novo cliente com motor_visual=v3_modular
            facts = _facts_concorrente("oficina-painel-v3", "Oficina Painel V3")
            salvar_cliente(facts.slug, facts, base_dir=root)

            # GET/POST /api/clientes/{slug}/custom + página do cliente
            resp_custom_post = client.post(
                f"/api/clientes/{facts.slug}/custom",
                json={
                    "css_text": ".destaque { letter-spacing: 0.02em; }",
                    "head_html": '<meta name="x-check" content="1">',
                    "body_html": "<!-- ok -->",
                },
            )
            self.assertEqual(resp_custom_post.status_code, 200)
            self.assertTrue(resp_custom_post.json()["ativo"])

            resp_custom_get = client.get(f"/api/clientes/{facts.slug}/custom")
            self.assertEqual(resp_custom_get.status_code, 200)
            self.assertIn(".destaque", resp_custom_get.json()["css_text"])
            self.assertTrue(carregar_custom_cliente(facts.slug, base_dir=root).ativo)

            resp_cli = client.get(f"/clientes/{facts.slug}")
            self.assertEqual(resp_cli.status_code, 200)
            self.assertIn("painel-custom-v3", resp_cli.text)
            self.assertIn("custom_editor.js", resp_cli.text)
            self.assertIn("Ativo", resp_cli.text)

    def test_deploy_subpasta_previa_e_compatibilidade_padrao(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            facts = _facts_concorrente("oficina-previa-sub", "Oficina Prévia Sub")
            salvar_cliente(facts.slug, facts, base_dir=root)

            dist_dir = root / "dist" / facts.slug
            dist_dir.mkdir(parents=True, exist_ok=True)
            (dist_dir / "index.html").write_text(
                '<!doctype html><html><head><link rel="stylesheet" href="styles.css"></head><body>OK</body></html>',
                encoding="utf-8",
            )
            (dist_dir / "styles.css").write_text("body{color:#111}", encoding="utf-8")

            app = criar_app(base_dir=root)
            client = TestClient(app)

            resp_prev = client.get(f"/clientes/{facts.slug}/preview")
            self.assertEqual(resp_prev.status_code, 200)
            self.assertIn("deploy-modo-subpasta", resp_prev.text)
            self.assertIn("deploy-url-preview", resp_prev.text)

            # Staging unitário
            hub_root, destino_sub = montar_hub_previas_subpasta(facts.slug, base_dir=root)
            self.assertTrue((destino_sub / "index.html").is_file())
            self.assertTrue((hub_root / "robots.txt").is_file())
            self.assertIn("Disallow: /", (hub_root / "robots.txt").read_text(encoding="utf-8"))
            self.assertIn("noindex", (hub_root / "index.html").read_text(encoding="utf-8"))

            # Deploy via rota com modo_subpasta=True
            chamadas_subproc: list[tuple[list[str], bool]] = []

            def _fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
                chamadas_subproc.append((list(cmd), bool(kwargs.get("shell", False))))
                return subprocess.CompletedProcess(
                    args=cmd,
                    returncode=0,
                    stdout="Success! https://previas-sgs.pages.dev",
                    stderr="",
                )

            with (
                patch("painel_web.routes_deploy.shutil.which", return_value="/usr/bin/wrangler"),
                patch("painel_web.routes_deploy.subprocess.run", side_effect=_fake_run),
            ):
                resp_sub = client.post(
                    f"/api/clientes/{facts.slug}/deploy",
                    json={"project_name": "previas-sgs", "modo_subpasta": True},
                )
            self.assertEqual(resp_sub.status_code, 200)
            body_sub = resp_sub.json()
            self.assertTrue(body_sub["ok"])
            self.assertTrue(body_sub["modo_subpasta"])
            self.assertEqual(body_sub["deploy_url"], f"https://previas-sgs.pages.dev/{facts.slug}/")
            self.assertFalse(chamadas_subproc[0][1])  # shell=False obrigatório
            self.assertIn("_previas_hub", " ".join(chamadas_subproc[0][0]))

            _, meta_sub = carregar_cliente(facts.slug, base_dir=root)
            self.assertEqual(meta_sub.deploy_url, f"https://previas-sgs.pages.dev/{facts.slug}/")

    def test_arquivos_etapa6_abaixo_de_500_linhas(self) -> None:
        arquivos = [
            "core/schemas.py",
            "core/schemas_v3.py",
            "core/direcao_arte_v3.py",
            "core/custom_overrides.py",
            "core/ai_writer.py",
            "core/builder_v3.py",
            "core/cardapio_v3.py",
            "blocos/v3/base_v3.html",
            "painel_web/app.py",
            "painel_web/routes_etapa6_v3.py",
            "painel_web/routes_clientes.py",
            "painel_web/routes_deploy.py",
            "painel_web/templates/novo.html",
            "painel_web/templates/cliente.html",
            "painel_web/templates/_cliente_custom.html",
            "painel_web/templates/preview.html",
            "painel_web/static/novo_preencher_ia.js",
            "painel_web/static/custom_editor.js",
            "painel_web/static/preview.js",
            "tests/test_v3_etapa6_direcao_arte_custom_subpasta.py",
        ]
        for rel in arquivos:
            caminho = BASE_DIR / rel
            self.assertTrue(caminho.is_file(), f"Arquivo ausente: {rel}")
            linhas = len(caminho.read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


if __name__ == "__main__":
    unittest.main()

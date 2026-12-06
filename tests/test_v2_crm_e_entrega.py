"""Testes automatizados da V2 — MT 4.2: Mini-CRM, Capa Hero, Logo sem recorte e Entrega."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote

from fastapi.testclient import TestClient
from jinja2 import Environment, FileSystemLoader, select_autoescape
from PIL import Image

from core.builder import construir_site
from core.color_engine import resolver_tema_cores
from core.image_processor import ProcessedAssets, processar_logo, processar_midia_cliente
from core.presets import proteger_contraste_logo
from core.schemas import ClientFacts, NicheConfig, SiteCopyAI
from core.workspace import carregar_cliente, salvar_cliente
from painel_web.app import criar_app

BASE_DIR = Path(__file__).resolve().parent.parent
BLOCOS_DIR = BASE_DIR / "blocos"


def _dados_exemplo(slug: str = "oficina-crm", nome: str = "Oficina CRM") -> dict:
    raw = json.loads(
        (BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8")
    )
    raw["slug"] = slug
    raw["nome_empresa"] = nome
    return raw


def _niche_serralheria() -> NicheConfig:
    raw = json.loads((BASE_DIR / "nichos" / "serralheria" / "config.json").read_text(encoding="utf-8"))
    return NicheConfig.model_validate(raw)


def _copy_minima() -> SiteCopyAI:
    return SiteCopyAI.model_validate(
        {
            "layout": {
                "hero_variant": "hero_split",
                "services_variant": "services_grid",
                "paleta_preferida": "aco_industrial",
            },
            "seo": {
                "title": "Oficina CRM — Serralheria e Portões em Campinas",
                "description": "Fabricação e instalação de portões automáticos, estruturas metálicas e grades em Campinas com garantia.",
            },
            "hero": {
                "eyebrow": "Serralheria em Campinas",
                "headline": "Portões e estruturas metálicas sob medida",
                "subheadline": "Atendimento direto com a oficina, medição técnica no local e instalação limpa em toda a região.",
                "cta_label": "Simular Orçamento Grátis",
            },
            "barra_confianca": [
                {"valor": "4.9 ★", "rotulo": "Nota no Google", "icone": "award"},
                {"valor": "15 anos", "rotulo": "De experiência", "icone": "shield-check"},
                {"valor": "Garantia", "rotulo": "Na instalação", "icone": "clock"},
            ],
            "servicos_titulo": "Especialidades sob medida para sua obra",
            "servicos": [
                {
                    "titulo": "Portão Basculante",
                    "descricao": "Fabricação reforçada em aço galvanizado com automatização rápida e alinhamento preciso.",
                    "destaque_tecnico": "Aço galvanizado reforçado",
                    "icone": "lock",
                },
                {
                    "titulo": "Cobertura Metálica",
                    "descricao": "Projetos para garagens, áreas gourmet e galpões com pintura anticorrosiva completa.",
                    "destaque_tecnico": "Pintura epóxi anticorrosiva",
                    "icone": "home",
                },
                {
                    "titulo": "Grades e Corrimãos",
                    "descricao": "Serralheria residencial e comercial com acabamento limpo e solda contínua.",
                    "destaque_tecnico": "Solda contínua acabada",
                    "icone": "wrench",
                },
            ],
            "como_trabalhamos": [
                {"titulo": "Atendimento ágil", "descricao": "Você envia a ideia e organizamos os detalhes pelo WhatsApp."},
                {"titulo": "Medição técnica", "descricao": "Conferimos vão e material ideal antes da fabricação."},
                {"titulo": "Entrega garantida", "descricao": "Instalação com equipe própria e garantia documentada."},
            ],
            "qualificador": {
                "titulo": "Monte seu orçamento em 3 passos",
                "subtitulo": "Escolha o serviço e a medida aproximada para agilizar o retorno da oficina.",
                "etapa1_pergunta": "Qual serviço você precisa?",
                "etapa1_opcoes": ["Portão Basculante", "Cobertura Metálica", "Grade de Proteção", "Corrimão"],
                "etapa1_opcao_indeciso": "Não sei qual modelo escolher",
                "etapa2_pergunta": "Qual o porte aproximado?",
                "etapa2_opcoes": ["Até 3m", "3m a 5m", "Acima de 5m"],
                "etapa2_opcao_indeciso": "Não sei a medida exata",
                "etapa3_pergunta": "Em qual bairro ou cidade?",
                "cta_label": "Enviar no WhatsApp",
            },
            "faq": [
                {"pergunta": "Vocês fazem medição no local?", "resposta": "Sim, agendamos medição técnica no imóvel antes de iniciar a fabricação."},
                {"pergunta": "Qual o prazo médio de entrega?", "resposta": "O prazo varia conforme o projeto e é confirmado por escrito no orçamento."},
                {"pergunta": "Trabalham com motorização de portão?", "resposta": "Sim, entregamos portões novos prontos ou com kit automatizador instalado."},
                {"pergunta": "Os serviços têm garantia?", "resposta": "Todos os serviços contam com garantia estrutural e de instalação pela oficina."},
            ],
            "cta_final": {
                "headline": "Peça seu orçamento direto com a oficina",
                "subtext": "Fale com nossa equipe no WhatsApp e agende uma avaliação para o seu projeto.",
                "cta_label": "Chamar no WhatsApp",
            },
        }
    )


class TestV2CrmEEntrega(unittest.TestCase):
    def test_crm_patch_venda_calcula_faturamento_e_delete_exclui_com_seguranca(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("cliente-a", _dados_exemplo("cliente-a", "Serralheria A"), base_dir=root)
            salvar_cliente("cliente-b", _dados_exemplo("cliente-b", "Serralheria B"), base_dir=root)
            (root / "entrada" / "cliente-a").mkdir(parents=True, exist_ok=True)
            (root / "dist" / "cliente-a").mkdir(parents=True, exist_ok=True)
            (root / "dist" / "cliente-a" / "index.html").write_text("<html>ok</html>", encoding="utf-8")

            client = TestClient(criar_app(base_dir=root))

            resp_patch_1 = client.patch(
                "/api/clientes/cliente-a/venda",
                json={"status_venda": "vendido", "valor_venda": "1.500,00", "notas_comerciais": "Fechou via Pix"},
            )
            self.assertEqual(resp_patch_1.status_code, 200)
            body_1 = resp_patch_1.json()
            self.assertTrue(body_1["ok"])
            self.assertEqual(body_1["status_venda"], "vendido")
            self.assertEqual(body_1["valor_venda"], 1500.0)
            self.assertEqual(body_1["resumo_crm"]["vendido"], 1)
            self.assertEqual(body_1["resumo_crm"]["faturamento_fechado"], 1500.0)
            self.assertEqual(body_1["resumo_crm"]["faturamento_fechado_fmt"], "R$ 1.500,00")

            resp_patch_2 = client.patch(
                "/api/clientes/cliente-b/venda",
                json={"status_venda": "enviado"},
            )
            self.assertEqual(resp_patch_2.status_code, 200)
            self.assertEqual(resp_patch_2.json()["resumo_crm"]["enviado"], 1)

            # Dashboard exibe cards CRM e controles
            resp_home = client.get("/")
            self.assertEqual(resp_home.status_code, 200)
            self.assertIn("Faturamento fechado (R$)", resp_home.text)
            self.assertIn("Responderam bem", resp_home.text)
            self.assertIn("R$ 1.500,00", resp_home.text)
            self.assertIn("crm-status-select", resp_home.text)

            # Validações de erro
            self.assertEqual(
                client.patch("/api/clientes/cliente-a/venda", json={"status_venda": "invalido"}).status_code,
                422,
            )
            self.assertEqual(
                client.patch("/api/clientes/cliente-a/venda", json={"valor_venda": -10}).status_code,
                422,
            )
            self.assertEqual(client.delete("/api/clientes/a..b").status_code, 400)
            self.assertEqual(client.delete("/api/clientes/SLUG_RUIM").status_code, 400)
            self.assertIn(client.delete("/api/clientes/..%2Ffora").status_code, (400, 404))
            self.assertEqual(client.delete("/api/clientes/nao-existe").status_code, 404)

            # Exclusão limpa cliente-a sem afetar cliente-b
            resp_del = client.delete("/api/clientes/cliente-a")
            self.assertEqual(resp_del.status_code, 200)
            self.assertFalse((root / "inputs" / "cliente-a").exists())
            self.assertFalse((root / "entrada" / "cliente-a").exists())
            self.assertFalse((root / "dist" / "cliente-a").exists())
            self.assertTrue((root / "inputs" / "cliente-b").is_dir())
            self.assertEqual(resp_del.json()["resumo_crm"]["total"], 1)
            self.assertEqual(resp_del.json()["resumo_crm"]["faturamento_fechado"], 0.0)

    def test_capa_hero_via_painel_e_manter_fundo_logo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-capa", _dados_exemplo("oficina-capa", "Oficina Capa"), base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            # Criar 2 fotos reais (galeria_01 menor que galeria_02)
            p1 = root / "tmp_f1.jpg"
            p2 = root / "tmp_f2.jpg"
            Image.new("RGB", (1100, 700), (180, 40, 40)).save(p1)
            Image.new("RGB", (1600, 1000), (30, 80, 160)).save(p2)

            resp_up = client.post(
                "/api/clientes/oficina-capa/midia/fotos",
                files=[
                    ("arquivos", ("f1.jpg", p1.read_bytes(), "image/jpeg")),
                    ("arquivos", ("f2.jpg", p2.read_bytes(), "image/jpeg")),
                ],
            )
            self.assertEqual(resp_up.status_code, 200)

            # Define galeria_01 como capa explícita (mesmo tendo resolução menor que galeria_02)
            resp_hero = client.post("/api/clientes/oficina-capa/midia/hero/galeria_01.jpg")
            self.assertEqual(resp_hero.status_code, 200)
            body_hero = resp_hero.json()
            self.assertEqual(body_hero["hero"]["nome"], "hero.jpg")
            self.assertEqual(body_hero["hero_origem_nome"], "galeria_01.jpg")
            self.assertTrue(body_hero["fotos"][0]["eh_capa"])
            self.assertFalse(body_hero["fotos"][1]["eh_capa"])

            # Verifica que selecionar_e_processar_hero prioriza hero.jpg sobre galeria_02.jpg
            logo_src = root / "inputs" / "oficina-capa" / "logo.jpg"
            Image.new("RGB", (320, 160), (20, 60, 120)).save(logo_src)

            with (
                patch("core.image_processor._remover_fundo_branco_floodfill") as mock_flood,
                patch("core.image_processor._remover_fundo_com_rembg") as mock_rembg,
            ):
                assets = processar_midia_cliente(
                    client_dir=root / "inputs" / "oficina-capa",
                    fallback_dir=root / "vazio",
                    output_assets_dir=root / "out_assets",
                    slug="oficina-capa",
                    logo_arquivo="logo.jpg",
                    fotos_arquivos=["hero.jpg", "galeria_01.jpg", "galeria_02.jpg"],
                    manter_fundo_logo=True,
                )
                mock_flood.assert_not_called()
                mock_rembg.assert_not_called()

            self.assertFalse(assets.usar_wordmark)
            self.assertEqual(assets.logo_origem, "original_sem_recorte")
            self.assertEqual(assets.hero_origem, "cliente")
            with Image.open(root / "out_assets" / "hero.webp") as h_img:
                # Cor vermelha de galeria_01/hero.jpg prevaleceu sobre azul de galeria_02.jpg
                r, _, b = h_img.convert("RGB").getpixel((h_img.width // 2, h_img.height // 2))
                self.assertGreater(r, b)

            # Checkboxes no POST /api/clientes/{slug} e tela /clientes/{slug}
            resp_edit = client.post(
                "/api/clientes/oficina-capa",
                json={"manter_fundo_logo": True, "modo_demonstracao": True},
            )
            self.assertEqual(resp_edit.status_code, 200)
            facts_salvo, _ = carregar_cliente("oficina-capa", base_dir=root)
            self.assertTrue(facts_salvo.manter_fundo_logo)
            self.assertTrue(facts_salvo.modo_demonstracao)

            resp_ficha = client.get("/clientes/oficina-capa")
            self.assertEqual(resp_ficha.status_code, 200)
            self.assertIn("Não remover fundo da logo", resp_ficha.text)
            self.assertIn("Modo demonstração (noindex no Google)", resp_ficha.text)

    def test_entrega_og_image_absoluta_favicon_noindex_e_prefixo_site_whatsapp(self) -> None:
        niche = _niche_serralheria()
        copy = _copy_minima()
        tema = resolver_tema_cores(niche)
        env = Environment(
            loader=FileSystemLoader(str(BLOCOS_DIR)),
            autoescape=select_autoescape(["html"]),
        )
        template = env.get_template("site_completo.html")

        facts_demo = ClientFacts.model_validate(_dados_exemplo("oficina-demo", "Oficina Demo"))
        facts_demo = facts_demo.model_copy(update={"modo_demonstracao": True})

        html_demo = template.render(
            facts=facts_demo,
            niche=niche,
            copy=copy,
            assets=ProcessedAssets(
                usar_wordmark=True,
                logo_rel_path=None,
                logo_origem="wordmark",
                logo_caminho_absoluto=None,
                hero_rel_path="assets/hero.webp",
                hero_origem="cliente",
                galeria_rel_paths=[],
            ),
            theme=tema,
            theme_css_vars=tema.to_css_vars(),
            json_ld_str=json.dumps({"@context": "https://schema.org", "@type": niche.schema_org_type}),
            css_href="styles.css",
            hero_template="hero_split.html",
            services_template="services_grid.html",
            deploy_url="https://oficina-demo.pages.dev/",
        )

        self.assertIn('<meta name="robots" content="noindex, nofollow" />', html_demo)
        self.assertIn(
            '<meta property="og:image" content="https://oficina-demo.pages.dev/assets/hero.webp" />',
            html_demo,
        )
        self.assertIn('<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,', html_demo)
        self.assertIn(quote("[Site] Olá, Oficina Demo!"), html_demo)
        self.assertIn('"[Site] Olá, " + (cfg.nomeEmpresa || "")', html_demo)

        facts_prod = facts_demo.model_copy(update={"modo_demonstracao": False})
        html_prod = template.render(
            facts=facts_prod,
            niche=niche,
            copy=copy,
            assets=ProcessedAssets(
                usar_wordmark=False,
                logo_rel_path="assets/logo.webp",
                logo_origem="rgba_original",
                logo_caminho_absoluto=None,
                hero_rel_path="assets/hero.webp",
                hero_origem="cliente",
                galeria_rel_paths=[],
            ),
            theme=tema,
            theme_css_vars=tema.to_css_vars(),
            json_ld_str="{}",
            css_href="styles.css",
            hero_template="hero_split.html",
            services_template="services_grid.html",
            deploy_url=None,
        )
        self.assertNotIn("noindex", html_prod)
        self.assertIn('<meta property="og:image" content="assets/hero.webp" />', html_prod)
        self.assertIn('<link rel="icon" type="image/webp" href="assets/logo.webp" />', html_prod)

    def test_ordem_extracao_pre_rembg_limpeza_halo_e_header_limpo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Logo RGBA com franja esbranquiçada e pixel alfa residual longe do centro
            img = Image.new("RGBA", (400, 220), (0, 0, 0, 0))
            for y in range(60, 160):
                for x in range(100, 300):
                    img.putpixel((x, y), (30, 64, 175, 255))
            # Franja clara semitransparente simulando resto de fundo branco do rembg
            for x in range(99, 301):
                img.putpixel((x, 59), (242, 244, 248, 170))
                img.putpixel((x, 160), (242, 244, 248, 170))
            # Sujeira alfa residual distante (não deve impedir o crop justo)
            img.putpixel((5, 5), (255, 255, 255, 5))

            raw_logo = root / "inputs" / "oficina-ordem" / "logo.png"
            raw_logo.parent.mkdir(parents=True, exist_ok=True)
            img.save(raw_logo, format="PNG")

            with patch("core.image_processor._remover_fundo_com_rembg", return_value=img):
                rgb_bg = Image.new("RGB", (400, 220), (140, 155, 175))
                rgb_bg.paste(img, (0, 0), img)
                rgb_path = root / "logo_complexa.jpg"
                rgb_bg.save(rgb_path, format="JPEG")
                usar_wm, _, origem, out_logo = processar_logo(
                    rgb_path, root / "out_assets", usar_rembg=True, manter_fundo_logo=False
                )

            self.assertFalse(usar_wm)
            self.assertEqual(origem, "rembg")
            self.assertIsNotNone(out_logo)
            with Image.open(out_logo) as saved:
                # Trim removeu as margens largas (ficou próximo de 200x100, nunca ~400x220)
                self.assertLess(saved.width, 230)
                self.assertLess(saved.height, 130)

            # Ordem no builder: extrai cores da logo bruta ANTES de chamar processar_midia_cliente
            niche = _niche_serralheria()
            tema = resolver_tema_cores(niche, cor_primaria_manual="#1E3A8A")
            prot = proteger_contraste_logo("escuro", tema, logo_cor="#1E293B", logo_clara=False)
            self.assertTrue(prot.precisa_protecao)
            self.assertNotIn("border ", prot.container_class)
            self.assertNotIn("shadow-sm", prot.container_class)
            self.assertIn("px-3.5 py-1.5", prot.container_class)

            entrada = root / "entrada" / "oficina-ordem"
            entrada.mkdir(parents=True, exist_ok=True)
            img.save(entrada / "logo.png", format="PNG")
            dados = _dados_exemplo("oficina-ordem", "Oficina Ordem")
            dados["logo_arquivo"] = "logo.png"
            dados["cor_primaria"] = None
            dados["cor_secundaria"] = None
            (entrada / "dados.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")

            ordem_chamadas: list[str] = []
            orig_extrair = __import__("core.builder", fromlist=["extrair_dupla_cores_logo"]).extrair_dupla_cores_logo
            orig_midia = __import__("core.builder", fromlist=["processar_midia_cliente"]).processar_midia_cliente

            def _spy_extrair(path):
                ordem_chamadas.append("extrair")
                return orig_extrair(path)

            def _spy_midia(*args, **kwargs):
                ordem_chamadas.append("midia")
                return orig_midia(*args, **kwargs)

            with (
                patch("core.builder.extrair_dupla_cores_logo", side_effect=_spy_extrair),
                patch("core.builder.processar_midia_cliente", side_effect=_spy_midia),
            ):
                res = construir_site(
                    "oficina-ordem",
                    usar_rembg=False,
                    copy_override=_copy_minima(),
                    base_dir=BASE_DIR,
                    entrada_dir=root / "entrada",
                    nichos_dir=BASE_DIR / "nichos",
                    cache_dir=root / "cache",
                    dist_root=root / "dist",
                    blocos_dir=BASE_DIR / "blocos",
                )

            self.assertEqual(ordem_chamadas, ["extrair", "midia"])
            self.assertEqual(res.theme.origem, "logo")
            html = res.index_path.read_text(encoding="utf-8")
            self.assertIn("h-10 md:h-12 w-auto", html)

    def test_arquivos_mt42_abaixo_de_500_linhas(self) -> None:
        for rel in (
            "core/schemas.py",
            "core/workspace.py",
            "core/image_processor.py",
            "core/color_engine.py",
            "core/presets.py",
            "core/builder.py",
            "blocos/base.html",
            "blocos/header.html",
            "blocos/site_completo.html",
            "blocos/location_footer.html",
            "blocos/qualifier.html",
            "painel_web/app.py",
            "painel_web/routes_crm.py",
            "painel_web/routes_clientes.py",
            "painel_web/routes_midia.py",
            "painel_web/templates/base.html",
            "painel_web/templates/index.html",
            "painel_web/templates/cliente.html",
            "painel_web/static/crm.js",
            "painel_web/static/crm.css",
            "painel_web/static/midia.js",
            "painel_web/static/painel.css",
            "tests/test_v2_crm_e_entrega.py",
        ):
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


if __name__ == "__main__":
    unittest.main()

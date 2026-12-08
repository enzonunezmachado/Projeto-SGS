"""Testes de regressão para logo branca/cinza 3D, paleta neutra aço e diagnósticos do painel."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from core.builder import construir_site
from core.color_engine import (
    CONTRASTE_MINIMO_WCAG_AA,
    extrair_dupla_cores_logo,
    extrair_paleta_neutra_logo,
)
from core.image_processor import ProcessedAssets, processar_logo
from core.schemas import SiteCopyAI
from core.workspace import salvar_cliente
from painel_web.app import criar_app

BASE_DIR = Path(__file__).resolve().parent.parent


def _dados_serralheria(slug: str, nome: str) -> dict:
    raw = json.loads(
        (BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8")
    )
    raw["slug"] = slug
    raw["nome_empresa"] = nome
    raw["cor_primaria"] = None
    raw["cor_secundaria"] = None
    return raw


def _copy_teste() -> SiteCopyAI:
    return SiteCopyAI.model_validate(
        {
            "layout": {
                "hero_variant": "hero_dark",
                "services_variant": "services_grid",
                "paleta_preferida": "aco_laranja",
            },
            "seo": {
                "title": "Serralheria Aço 3D — Portões e Estruturas em Embu",
                "description": "Fabricação de portões, corrimãos e coberturas sob medida com atendimento rápido no WhatsApp.",
            },
            "hero": {
                "eyebrow": "Serralheria sob medida",
                "headline": "Portões e estruturas em aço com entrega rápida",
                "subheadline": "Medição no local, fabricação própria e instalação limpa para residências e comércios.",
                "cta_label": "Solicitar Orçamento",
            },
            "barra_confianca": [
                {"valor": "5.0 ★", "rotulo": "Nota no Google", "icone": "award"},
                {"valor": "Sob medida", "rotulo": "Projeto próprio", "icone": "ruler"},
                {"valor": "Garantia", "rotulo": "Na instalação", "icone": "shield-check"},
            ],
            "servicos_titulo": "Serviços especializados",
            "servicos": [
                {
                    "titulo": "Portão Basculante",
                    "descricao": "Estrutura reforçada com motorização silenciosa e acabamento anticorrosivo.",
                    "destaque_tecnico": "Aço galvanizado",
                    "icone": "lock",
                },
                {
                    "titulo": "Corrimão Metálico",
                    "descricao": "Corrimãos e guarda-corpos sob medida para escadas e rampas.",
                    "destaque_tecnico": "Solda contínua",
                    "icone": "wrench",
                },
                {
                    "titulo": "Cobertura Metálica",
                    "descricao": "Coberturas para garagens e galpões com vedação completa.",
                    "destaque_tecnico": "Pintura epóxi",
                    "icone": "home",
                },
            ],
            "como_trabalhamos": [
                {"titulo": "Contato ágil", "descricao": "Atendimento direto pelo WhatsApp."},
                {"titulo": "Medição técnica", "descricao": "Conferência exata do vão no imóvel."},
                {"titulo": "Instalação limpa", "descricao": "Entrega no prazo com garantia."},
            ],
            "qualificador": {
                "titulo": "Monte seu orçamento",
                "subtitulo": "Escolha o serviço para adiantar seu atendimento.",
                "etapa1_pergunta": "Qual serviço você precisa?",
                "etapa1_opcoes": ["Portão Basculante", "Portão Deslizante", "Corrimão", "Cobertura"],
                "etapa1_opcao_indeciso": "Ainda estou avaliando",
                "etapa2_pergunta": "Qual o porte aproximado?",
                "etapa2_opcoes": ["Até 3m", "3m a 6m", "Acima de 6m"],
                "etapa2_opcao_indeciso": "Não sei a medida",
                "etapa3_pergunta": "Qual seu bairro?",
                "cta_label": "Enviar no WhatsApp",
            },
            "faq": [
                {
                    "pergunta": "Vocês fazem medição no local?",
                    "resposta": "Sim, agendamos visita técnica presencial para conferir medidas exatas antes da fabricação.",
                },
                {
                    "pergunta": "Atendem residências e comércios?",
                    "resposta": "Sim, atendemos casas, condomínios, lojas e galpões com instalação completa e equipe própria.",
                },
                {
                    "pergunta": "Os serviços possuem garantia?",
                    "resposta": "Sim, oferecemos garantia estrutural de fabricação e instalação em todos os projetos entregues.",
                },
                {
                    "pergunta": "Como posso pedir um orçamento?",
                    "resposta": "Basta chamar direto no WhatsApp informando o serviço desejado e o bairro para agilizar o cálculo.",
                },
            ],
            "cta_final": {
                "headline": "Peça seu orçamento direto",
                "subtext": "Envie sua necessidade pelo WhatsApp e receba orientação técnica.",
                "cta_label": "Chamar no WhatsApp",
            },
        }
    )


def _criar_logo_branca_3d_rgba(destino: Path, tamanho: tuple[int, int] = (320, 140)) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGBA", tamanho, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    w, h = tamanho
    # Sombra/bevel cinza 3D e traço branco principal
    draw.rectangle([w // 8 + 4, h // 4 + 4, w - w // 8 + 4, h - h // 4 + 4], fill=(148, 163, 184, 255))
    draw.rectangle([w // 8, h // 4, w - w // 8, h - h // 4], fill=(255, 255, 255, 255))
    img.save(destino, format="PNG")
    return destino


class TestV2LogoBrancaECores(unittest.TestCase):
    def test_logo_branca_e_cinza_3d_preservada_nos_estagios(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 1) Estágio 1 (RGBA transparente com branco + sombra cinza 3D) e largura 150px
            logo_150 = _criar_logo_branca_3d_rgba(root / "logo_150.png", tamanho=(150, 70))
            usar_wm, _, orig_1, out_1 = processar_logo(logo_150, root / "out1", usar_rembg=False)
            self.assertFalse(usar_wm)
            self.assertEqual(orig_1, "rgba_original")
            self.assertIsNotNone(out_1)

            # 2) Estágio 2 (fundo branco sólido + contorno prata 3D)
            logo_branco = root / "logo_fundo_branco.png"
            bg = Image.new("RGB", (320, 140), (255, 255, 255))
            d = ImageDraw.Draw(bg)
            d.rectangle([50, 35, 270, 105], fill=(160, 170, 185))
            d.rectangle([56, 41, 264, 99], fill=(248, 250, 252))
            bg.save(logo_branco, format="PNG")
            usar_wm2, _, orig_2, out_2 = processar_logo(logo_branco, root / "out2", usar_rembg=False)
            self.assertFalse(usar_wm2)
            self.assertEqual(orig_2, "pillow_branco")
            with Image.open(out_2) as saved2:
                rgba2 = saved2.convert("RGBA")
                centro = rgba2.getpixel((rgba2.width // 2, rgba2.height // 2))
                self.assertGreaterEqual(centro[3], 240)
                self.assertGreaterEqual(centro[0], 240)

            # 3) Estágio 3 (rembg com franja esbranquiçada) não corrói traço branco opaco
            rgba_3d = Image.open(_criar_logo_branca_3d_rgba(root / "src_3d.png")).convert("RGBA")
            dark_jpg = root / "logo_escura.jpg"
            bg_dark = Image.new("RGB", rgba_3d.size, (18, 22, 28))
            bg_dark.paste(rgba_3d, (0, 0), rgba_3d)
            bg_dark.save(dark_jpg, format="JPEG")

            with patch("core.image_processor._remover_fundo_com_rembg", return_value=rgba_3d):
                usar_wm3, _, orig_3, out_3 = processar_logo(dark_jpg, root / "out3", usar_rembg=True)
            self.assertFalse(usar_wm3)
            self.assertEqual(orig_3, "rembg")
            self.assertIsNotNone(out_3)

            # 4) Fallback quando rembg devolve recorte vazio (sem exception) -> salva original sem recorte
            vazia = Image.new("RGBA", rgba_3d.size, (0, 0, 0, 0))
            with patch("core.image_processor._remover_fundo_com_rembg", return_value=vazia):
                usar_wm4, _, orig_4, out_4 = processar_logo(dark_jpg, root / "out4", usar_rembg=True)
            self.assertFalse(usar_wm4)
            self.assertEqual(orig_4, "original_sem_recorte")
            self.assertIsNotNone(out_4)

    def test_builder_logo_branca_cinza_usa_paleta_aco_sem_laranja(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entrada = root / "entrada" / "fs-aco-3d"
            entrada.mkdir(parents=True, exist_ok=True)
            logo_path = _criar_logo_branca_3d_rgba(entrada / "logo.png")
            (entrada / "fotos").mkdir(exist_ok=True)
            Image.new("RGB", (1400, 900), (70, 80, 95)).save(entrada / "fotos" / "hero.jpg")

            self.assertEqual(extrair_dupla_cores_logo(logo_path), (None, None))
            neutra = extrair_paleta_neutra_logo(logo_path)
            self.assertEqual(neutra, ("#334155", "#64748B"))

            dados = _dados_serralheria("fs-aco-3d", "Fs de Souza Serralheria")
            dados["logo_arquivo"] = "logo.png"
            dados["fotos_arquivos"] = ["fotos/hero.jpg"]
            dados["preset"] = "industrial_forte"
            (entrada / "dados.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")

            res = construir_site(
                "fs-aco-3d",
                usar_rembg=False,
                copy_override=_copy_teste(),
                base_dir=BASE_DIR,
                entrada_dir=root / "entrada",
                nichos_dir=BASE_DIR / "nichos",
                cache_dir=root / "cache",
                dist_root=root / "dist",
                blocos_dir=BASE_DIR / "blocos",
            )

            self.assertFalse(res.assets.usar_wordmark)
            self.assertEqual(res.theme.origem, "logo")
            self.assertNotEqual(res.theme.brand, "#C2410C")
            self.assertEqual(res.theme.brand, "#334155")
            self.assertGreaterEqual(res.theme.contraste_botao, CONTRASTE_MINIMO_WCAG_AA)
            html = res.index_path.read_text(encoding="utf-8")
            self.assertIn('src="assets/logo.webp"', html)
            self.assertIn("opacity-65", html)
            self.assertNotIn("#C2410C", html)

    def test_painel_retorna_aviso_logo_pequena_e_diagnostico_no_build(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("oficina-diag", _dados_serralheria("oficina-diag", "Oficina Diag"), base_dir=root)
            client = TestClient(criar_app(base_dir=root))

            buf_peq = root / "peq.png"
            Image.new("RGBA", (100, 30), (255, 255, 255, 255)).save(buf_peq)
            resp_peq = client.post(
                "/api/clientes/oficina-diag/midia/logo",
                files={"arquivo": ("peq.png", buf_peq.read_bytes(), "image/png")},
            )
            self.assertEqual(resp_peq.status_code, 200)
            self.assertIn("aviso", resp_peq.json())
            self.assertIn("100x30px", resp_peq.json()["aviso"])

            fake_res = SimpleNamespace(
                slug="oficina-diag",
                preset_nome="industrial_forte",
                header_style="escuro",
                css_bytes=18432,
                ctas_count=4,
                cache_hit=True,
                assets=ProcessedAssets(
                    usar_wordmark=False,
                    logo_rel_path="assets/logo.webp",
                    logo_origem="rgba_original",
                    logo_caminho_absoluto=None,
                    hero_rel_path="assets/hero.webp",
                    hero_origem="cliente",
                    galeria_rel_paths=["assets/obra_01.webp", "assets/obra_02.webp"],
                ),
                theme=SimpleNamespace(origem="logo", brand="#334155"),
            )
            with patch("painel_web.routes_midia.construir_site", return_value=fake_res):
                resp_gerar = client.post(
                    "/api/clientes/oficina-diag/gerar",
                    json={"usar_ia": False, "preset": "industrial_forte"},
                )
            self.assertEqual(resp_gerar.status_code, 200)
            body = resp_gerar.json()
            self.assertFalse(body["usar_wordmark"])
            self.assertEqual(body["logo_origem"], "rgba_original")
            self.assertEqual(body["tema_origem"], "logo")
            self.assertEqual(body["tema_brand"], "#334155")
            self.assertEqual(body["hero_origem"], "cliente")
            self.assertEqual(body["fotos_galeria"], 2)

    def test_arquivos_alterados_abaixo_de_500_linhas(self) -> None:
        for rel in (
            "core/image_processor.py",
            "core/color_engine.py",
            "core/builder.py",
            "blocos/hero_dark.html",
            "painel_web/routes_midia.py",
            "painel_web/static/midia.js",
            "painel_web/templates/preview.html",
            "tests/test_v2_logo_branca_e_cores.py",
        ):
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


if __name__ == "__main__":
    unittest.main()

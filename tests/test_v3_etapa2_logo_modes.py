"""Testes da Etapa 2 do Motor v3: Logo em 4 modos (CIELAB), Bancada de Logo e Seletor 1-clique."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from core.builder import BASE_DIR, carregar_config_nicho
from core.builder_v3 import construir_site_v3
from core.color_engine import CONTRASTE_MINIMO_WCAG_AA, razao_contraste
from core.galeria_fixtures_data import obter_facts_e_copy_perfil
from core.galeria_teste import (
    _criar_logo_limpa,
    _criar_logo_texturizada,
    construir_bancada_logo,
    construir_celula_logo_galeria,
)
from core.logo_modes import (
    ORDEM_MODOS_LOGO_V3,
    analisar_bordas_logo_cielab,
    rgb_para_cielab,
)
from core.schemas import ClientFacts
from core.schemas_v3 import BlocosV3, DesignV3Config
from core.workspace import carregar_cliente, salvar_cliente
from painel_web.app import criar_app


def _fake_css_compiler(_tokens: Path, out_css: Path, **_kwargs) -> int:
    out_css.write_text("/* stub */\nbody{background:var(--surface);color:var(--ink);}\n", encoding="utf-8")
    return out_css.stat().st_size


def _criar_logo_solida_escura(destino: Path, cor: tuple[int, int, int] = (18, 32, 58)) -> None:
    img = Image.new("RGB", (420, 180), cor)
    draw = ImageDraw.Draw(img)
    draw.rectangle([60, 54, 140, 126], fill=(245, 158, 11))
    draw.rectangle([165, 68, 360, 94], fill=(248, 250, 252))
    draw.rectangle([165, 106, 300, 122], fill=(203, 213, 225))
    destino.parent.mkdir(parents=True, exist_ok=True)
    img.save(destino, format="PNG")


def _criar_logo_transparente(destino: Path) -> None:
    img = Image.new("RGBA", (420, 180), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rectangle([70, 50, 350, 130], fill=(15, 76, 129, 255))
    destino.parent.mkdir(parents=True, exist_ok=True)
    img.save(destino, format="PNG")


def _criar_logo_pequena(destino: Path) -> None:
    img = Image.new("RGB", (80, 30), (255, 255, 255))
    destino.parent.mkdir(parents=True, exist_ok=True)
    img.save(destino, format="PNG")


class TestMotorV3Etapa2LogoModes(unittest.TestCase):
    """Valida classificação CIELAB, renderização dos 4 modos, Bancada de Logo e API 1-clique."""

    def test_cielab_conversao_e_classificacao_5_cenarios(self) -> None:
        l_branco, a_branco, b_branco = rgb_para_cielab(255, 255, 255)
        l_preto, _, _ = rgb_para_cielab(0, 0, 0)
        self.assertAlmostEqual(l_branco, 100.0, delta=0.5)
        self.assertAlmostEqual(a_branco, 0.0, delta=0.5)
        self.assertAlmostEqual(b_branco, 0.0, delta=0.5)
        self.assertAlmostEqual(l_preto, 0.0, delta=0.5)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 1. Ausente -> wordmark
            an_ausente = analisar_bordas_logo_cielab(None)
            self.assertFalse(an_ausente.valida)
            self.assertEqual(an_ausente.modo_recomendado, "wordmark")

            # 2. Resolução baixa (< 140x40) -> wordmark
            p_peq = root / "pequena.png"
            _criar_logo_pequena(p_peq)
            an_peq = analisar_bordas_logo_cielab(p_peq)
            self.assertFalse(an_peq.valida)
            self.assertEqual(an_peq.modo_recomendado, "wordmark")
            self.assertEqual(an_peq.motivo, "resolucao_baixa")

            # 3. Transparente nativa -> recortar
            p_transp = root / "transp.png"
            _criar_logo_transparente(p_transp)
            an_transp = analisar_bordas_logo_cielab(p_transp)
            self.assertTrue(an_transp.valida)
            self.assertTrue(an_transp.borda_transparente)
            self.assertEqual(an_transp.modo_recomendado, "recortar")

            # 4. Fundo branco uniforme -> recortar
            p_branca = root / "branca.png"
            _criar_logo_limpa(p_branca)
            an_branca = analisar_bordas_logo_cielab(p_branca)
            self.assertTrue(an_branca.valida)
            self.assertEqual(an_branca.modo_recomendado, "recortar")
            self.assertEqual(an_branca.motivo, "fundo_branco_uniforme")

            # 5. Fundo sólido escuro -> integrar_fundo com cor exata da borda
            p_navy = root / "navy.png"
            _criar_logo_solida_escura(p_navy, (18, 32, 58))
            an_navy = analisar_bordas_logo_cielab(p_navy)
            self.assertTrue(an_navy.valida)
            self.assertEqual(an_navy.modo_recomendado, "integrar_fundo")
            self.assertEqual(an_navy.cor_borda_hex, "#12203A")
            self.assertLessEqual(an_navy.delta_e_medio, 1.0)

            # 6. Borda texturizada 3D (Perfil B) -> selo
            p_tex = root / "texturizada.png"
            _criar_logo_texturizada(p_tex)
            an_tex = analisar_bordas_logo_cielab(p_tex)
            self.assertTrue(an_tex.valida)
            self.assertEqual(an_tex.modo_recomendado, "selo")
            self.assertEqual(an_tex.motivo, "borda_texturizada_complexa")

    def test_construir_site_v3_todos_4_modos_e_contraste_header_integrado(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            facts_base, copy = obter_facts_e_copy_perfil("teste-ideal")
            niche_config, niche_dir = carregar_config_nicho(facts_base.nicho, BASE_DIR / "nichos")

            # 1) Modo recortar com logo de fundo branco -> gera assets/logo.webp recortada
            dir_limpa = root / "inputs" / "metal-limpa"
            (dir_limpa / "fotos").mkdir(parents=True, exist_ok=True)
            _criar_logo_limpa(dir_limpa / "logo.png")
            facts_limpa = facts_base.model_copy(update={"slug": "metal-limpa", "logo_arquivo": "logo.png"})
            dist_rec = root / "dist" / "recortar"
            res_rec = construir_site_v3(
                facts_limpa,
                niche_config,
                client_dir=dir_limpa,
                niche_dir=niche_dir,
                base_dir=BASE_DIR,
                pasta_entrada=dir_limpa.parent,
                pasta_cache=root / "cache",
                pasta_blocos=BASE_DIR / "blocos",
                dist_dir=dist_rec,
                dna_override="clean",
                logo_modo_override="recortar",
                sem_ia=True,
                usar_rembg=False,
                copy_override=copy,
                css_compiler=_fake_css_compiler,
            )
            html_rec = (dist_rec / "index.html").read_text(encoding="utf-8")
            self.assertEqual(res_rec.header_style, "recortar")
            self.assertIn('data-logo-modo="recortar"', html_rec)
            self.assertTrue((dist_rec / "assets" / "logo.webp").is_file())

            # 2) Logo escura sólida -> integrar_fundo, selo, wordmark e fallback seguro sem rembg
            client_dir = root / "inputs" / "metal-navy"
            (client_dir / "fotos").mkdir(parents=True, exist_ok=True)
            _criar_logo_solida_escura(client_dir / "logo.png", (18, 32, 58))
            facts = facts_base.model_copy(update={"slug": "metal-navy", "logo_arquivo": "logo.png"})

            for modo in ("integrar_fundo", "selo", "wordmark", "recortar"):
                dist_dir = root / "dist" / f"navy_{modo}"
                res = construir_site_v3(
                    facts,
                    niche_config,
                    client_dir=client_dir,
                    niche_dir=niche_dir,
                    base_dir=BASE_DIR,
                    pasta_entrada=client_dir.parent,
                    pasta_cache=root / "cache",
                    pasta_blocos=BASE_DIR / "blocos",
                    dist_dir=dist_dir,
                    dna_override="clean",
                    logo_modo_override=modo,
                    sem_ia=True,
                    usar_rembg=False,
                    copy_override=copy,
                    css_compiler=_fake_css_compiler,
                )
                html = (dist_dir / "index.html").read_text(encoding="utf-8")
                esperado = "selo" if modo == "recortar" else modo
                self.assertEqual(res.header_style, esperado)
                self.assertIn(f'data-logo-modo="{esperado}"', html)

                if modo == "integrar_fundo":
                    self.assertTrue((dist_dir / "assets" / "logo_full.webp").is_file())
                    self.assertIn("--header-bg: #12203A", html)
                    self.assertIn("v3-logo-feathered", html)
                    self.assertIn("--header-ink: #F8FAFC", html)
                    self.assertGreaterEqual(razao_contraste("#12203A", "#F8FAFC"), CONTRASTE_MINIMO_WCAG_AA)
                elif modo == "selo":
                    self.assertTrue((dist_dir / "assets" / "logo_full.webp").is_file())
                    self.assertIn("v3-logo-selo", html)
                elif modo == "wordmark":
                    self.assertTrue(res.assets.usar_wordmark)
                    self.assertNotIn("assets/logo_full.webp", html)

    def test_bancada_de_logo_12_celulas_e_rotas_seguras(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            celulas = construir_bancada_logo(
                base_dir=workspace,
                dna_id="clean",
                force_fixtures=True,
                usar_rembg=False,
                css_compiler=_fake_css_compiler,
            )
            self.assertEqual(len(celulas), 12)
            por_chave = {(c["perfil"], c["modo"]): c for c in celulas}

            self.assertTrue(por_chave[("teste-ideal", "recortar")]["eh_recomendado"])
            self.assertTrue(por_chave[("teste-texturizado", "selo")]["eh_recomendado"])
            self.assertTrue(por_chave[("teste-pobre", "wordmark")]["eh_recomendado"])
            for modo in ORDEM_MODOS_LOGO_V3:
                self.assertEqual(por_chave[("teste-pobre", modo)]["modo_efetivo"], "wordmark")

            app = criar_app(base_dir=workspace)
            client = TestClient(app)

            pagina = client.get("/galeria-teste?aba=logos")
            self.assertEqual(pagina.status_code, 200)
            self.assertIn("Bancada de Logo", pagina.text)

            prev = client.get("/galeria-teste/logo-preview/clean/teste-texturizado/selo/")
            self.assertEqual(prev.status_code, 200)
            self.assertIn('data-logo-modo="selo"', prev.text)

            traversal = client.get("/galeria-teste/logo-preview/clean/teste-ideal/selo/..%2F..%2Fdados.json")
            self.assertIn(traversal.status_code, (400, 404))

            invalido = client.get("/galeria-teste/logo-preview/clean/teste-ideal/modo-fake/")
            self.assertEqual(invalido.status_code, 404)

    def test_api_cliente_logo_modos_1_clique_preserva_layout_travado(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            design_travado = DesignV3Config(
                dna="editorial",
                seed=777,
                logo_modo="auto",
                blocos=BlocosV3(header="centralizado", hero="split"),
                ordem="B",
                travas=["dna", "hero"],
            )
            facts = ClientFacts(
                slug="marmoraria-real",
                nicho="marmoraria",
                nome_empresa="Marmoraria Real",
                whatsapp_e164="5511988887777",
                telefone_exibicao="(11) 98888-7777",
                cidade="São Paulo",
                uf="SP",
                bairro="Pinheiros",
                endereco_completo="Rua dos Pinheiros, 500 - Pinheiros, São Paulo - SP",
                horario_funcionamento="Seg a Sex 08h às 18h",
                servicos_brutos=["Bancadas em quartzo", "Pias esculpidas"],
                motor_visual="v3_modular",
                design_v3=design_travado,
            )
            salvar_cliente("marmoraria-real", facts, base_dir=workspace)
            _criar_logo_solida_escura(workspace / "inputs" / "marmoraria-real" / "logo.png", (24, 42, 68))

            app = criar_app(base_dir=workspace)
            client = TestClient(app)

            r_get = client.get("/api/clientes/marmoraria-real/logo-modos")
            self.assertEqual(r_get.status_code, 200)
            data_get = r_get.json()
            self.assertTrue(data_get["ok"])
            self.assertEqual(data_get["analise"]["modo_recomendado"], "integrar_fundo")
            self.assertEqual(data_get["analise"]["cor_borda_hex"], "#182A44")
            self.assertEqual(len(data_get["modos"]), 4)

            r_post = client.post("/api/clientes/marmoraria-real/logo-modo", json={"logo_modo": "selo"})
            self.assertEqual(r_post.status_code, 200)
            self.assertEqual(r_post.json()["modo_efetivo"], "selo")

            facts_recarregado, _ = carregar_cliente("marmoraria-real", base_dir=workspace)
            self.assertIsNotNone(facts_recarregado.design_v3)
            self.assertEqual(facts_recarregado.design_v3.logo_modo, "selo")
            # Layout travado permanece 100% intacto
            self.assertEqual(facts_recarregado.design_v3.dna, "editorial")
            self.assertEqual(facts_recarregado.design_v3.seed, 777)
            self.assertEqual(facts_recarregado.design_v3.blocos.header, "centralizado")
            self.assertEqual(facts_recarregado.design_v3.blocos.hero, "split")
            self.assertEqual(facts_recarregado.design_v3.ordem, "B")
            self.assertEqual(facts_recarregado.design_v3.travas, ["dna", "hero"])
            self.assertTrue(facts_recarregado.manter_fundo_logo)
            self.assertFalse(facts_recarregado.forcar_wordmark)

            r_bad = client.post("/api/clientes/marmoraria-real/logo-modo", json={"logo_modo": "inexistente"})
            self.assertEqual(r_bad.status_code, 400)


if __name__ == "__main__":
    unittest.main()

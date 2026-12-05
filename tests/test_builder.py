"""Testes automatizados de integração ponta a ponta (Microfase 11)."""

from __future__ import annotations

import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from PIL import Image, ImageDraw

import gerar
from core.builder import BuilderError, construir_site, montar_json_ld
from core.schemas import ClientFacts, NicheConfig
from scripts.demo_data import criar_copy_demo

BASE_DIR = Path(__file__).resolve().parent.parent


def _criar_logo_branca(destino: Path) -> None:
    img = Image.new("RGB", (360, 140), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.rectangle([30, 25, 330, 115], fill=(15, 76, 129))
    img.save(destino, format="PNG")


def _criar_foto(destino: Path, largura: int, altura: int, cor: tuple[int, int, int]) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (largura, altura), cor)
    draw = ImageDraw.Draw(img)
    draw.rectangle([40, 40, largura - 40, altura - 40], outline=(245, 158, 11), width=8)
    img.save(destino, format="JPEG", quality=90)


class _FakeModels:
    def __init__(self, payload_json: str) -> None:
        self._payload_json = payload_json
        self.calls = 0

    def generate_content(self, **kwargs):
        self.calls += 1
        return SimpleNamespace(text=self._payload_json)


class _FakeAIClient:
    def __init__(self, payload_json: str) -> None:
        self.models = _FakeModels(payload_json)


class TestBuilderEndToEnd(unittest.TestCase):
    def test_arquivos_respeitam_limite_500_linhas(self) -> None:
        for rel in ("core/builder.py", "gerar.py"):
            caminho = BASE_DIR / rel
            self.assertTrue(caminho.is_file(), f"Arquivo ausente: {rel}")
            linhas = len(caminho.read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} excedeu 500 linhas ({linhas}).")

    def test_construir_site_ponta_a_ponta_com_mock_e_sem_ia(self) -> None:
        dados_orig = json.loads(
            (BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8")
        )
        copy_json = json.dumps(criar_copy_demo().model_dump(mode="json"), ensure_ascii=False)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entrada_dir = root / "entrada"
            cliente_dir = entrada_dir / "exemplo-serralheria"
            cliente_dir.mkdir(parents=True)
            cache_dir = root / "cache"
            dist_root = root / "dist"

            _criar_logo_branca(cliente_dir / "logo.png")
            _criar_foto(cliente_dir / "fotos" / "hero_fachada.jpg", 1400, 900, (30, 41, 59))
            _criar_foto(cliente_dir / "fotos" / "obra_vertical.jpg", 700, 1000, (39, 39, 42))

            dados = dict(dados_orig)
            dados["logo_arquivo"] = "logo.png"
            dados["fotos_arquivos"] = ["fotos/hero_fachada.jpg", "fotos/obra_vertical.jpg"]
            (cliente_dir / "dados.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")

            fake_ai = _FakeAIClient(copy_json)
            res1 = construir_site(
                "exemplo-serralheria",
                usar_rembg=False,
                base_dir=BASE_DIR,
                entrada_dir=entrada_dir,
                nichos_dir=BASE_DIR / "nichos",
                cache_dir=cache_dir,
                dist_root=dist_root,
                blocos_dir=BASE_DIR / "blocos",
                ai_client=fake_ai,
            )

            self.assertFalse(res1.cache_hit)
            self.assertEqual(fake_ai.models.calls, 1)
            self.assertTrue(res1.index_path.is_file())
            self.assertTrue(res1.css_path.is_file())
            self.assertLess(res1.css_bytes, 30_720)
            self.assertEqual(res1.ctas_count, 4)
            self.assertFalse(res1.assets.usar_wordmark)
            self.assertEqual(res1.assets.hero_origem, "cliente")
            self.assertGreaterEqual(res1.theme.contraste_botao, 4.5)
            self.assertTrue((res1.dist_dir / "assets" / "logo.webp").is_file())
            self.assertTrue((res1.dist_dir / "assets" / "hero.webp").is_file())
            self.assertTrue((res1.dist_dir / "assets" / "obra_01.webp").is_file())

            html = res1.index_path.read_text(encoding="utf-8")
            css_text = res1.css_path.read_text(encoding="utf-8")
            self.assertNotIn("cdn.tailwindcss.com", html)
            self.assertIn("https://maps.google.com/maps?q=", html)
            self.assertIn("HomeAndConstructionBusiness", html)
            self.assertEqual(
                re.findall(r'data-cta="[^"]+"', html),
                ['data-cta="hero"', 'data-cta="qualifier"', 'data-cta="footer"', 'data-cta="floating"'],
            )
            # MT 0.1: WhatsApp flutuante nunca pode ter ?text= vazio e _tw_entry.css deve ser removido
            self.assertRegex(html, r'href="https://wa\.me/5519998765432\?text=[^"]+?"[^>]*data-cta="floating"')
            self.assertFalse((res1.dist_dir / "_tw_entry.css").exists())
            # MT 0.1: classes alternadas por JS no menu mobile, galeria e qualificador continuam no CSS
            for classe_js in (".hidden", ".ring-1", ".underline", ".w-7"):
                self.assertIn(classe_js, css_text, f"Classe JS '{classe_js}' ausente no styles.css minificado.")

            # 2a geração com --sem-ia e forcar_wordmark=True deve limpar logo.webp antigo e usar cache
            dados["forcar_wordmark"] = True
            (cliente_dir / "dados.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
            res2 = construir_site(
                "exemplo-serralheria",
                sem_ia=True,
                usar_rembg=False,
                base_dir=BASE_DIR,
                entrada_dir=entrada_dir,
                nichos_dir=BASE_DIR / "nichos",
                cache_dir=cache_dir,
                dist_root=dist_root,
                blocos_dir=BASE_DIR / "blocos",
            )
            self.assertTrue(res2.cache_hit)
            self.assertTrue(res2.assets.usar_wordmark)
            self.assertFalse((res2.dist_dir / "assets" / "logo.webp").exists())

    def test_sem_ia_sem_cache_e_cliente_inexistente_falham_com_erro_claro(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entrada_dir = root / "entrada"
            entrada_dir.mkdir()
            with self.assertRaises(BuilderError):
                construir_site("nao-existe", entrada_dir=entrada_dir)

            cliente_dir = entrada_dir / "exemplo-serralheria"
            cliente_dir.mkdir()
            shutil.copy(
                BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json",
                cliente_dir / "dados.json",
            )
            with self.assertRaises(BuilderError) as ctx:
                construir_site(
                    "exemplo-serralheria",
                    sem_ia=True,
                    entrada_dir=entrada_dir,
                    cache_dir=root / "cache",
                    dist_root=root / "dist",
                )
            self.assertIn("PROMPT_PLANO_B_MANUAL.md", str(ctx.exception))

    def test_cli_gerar_retorna_codigo_1_para_cliente_inexistente(self) -> None:
        codigo = gerar.main(["--cliente", "cliente-inexistente-xyz", "--sem-ia"])
        self.assertEqual(codigo, 1)

    def test_mt01_json_ld_omite_geo_nulo_e_painel_sem_defaults_fake(self) -> None:
        dados = json.loads(
            (BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8")
        )
        niche = NicheConfig.model_validate(
            json.loads((BASE_DIR / "nichos" / "serralheria" / "config.json").read_text(encoding="utf-8"))
        )

        facts_com_geo = ClientFacts.model_validate(dados)
        ld_com_geo = json.loads(montar_json_ld(facts_com_geo, niche))
        self.assertIn("geo", ld_com_geo)

        dados_sem_geo = dict(dados, latitude=None, longitude=None)
        facts_sem_geo = ClientFacts.model_validate(dados_sem_geo)
        ld_sem_geo = json.loads(montar_json_ld(facts_sem_geo, niche))
        self.assertNotIn("geo", ld_sem_geo)

        import painel

        self.assertIsNone(painel.MODELO_DADOS["nota_google"])
        self.assertIsNone(painel.MODELO_DADOS["total_avaliacoes"])
        self.assertIsNone(painel.MODELO_DADOS["anos_experiencia"])


if __name__ == "__main__":
    unittest.main()

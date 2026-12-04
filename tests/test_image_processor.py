"""Testes unitários do processador de imagens e porteiro de logo (Microfase 5)."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

from core.image_processor import processar_midia_cliente


def _criar_imagem(
    caminho: Path,
    tamanho: tuple[int, int],
    cor: tuple[int, ...],
    modo: str = "RGB",
) -> Path:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new(modo, tamanho, cor)
    img.save(caminho)
    return caminho


class TestImageProcessor(unittest.TestCase):
    def test_foto_vertical_pequena_rejeitada_no_hero_e_usa_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            client_dir = base / "entrada" / "serralheria-a"
            fallback_dir = base / "nichos" / "serralheria" / "assets_fallback"
            out_assets = base / "dist" / "serralheria-a" / "assets"

            # Foto vertical pequena do cliente (rejeitada para Hero, aceita na galeria)
            _criar_imagem(client_dir / "fotos" / "fachada_vertical.jpg", (600, 900), (80, 90, 100))
            # Foto horizontal boa no fallback do nicho
            _criar_imagem(fallback_dir / "hero_01.jpg", (1400, 900), (40, 60, 80))

            res = processar_midia_cliente(
                client_dir=client_dir,
                fallback_dir=fallback_dir,
                output_assets_dir=out_assets,
                slug="serralheria-a",
            )

            self.assertTrue(res.usar_wordmark)
            self.assertEqual(res.hero_origem, "fallback_nicho")
            self.assertEqual(res.hero_rel_path, "assets/hero.webp")
            self.assertTrue((out_assets / "hero.webp").is_file())
            self.assertEqual(res.galeria_rel_paths, ["assets/obra_01.webp"])
            self.assertTrue((out_assets / "obra_01.webp").is_file())

    def test_foto_horizontal_grande_aceita_no_hero_e_convertida_webp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            client_dir = base / "entrada" / "serralheria-b"
            fallback_dir = base / "fallback"
            out_assets = base / "dist" / "assets"

            _criar_imagem(client_dir / "fotos" / "portao_bom.jpg", (1800, 1100), (120, 70, 40))

            res = processar_midia_cliente(
                client_dir=client_dir,
                fallback_dir=fallback_dir,
                output_assets_dir=out_assets,
                slug="serralheria-b",
            )

            self.assertEqual(res.hero_origem, "cliente")
            self.assertEqual(res.hero_rel_path, "assets/hero.webp")
            with Image.open(out_assets / "hero.webp") as saved:
                self.assertEqual(saved.format, "WEBP")
                self.assertEqual(saved.width, 1600)

    def test_logo_pequena_e_forcar_wordmark_ativam_wordmark(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            client_dir = base / "entrada" / "serralheria-c"
            out_assets = base / "dist" / "assets"

            _criar_imagem(client_dir / "logo_miniatura.png", (120, 60), (200, 80, 20))
            res_pequena = processar_midia_cliente(
                client_dir=client_dir,
                fallback_dir=base / "vazio",
                output_assets_dir=out_assets,
                slug="serralheria-c",
                logo_arquivo="logo_miniatura.png",
            )
            self.assertTrue(res_pequena.usar_wordmark)
            self.assertEqual(res_pequena.logo_origem, "wordmark")
            self.assertIsNone(res_pequena.hero_rel_path)
            self.assertEqual(res_pequena.hero_origem, "nenhuma")

            _criar_imagem(client_dir / "logo_grande.png", (400, 200), (200, 80, 20))
            res_forcada = processar_midia_cliente(
                client_dir=client_dir,
                fallback_dir=base / "vazio",
                output_assets_dir=out_assets,
                slug="serralheria-c",
                logo_arquivo="logo_grande.png",
                forcar_wordmark=True,
            )
            self.assertTrue(res_forcada.usar_wordmark)
            self.assertEqual(res_forcada.logo_origem, "wordmark")

    def test_logo_fundo_branco_usa_floodfill_e_preserva_branco_interno(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            client_dir = base / "entrada" / "serralheria-d"
            out_assets = base / "dist" / "assets"
            logo_path = client_dir / "logo_branca.png"
            logo_path.parent.mkdir(parents=True, exist_ok=True)

            # Fundo branco externo + escudo azul + miolo branco interno (simula texto branco)
            img = Image.new("RGB", (320, 160), (255, 255, 255))
            draw = ImageDraw.Draw(img)
            draw.rectangle([40, 20, 280, 140], fill=(15, 76, 129))
            draw.rectangle([120, 60, 200, 100], fill=(255, 255, 255))
            img.save(logo_path)

            res = processar_midia_cliente(
                client_dir=client_dir,
                fallback_dir=base / "vazio",
                output_assets_dir=out_assets,
                slug="serralheria-d",
                logo_arquivo="logo_branca.png",
            )

            self.assertFalse(res.usar_wordmark)
            self.assertEqual(res.logo_origem, "pillow_branco")
            self.assertEqual(res.logo_rel_path, "assets/logo.webp")
            self.assertIsNotNone(res.logo_caminho_absoluto)

            with Image.open(out_assets / "logo.webp") as processed:
                rgba = processed.convert("RGBA")
                # Centro deve preservar o branco interno (opaco) sem furar a logo
                centro = rgba.getpixel((rgba.width // 2, rgba.height // 2))
                self.assertGreaterEqual(centro[3], 240)
                self.assertGreaterEqual(centro[0], 240)

    def test_logo_rgba_transparente_mantida_no_estagio_1(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            client_dir = base / "entrada" / "serralheria-e"
            out_assets = base / "dist" / "assets"
            logo_path = client_dir / "logo_rgba.png"
            logo_path.parent.mkdir(parents=True, exist_ok=True)

            img = Image.new("RGBA", (300, 150), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            draw.rectangle([50, 30, 250, 120], fill=(194, 65, 12, 255))
            img.save(logo_path)

            res = processar_midia_cliente(
                client_dir=client_dir,
                fallback_dir=base / "vazio",
                output_assets_dir=out_assets,
                slug="serralheria-e",
                logo_arquivo="logo_rgba.png",
            )
            self.assertFalse(res.usar_wordmark)
            self.assertEqual(res.logo_origem, "rgba_original")

    def test_logo_fundo_complexo_chama_rembg_e_faz_fallback_em_erro(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            client_dir = base / "entrada" / "serralheria-f"
            out_assets = base / "dist" / "assets"
            logo_path = _criar_imagem(client_dir / "logo_complexa.jpg", (300, 150), (35, 80, 120))

            saida_fake = Image.new("RGBA", (300, 150), (0, 0, 0, 0))
            ImageDraw.Draw(saida_fake).rectangle([40, 25, 260, 125], fill=(245, 158, 11, 255))

            with patch("core.image_processor._remover_fundo_com_rembg", return_value=saida_fake) as mock_rembg:
                res_ok = processar_midia_cliente(
                    client_dir=client_dir,
                    fallback_dir=base / "vazio",
                    output_assets_dir=out_assets,
                    slug="serralheria-f",
                    logo_arquivo=logo_path.name,
                )
                mock_rembg.assert_called_once()
                self.assertFalse(res_ok.usar_wordmark)
                self.assertEqual(res_ok.logo_origem, "rembg")

            with patch("core.image_processor._remover_fundo_com_rembg", side_effect=RuntimeError("falha onnx")):
                res_erro = processar_midia_cliente(
                    client_dir=client_dir,
                    fallback_dir=base / "vazio",
                    output_assets_dir=out_assets,
                    slug="serralheria-f",
                    logo_arquivo=logo_path.name,
                )
                self.assertTrue(res_erro.usar_wordmark)
                self.assertEqual(res_erro.logo_origem, "wordmark")


if __name__ == "__main__":
    unittest.main()

"""Testes automatizados do pacote de estresse com 3 perfis reais (Microfase 12)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.teste_estresse import executar_teste_estresse

BASE_DIR = Path(__file__).resolve().parent.parent


class TestEstresseMicrofase12(unittest.TestCase):
    def test_arquivos_m12_respeitam_500_linhas(self) -> None:
        for rel in ("scripts/teste_estresse.py", "tests/test_estresse_m12.py"):
            caminho = BASE_DIR / rel
            self.assertTrue(caminho.is_file(), f"Arquivo ausente: {rel}")
            linhas = len(caminho.read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} excedeu 500 linhas ({linhas}).")

    def test_tres_perfis_de_estresse_passam_no_checklist(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            auditorias = executar_teste_estresse(
                entrada_root=root / "entrada",
                dist_root=root / "dist",
                cache_dir=root / "cache",
                usar_rembg=False,
            )

            self.assertEqual(len(auditorias), 3)
            por_slug = {a.perfil: a for a in auditorias}

            for slug, aud in por_slug.items():
                self.assertEqual(aud.warnings, [], f"{slug} teve avisos: {aud.warnings}")
                self.assertTrue(aud.arquivos_locais_ok)
                self.assertEqual(aud.build.ctas_count, 4)
                self.assertGreaterEqual(aud.build.theme.contraste_botao, 4.5)
                self.assertLess(aud.build.css_bytes, 30_720)

            # 1) Cenário Pobre: Wordmark ativa, miniatura < 320px rejeitada, reviews e galeria ocultos
            pobre = por_slug["estresse-pobre"].build
            pobre_html = pobre.index_path.read_text(encoding="utf-8")
            self.assertTrue(pobre.assets.usar_wordmark)
            self.assertIn(pobre.assets.hero_origem, ("nenhuma", "fallback_nicho"))
            self.assertEqual(pobre.assets.galeria_rel_paths, [])
            self.assertEqual(list((pobre.dist_dir / "assets").glob("obra_*.webp")), [])
            self.assertNotIn('id="galeria"', pobre_html)
            self.assertNotIn('id="avaliacoes"', pobre_html)
            self.assertTrue(pobre.hero_template.startswith("v3/heroes/"))

            # 2) Cenário Completo: logo processada, cor extraída da logo, 6 fotos válidas na galeria e 4 reviews
            completo = por_slug["estresse-completo"].build
            comp_html = completo.index_path.read_text(encoding="utf-8")
            self.assertFalse(completo.assets.usar_wordmark)
            self.assertEqual(completo.theme.origem, "logo")
            self.assertEqual(completo.assets.hero_origem, "cliente")
            self.assertEqual(
                completo.assets.galeria_rel_paths,
                [f"assets/obra_{i:02d}.webp" for i in range(1, 7)],
            )
            for rel in completo.assets.galeria_rel_paths:
                arq = completo.dist_dir / rel
                self.assertTrue(arq.is_file(), f"Arquivo ausente: {arq}")
                self.assertGreater(arq.stat().st_size, 0, f"Arquivo vazio: {arq}")
                self.assertIn(rel, comp_html)
            self.assertIn('id="galeria"', comp_html)
            self.assertIn("Marcos Vinícius", comp_html)
            self.assertTrue(completo.services_template.startswith("v3/servicos/"))

            # 3) Cenário Paleta Alternativa: forcar_wordmark=True, paleta grafite_amarelo e contraste WCAG AA
            dark = por_slug["estresse-dark"].build
            self.assertTrue(dark.assets.usar_wordmark)
            self.assertEqual(dark.theme.origem, "paleta_nicho")
            self.assertTrue(dark.theme.paleta_base.startswith("grafite_amarelo"))
            self.assertGreaterEqual(dark.theme.contraste_botao, 4.5)
            self.assertTrue(dark.hero_template.startswith("v3/heroes/"))


if __name__ == "__main__":
    unittest.main()

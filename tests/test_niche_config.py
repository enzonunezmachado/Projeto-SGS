"""Testes de validação do pacote do nicho piloto serralheria (Microfase 3)."""

import json
import unittest
from pathlib import Path

from core.schemas import NicheConfig

BASE_DIR = Path(__file__).resolve().parent.parent
NICHE_DIR = BASE_DIR / "nichos" / "serralheria"


def _luminancia_relativa(hex_color: str) -> float:
    limpo = hex_color.lstrip("#")
    canais = [int(limpo[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    linear = [
        c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        for c in canais
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _razao_contraste(cor_a: str, cor_b: str) -> float:
    l1 = _luminancia_relativa(cor_a)
    l2 = _luminancia_relativa(cor_b)
    maior, menor = max(l1, l2), min(l1, l2)
    return (maior + 0.05) / (menor + 0.05)


class TestNicheSerralheria(unittest.TestCase):
    def test_config_json_valido_no_schema(self) -> None:
        config_path = NICHE_DIR / "config.json"
        self.assertTrue(config_path.exists(), "nichos/serralheria/config.json não encontrado.")

        raw = json.loads(config_path.read_text(encoding="utf-8"))
        cfg = NicheConfig.model_validate(raw)

        self.assertEqual(cfg.nicho, "serralheria")
        self.assertTrue(
            {"aco_laranja", "grafite_amarelo", "naval_cobre", "aco_grafite"}.issubset(
                set(cfg.paletas.keys())
            )
        )
        for opcao in cfg.qualificador_padrao.etapa1_opcoes:
            self.assertLessEqual(len(opcao), 28)
        for opcao in cfg.qualificador_padrao.etapa2_opcoes:
            self.assertLessEqual(len(opcao), 28)
        self.assertIn("Não sei", cfg.qualificador_padrao.etapa1_opcao_indeciso)
        self.assertIn("Não sei", cfg.qualificador_padrao.etapa2_opcao_indeciso)

    def test_paletas_atendem_contraste_wcag_aa(self) -> None:
        raw = json.loads((NICHE_DIR / "config.json").read_text(encoding="utf-8"))
        cfg = NicheConfig.model_validate(raw)

        for chave, paleta in cfg.paletas.items():
            contraste_botao = _razao_contraste(paleta.brand, paleta.brand_ink)
            contraste_texto = _razao_contraste(paleta.ink, paleta.surface)
            contraste_muted = _razao_contraste(paleta.muted, paleta.surface)

            self.assertGreaterEqual(
                contraste_botao,
                4.5,
                f"Paleta '{chave}' falhou no contraste do botão ({contraste_botao:.2f}:1).",
            )
            self.assertGreaterEqual(
                contraste_texto,
                4.5,
                f"Paleta '{chave}' falhou no contraste ink/surface ({contraste_texto:.2f}:1).",
            )
            self.assertGreaterEqual(
                contraste_muted,
                4.5,
                f"Paleta '{chave}' falhou no contraste muted/surface ({contraste_muted:.2f}:1).",
            )

    def test_prompt_regras_e_readme_fallback_existem(self) -> None:
        prompt_path = NICHE_DIR / "prompt_regras.txt"
        readme_path = NICHE_DIR / "assets_fallback" / "README.md"

        self.assertTrue(prompt_path.exists(), "prompt_regras.txt não encontrado.")
        self.assertTrue(readme_path.exists(), "assets_fallback/README.md não encontrado.")

        conteudo = prompt_path.read_text(encoding="utf-8").lower()
        self.assertGreater(len(conteudo), 500)
        self.assertIn("organiza e filtra", conteudo)
        self.assertIn("etapa1_opcao_indeciso", conteudo)
        self.assertIn("etapa2_opcao_indeciso", conteudo)


if __name__ == "__main__":
    unittest.main()

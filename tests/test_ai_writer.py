"""Testes unitários do redator IA resiliente (Microfase 10 — sem gasto de cota)."""

from __future__ import annotations

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from core.ai_writer import (
    DEFAULT_PRIMARY_MODEL,
    AIWriterError,
    gerar_copy_site,
    resolver_cadeia_modelos,
)
from core.schemas import ClientFacts, NicheConfig, SiteCopyAI
from scripts.demo_data import criar_copy_demo

BASE_DIR = Path(__file__).resolve().parent.parent


class _FakeModels:
    def __init__(self, script_fn):
        self._script_fn = script_fn
        self.chamadas: list[dict] = []

    def generate_content(self, *, model: str, contents: str, config: object):
        self.chamadas.append({"model": model, "contents": contents, "config": config})
        return self._script_fn(len(self.chamadas), model, contents)


class _FakeClient:
    def __init__(self, script_fn):
        self.models = _FakeModels(script_fn)


class TestAIWriter(unittest.TestCase):
    def setUp(self) -> None:
        self.facts = ClientFacts.model_validate(
            json.loads((BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8"))
        )
        self.niche = NicheConfig.model_validate(
            json.loads((BASE_DIR / "nichos" / "serralheria" / "config.json").read_text(encoding="utf-8"))
        )
        self.valid_dict = criar_copy_demo().model_dump(mode="json")

    def test_regra_500_linhas_e_sdk_oficial(self) -> None:
        for rel in ("core/ai_writer.py", "core/copy_sanitizer.py"):
            caminho = BASE_DIR / rel
            conteudo = caminho.read_text(encoding="utf-8")
            linhas = len(conteudo.splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} excedeu 500 linhas ({linhas}).")
        ai_writer_code = (BASE_DIR / "core" / "ai_writer.py").read_text(encoding="utf-8")
        self.assertIn("from google import genai", ai_writer_code)
        self.assertNotIn("google.generativeai", ai_writer_code)
        self.assertEqual(DEFAULT_PRIMARY_MODEL, "gemini-3.5-flash-lite")

    def test_cadeia_de_modelos_env(self) -> None:
        with patch.dict(
            os.environ,
            {
                "GEMINI_MODEL": "gemini-3.5-flash-lite",
                "GEMINI_FALLBACK_MODELS": "gemini-3.1-flash-lite, gemini-4-hydrogen, gemini-3.5-flash-lite",
            },
            clear=False,
        ):
            cadeia = resolver_cadeia_modelos()
        self.assertEqual(
            cadeia,
            ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-4-hydrogen"],
        )

    def test_cache_hit_e_force_refresh(self) -> None:
        fake = _FakeClient(
            lambda idx, model, contents: SimpleNamespace(
                text=json.dumps(self.valid_dict, ensure_ascii=False)
            )
        )
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp) / "cache"
            # 1a execução: chama API e grava cache
            res1 = gerar_copy_site(
                self.facts,
                self.niche,
                cache_dir=cache_dir,
                client=fake,
            )
            self.assertFalse(res1.cache_hit)
            self.assertEqual(res1.tentativas, 1)
            self.assertTrue(res1.cache_path.is_file())
            self.assertEqual(len(fake.models.chamadas), 1)

            # 2a execução: CACHE HIT (0 chamadas e funciona mesmo sem GEMINI_API_KEY)
            with patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
                res2 = gerar_copy_site(
                    self.facts,
                    self.niche,
                    cache_dir=cache_dir,
                    client=None,
                )
            self.assertTrue(res2.cache_hit)
            self.assertEqual(res2.tentativas, 0)
            self.assertIsNone(res2.modelo_usado)
            self.assertEqual(len(fake.models.chamadas), 1)

            # 3a execução com force_refresh=True: chama API novamente
            res3 = gerar_copy_site(
                self.facts,
                self.niche,
                cache_dir=cache_dir,
                force_refresh=True,
                client=fake,
            )
            self.assertFalse(res3.cache_hit)
            self.assertEqual(len(fake.models.chamadas), 2)

    def test_backoff_429_503_e_fallback_automatico_de_modelo(self) -> None:
        sleeps: list[float] = []

        def roteiro(idx: int, model: str, contents: str):
            if model == "gemini-3.5-flash-lite":
                if idx == 1:
                    raise RuntimeError("429 RESOURCE_EXHAUSTED: cota temporariamente excedida")
                raise RuntimeError("503 UNAVAILABLE: modelo sobrecarregado")
            if model == "gemini-3.1-flash-lite":
                return SimpleNamespace(text=json.dumps(self.valid_dict, ensure_ascii=False))
            raise AssertionError(f"Modelo inesperado: {model}")

        fake = _FakeClient(roteiro)
        with tempfile.TemporaryDirectory() as tmp:
            res = gerar_copy_site(
                self.facts,
                self.niche,
                cache_dir=Path(tmp) / "cache",
                modelo_principal="gemini-3.5-flash-lite",
                modelos_reserva=["gemini-3.1-flash-lite", "gemini-4-hydrogen"],
                max_tentativas_por_modelo=2,
                backoff_base_segundos=1.0,
                sleep_fn=sleeps.append,
                client=fake,
            )

        self.assertFalse(res.cache_hit)
        self.assertEqual(res.modelo_usado, "gemini-3.1-flash-lite")
        self.assertEqual(res.tentativas, 3)
        self.assertEqual(sleeps, [1.0])
        self.assertEqual(
            [c["model"] for c in fake.models.chamadas],
            ["gemini-3.5-flash-lite", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"],
        )

    def test_404_not_found_pula_imediatamente_para_reserva(self) -> None:
        sleeps: list[float] = []

        def roteiro(idx: int, model: str, contents: str):
            if model == "modelo-inexistente":
                raise RuntimeError("404 NOT_FOUND: model not found")
            return SimpleNamespace(text=json.dumps(self.valid_dict, ensure_ascii=False))

        fake = _FakeClient(roteiro)
        with tempfile.TemporaryDirectory() as tmp:
            res = gerar_copy_site(
                self.facts,
                self.niche,
                cache_dir=Path(tmp) / "cache",
                modelo_principal="modelo-inexistente",
                modelos_reserva=["gemini-3.5-flash-lite"],
                sleep_fn=sleeps.append,
                client=fake,
            )

        self.assertEqual(res.modelo_usado, "gemini-3.5-flash-lite")
        self.assertEqual(sleeps, [])
        self.assertEqual(len(fake.models.chamadas), 2)

    def test_retry_corretivo_resolve_violacao_de_limite(self) -> None:
        invalido = copy.deepcopy(self.valid_dict)
        invalido["hero"]["headline"] = "Portões Automáticos e Coberturas Residenciais e Industriais com Garantia Total"

        def roteiro(idx: int, model: str, contents: str):
            if idx == 1:
                return SimpleNamespace(text=json.dumps(invalido, ensure_ascii=False))
            self.assertIn("CORREÇÃO OBRIGATÓRIA", contents)
            return SimpleNamespace(text=json.dumps(self.valid_dict, ensure_ascii=False))

        fake = _FakeClient(roteiro)
        with tempfile.TemporaryDirectory() as tmp:
            res = gerar_copy_site(
                self.facts,
                self.niche,
                cache_dir=Path(tmp) / "cache",
                client=fake,
            )

        self.assertFalse(res.ajustado_por_truncamento)
        self.assertEqual(res.tentativas, 2)
        self.assertLessEqual(len(res.copy.hero.headline), 48)

    def test_truncamento_limpo_por_palavra_e_paleta_fallback(self) -> None:
        invalido = copy.deepcopy(self.valid_dict)
        invalido["hero"]["headline"] = "Portões Basculantes Automáticos Reforçados Sob Encomenda Rápida"
        invalido["layout"]["paleta_preferida"] = "paleta_fantasia_inexistente"

        fake = _FakeClient(
            lambda idx, model, contents: SimpleNamespace(text=json.dumps(invalido, ensure_ascii=False))
        )
        with tempfile.TemporaryDirectory() as tmp:
            res = gerar_copy_site(
                self.facts,
                self.niche,
                cache_dir=Path(tmp) / "cache",
                client=fake,
            )

        self.assertTrue(res.ajustado_por_truncamento)
        self.assertEqual(res.tentativas, 2)
        self.assertIsInstance(res.copy, SiteCopyAI)
        self.assertLessEqual(len(res.copy.hero.headline), 48)
        self.assertGreaterEqual(len(res.copy.hero.headline), 20)
        # Não cortou palavra no meio ("Encomenda" / "Rápida" ficam fora, terminando em palavra inteira)
        self.assertFalse(res.copy.hero.headline.endswith("Encomend"))
        self.assertIn(res.copy.layout.paleta_preferida, self.niche.paletas)

    def test_erro_auth_e_sem_ia_orientam_plano_b(self) -> None:
        fake_auth = _FakeClient(
            lambda idx, model, contents: (_ for _ in ()).throw(RuntimeError("401 API_KEY_INVALID"))
        )
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp) / "cache"
            with self.assertRaises(AIWriterError) as ctx_auth:
                gerar_copy_site(
                    self.facts,
                    self.niche,
                    cache_dir=cache_dir,
                    modelo_principal="gemini-3.5-flash-lite",
                    modelos_reserva=["gemini-3.1-flash-lite"],
                    client=fake_auth,
                )
            self.assertIn("PROMPT_PLANO_B_MANUAL.md", str(ctx_auth.exception))
            self.assertEqual(len(fake_auth.models.chamadas), 1)

            with self.assertRaises(AIWriterError) as ctx_sem_ia:
                gerar_copy_site(
                    self.facts,
                    self.niche,
                    cache_dir=cache_dir,
                    sem_ia=True,
                )
            self.assertIn("PROMPT_PLANO_B_MANUAL.md", str(ctx_sem_ia.exception))


if __name__ == "__main__":
    unittest.main()

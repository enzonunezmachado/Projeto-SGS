"""Testes automatizados da V2 — MT 1.3: Motor de Presets curados e proteção de contraste da logo."""

from __future__ import annotations

import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

import gerar
from core.builder import construir_site
from core.color_engine import resolver_tema_cores
from core.presets import (
    PRESETS_CURADOS,
    SECOES_OBRIGATORIAS,
    VisualPreset,
    proteger_contraste_logo,
    resolver_preset,
)
from core.schemas import ClientFacts, NicheConfig
from scripts.demo_data import criar_copy_demo

BASE_DIR = Path(__file__).resolve().parent.parent


def _carregar_niche() -> NicheConfig:
    raw = json.loads((BASE_DIR / "nichos" / "serralheria" / "config.json").read_text(encoding="utf-8"))
    return NicheConfig.model_validate(raw)


def _carregar_facts_base() -> dict:
    return json.loads((BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8"))


def _criar_logo_roxa_transparente(destino: Path) -> None:
    img = Image.new("RGBA", (280, 110), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 20, 260, 90], fill=(50, 51, 89, 255))
    img.save(destino, format="PNG")


def _criar_foto_galeria(destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (800, 600), (30, 41, 59))
    draw = ImageDraw.Draw(img)
    draw.rectangle([50, 50, 750, 550], outline=(211, 155, 75), width=8)
    img.save(destino, format="JPEG", quality=88)


class TestV2Presets(unittest.TestCase):
    def test_presets_curados_sao_distintos_e_sem_duplicatas(self) -> None:
        for chave in ("industrial_forte", "editorial_claro", "tecnico_direto"):
            self.assertIn(chave, PRESETS_CURADOS)

        combinacoes = set()
        for nome, preset in PRESETS_CURADOS.items():
            self.assertEqual(preset.nome, nome)
            self.assertEqual(len(preset.section_order), len(SECOES_OBRIGATORIAS))
            self.assertEqual(len(set(preset.section_order)), len(SECOES_OBRIGATORIAS))
            self.assertEqual(set(preset.section_order), set(SECOES_OBRIGATORIAS))
            self.assertEqual(preset.section_order[0], "hero")
            self.assertEqual(preset.section_order[-1], "location_footer")
            combinacoes.add((preset.header_style, preset.hero_variant, preset.section_order))

        # Os 3 presets principais devem variar de fato entre si
        self.assertGreaterEqual(len(combinacoes), 3)

        # Invariante contra duplicata ou omissão de seção
        with self.assertRaises(ValueError):
            VisualPreset(
                nome="invalido",
                titulo="Inválido",
                descricao="Duplicado",
                header_style="claro",
                hero_variant="hero_split",
                services_variant="services_grid",
                section_order=("hero", "hero", "services", "process", "gallery", "qualifier", "reviews", "faq", "location_footer"),
            )

    def test_resolver_preset_e_fallback_deterministico(self) -> None:
        niche = _carregar_niche()
        raw = _carregar_facts_base()

        # Sem preset no cliente -> cai no padrão do nicho
        facts_sem = ClientFacts.model_validate(raw)
        self.assertIsNone(facts_sem.preset)
        self.assertEqual(resolver_preset(facts_sem, niche).nome, niche.preset_padrao)

        # Preset inválido no cliente -> fallback seguro sem quebrar
        facts_invalido = ClientFacts.model_validate(dict(raw, preset="preset_que_nao_existe"))
        self.assertEqual(resolver_preset(facts_invalido, niche).nome, niche.preset_padrao)

        # Preset explícito no cliente e override por CLI
        facts_valido = ClientFacts.model_validate(dict(raw, preset="  INDUSTRIAL_FORTE "))
        self.assertEqual(facts_valido.preset, "industrial_forte")
        self.assertEqual(resolver_preset(facts_valido, niche).nome, "industrial_forte")
        self.assertEqual(
            resolver_preset(facts_valido, niche, preset_override="tecnico_direto").nome,
            "tecnico_direto",
        )

    def test_protecao_contraste_logo_ativa_apenas_em_baixo_contraste(self) -> None:
        niche = _carregar_niche()
        tema_roxo = resolver_tema_cores(
            niche,
            cor_primaria_manual="#323359",
            cor_secundaria_manual="#D39B4B",
        )

        # Baixo contraste: logo escura (#323359) sobre header escuro (--brand-deep) -> ATIVA badge claro
        prot_escuro = proteger_contraste_logo("escuro", tema_roxo, logo_cor="#323359", logo_clara=False)
        self.assertTrue(prot_escuro.precisa_protecao)
        self.assertIn("bg-[var(--surface-alt)]", prot_escuro.container_class)
        self.assertLess(prot_escuro.contraste or 0.0, 4.5)

        # Baixo contraste: logo branca sobre header claro -> ATIVA badge escuro
        prot_branco_claro = proteger_contraste_logo("claro", tema_roxo, logo_cor="#FFFFFF", logo_clara=True)
        self.assertTrue(prot_branco_claro.precisa_protecao)
        self.assertIn("bg-[var(--brand-deep)]", prot_branco_claro.container_class)

        # Alto contraste: logo escura (#323359) sobre header claro (#FFFFFF) -> NÃO ativa
        prot_claro = proteger_contraste_logo("claro", tema_roxo, logo_cor="#323359", logo_clara=False)
        self.assertFalse(prot_claro.precisa_protecao)
        self.assertEqual(prot_claro.container_class, "")
        self.assertGreaterEqual(prot_claro.contraste or 0.0, 4.5)

        # Alto contraste: logo branca sobre header escuro -> NÃO ativa
        prot_branco_escuro = proteger_contraste_logo("escuro", tema_roxo, logo_cor="#FFFFFF", logo_clara=True)
        self.assertFalse(prot_branco_escuro.precisa_protecao)
        self.assertEqual(prot_branco_escuro.container_class, "")

        # Wordmark nunca recebe container protetor
        prot_wordmark = proteger_contraste_logo("escuro", tema_roxo, logo_cor="#323359", usar_wordmark=True)
        self.assertFalse(prot_wordmark.precisa_protecao)

    def test_build_sem_ia_muda_header_ordem_secoes_e_protege_logo_dentro_do_teto_css(self) -> None:
        raw = _carregar_facts_base()
        copy_demo = criar_copy_demo()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entrada_dir = root / "entrada"
            cliente_dir = entrada_dir / "exemplo-serralheria"
            cliente_dir.mkdir(parents=True)
            _criar_logo_roxa_transparente(cliente_dir / "logo.png")
            _criar_foto_galeria(cliente_dir / "fotos" / "obra_01.jpg")

            dados = dict(raw)
            dados["logo_arquivo"] = "logo.png"
            dados["fotos_arquivos"] = ["fotos/obra_01.jpg"]
            dados["cor_primaria"] = "#323359"
            dados["cor_secundaria"] = "#D39B4B"
            (cliente_dir / "dados.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")

            res_ind = construir_site(
                "exemplo-serralheria",
                usar_rembg=False,
                preset_override="industrial_forte",
                copy_override=copy_demo,
                base_dir=BASE_DIR,
                entrada_dir=entrada_dir,
                nichos_dir=BASE_DIR / "nichos",
                cache_dir=root / "cache",
                dist_root=root / "dist_ind",
                blocos_dir=BASE_DIR / "blocos",
            )
            html_ind = res_ind.index_path.read_text(encoding="utf-8")

            res_tec = construir_site(
                "exemplo-serralheria",
                usar_rembg=False,
                preset_override="tecnico_direto",
                copy_override=copy_demo,
                base_dir=BASE_DIR,
                entrada_dir=entrada_dir,
                nichos_dir=BASE_DIR / "nichos",
                cache_dir=root / "cache",
                dist_root=root / "dist_tec",
                blocos_dir=BASE_DIR / "blocos",
            )
            html_tec = res_tec.index_path.read_text(encoding="utf-8")

            # Header e proteção de logo mudam conforme o preset
            self.assertIn('data-header-style="escuro"', html_ind)
            self.assertIn('data-logo-protected="true"', html_ind)
            self.assertIn('data-header-style="compacto"', html_tec)
            self.assertNotIn('data-logo-protected="true"', html_tec)

            # Ordem real das seções muda entre presets
            self.assertLess(html_ind.index('id="obras"'), html_ind.index('id="orcamento"'))
            self.assertLess(html_tec.index('id="orcamento"'), html_tec.index('id="obras"'))
            self.assertIn("card-preset-left", html_tec)

            # Teto de CSS (< 30 KB) e regra estrita de CTAs mantidos
            self.assertLessEqual(res_ind.css_bytes, 30_720)
            self.assertLessEqual(res_tec.css_bytes, 30_720)
            for html in (html_ind, html_tec):
                self.assertEqual(
                    re.findall(r'data-cta="[^"]+"', html),
                    ['data-cta="hero"', 'data-cta="qualifier"', 'data-cta="footer"', 'data-cta="floating"'],
                )

    def test_sincronizar_inputs_trunca_galeria_em_12_fotos(self) -> None:
        raw = _carregar_facts_base()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            origem = root / "inputs" / "serralheria-gl"
            origem.mkdir(parents=True)
            dados = dict(raw, slug="serralheria-gl")
            (origem / "dados.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")

            for idx in range(1, 15):
                _criar_foto_galeria(origem / f"galeria_{idx:02d}.jpg")

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                gerar._sincronizar_inputs_planos("serralheria-gl", base_dir=root)

            saida = buf.getvalue()
            self.assertIn("[AVISO] 14 fotos encontradas", saida)
            self.assertIn("usando as 12 primeiras", saida)

            dados_sync = json.loads((root / "entrada" / "serralheria-gl" / "dados.json").read_text(encoding="utf-8"))
            facts = ClientFacts.model_validate(dados_sync)
            self.assertEqual(len(facts.fotos_arquivos), gerar.MAX_FOTOS_GALERIA)
            self.assertEqual(facts.fotos_arquivos[0], "fotos/galeria_01.jpg")
            self.assertEqual(facts.fotos_arquivos[-1], "fotos/galeria_12.jpg")
            copiadas = sorted((root / "entrada" / "serralheria-gl" / "fotos").iterdir())
            self.assertEqual(len(copiadas), 12)

    def test_arquivos_mt13_abaixo_de_500_linhas(self) -> None:
        for rel in (
            "core/presets.py",
            "core/schemas.py",
            "core/image_processor.py",
            "core/builder.py",
            "gerar.py",
            "blocos/tokens.css",
            "blocos/header.html",
            "blocos/site_completo.html",
            "blocos/services_grid.html",
            "blocos/services_cards_photo.html",
            "tests/test_v2_presets.py",
        ):
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


if __name__ == "__main__":
    unittest.main()

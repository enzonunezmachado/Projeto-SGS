"""Testes automatizados das melhorias de produção do Projeto-SGS.

Cobre as 9 melhorias validadas em produção:
1. CNPJ no schema, painel e rodapés v3
2. Qualificador #orcamento (medição no local + chips de cidades reais + input de bairro)
3. Reforço de anos_experiencia no Hero e na Barra de Confiança (desde YYYY)
4. Monograma SVG geométrico de fallback no lugar de ícone genérico de ferramenta
5. map_query_override e CEP no endereço e no Google Maps
6. Sincronização de cache/<slug>_copy.json ao editar nome_empresa/cidade/bairro
7. Tolerância a >12 fotos em fotos_arquivos sem ocultar o cliente da lista
8. & 9. Deploy Cloudflare Pages robusto no Windows/Wrangler 4.175+ (sem travar)
"""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from core.melhorias_v3 import (
    calcular_ano_fundacao,
    enriquecer_hero_com_experiencia,
    extrair_urls_deploy_cloudflare,
    gerar_sigla_monograma,
    montar_endereco_exibicao,
    montar_query_mapa,
    normalizar_cep,
    normalizar_cnpj,
    resolver_cidades_qualificador,
    sincronizar_cache_copy_ao_editar,
)

BASE_DIR = Path(__file__).resolve().parent.parent

try:
    import fastapi  # noqa: F401
    import jinja2  # noqa: F401
    import pydantic  # noqa: F401

    TEM_STACK_WEB = True
except ImportError:
    TEM_STACK_WEB = False


class TestMelhoriasProducaoPuras(unittest.TestCase):
    """Testes puros (stdlib) que executam em qualquer ambiente sem dependências externas."""

    def test_normalizar_cnpj_e_cep(self) -> None:
        self.assertEqual(normalizar_cnpj("01198961000115"), "01.198.961/0001-15")
        self.assertEqual(normalizar_cnpj("01.198.961/0001-15"), "01.198.961/0001-15")
        self.assertIsNone(normalizar_cnpj("   "))
        self.assertEqual(normalizar_cep("06803000"), "06803-000")
        self.assertEqual(normalizar_cep("06803-000"), "06803-000")
        self.assertIsNone(normalizar_cep(""))

    def test_gerar_sigla_monograma_empresas_reais(self) -> None:
        self.assertEqual(gerar_sigla_monograma("Serralheria ALÊ"), "ALÊ")
        self.assertEqual(gerar_sigla_monograma("FL serralheria serviços em geral"), "FL")
        self.assertEqual(gerar_sigla_monograma("Serralheria Fogo e Forja"), "FF")
        self.assertEqual(gerar_sigla_monograma("Serralheria Aço Forte"), "AF")
        self.assertEqual(gerar_sigla_monograma("Serralheria Santo Expedito"), "SE")
        self.assertEqual(gerar_sigla_monograma("JP Triângulo Serralheria"), "JP")

    def test_mapa_override_e_cep(self) -> None:
        facts_cep = SimpleNamespace(
            nome_empresa="Serralheria ALÊ",
            endereco_completo="Av. Elias Yazbek, 1500 - Centro, Embu das Artes - SP",
            cep="06803000",
            map_query_override=None,
        )
        end_exib = montar_endereco_exibicao(facts_cep)
        self.assertIn("CEP 06803-000", end_exib)
        self.assertIn("CEP 06803-000", montar_query_mapa(facts_cep))

        # Sem duplicar CEP caso já esteja no endereço
        facts_dup = SimpleNamespace(
            nome_empresa="Serralheria ALÊ",
            endereco_completo="Av. Elias Yazbek, 1500 - CEP 06803-000, Embu das Artes - SP",
            cep="06803-000",
            map_query_override=None,
        )
        self.assertEqual(montar_endereco_exibicao(facts_dup).count("06803-000"), 1)

        # Override tem precedência absoluta
        facts_ov = SimpleNamespace(
            nome_empresa="Serralheria Nova",
            endereco_completo="Rua A, 10",
            cep="06803-000",
            map_query_override="Serralheria Antiga Embu das Artes",
        )
        self.assertEqual(montar_query_mapa(facts_ov), "Serralheria Antiga Embu das Artes")

    def test_resolver_cidades_qualificador(self) -> None:
        facts_embu = SimpleNamespace(cidade="Embu das Artes", cidades_atendidas=[])
        cidades = resolver_cidades_qualificador(facts_embu)
        self.assertEqual(cidades[0], "Embu das Artes")
        self.assertIn("Taboão da Serra", cidades)
        self.assertIn("Itapecerica da Serra", cidades)
        self.assertIn("Cotia", cidades)

        facts_custom = SimpleNamespace(
            cidade="Sorocaba",
            cidades_atendidas=["Votorantim", "Araçoiaba"],
        )
        cidades_custom = resolver_cidades_qualificador(facts_custom)
        self.assertEqual(cidades_custom[:3], ["Sorocaba", "Votorantim", "Araçoiaba"])

    def test_enriquecer_hero_com_anos_experiencia(self) -> None:
        self.assertEqual(calcular_ano_fundacao(30, ano_atual=2026), 1996)
        facts = SimpleNamespace(cidade="Embu das Artes", uf="SP", anos_experiencia=30)
        copy = SimpleNamespace(
            hero=SimpleNamespace(
                eyebrow="Serralheria em Embu das Artes",
                headline="Portões e Estruturas Sob Medida",
                subheadline="Fabricação própria em aço galvanizado com acabamento reforçado.",
            )
        )
        enriquecido = enriquecer_hero_com_experiencia(copy, facts, ano_atual=2026)
        self.assertIn("Desde 1996", enriquecido.hero.eyebrow)
        self.assertIn("+30 anos", enriquecido.hero.eyebrow)
        self.assertIn("Embu das Artes - SP", enriquecido.hero.eyebrow)
        self.assertTrue(enriquecido.hero.subheadline.startswith("Há mais de 30 anos entregando "))

    def test_sincronizar_cache_copy_ao_editar_nome_cidade_bairro(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache_file = root / "cache" / "cliente-ale_copy.json"
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(
                json.dumps(
                    {
                        "seo": {
                            "title": "Serralheria Antiga | Portões em Taboão da Serra",
                            "description": "Serralheria Antiga no Jardim Maria Rosa em Taboão da Serra com fabricação própria de portões e estruturas.",
                        },
                        "hero": {
                            "eyebrow": "Serralheria Antiga em Taboão da Serra",
                        },
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            anterior = SimpleNamespace(
                nome_empresa="Serralheria Antiga",
                cidade="Taboão da Serra",
                bairro="Jardim Maria Rosa",
                uf="SP",
            )
            novo = SimpleNamespace(
                nome_empresa="Serralheria ALÊ",
                cidade="Embu das Artes",
                bairro="Jd. Santo Eduardo",
                uf="SP",
            )
            alterou = sincronizar_cache_copy_ao_editar("cliente-ale", anterior, novo, base_dir=root)
            self.assertTrue(alterou)
            salvo = json.loads(cache_file.read_text(encoding="utf-8"))
            self.assertIn("Serralheria ALÊ", salvo["seo"]["title"])
            self.assertIn("Embu das Artes", salvo["seo"]["title"])
            self.assertNotIn("Serralheria Antiga", salvo["seo"]["title"])
            self.assertIn("Jd. Santo Eduardo", salvo["seo"]["description"])
            self.assertIn("Embu das Artes", salvo["hero"]["eyebrow"])
            self.assertLessEqual(len(salvo["seo"]["title"]), 60)
            self.assertLessEqual(len(salvo["seo"]["description"]), 155)

    def test_extrair_urls_deploy_cloudflare(self) -> None:
        saida = "✨ Deployment complete! Take a peek over at https://a1b2c3d4.serralheria-ale.pages.dev\n"
        res = extrair_urls_deploy_cloudflare(saida, "serralheria-ale")
        self.assertEqual(res["dominio_principal"], "https://serralheria-ale.pages.dev")
        self.assertEqual(res["deploy_url"], "https://serralheria-ale.pages.dev")
        self.assertEqual(res["preview_url"], "https://a1b2c3d4.serralheria-ale.pages.dev")

        res_sub = extrair_urls_deploy_cloudflare(
            saida, "previas-sgs", modo_subpasta=True, slug="serralheria-ale"
        )
        self.assertEqual(res_sub["deploy_url"], "https://previas-sgs.pages.dev/serralheria-ale/")
        self.assertEqual(res_sub["preview_url"], "https://a1b2c3d4.serralheria-ale.pages.dev/serralheria-ale/")

    def test_contratos_templates_v3_higiene_e_limite_500_linhas(self) -> None:
        # Monograma SVG nos headers v3 (sem render_icon(niche.icone_wordmark))
        for rel in ("blocos/v3/headers/_brand_macro.html", "blocos/v3/header_v3.html"):
            txt = (BASE_DIR / rel).read_text(encoding="utf-8")
            self.assertIn("data-brand-monograma", txt)
            self.assertIn("var(--brand)", txt)
            self.assertIn("var(--brand-ink)", txt)
            self.assertNotIn("icone_wordmark", txt)

        # Qualificadores: medição + chips de cidades + input de bairro
        for rel in (
            "blocos/v3/qualificadores/qualificador_chips_toque.html",
            "blocos/v3/qualificadores/qualificador_etapas.html",
            "blocos/v3/qualifier_v3.html",
        ):
            txt = (BASE_DIR / rel).read_text(encoding="utf-8")
            self.assertIn("Não sei as medidas / Preciso de medição", txt)
            self.assertIn("Não sei as medidas (preciso de medição no local)", txt)
            self.assertIn("data-qual-bairro-input", txt)
            self.assertIn("Outra região", txt)

        # Rodapés: CNPJ + map_query_v3 + CEP
        for rel in (
            "blocos/v3/rodapes/rodape_compacto_direto.html",
            "blocos/v3/rodapes/rodape_mapa_dividido.html",
            "blocos/v3/footer_v3.html",
        ):
            txt = (BASE_DIR / rel).read_text(encoding="utf-8")
            self.assertIn("facts.cnpj", txt)
            self.assertIn("map_query_v3", txt)
            self.assertIn("endereco_exib", txt)

        # Higiene estrita em todos templates v3
        proibidos = (
            re.compile(r"#[0-9A-Fa-f]{6}\b"),
            re.compile(r"\bbg-white\b"),
            re.compile(r"\btext-white\b"),
            re.compile(r"\binnerHTML\b"),
        )
        for arq in sorted((BASE_DIR / "blocos" / "v3").rglob("*.html")):
            conteudo = arq.read_text(encoding="utf-8")
            for rx in proibidos:
                self.assertIsNone(rx.search(conteudo), f"Token proibido {rx.pattern} em {arq.name}")

        # Guardrail de <= 500 linhas nos arquivos tocados
        for rel in (
            "core/melhorias_v3.py",
            "core/schemas.py",
            "core/workspace.py",
            "core/builder_v3.py",
            "core/fontes_v3.py",
            "core/combinador_preview_dados.py",
            "painel_web/routes_clientes.py",
            "painel_web/routes_deploy.py",
            "painel_web/routes_estudio.py",
            "painel_web/templates/cliente.html",
            "painel_web/templates/novo.html",
            "painel_web/templates/index.html",
            "painel_web/static/preview.js",
            "painel_web/static/wizard_cliente.js",
            "painel_web/static/estudio.js",
            "tests/test_melhorias_producao.py",
        ):
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


@unittest.skipUnless(TEM_STACK_WEB, "FastAPI/Pydantic/Jinja2 não instalados neste container.")
class TestMelhoriasProducaoIntegracao(unittest.TestCase):
    """Testes integrados (Schema, Workspace, Motor v3, Painel e Deploy Cloudflare)."""

    def _dados_base(self, slug: str = "serralheria-ale") -> dict:
        raw = json.loads(
            (BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8")
        )
        raw.update(
            {
                "slug": slug,
                "nome_empresa": "Serralheria ALÊ",
                "cidade": "Embu das Artes",
                "uf": "SP",
                "bairro": "Jd. Santo Eduardo",
                "anos_experiencia": 30,
                "cnpj": "01198961000115",
                "cep": "06803000",
                "map_query_override": "Serralheria Antiga Embu",
                "logo_arquivo": None,
                "forcar_wordmark": True,
            }
        )
        return raw

    def test_fotos_acima_de_12_nao_oculta_cliente_e_exibe_aviso(self) -> None:
        from core.schemas import ClientFacts
        from core.workspace import listar_clientes, salvar_cliente

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dados = self._dados_base("cliente-15-fotos")
            dados["fotos_arquivos"] = [f"fotos/foto_{i:02d}.jpg" for i in range(1, 16)]
            facts = ClientFacts.model_validate(dados)
            self.assertEqual(len(facts.fotos_arquivos), 15)
            self.assertEqual(facts.cnpj, "01.198.961/0001-15")
            self.assertEqual(facts.cep, "06803-000")

            salvar_cliente("cliente-15-fotos", facts, base_dir=root)
            resumos = listar_clientes(base_dir=root)
            self.assertEqual(len(resumos), 1)
            self.assertEqual(resumos[0].slug, "cliente-15-fotos")
            self.assertIsNotNone(resumos[0].aviso_fotos_excedentes)

    def test_deploy_windows_cmd_force_create_e_commit_dirty(self) -> None:
        from fastapi.testclient import TestClient

        from core.workspace import carregar_cliente, salvar_cliente
        from painel_web import routes_deploy
        from painel_web.app import criar_app

        # No Windows, evita .ps1 e prefere npx.cmd
        def _fake_which(nome: str) -> str | None:
            return {
                "wrangler.cmd": None,
                "wrangler": None,
                "npx.cmd": r"C:\Program Files\nodejs\npx.cmd",
                "npx": r"C:\Program Files\nodejs\npx.ps1",
            }.get(nome)

        with patch("painel_web.routes_deploy.shutil.which", side_effect=_fake_which):
            prefixo = routes_deploy._localizar_prefixo_wrangler(is_windows=True)
        self.assertEqual(prefixo, [r"C:\Program Files\nodejs\npx.cmd", "--yes", "wrangler"])

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("serralheria-ale", self._dados_base("serralheria-ale"), base_dir=root)
            dist_dir = root / "dist" / "serralheria-ale"
            dist_dir.mkdir(parents=True, exist_ok=True)
            (dist_dir / "index.html").write_text("<html><body>OK</body></html>", encoding="utf-8")

            chamadas: list[tuple[list[str], dict]] = []

            def _fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
                chamadas.append((list(cmd), dict(kwargs)))
                if len(chamadas) == 1:
                    return subprocess.CompletedProcess(
                        cmd, 1, stdout="", stderr="Error: Project not found (8000007)"
                    )
                if "create" in cmd:
                    return subprocess.CompletedProcess(cmd, 0, stdout="Successfully created project", stderr="")
                return subprocess.CompletedProcess(
                    cmd,
                    0,
                    stdout="Deployment complete! https://abc12345.serralheria-ale.pages.dev\n",
                    stderr="",
                )

            client = TestClient(criar_app(base_dir=root))
            with (
                patch("painel_web.routes_deploy.shutil.which", return_value="/usr/bin/wrangler"),
                patch("painel_web.routes_deploy.subprocess.run", side_effect=_fake_run),
            ):
                resp = client.post(
                    "/api/clientes/serralheria-ale/deploy",
                    json={"project_name": "serralheria-ale"},
                )

            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertTrue(body["ok"])
            self.assertEqual(body["deploy_url"], "https://serralheria-ale.pages.dev")
            self.assertEqual(body["preview_url"], "https://abc12345.serralheria-ale.pages.dev")
            self.assertEqual(body["dominio_principal"], "https://serralheria-ale.pages.dev")

            self.assertEqual(len(chamadas), 3)
            self.assertIn("--commit-dirty=true", chamadas[0][0])
            self.assertIn("--force", chamadas[1][0])
            self.assertIn("create", chamadas[1][0])
            for _, kw in chamadas:
                self.assertFalse(kw["shell"])
                self.assertEqual(kw["stdin"], subprocess.DEVNULL)
                self.assertEqual(kw["env"]["CI"], "1")
                self.assertEqual(kw["env"]["WRANGLER_SEND_METRICS"], "false")
                self.assertLessEqual(kw["timeout"], 90)

            _, meta = carregar_cliente("serralheria-ale", base_dir=root)
            self.assertEqual(meta.deploy_url, "https://serralheria-ale.pages.dev")
            self.assertEqual(meta.cloudflare_project_name, "serralheria-ale")


if __name__ == "__main__":
    unittest.main()

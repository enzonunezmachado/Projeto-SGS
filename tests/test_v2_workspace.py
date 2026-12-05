"""Testes automatizados da V2 — MT 1.4: Workspace unificado e meta.json por cliente."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from core.schemas import ClientFacts, ClientMeta
from core.workspace import (
    MAX_FOTOS_GALERIA,
    WorkspaceError,
    carregar_cliente,
    descobrir_midia_cliente,
    listar_clientes,
    registrar_build,
    resolver_caminhos_cliente,
    salvar_cliente,
    sincronizar_para_entrada,
)

BASE_DIR = Path(__file__).resolve().parent.parent


def _dados_exemplo(slug: str = "alpha-serralheria", nome: str = "Alpha Serralheria") -> dict:
    raw = json.loads(
        (BASE_DIR / "entrada" / "exemplo-serralheria" / "dados.json").read_text(encoding="utf-8")
    )
    raw["slug"] = slug
    raw["nome_empresa"] = nome
    return raw


class TestV2Workspace(unittest.TestCase):
    def test_salvar_e_carregar_cliente_persiste_dados_e_meta_atomicos(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dados = _dados_exemplo("oficina-alpha", "Oficina Alpha")
            facts, meta = salvar_cliente("oficina-alpha", dados, base_dir=root)

            paths = resolver_caminhos_cliente("oficina-alpha", base_dir=root)
            self.assertTrue(paths.dados_path.is_file())
            self.assertTrue(paths.meta_path.is_file())
            self.assertEqual(facts.slug, "oficina-alpha")
            self.assertEqual(meta.status, "rascunho")
            self.assertEqual(meta.nicho, "serralheria")

            # Re-salvar atualizando deploy_url e preset preserva criado_em
            criado_orig = meta.criado_em
            meta_pub = meta.model_copy(
                update={"status": "publicado", "deploy_url": "https://alpha.pages.dev"}
            )
            salvar_cliente("oficina-alpha", dict(dados, preset="marca_forte"), meta_pub, base_dir=root)

            facts2, meta2 = carregar_cliente("oficina-alpha", base_dir=root)
            self.assertEqual(facts2.preset, "marca_forte")
            self.assertEqual(meta2.criado_em, criado_orig)
            self.assertEqual(meta2.status, "publicado")
            self.assertEqual(meta2.deploy_url, "https://alpha.pages.dev")
            self.assertEqual(meta2.preset, "marca_forte")

    def test_compatibilidade_retroativa_cliente_legado_sem_meta_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pasta = root / "inputs" / "serralheria-gl"
            pasta.mkdir(parents=True)
            dados = json.loads(
                (BASE_DIR / "inputs" / "serralheria-gl" / "dados.json").read_text(encoding="utf-8")
            )
            (pasta / "dados.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")

            facts, meta = carregar_cliente("serralheria-gl", base_dir=root)
            self.assertIsInstance(facts, ClientFacts)
            self.assertIsInstance(meta, ClientMeta)
            self.assertEqual(meta.slug, "serralheria-gl")
            self.assertEqual(meta.status, "rascunho")
            self.assertIsNone(meta.ultimo_build_em)

            # Se dist/<slug>/index.html já existir, hidrata como 'gerado'
            dist_index = root / "dist" / "serralheria-gl" / "index.html"
            dist_index.parent.mkdir(parents=True)
            dist_index.write_text("<html></html>", encoding="utf-8")
            _, meta_com_dist = carregar_cliente("serralheria-gl", base_dir=root)
            self.assertEqual(meta_com_dist.status, "gerado")

    def test_listar_clientes_multiplos_ordenados_e_ignora_pastas_invalidas(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("zeta-metal", _dados_exemplo("zeta-metal", "Zeta Metal"), base_dir=root)
            salvar_cliente("beta-acero", _dados_exemplo("beta-acero", "Beta Aço"), base_dir=root)
            # Pastas que devem ser ignoradas na listagem
            (root / "inputs" / ".oculto").mkdir(parents=True)
            (root / "inputs" / "pasta-vazia").mkdir(parents=True)

            # Adiciona logo e 2 fotos em beta-acero
            beta_dir = root / "inputs" / "beta-acero"
            (beta_dir / "logo.png").write_bytes(b"fake")
            (beta_dir / "hero.jpg").write_bytes(b"fake")
            (beta_dir / "galeria_01.jpg").write_bytes(b"fake")

            lista = listar_clientes(base_dir=root)
            self.assertEqual([c.slug for c in lista], ["beta-acero", "zeta-metal"])
            self.assertTrue(lista[0].tem_logo)
            self.assertEqual(lista[0].qtd_fotos, 2)
            self.assertFalse(lista[1].tem_logo)
            self.assertEqual(lista[1].qtd_fotos, 0)

    def test_registrar_build_atualiza_meta_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            salvar_cliente("cliente-build", _dados_exemplo("cliente-build", "Cliente Build"), base_dir=root)
            meta = registrar_build("cliente-build", "industrial_forte", 27_950, base_dir=root)

            self.assertEqual(meta.status, "gerado")
            self.assertEqual(meta.preset, "industrial_forte")
            self.assertEqual(meta.ultimo_build_css_bytes, 27_950)
            self.assertIsNotNone(meta.ultimo_build_em)

            _, meta_lido = carregar_cliente("cliente-build", base_dir=root)
            self.assertEqual(meta_lido.status, "gerado")
            self.assertEqual(meta_lido.preset, "industrial_forte")
            self.assertEqual(meta_lido.ultimo_build_css_bytes, 27_950)

    def test_bloqueia_path_traversal_e_limita_fotos_em_12(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for slug_ruim in ("../segredo", "a/b", "", "COM_MAIUSCULA"):
                with self.assertRaises(WorkspaceError):
                    resolver_caminhos_cliente(slug_ruim, base_dir=root)

            pasta = root / "inputs" / "cliente-fotos"
            salvar_cliente("cliente-fotos", _dados_exemplo("cliente-fotos", "Cliente Fotos"), base_dir=root)
            (pasta / "hero.jpg").write_bytes(b"h")
            for idx in range(1, 15):
                (pasta / f"galeria_{idx:02d}.jpg").write_bytes(b"g")

            _, fotos = descobrir_midia_cliente(pasta, avisar_truncamento=False)
            self.assertEqual(len(fotos), MAX_FOTOS_GALERIA)
            self.assertEqual(fotos[0].name, "hero.jpg")

            sync_path = sincronizar_para_entrada("cliente-fotos", base_dir=root)
            self.assertIsNotNone(sync_path)
            dados_sync = json.loads(sync_path.read_text(encoding="utf-8"))
            self.assertEqual(len(dados_sync["fotos_arquivos"]), 12)
            self.assertEqual(dados_sync["fotos_arquivos"][0], "fotos/hero.jpg")

    def test_arquivos_mt14_abaixo_de_500_linhas(self) -> None:
        for rel in (
            "core/schemas.py",
            "core/workspace.py",
            "gerar.py",
            "painel.py",
            "tests/test_v2_workspace.py",
        ):
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


if __name__ == "__main__":
    unittest.main()

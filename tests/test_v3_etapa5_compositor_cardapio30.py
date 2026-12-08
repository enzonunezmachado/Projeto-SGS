"""Testes da Etapa 5 do Motor v3: Compositor Determinístico, Anti-Frankenstein e Cardápio de 30."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from core.builder import BASE_DIR, localizar_tailwind_cli
from core.cardapio_v3 import (
    CARDAPIO_CLIENTES_SUBDIR,
    CARDAPIO_GALERIA_SUBDIR,
    escolher_card_cliente,
    gerar_pagina_cardapio_cliente,
    gerar_pagina_cardapio_galeria,
)
from core.compositor_v3 import (
    PROIBIDOS_REL_PATH,
    banir_combinacao_v3,
    carregar_proibidos_v3,
    combinacao_eh_proibida,
    gerar_cardapio_30_receitas,
    remover_proibido_v3,
    sortear_design_v3,
    validar_anti_frankenstein,
)
from core.dna import ORDEM_DNAS_V3
from core.galeria_fixtures_data import obter_facts_e_copy_perfil
from core.galeria_teste import garantir_fixtures_galeria
from core.schemas_v3 import BlocosV3, DesignV3Config
from core.workspace import carregar_cliente, resolver_caminhos_cliente, salvar_cliente
from painel_web.app import criar_app


def _fake_css_compiler(_tokens: Path, out_css: Path, **_kwargs) -> int:
    out_css.write_text("/* stub */\nbody{background:var(--surface);color:var(--ink);}\n", encoding="utf-8")
    return out_css.stat().st_size


class TestMotorV3Etapa5CompositorCardapio30(unittest.TestCase):
    """Valida determinismo, cadeados, anti-Frankenstein, banimentos, paginação 6/30 e limpeza."""

    def test_sortear_determinismo_e_respeito_estrito_aos_cadeados(self) -> None:
        r1 = sortear_design_v3(seed=2026, validar_midia_hero=False)
        r2 = sortear_design_v3(seed=2026, validar_midia_hero=False)
        self.assertEqual(r1.model_dump(), r2.model_dump())

        base = DesignV3Config(
            dna="industrial",
            seed=111,
            logo_modo="selo",
            blocos=BlocosV3(
                header="header_faixa_utilidade",
                hero="hero_dividido",
                servicos="servicos_carrossel",
                galeria="galeria_destaque_miniaturas",
                avaliacoes="avaliacoes_grade",
                qualificador="qualificador_chips_toque",
                rodape="rodape_mapa_dividido",
            ),
            ordem="B",
            travas=["dna", "hero", "servicos"],
        )

        variou_algum_destravado = False
        for s in (1001, 2002, 3003, 4004, 5005):
            novo = sortear_design_v3(
                seed=s,
                design_atual=base,
                travas=["dna", "hero", "servicos"],
                validar_midia_hero=False,
            )
            self.assertEqual(novo.dna, "industrial")
            self.assertEqual(novo.blocos.hero, "hero_dividido")
            self.assertEqual(novo.blocos.servicos, "servicos_carrossel")
            self.assertEqual(novo.logo_modo, "selo")
            if (
                novo.blocos.header != base.blocos.header
                or novo.blocos.galeria != base.blocos.galeria
                or novo.ordem != base.ordem
            ):
                variou_algum_destravado = True
        self.assertTrue(variou_algum_destravado)

    def test_anti_frankenstein_e_guarda_hero_estreito(self) -> None:
        # 1. Duplo mosaico (Hero + Galeria) bloqueado
        duplo_mosaico = DesignV3Config(
            dna="clean",
            blocos=BlocosV3(
                header="header_barra_limpa",
                hero="hero_mosaico_obra",
                servicos="servicos_grade",
                galeria="galeria_mosaico",
                avaliacoes="avaliacoes_grade",
                qualificador="qualificador_etapas",
                rodape="rodape_mapa_dividido",
            ),
        )
        ok, motivo = validar_anti_frankenstein(duplo_mosaico, validar_midia_hero=False)
        self.assertFalse(ok)
        self.assertEqual(motivo, "duplo_mosaico_hero_galeria")

        # 2. Duplo carrossel consecutivo (Ordem A: services -> gallery) bloqueado
        duplo_carrossel = DesignV3Config(
            dna="industrial",
            ordem="A",
            blocos=BlocosV3(
                header="header_barra_limpa",
                hero="hero_dividido",
                servicos="servicos_carrossel",
                galeria="galeria_carrossel",
                avaliacoes="avaliacoes_grade",
                qualificador="qualificador_etapas",
                rodape="rodape_mapa_dividido",
            ),
        )
        ok2, motivo2 = validar_anti_frankenstein(duplo_carrossel, validar_midia_hero=False)
        self.assertFalse(ok2)
        self.assertEqual(motivo2, "duplo_carrossel_consecutivo")

        # 3. Excesso de blocos de superfície profunda (>= 3) bloqueado
        excesso_escuro = DesignV3Config(
            dna="editorial",
            ordem="A",
            blocos=BlocosV3(
                header="header_barra_limpa",
                hero="hero_tela_cheia",
                servicos="servicos_bento",
                galeria="galeria_destaque_miniaturas",
                avaliacoes="avaliacoes_faixa_citacao",
                qualificador="qualificador_etapas",
                rodape="rodape_mapa_dividido",
            ),
        )
        ok3, motivo3 = validar_anti_frankenstein(excesso_escuro, validar_midia_hero=False)
        self.assertFalse(ok3)
        self.assertEqual(motivo3, "excesso_superficie_profunda")

        # 4. Hero estreito (<1200px) nunca recebe hero_tela_cheia no sorteio
        with tempfile.TemporaryDirectory() as tmp:
            narrow_path = Path(tmp) / "hero_narrow.jpg"
            Image.new("RGB", (900, 600), (40, 60, 80)).save(narrow_path)
            for s in range(100, 125):
                d = sortear_design_v3(
                    seed=s,
                    hero_image_abs=narrow_path,
                    qtd_fotos_galeria=2,
                    validar_midia_hero=True,
                )
                self.assertNotEqual(d.blocos.hero, "hero_tela_cheia")

    def test_banir_combinacao_persiste_filtra_e_remove(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sorteado = sortear_design_v3(seed=777, validar_midia_hero=False)
            regra = banir_combinacao_v3(
                {
                    "dna": sorteado.dna,
                    "hero": sorteado.blocos.hero,
                    "servicos": sorteado.blocos.servicos,
                },
                base_dir=root,
                motivo="Teste QA",
            )
            self.assertTrue((root / PROIBIDOS_REL_PATH).is_file())

            proibidos = carregar_proibidos_v3(root)
            self.assertEqual(len(proibidos), 1)
            self.assertTrue(combinacao_eh_proibida(sorteado, proibidos))

            novo = sortear_design_v3(seed=777, proibidos=proibidos, validar_midia_hero=False)
            self.assertFalse(combinacao_eh_proibida(novo, proibidos))

            self.assertTrue(remover_proibido_v3(regra["id"], base_dir=root))
            self.assertEqual(carregar_proibidos_v3(root), [])

    def test_gerar_cardapio_30_receitas_cobre_4_dnas_e_pagina_galeria_compila_so_6(self) -> None:
        receitas = gerar_cardapio_30_receitas(base_seed=1001, total=30, validar_midia_hero=False)
        self.assertEqual(len(receitas), 30)
        dnas_presentes = {r["dna"] for r in receitas}
        self.assertEqual(dnas_presentes, set(ORDEM_DNAS_V3))
        self.assertEqual(receitas[0]["pagina"], 1)
        self.assertEqual(receitas[5]["pagina"], 1)
        self.assertEqual(receitas[6]["pagina"], 2)
        self.assertEqual(receitas[29]["pagina"], 5)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p1 = gerar_pagina_cardapio_galeria(
                "teste-ideal",
                pagina=1,
                base_seed=1001,
                base_dir=root,
                css_compiler=_fake_css_compiler,
            )
            self.assertEqual(len(p1["cards"]), 6)
            lote_dir = root / "dist" / CARDAPIO_GALERIA_SUBDIR / "teste-ideal" / "lote_1001"
            cards_criados = sorted(p.name for p in lote_dir.glob("card_*"))
            self.assertEqual(cards_criados, [f"card_{i:02d}" for i in range(1, 7)])

            p2 = gerar_pagina_cardapio_galeria(
                "teste-ideal",
                pagina=2,
                base_seed=1001,
                base_dir=root,
                css_compiler=_fake_css_compiler,
            )
            self.assertEqual([c["indice"] for c in p2["cards"]], [7, 8, 9, 10, 11, 12])
            cards_apos_p2 = sorted(p.name for p in lote_dir.glob("card_*"))
            self.assertEqual(cards_apos_p2, [f"card_{i:02d}" for i in range(1, 13)])

    def test_fluxo_cliente_real_cardapio30_escolher_limpa_temporarios_e_edicao_preserva_layout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pastas = garantir_fixtures_galeria(base_dir=root, force=True)
            facts_base, copy_base = obter_facts_e_copy_perfil("teste-ideal")
            slug = "cliente-cardapio-v3"
            facts = facts_base.model_copy(
                update={
                    "slug": slug,
                    "design_v3": DesignV3Config(dna="clean", logo_modo="selo"),
                }
            )
            salvar_cliente(slug, facts, base_dir=root)
            paths = resolver_caminhos_cliente(slug, base_dir=root)

            # Copia mídia de fixture para inputs/<slug>/
            src_dir = pastas["teste-ideal"]
            for arq in src_dir.glob("*.png"):
                shutil.copy2(arq, paths.inputs_dir / arq.name)
            fotos_src = src_dir / "fotos"
            if fotos_src.is_dir():
                for idx, arq in enumerate(sorted(fotos_src.glob("*.jpg")), start=1):
                    nome_dest = "hero.jpg" if idx == 1 else f"galeria_{idx - 1:02d}.jpg"
                    shutil.copy2(arq, paths.inputs_dir / nome_dest)

            app = criar_app(base_dir=root)
            client = TestClient(app)

            # Sem cache, API bloqueia sem gastar tokens
            r_sem_cache = client.post(f"/api/clientes/{slug}/cardapio-30", json={"pagina": 1})
            self.assertEqual(r_sem_cache.status_code, 400)
            self.assertIn("cache", r_sem_cache.json()["erro"].lower())

            # Grava cache de copy (simula 1 chamada prévia de IA)
            cache_dir = root / "cache"
            cache_dir.mkdir(parents=True, exist_ok=True)
            (cache_dir / f"{slug}_copy.json").write_text(
                json.dumps(copy_base.model_dump(mode="json"), indent=2, ensure_ascii=False),
                encoding="utf-8",
            )

            # Gera página 1 (6 cards)
            res_p1 = gerar_pagina_cardapio_cliente(
                slug,
                pagina=1,
                base_seed=2026,
                base_dir=root,
                css_compiler=_fake_css_compiler,
            )
            self.assertEqual(len(res_p1["cards"]), 6)
            temp_root = root / "dist" / CARDAPIO_CLIENTES_SUBDIR / slug
            self.assertTrue(temp_root.is_dir())

            # Preview estático da página 1 funciona e bloqueia travessia/índice inválido
            r_prev = client.get(f"/clientes/{slug}/cardapio-30-preview/2026/1/")
            self.assertEqual(r_prev.status_code, 200)
            self.assertEqual(
                client.get(f"/clientes/{slug}/cardapio-30-preview/2026/31/").status_code, 404
            )
            self.assertIn(
                client.get(f"/clientes/{slug}/cardapio-30-preview/2026/1/..%2Fdados.json").status_code,
                (400, 404),
            )

            # Escolhe card #3 -> trava JSON, gera dist/<slug>/index.html e APAGA os 29 temporários
            escolhido = escolher_card_cliente(
                slug,
                indice=3,
                base_seed=2026,
                base_dir=root,
                css_compiler=_fake_css_compiler,
            )
            self.assertTrue(escolhido["ok"])
            self.assertTrue(escolhido["temporarios_limpos"])
            self.assertFalse(temp_root.exists(), "Pasta temporária do Cardápio de 30 deveria ter sido apagada!")
            self.assertTrue((root / "dist" / slug / "index.html").is_file())

            facts_pos, _ = carregar_cliente(slug, base_dir=root)
            self.assertEqual(facts_pos.motor_visual, "v3_modular")
            self.assertIsNotNone(facts_pos.design_v3)
            assert facts_pos.design_v3 is not None
            self.assertEqual(facts_pos.design_v3.logo_modo, "selo")
            design_travado_antes = facts_pos.design_v3.model_dump()

            # Edição rápida (cor e WhatsApp) via API preserva 100% do layout travado
            r_edit = client.post(
                f"/api/clientes/{slug}",
                json={
                    "nome_empresa": facts_pos.nome_empresa,
                    "whatsapp_e164": "5511988887777",
                    "cor_primaria": "#0F4C81",
                },
            )
            self.assertEqual(r_edit.status_code, 200)
            facts_editado, _ = carregar_cliente(slug, base_dir=root)
            self.assertEqual(facts_editado.motor_visual, "v3_modular")
            self.assertEqual(facts_editado.cor_primaria, "#0F4C81")
            assert facts_editado.design_v3 is not None
            self.assertEqual(facts_editado.design_v3.model_dump(), design_travado_antes)

    def test_rotas_painel_galeria_cardapio30_proibidos_e_aleatorizar_cadeados(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            facts_base, copy_base = obter_facts_e_copy_perfil("teste-ideal")
            slug = "cliente-cadeados"
            design_init = DesignV3Config(
                dna="editorial",
                seed=555,
                blocos=BlocosV3(
                    header="header_barra_limpa",
                    hero="hero_dividido",
                    servicos="servicos_grade",
                    galeria="galeria_mosaico",
                    avaliacoes="avaliacoes_grade",
                    qualificador="qualificador_etapas",
                    rodape="rodape_mapa_dividido",
                ),
            )
            salvar_cliente(
                slug,
                facts_base.model_copy(
                    update={"slug": slug, "motor_visual": "v3_modular", "design_v3": design_init}
                ),
                base_dir=root,
            )

            app = criar_app(base_dir=root)
            client = TestClient(app)

            # Páginas HTML (Galeria aba cardapio30, Cardápio do cliente e Editor do cliente)
            r_gal = client.get("/galeria-teste?aba=cardapio30")
            self.assertEqual(r_gal.status_code, 200)
            self.assertIn("painel-aba-cardapio30", r_gal.text)

            r_c30 = client.get(f"/clientes/{slug}/cardapio-30")
            self.assertEqual(r_c30.status_code, 200)
            self.assertIn("c30c-raiz", r_c30.text)

            r_cli = client.get(f"/clientes/{slug}?modelo_escolhido=3")
            self.assertEqual(r_cli.status_code, 200)
            self.assertIn("painel-compositor-v3", r_cli.text)
            self.assertIn("Modelo <strong>#3</strong> travado", r_cli.text)

            # Banir e remover via API
            r_ban = client.post(
                "/api/galeria-teste/banir-combinacao",
                json={"dna": "clean", "hero": "hero_tipografico", "servicos": "servicos_abas"},
            )
            self.assertEqual(r_ban.status_code, 200)
            regra_id = r_ban.json()["regra"]["id"]
            self.assertEqual(client.get("/api/galeria-teste/proibidos").json()["total"], 1)
            self.assertEqual(
                client.delete(f"/api/galeria-teste/proibidos/{regra_id}").status_code, 200
            )
            self.assertEqual(client.delete("/api/galeria-teste/proibidos/invalido!").status_code, 400)

            # Aleatorizar sem cache (salva composição com cadeados respeitados, 0 tokens)
            r_rand = client.post(
                f"/api/clientes/{slug}/aleatorizar-v3",
                json={"travas": ["dna", "hero"], "seed": 8888},
            )
            self.assertEqual(r_rand.status_code, 200)
            body_rand = r_rand.json()
            self.assertTrue(body_rand["ok"])
            self.assertTrue(body_rand["salvo_sem_build"])
            self.assertEqual(body_rand["receita"]["dna"], "editorial")
            self.assertEqual(body_rand["receita"]["blocos"]["hero"]["id"], "hero_dividido")

            # Se Tailwind CLI existir no ambiente (Windows VM), valida build completo no aleatorizar
            try:
                localizar_tailwind_cli(BASE_DIR)
                tem_tw = True
            except Exception:
                tem_tw = False

            if tem_tw:
                cache_dir = root / "cache"
                cache_dir.mkdir(parents=True, exist_ok=True)
                (cache_dir / f"{slug}_copy.json").write_text(
                    json.dumps(copy_base.model_dump(mode="json"), indent=2, ensure_ascii=False),
                    encoding="utf-8",
                )
                r_rand2 = client.post(
                    f"/api/clientes/{slug}/aleatorizar-v3",
                    json={"travas": ["dna", "hero"], "seed": 9999},
                )
                self.assertEqual(r_rand2.status_code, 200)
                body2 = r_rand2.json()
                self.assertTrue(body2["build_ok"])
                self.assertLess(body2["css_bytes"], 30_720)
                self.assertEqual(body2["receita"]["dna"], "editorial")
                self.assertEqual(body2["receita"]["blocos"]["hero"]["id"], "hero_dividido")


if __name__ == "__main__":
    unittest.main()

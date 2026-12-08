"""Testes automatizados da V2 — MT 4.3: Pacote de 5 novos nichos plug-and-play."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from core.builder import construir_site
from core.color_engine import CONTRASTE_MINIMO_WCAG_AA, razao_contraste
from core.schemas import ClientFacts, NicheConfig, SiteCopyAI
from core.schemas_v3 import PRESET_LEGADO_PARA_DNA_V3
from painel_web.app import criar_app

BASE_DIR = Path(__file__).resolve().parent.parent

NICHOS_ESPERADOS = (
    "serralheria",
    "vidracaria",
    "climatizacao",
    "marcenaria",
    "marmoraria",
    "estetica-automotiva",
)


def _copy_para_nicho(niche: NicheConfig, empresa: str, cidade: str) -> dict:
    """Monta um SiteCopyAI de cache válido e coerente para smoke build --sem-ia."""
    opcoes = list(niche.qualificador_padrao.etapa1_opcoes[:4])
    return {
        "layout": {
            "hero_variant": "hero_split",
            "services_variant": "services_grid",
            "paleta_preferida": niche.paleta_padrao,
        },
        "seo": {
            "title": f"{empresa} | {niche.nome_exibicao[:25]} em {cidade}"[:60],
            "description": (
                f"Atendimento técnico e projetos sob medida de {niche.nome_exibicao.lower()} "
                f"em {cidade}. Solicite seu orçamento organizado pelo WhatsApp."
            )[:155],
        },
        "hero": {
            "eyebrow": f"{niche.nome_exibicao[:22]} em {cidade}"[:38],
            "headline": f"Serviços sob medida em {cidade}"[:48],
            "subheadline": (
                f"Atendimento direto em {cidade} com vistoria técnica no local, "
                "materiais certificados e instalação organizada."
            )[:135],
            "cta_label": "Simular Orçamento Grátis",
        },
        "barra_confianca": [
            {"valor": "4.9 ★", "rotulo": "Nota no Google", "icone": "award"},
            {"valor": "Sob Medida", "rotulo": "Medição Técnica Local", "icone": "ruler"},
            {"valor": "Garantia", "rotulo": "Serviço Documentado", "icone": "shield-check"},
        ],
        "servicos_titulo": "Principais especialidades atendidas",
        "servicos": [
            {
                "titulo": opcoes[0][:34],
                "descricao": f"Execução completa de {opcoes[0].lower()} com material certificado e acabamento técnico.",
                "destaque_tecnico": "Acabamento sob medida",
                "icone": niche.icone_wordmark,
            },
            {
                "titulo": opcoes[1][:34],
                "descricao": f"Atendimento especializado em {opcoes[1].lower()} para imóveis residenciais e comerciais.",
                "destaque_tecnico": "Instalação com garantia",
                "icone": "wrench",
            },
            {
                "titulo": opcoes[2][:34],
                "descricao": f"Projeto personalizado de {opcoes[2].lower()} com conferência técnica antes da entrega.",
                "destaque_tecnico": "Prazo combinado em pedido",
                "icone": "clock",
            },
        ],
        "como_trabalhamos": [
            {"titulo": "1. Pedido rápido", "descricao": "Você escolhe o serviço e envia as informações em menos de um minuto."},
            {"titulo": "2. Avaliação técnica", "descricao": "Confirmamos medidas e especificações antes de fechar o orçamento."},
            {"titulo": "3. Entrega limpa", "descricao": "Execução organizada por equipe própria e garantia após a conclusão."},
        ],
        "qualificador": {
            "titulo": "Monte seu pedido em 1 minuto",
            "subtitulo": "Organize tipo de serviço, porte e bairro para agilizar seu retorno no WhatsApp.",
            "etapa1_pergunta": "Qual serviço você precisa hoje?",
            "etapa1_opcoes": opcoes,
            "etapa1_opcao_indeciso": niche.qualificador_padrao.etapa1_opcao_indeciso,
            "etapa2_pergunta": "Qual é o porte aproximado?",
            "etapa2_opcoes": list(niche.qualificador_padrao.etapa2_opcoes[:3]),
            "etapa2_opcao_indeciso": niche.qualificador_padrao.etapa2_opcao_indeciso,
            "etapa3_pergunta": "Em qual bairro ou cidade será?",
            "cta_label": "Enviar Pedido no WhatsApp",
        },
        "faq": [
            {
                "pergunta": "Vocês atendem com medição ou avaliação no local?",
                "resposta": f"Sim. Atendemos {cidade} e região com conferência técnica antes da execução final do pedido.",
            },
            {
                "pergunta": "Qual é o prazo médio para entrega do serviço?",
                "resposta": "O prazo varia conforme o projeto e é informado com transparência já na aprovação do orçamento.",
            },
            {
                "pergunta": "Os serviços possuem garantia após a entrega?",
                "resposta": "Sim, todos os trabalhos contam com garantia técnica de material e mão de obra aplicada.",
            },
            {
                "pergunta": "Como funciona o pagamento e o agendamento?",
                "resposta": "Combinamos as condições e a melhor janela de horário diretamente pelo WhatsApp após a cotação.",
            },
        ],
        "cta_final": {
            "headline": "Pronto para solicitar seu orçamento?",
            "subtext": f"Fale direto com nossa equipe em {cidade} e receba atendimento técnico sem enrolação.",
            "cta_label": "Falar no WhatsApp",
        },
    }


class TestPacoteNichosMT43(unittest.TestCase):
    def test_todos_os_nichos_carregam_no_schema_com_contraste_wcag_aa(self) -> None:
        for nicho in NICHOS_ESPERADOS:
            pasta = BASE_DIR / "nichos" / nicho
            cfg_path = pasta / "config.json"
            regras_path = pasta / "prompt_regras.txt"

            self.assertTrue(cfg_path.is_file(), f"Falta config.json para {nicho}")
            self.assertTrue(regras_path.is_file(), f"Falta prompt_regras.txt para {nicho}")
            self.assertGreater(len(regras_path.read_text(encoding="utf-8").strip()), 200)

            raw = json.loads(cfg_path.read_text(encoding="utf-8"))
            cfg = NicheConfig.model_validate(raw)
            self.assertEqual(cfg.nicho, nicho)
            self.assertIn(cfg.preset_padrao, PRESET_LEGADO_PARA_DNA_V3)

            for opc in cfg.qualificador_padrao.etapa1_opcoes + cfg.qualificador_padrao.etapa2_opcoes:
                self.assertGreaterEqual(len(opc), 3, f"{nicho}: opção curta '{opc}'")
                self.assertLessEqual(len(opc), 28, f"{nicho}: opção longa '{opc}'")

            for chave_pal, paleta in cfg.paletas.items():
                contraste_brand = razao_contraste(paleta.brand, paleta.brand_ink)
                self.assertGreaterEqual(
                    contraste_brand,
                    CONTRASTE_MINIMO_WCAG_AA,
                    f"{nicho}/{chave_pal}: contraste brand={contraste_brand:.2f}",
                )
                if paleta.accent and paleta.accent_ink:
                    contraste_accent = razao_contraste(paleta.accent, paleta.accent_ink)
                    self.assertGreaterEqual(
                        contraste_accent,
                        CONTRASTE_MINIMO_WCAG_AA,
                        f"{nicho}/{chave_pal}: contraste accent={contraste_accent:.2f}",
                    )
                self.assertGreaterEqual(razao_contraste(paleta.ink, paleta.surface), 7.0)
                self.assertGreaterEqual(razao_contraste(paleta.muted, paleta.surface), CONTRASTE_MINIMO_WCAG_AA)

    def test_painel_novo_lista_todos_os_6_nichos(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = criar_app(base_dir=Path(tmp))
            client = TestClient(app)
            resp = client.get("/novo")
            self.assertEqual(resp.status_code, 200)
            html = resp.text

            for nicho in NICHOS_ESPERADOS:
                raw = json.loads((BASE_DIR / "nichos" / nicho / "config.json").read_text(encoding="utf-8"))
                self.assertIn(f'value="{nicho}"', html)
                self.assertIn(raw["nome_exibicao"], html)

    def test_smoke_build_sem_ia_novos_nichos(self) -> None:
        cenarios = [
            {
                "slug": "vidracaria-cristal",
                "nicho": "vidracaria",
                "nome_empresa": "Vidraçaria Cristal Sul",
                "cidade": "Curitiba",
                "uf": "PR",
                "bairro": "Água Verde",
                "servicos_brutos": ["Box de Banheiro", "Espelho Sob Medida", "Sacada"],
                "schema_esperado": "HomeAndConstructionBusiness",
                "label_esperada": "da vidraçaria",
            },
            {
                "slug": "studio-brilho-auto",
                "nicho": "estetica-automotiva",
                "nome_empresa": "Studio Brilho Automotivo",
                "cidade": "Campinas",
                "uf": "SP",
                "bairro": "Cambuí",
                "servicos_brutos": ["Polimento Técnico", "Vitrificação", "Higienização"],
                "schema_esperado": "AutoRepair",
                "label_esperada": "Resultados",
            },
        ]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entrada_dir = root / "entrada"
            cache_dir = root / "cache"
            dist_dir = root / "dist"
            cache_dir.mkdir(parents=True, exist_ok=True)

            for item in cenarios:
                niche_raw = json.loads(
                    (BASE_DIR / "nichos" / item["nicho"] / "config.json").read_text(encoding="utf-8")
                )
                niche_cfg = NicheConfig.model_validate(niche_raw)

                facts = ClientFacts(
                    slug=item["slug"],
                    nicho=item["nicho"],
                    nome_empresa=item["nome_empresa"],
                    whatsapp_e164="5511999998888",
                    telefone_exibicao="(11) 99999-8888",
                    cidade=item["cidade"],
                    uf=item["uf"],
                    bairro=item["bairro"],
                    endereco_completo=f"Av. Principal, 500 - {item['bairro']}, {item['cidade']} - {item['uf']}",
                    horario_funcionamento="Seg a Sex: 8h às 18h",
                    servicos_brutos=item["servicos_brutos"],
                )
                cdir = entrada_dir / item["slug"]
                cdir.mkdir(parents=True, exist_ok=True)
                (cdir / "dados.json").write_text(
                    facts.model_dump_json(indent=2),
                    encoding="utf-8",
                )

                copy_obj = SiteCopyAI.model_validate(
                    _copy_para_nicho(niche_cfg, item["nome_empresa"], item["cidade"])
                )
                (cache_dir / f"{item['slug']}_copy.json").write_text(
                    copy_obj.model_dump_json(indent=2),
                    encoding="utf-8",
                )

                res = construir_site(
                    item["slug"],
                    sem_ia=True,
                    usar_rembg=False,
                    base_dir=BASE_DIR,
                    entrada_dir=entrada_dir,
                    nichos_dir=BASE_DIR / "nichos",
                    cache_dir=cache_dir,
                    dist_root=dist_dir,
                    blocos_dir=BASE_DIR / "blocos",
                )

                self.assertTrue(res.index_path.is_file())
                self.assertTrue(res.css_path.is_file())
                self.assertLess(res.css_bytes, 30 * 1024)
                self.assertGreaterEqual(res.theme.contraste_botao, CONTRASTE_MINIMO_WCAG_AA)

                html = res.index_path.read_text(encoding="utf-8")
                self.assertNotIn("{{", html)
                self.assertNotIn("{%", html)
                self.assertIn(item["nome_empresa"], html)
                self.assertIn(item["schema_esperado"], html)
                self.assertIn(item["label_esperada"], html)

    def test_arquivos_mt43_abaixo_de_500_linhas(self) -> None:
        alvos = [
            "docs/PASSAGEM_DE_BASTAO.md",
            "tests/test_v2_crm_e_entrega.py",
            "tests/test_v2_nichos_pacote.py",
        ]
        for nicho in NICHOS_ESPERADOS:
            alvos.append(f"nichos/{nicho}/config.json")
            alvos.append(f"nichos/{nicho}/prompt_regras.txt")

        for rel in alvos:
            linhas = len((BASE_DIR / rel).read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(linhas, 500, f"{rel} ultrapassou 500 linhas ({linhas}).")


if __name__ == "__main__":
    unittest.main()

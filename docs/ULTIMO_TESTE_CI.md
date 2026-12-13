# Último Relatório de Testes (GitHub Actions)

- **Status:** `FALHOU` (exit code `1`)
- **Resumo:** `Ran 163 tests in 102.628s | FAILED (failures=5, errors=1, skipped=1)`
- **Commit testado:** `6fe203362bbb` (branch `main`)
- **Executado em:** `2026-12-13 01:44:22 UTC`
- **Execução no GitHub:** https://github.com/enzonunezmachado/Projeto-SGS/actions/runs/49052465944

## Detalhes das Falhas / Erros

```text
======================================================================
ERROR: test_build_v3_producao_gera_seo_menu_mobile_lightbox_social_e_copiar_endereco (test_seo_menu_lightbox_social.TestSiteV3RecursosProducao.test_build_v3_producao_gera_seo_menu_mobile_lightbox_social_e_copiar_endereco)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/home/runner/work/Projeto-SGS/Projeto-SGS/tests/test_seo_menu_lightbox_social.py", line 256, in test_build_v3_producao_gera_seo_menu_mobile_lightbox_social_e_copiar_endereco
    self.construir_site_v3(
TypeError: construir_site_v3() got an unexpected keyword argument 'footer_override'

======================================================================
FAIL: test_construir_site_ponta_a_ponta_com_mock_e_sem_ia (test_builder.TestBuilderEndToEnd.test_construir_site_ponta_a_ponta_com_mock_e_sem_ia)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/home/runner/work/Projeto-SGS/Projeto-SGS/tests/test_builder.py", line 101, in test_construir_site_ponta_a_ponta_com_mock_e_sem_ia
    self.assertLess(res1.css_bytes, 30_720)
AssertionError: 31047 not less than 30720

======================================================================
FAIL: test_tres_perfis_de_estresse_passam_no_checklist (test_estresse_m12.TestEstresseMicrofase12.test_tres_perfis_de_estresse_passam_no_checklist)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/home/runner/work/Projeto-SGS/Projeto-SGS/tests/test_estresse_m12.py", line 36, in test_tres_perfis_de_estresse_passam_no_checklist
    self.assertEqual(aud.warnings, [], f"{slug} teve avisos: {aud.warnings}")
AssertionError: Lists differ: ['CSS excedeu 30 KB (31064 bytes).'] != []

First list contains 1 additional elements.
First extra element 0:
'CSS excedeu 30 KB (31064 bytes).'

- ['CSS excedeu 30 KB (31064 bytes).']
+ [] : estresse-completo teve avisos: ['CSS excedeu 30 KB (31064 bytes).']

======================================================================
FAIL: test_matriz_3x4_galeria_teste_deterministica (test_v3_etapa1_dna_galeria.TestMotorV3Etapa1.test_matriz_3x4_galeria_teste_deterministica)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/home/runner/work/Projeto-SGS/Projeto-SGS/tests/test_v3_etapa1_dna_galeria.py", line 221, in test_matriz_3x4_galeria_teste_deterministica
    self.assertLess(cel["css_bytes"], CSS_LIMITE_BYTES)
AssertionError: 31226 not less than 30720

======================================================================
FAIL: test_construir_site_v3_todos_headers_heroes_flip_e_fallback_1200px (test_v3_etapa3_headers_heroes.TestMotorV3Etapa3HeadersHeroes.test_construir_site_v3_todos_headers_heroes_flip_e_fallback_1200px)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/home/runner/work/Projeto-SGS/Projeto-SGS/tests/test_v3_etapa3_headers_heroes.py", line 274, in test_construir_site_v3_todos_headers_heroes_flip_e_fallback_1200px
    self.assertLess(res_real.css_bytes, 30 * 1024)
AssertionError: 31643 not less than 30720

======================================================================
FAIL: test_todas_14_variantes_corpo_chips_toque_mapa_lazy_e_aberto_agora (test_v3_etapa4_blocos_corpo.TestMotorV3Etapa4BlocosCorpo.test_todas_14_variantes_corpo_chips_toque_mapa_lazy_e_aberto_agora)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/home/runner/work/Projeto-SGS/Projeto-SGS/tests/test_v3_etapa4_blocos_corpo.py", line 264, in test_todas_14_variantes_corpo_chips_toque_mapa_lazy_e_aberto_agora
    self.assertLess(res_real.css_bytes, 30 * 1024)
AssertionError: 31488 not less than 30720

----------------------------------------------------------------------
Ran 163 tests in 102.628s

FAILED (failures=5, errors=1, skipped=1)
[AVISO] 15 fotos encontradas em /tmp/tmp255iwk6e/inputs/cliente-fotos; usando as 12 primeiras.
```

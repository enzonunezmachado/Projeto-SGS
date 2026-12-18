# Último Relatório de Testes (GitHub Actions)

- **Status:** `FALHOU` (exit code `1`)
- **Resumo:** `Ran 186 tests in 91.289s | FAILED (failures=1, skipped=1)`
- **Commit testado:** `f4a3d3fcf412` (branch `main`)
- **Executado em:** `2026-12-18 02:01:07 UTC`
- **Execução no GitHub:** https://github.com/enzonunezmachado/Projeto-SGS/actions/runs/50205585321

## Detalhes das Falhas / Erros

```text
======================================================================
FAIL: test_construir_site_v3_todos_headers_heroes_flip_e_fallback_1200px (test_v3_etapa3_headers_heroes.TestMotorV3Etapa3HeadersHeroes.test_construir_site_v3_todos_headers_heroes_flip_e_fallback_1200px)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/home/runner/work/Projeto-SGS/Projeto-SGS/tests/test_v3_etapa3_headers_heroes.py", line 274, in test_construir_site_v3_todos_headers_heroes_flip_e_fallback_1200px
    self.assertLess(res_real.css_bytes, 30 * 1024)
AssertionError: 30835 not less than 30720

----------------------------------------------------------------------
Ran 186 tests in 91.289s

FAILED (failures=1, skipped=1)
[AVISO] 15 fotos encontradas em /tmp/tmpykdl5bbp/inputs/cliente-fotos; usando as 12 primeiras.
```

# Último Relatório de Testes (GitHub Actions)

- **Status:** `FALHOU` (exit code `1`)
- **Resumo:** `Ran 155 tests in 81.346s | FAILED (failures=1)`
- **Commit testado:** `a5e619866d99` (branch `main`)
- **Executado em:** `2026-12-12 18:21:15 UTC`
- **Execução no GitHub:** https://github.com/enzonunezmachado/Projeto-SGS/actions/runs/49009184766

## Detalhes das Falhas / Erros

```text
======================================================================
FAIL: test_maps_coleta_profunda_ate_60_e_limite_12_na_aplicacao (test_melhorias_ux_fontes_maps.TestMelhoriasUXFontesMaps.test_maps_coleta_profunda_ate_60_e_limite_12_na_aplicacao)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/home/runner/work/Projeto-SGS/Projeto-SGS/tests/test_melhorias_ux_fontes_maps.py", line 188, in test_maps_coleta_profunda_ate_60_e_limite_12_na_aplicacao
    self.assertTrue(all("=s1600" in u for u in limpas))
AssertionError: False is not true

----------------------------------------------------------------------
Ran 155 tests in 81.346s

FAILED (failures=1)
[AVISO] 15 fotos encontradas em /tmp/tmpxw4lqoam/inputs/cliente-fotos; usando as 12 primeiras.
```

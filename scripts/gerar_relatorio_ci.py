"""Gera `docs/ULTIMO_TESTE_CI.md` a partir do log da execução do GitHub Actions.

Mantém um resumo objetivo com status, hash do commit e tracebacks completos
em caso de falha, permitindo diagnóstico imediato sem copiar logs manualmente.
"""

from __future__ import annotations

import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

MAX_LOG_CHARS = 12_000


def _extrair_trecho_erros(texto: str) -> str:
    """Extrai blocos de FAIL/ERROR e tracebacks completos do output do unittest."""
    linhas = texto.splitlines()
    inicio_falhas = None
    for idx, linha in enumerate(linhas):
        if linha.startswith("=" * 20) or linha.startswith("FAIL:") or linha.startswith("ERROR:"):
            inicio_falhas = idx
            break
    if inicio_falhas is not None:
        trecho = "\n".join(linhas[inicio_falhas:]).strip()
    else:
        trecho = "\n".join(linhas[-120:]).strip()

    if len(trecho) > MAX_LOG_CHARS:
        trecho = trecho[:MAX_LOG_CHARS].rstrip() + "\n... [log truncado em 12.000 caracteres]"
    return trecho or "(sem saída registrada)"


def _extrair_resumo_unittest(texto: str) -> str:
    linhas_resumo: list[str] = []
    for linha in texto.splitlines():
        limpa = linha.strip()
        if re.match(r"^Ran \d+ tests? in ", limpa) or limpa.startswith(("OK", "FAILED")):
            linhas_resumo.append(limpa)
    return " | ".join(linhas_resumo[-2:]) if linhas_resumo else "Resumo indisponível"


def main() -> int:
    if len(sys.argv) < 4:
        print("Uso: python scripts/gerar_relatorio_ci.py <log_path> <exit_code> <output_md>")
        return 2

    log_path = Path(sys.argv[1])
    exit_code = int(sys.argv[2])
    output_md = Path(sys.argv[3])

    log_texto = log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
    status = "PASSOU" if exit_code == 0 else "FALHOU"
    agora = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    sha = (os.getenv("GITHUB_SHA") or "local")[:12]
    branch = os.getenv("GITHUB_REF_NAME") or "local"
    repo = os.getenv("GITHUB_REPOSITORY") or ""
    run_id = os.getenv("GITHUB_RUN_ID") or ""
    run_url = f"https://github.com/{repo}/actions/runs/{run_id}" if (repo and run_id) else "local"
    resumo = _extrair_resumo_unittest(log_texto)

    partes = [
        "# Último Relatório de Testes (GitHub Actions)",
        "",
        f"- **Status:** `{status}` (exit code `{exit_code}`)",
        f"- **Resumo:** `{resumo}`",
        f"- **Commit testado:** `{sha}` (branch `{branch}`)",
        f"- **Executado em:** `{agora}`",
        f"- **Execução no GitHub:** {run_url}",
        "",
    ]

    if exit_code != 0:
        partes.extend(
            [
                "## Detalhes das Falhas / Erros",
                "",
                "```text",
                _extrair_trecho_erros(log_texto),
                "```",
                "",
            ]
        )
    else:
        partes.extend(
            [
                "Todos os testes passaram sem erros ou falhas.",
                "",
            ]
        )

    output_md.parent.mkdir(parents=True, exist_ok=True)
    output_md.write_text("\n".join(partes), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

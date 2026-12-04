"""Valida rapidamente se Python, pacotes e Tailwind CLI estão prontos (Microfase 1)."""

import importlib
import shutil
import subprocess
import sys
from pathlib import Path

REQUIRED_MODULES = [
    ("google.genai", "google-genai"),
    ("pydantic", "pydantic"),
    ("jinja2", "jinja2"),
    ("PIL", "pillow"),
    ("rembg", "rembg"),
    ("onnxruntime", "onnxruntime"),
    ("dotenv", "python-dotenv"),
]


def main() -> int:
    if sys.version_info < (3, 10):
        print(f"ERRO: Python 3.10+ exigido. Versão atual: {sys.version.split()[0]}")
        return 1

    print(f"Python OK: {sys.version.split()[0]}")
    missing: list[str] = []
    for mod_name, pkg_name in REQUIRED_MODULES:
        try:
            importlib.import_module(mod_name)
            print(f"  [OK] {pkg_name}")
        except ImportError:
            print(f"  [FALTA] {pkg_name}")
            missing.append(pkg_name)

    local_bin = Path("./tailwindcss.exe" if sys.platform.startswith("win") else "./tailwindcss")
    cli_cmd = str(local_bin) if local_bin.exists() else shutil.which("tailwindcss")

    if not cli_cmd:
        print("  [FALTA] tailwindcss CLI (execute pip install -r requirements.txt)")
        return 1

    result = subprocess.run([cli_cmd, "--help"], capture_output=True, text=True)
    if result.returncode != 0:
        print(f"  [ERRO] Falha ao executar '{cli_cmd} --help': {result.stderr}")
        return 1

    print(f"  [OK] Tailwind Standalone CLI ({cli_cmd})")
    if missing:
        print("\nInstale os pacotes faltantes com: pip install -r requirements.txt")
        return 1

    print("\nAmbiente da Microfase 1 validado com sucesso!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

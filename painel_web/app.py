"""Aplicação FastAPI do Dashboard Web Local (V2 — MT 3.1)."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from core.workspace import BASE_DIR
from painel_web.routes_atalhos import router as atalhos_router
from painel_web.routes_avaliacoes import router as avaliacoes_router
from painel_web.routes_cardapio_v3 import router as cardapio_v3_router
from painel_web.routes_clientes import router as clientes_router
from painel_web.routes_crm import router as crm_router
from painel_web.routes_deploy import router as deploy_router
from painel_web.routes_etapa6_v3 import router as etapa6_v3_router
from painel_web.routes_estudio import router as estudio_router
from painel_web.routes_estudio_rascunho import router as estudio_rascunho_router
from painel_web.routes_galeria import router as galeria_router
from painel_web.routes_galeria_blocos import router as galeria_blocos_router
from painel_web.routes_logo_v3 import router as logo_v3_router
from painel_web.routes_midia import router as midia_router
from painel_web.routes_print import router as print_router
from painel_web.routes_sheets import router as sheets_router
from painel_web.routes_wizard import router as wizard_router

PAINEL_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = PAINEL_DIR / "templates"
STATIC_DIR = PAINEL_DIR / "static"


def criar_app(base_dir: Optional[Path] = None) -> FastAPI:
    """Cria a instância FastAPI apontando para o workspace informado."""
    workspace_dir = Path(base_dir).resolve() if base_dir is not None else BASE_DIR
    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

    application = FastAPI(title="Painel SGS", docs_url=None, redoc_url=None)
    application.state.base_dir = workspace_dir
    application.state.templates = templates
    application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    application.include_router(atalhos_router)
    application.include_router(avaliacoes_router)
    application.include_router(cardapio_v3_router)
    application.include_router(etapa6_v3_router)
    application.include_router(clientes_router)
    application.include_router(crm_router)
    application.include_router(midia_router)
    application.include_router(deploy_router)
    application.include_router(galeria_router)
    application.include_router(galeria_blocos_router)
    application.include_router(logo_v3_router)
    application.include_router(print_router)
    application.include_router(sheets_router)
    application.include_router(wizard_router)
    application.include_router(estudio_router)
    application.include_router(estudio_rascunho_router)
    return application


app = criar_app()


def main() -> None:
    """Inicia o servidor local exclusivamente em loopback (127.0.0.1:8000)."""
    uvicorn.run("painel_web.app:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    main()

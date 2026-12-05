"""Painel local em Tkinter puro para gerenciar clientes e gerar sites via gerar.py."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from core.workspace import (
    BASE_DIR,
    EXTS_IMAGEM,
    WorkspaceError,
    descobrir_midia_cliente,
    listar_clientes,
    resolver_caminhos_cliente,
    salvar_cliente,
)

INPUTS_DIR = BASE_DIR / "inputs"
DIST_DIR = BASE_DIR / "dist"

MODELO_DADOS = {
    "slug": "",
    "nicho": "serralheria",
    "nome_empresa": "Nome da Empresa",
    "whatsapp_e164": "5511999999999",
    "telefone_exibicao": "(11) 99999-9999",
    "cidade": "São Paulo",
    "uf": "SP",
    "bairro": "Centro",
    "endereco_completo": "Rua Exemplo, 100 - Centro, São Paulo - SP",
    "latitude": None,
    "longitude": None,
    "horario_funcionamento": "Seg a Sex: 8h às 18h | Sáb: 8h às 12h",
    "nota_google": None,
    "total_avaliacoes": None,
    "anos_experiencia": None,
    "servicos_brutos": [
        "Portão basculante automático",
        "Portão deslizante sob medida",
        "Cobertura metálica e policarbonato",
    ],
    "observacoes_dono": "Atendimento com fabricação própria e visita técnica para medição.",
    "avaliacoes_reais": [],
    "logo_arquivo": None,
    "fotos_arquivos": [],
    "forcar_wordmark": False,
}


def _normalizar_slug(texto: str) -> str:
    slug = re.sub(r"[^a-z0-9-]+", "-", texto.strip().lower()).strip("-")
    return slug or "novo-cliente"


class PainelSGS(tk.Tk):
    """Interface visual local para operar a fábrica de sites."""

    def __init__(self) -> None:
        super().__init__()
        self.title("Painel SGS — Gerador de Sites")
        self.geometry("860x720")
        self.minsize(720, 600)

        INPUTS_DIR.mkdir(parents=True, exist_ok=True)
        self.cliente_var = tk.StringVar()
        self.logo_status_var = tk.StringVar(value="Logo: nenhum")
        self.hero_status_var = tk.StringVar(value="Hero: nenhum")
        self.galeria_status_var = tk.StringVar(value="Galeria: 0 fotos")

        self._montar_ui()
        self._atualizar_lista_clientes()

    def _montar_ui(self) -> None:
        pad = {"padx": 12, "pady": 6}

        topo = ttk.Frame(self)
        topo.pack(fill="x", **pad)
        ttk.Label(topo, text="Cliente:", font=("Segoe UI", 10, "bold")).pack(side="left")
        self.combo = ttk.Combobox(topo, textvariable=self.cliente_var, state="readonly", width=32)
        self.combo.pack(side="left", padx=(8, 8))
        self.combo.bind("<<ComboboxSelected>>", lambda _e: self._carregar_cliente())
        ttk.Button(topo, text="+ Novo Cliente", command=self._novo_cliente).pack(side="left")

        imgs = ttk.LabelFrame(self, text="Imagens (cópia e renomeação automática em inputs/<slug>/)")
        imgs.pack(fill="x", **pad)

        for row, (texto, cmd, var) in enumerate(
            [
                ("Selecionar Logo", self._selecionar_logo, self.logo_status_var),
                ("Selecionar Hero (opcional)", self._selecionar_hero, self.hero_status_var),
                ("Selecionar Fotos da Galeria", self._selecionar_galeria, self.galeria_status_var),
            ]
        ):
            ttk.Button(imgs, text=texto, width=26, command=cmd).grid(row=row, column=0, padx=8, pady=4, sticky="w")
            ttk.Label(imgs, textvariable=var).grid(row=row, column=1, padx=8, pady=4, sticky="w")

        dados_frame = ttk.LabelFrame(self, text="dados.json do cliente")
        dados_frame.pack(fill="both", expand=True, **pad)
        self.texto_dados = tk.Text(dados_frame, wrap="none", font=("Consolas", 10), height=16)
        scroll_y = ttk.Scrollbar(dados_frame, orient="vertical", command=self.texto_dados.yview)
        self.texto_dados.configure(yscrollcommand=scroll_y.set)
        self.texto_dados.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=6)
        scroll_y.pack(side="right", fill="y", pady=6, padx=(0, 6))

        acoes = ttk.Frame(self)
        acoes.pack(fill="x", **pad)
        self.btn_gerar = ttk.Button(acoes, text="Gerar Site", command=self._gerar_site)
        self.btn_gerar.pack(side="left")
        self.btn_abrir = ttk.Button(acoes, text="Abrir pasta / Ver site", command=self._abrir_dist, state="disabled")
        self.btn_abrir.pack(side="left", padx=(10, 0))

        log_frame = ttk.LabelFrame(self, text="Log de execução")
        log_frame.pack(fill="x", **pad)
        self.texto_log = tk.Text(log_frame, height=8, state="disabled", font=("Consolas", 9))
        self.texto_log.pack(fill="x", padx=6, pady=6)

    def _log(self, msg: str) -> None:
        self.texto_log.configure(state="normal")
        self.texto_log.insert("end", msg + "\n")
        self.texto_log.see("end")
        self.texto_log.configure(state="disabled")

    def _pasta_cliente(self) -> Path | None:
        slug = self.cliente_var.get().strip()
        if not slug:
            return None
        try:
            return resolver_caminhos_cliente(slug, base_dir=BASE_DIR).inputs_dir
        except WorkspaceError:
            return None

    def _atualizar_lista_clientes(self, selecionar: str | None = None) -> None:
        clientes = [item.slug for item in listar_clientes(base_dir=BASE_DIR)]
        self.combo["values"] = clientes
        if selecionar and selecionar in clientes:
            self.cliente_var.set(selecionar)
        elif clientes and self.cliente_var.get() not in clientes:
            self.cliente_var.set(clientes[0])
        self._carregar_cliente()

    def _carregar_cliente(self) -> None:
        slug = self.cliente_var.get().strip()
        if not slug:
            return
        try:
            paths = resolver_caminhos_cliente(slug, base_dir=BASE_DIR)
        except WorkspaceError:
            return
        if paths.dados_path.is_file():
            self.texto_dados.delete("1.0", "end")
            self.texto_dados.insert("1.0", paths.dados_path.read_text(encoding="utf-8"))
        self._atualizar_status_imagens()
        self.btn_abrir.configure(state="normal" if paths.dist_index_path.is_file() else "disabled")

    def _atualizar_status_imagens(self) -> None:
        pasta = self._pasta_cliente()
        if not pasta or not pasta.exists():
            return
        logo_arq, fotos = descobrir_midia_cliente(pasta, avisar_truncamento=False)
        tem_hero = any(p.stem == "hero" for p in fotos)
        qtd_gal = sum(1 for p in fotos if p.stem.startswith("galeria_"))
        self.logo_status_var.set("Logo: ok" if logo_arq else "Logo: nenhum")
        self.hero_status_var.set("Hero: ok" if tem_hero else "Hero: nenhum")
        self.galeria_status_var.set(f"Galeria: {qtd_gal} foto(s)")

    def _novo_cliente(self) -> None:
        nome = simpledialog.askstring("Novo Cliente", "Slug do cliente (ex.: serralheria-silva):", parent=self)
        if not nome:
            return
        slug = _normalizar_slug(nome)
        paths = resolver_caminhos_cliente(slug, base_dir=BASE_DIR)
        if not paths.dados_path.exists():
            modelo = dict(MODELO_DADOS)
            modelo["slug"] = slug
            salvar_cliente(slug, modelo, base_dir=BASE_DIR)
        self._atualizar_lista_clientes(selecionar=slug)
        self._log(f"[OK] Cliente '{slug}' pronto em inputs/{slug}/")

    def _substituir_arquivo_unico(self, prefixo: str, titulo: str) -> None:
        pasta = self._pasta_cliente()
        if not pasta:
            return
        arq = filedialog.askopenfilename(
            title=titulo,
            filetypes=[("Imagens", "*.png *.jpg *.jpeg *.webp *.svg"), ("Todos", "*.*")],
        )
        if not arq:
            return
        for antigo in pasta.iterdir():
            if antigo.is_file() and antigo.stem == prefixo:
                antigo.unlink()
        origem = Path(arq)
        destino = pasta / f"{prefixo}{origem.suffix.lower()}"
        shutil.copy2(origem, destino)
        self._atualizar_status_imagens()
        self._log(f"[OK] {destino.name} salvo em inputs/{pasta.name}/")

    def _selecionar_logo(self) -> None:
        self._substituir_arquivo_unico("logo", "Selecionar Logo")

    def _selecionar_hero(self) -> None:
        self._substituir_arquivo_unico("hero", "Selecionar Hero (opcional)")

    def _selecionar_galeria(self) -> None:
        pasta = self._pasta_cliente()
        if not pasta:
            return
        arqs = filedialog.askopenfilenames(
            title="Selecionar Fotos da Galeria",
            filetypes=[("Imagens", "*.png *.jpg *.jpeg *.webp"), ("Todos", "*.*")],
        )
        if not arqs:
            return
        for antigo in pasta.iterdir():
            if antigo.is_file() and antigo.stem.startswith("galeria_"):
                antigo.unlink()
        for idx, arq in enumerate(arqs, start=1):
            origem = Path(arq)
            destino = pasta / f"galeria_{idx:02d}{origem.suffix.lower()}"
            shutil.copy2(origem, destino)
        self._atualizar_status_imagens()
        self._log(f"[OK] {len(arqs)} foto(s) salva(s) como galeria_01..{len(arqs):02d} em inputs/{pasta.name}/")

    def _gerar_site(self) -> None:
        pasta = self._pasta_cliente()
        if not pasta:
            return
        conteudo = self.texto_dados.get("1.0", "end").strip()
        try:
            payload = json.loads(conteudo)
            salvar_cliente(pasta.name, payload, base_dir=BASE_DIR)
        except (json.JSONDecodeError, WorkspaceError) as exc:
            messagebox.showerror("JSON inválido", f"Corrija o dados.json antes de gerar:\n{exc}")
            return

        self.btn_gerar.configure(state="disabled")
        self.btn_abrir.configure(state="disabled")
        self._log(f"--- Gerando site para '{pasta.name}' ---")

        def _worker() -> None:
            proc = subprocess.run(
                [sys.executable, str(BASE_DIR / "gerar.py"), "--cliente", pasta.name],
                cwd=str(BASE_DIR),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            saida = (proc.stdout or "") + (proc.stderr or "")
            self.after(0, lambda: self._ao_concluir_geracao(pasta.name, proc.returncode, saida))

        threading.Thread(target=_worker, daemon=True).start()

    def _ao_concluir_geracao(self, slug: str, code: int, saida: str) -> None:
        for linha in saida.strip().splitlines():
            self._log(linha)
        self.btn_gerar.configure(state="normal")
        if code == 0:
            self.btn_abrir.configure(state="normal")
            self._log(f"[PRONTO] dist/{slug}/index.html gerado.")
        else:
            messagebox.showerror("Erro ao gerar", "Veja os detalhes no log abaixo.")

    def _abrir_dist(self) -> None:
        pasta = self._pasta_cliente()
        if not pasta:
            return
        alvo = DIST_DIR / pasta.name
        if alvo.is_dir():
            os.startfile(str(alvo))  # type: ignore[attr-defined]


if __name__ == "__main__":
    PainelSGS().mainloop()

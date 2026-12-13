"""Montador do HTML interativo do Combinador Visual Real (`preview_combinador.html`)."""

from __future__ import annotations

import json
from typing import Any

_SHELL_CSS = """
*,*::before,*::after{box-sizing:border-box}
html,body{margin:0;height:100%;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#0b1120;color:#e2e8f0}
body{display:flex;flex-direction:column;overflow:hidden}
.toolbar{flex:0 0 auto;background:#0f172a;border-bottom:1px solid #1e293b;padding:8px 12px;display:flex;flex-direction:column;gap:8px;z-index:40}
.bar-top{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px}
.brand-group,.ctrl-group,.actions-group{display:flex;flex-wrap:wrap;align-items:center;gap:6px}
.brand-title{font-size:13px;font-weight:700;color:#f8fafc;letter-spacing:-.01em}
.progress-tag{font-size:11px;font-weight:600;color:#93c5fd;background:#172554;border:1px solid #1e40af;border-radius:6px;padding:2px 7px}
.lbl-inline{font-size:11px;color:#94a3b8;font-weight:600;text-transform:uppercase;letter-spacing:.04em}
.sel{background:#1e293b;color:#f8fafc;border:1px solid #334155;border-radius:6px;padding:4px 8px;font-size:12px;font-weight:500;max-width:100%;min-width:0}
.sel-mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:11.5px;flex:1 1 auto}
.btn{background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:6px;padding:4px 9px;font-size:12px;font-weight:600;cursor:pointer;white-space:nowrap}
.btn:hover{background:#334155;border-color:#475569}
.btn-icon{padding:4px 7px;font-size:11px}
.btn-primary{background:#2563eb;border-color:#3b82f6;color:#fff}
.btn-primary:hover{background:#1d4ed8}
.btn-seg.ativo{background:#0ea5e9;border-color:#38bdf8;color:#082f49}
.slots-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}
@media (max-width:1180px){.slots-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:680px){.slots-grid{grid-template-columns:1fr}}
.slot-card{background:#131c31;border:1px solid #24324a;border-radius:8px;padding:6px 8px;display:flex;flex-direction:column;gap:5px}
.slot-head{display:flex;align-items:center;justify-content:space-between;gap:6px}
.slot-title{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.05em;color:#94a3b8}
.slot-status{font-size:10.5px;font-weight:700;padding:1px 6px;border-radius:4px}
.st-pendente{color:#94a3b8;background:#1e293b}
.st-aprovar{color:#dcfce7;background:#15803d}
.st-ajustar{color:#fef3c7;background:#b45309}
.st-lixo{color:#fee2e2;background:#b91c1c}
.slot-picker{display:flex;align-items:center;gap:4px}
.slot-triage{display:flex;align-items:center;gap:4px;flex-wrap:wrap}
.btn-t{flex:1 1 0;padding:3px 6px;border-radius:5px;border:1px solid #334155;background:#0f172a;color:#cbd5e1;font-size:11px;font-weight:600;cursor:pointer}
.btn-t:hover{border-color:#64748b;color:#f8fafc}
.btn-t.ativo[data-status="Aprovar"]{background:#16a34a;border-color:#22c55e;color:#fff}
.btn-t.ativo[data-status="Ajustar"]{background:#d97706;border-color:#f59e0b;color:#fff}
.btn-t.ativo[data-status="Lixo"]{background:#dc2626;border-color:#ef4444;color:#fff}
.note-input{width:100%;background:#0b1120;color:#f8fafc;border:1px solid #f59e0b;border-radius:5px;padding:4px 7px;font-size:11.5px;outline:none}
.stage{flex:1 1 auto;min-height:0;display:flex;justify-content:center;align-items:stretch;background:#060a14;overflow:auto}
.stage.is-mobile{padding:14px 12px}
.preview-frame{width:100%;height:100%;border:0;background:#fff;transition:width 180ms ease}
.stage.is-mobile .preview-frame{width:390px;max-width:100%;border:2px solid #334155;border-radius:16px;box-shadow:0 20px 50px rgba(0,0,0,.55)}
.report-panel{position:fixed;right:14px;top:54px;width:min(560px,calc(100vw - 28px));background:#0f172a;border:1px solid #334155;border-radius:10px;padding:12px;box-shadow:0 20px 50px rgba(0,0,0,.6);z-index:60}
.report-head{display:flex;align-items:center;justify-content:space-between;margin-bottom:8px}
.report-area{width:100%;height:280px;background:#020617;color:#e2e8f0;border:1px solid #334155;border-radius:6px;padding:10px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px;line-height:1.45;resize:vertical}
.toast{position:fixed;bottom:16px;right:16px;background:#16a34a;color:#fff;padding:8px 14px;border-radius:8px;font-size:12.5px;font-weight:600;box-shadow:0 10px 24px rgba(0,0,0,.45);z-index:70}
""".strip()

_COMBINADOR_JS = r"""
(function () {
  "use strict";
  var STORAGE_KEY = "sgs_combinador_triagem_v1";
  var compiledCss = JSON.parse(document.getElementById("sgs-compiled-css").textContent || '""');
  var catalog = JSON.parse(document.getElementById("sgs-catalog-data").textContent || "{}");
  var categorias = catalog.categorias || [];
  var perfis = catalog.perfis || [];
  var perfisMap = {};
  perfis.forEach(function (p) { perfisMap[p.id] = p; });

  var estado = {
    verdicts: {},
    selection: { nicho: perfis.length ? perfis[0].id : "", header: "", hero: "", servicos: "", footer: "", viewport: "desktop" }
  };
  categorias.forEach(function (cat) {
    if (cat.itens && cat.itens.length) estado.selection[cat.chave] = cat.itens[0].id;
  });

  try {
    var salvo = JSON.parse(window.localStorage.getItem(STORAGE_KEY) || "null");
    if (salvo && typeof salvo === "object") {
      if (salvo.verdicts && typeof salvo.verdicts === "object") estado.verdicts = salvo.verdicts;
      if (salvo.selection && typeof salvo.selection === "object") {
        if (salvo.selection.nicho && perfisMap[salvo.selection.nicho]) estado.selection.nicho = salvo.selection.nicho;
        categorias.forEach(function (cat) {
          var escolhido = salvo.selection[cat.chave];
          if ((cat.itens || []).some(function (it) { return it.id === escolhido; })) {
            estado.selection[cat.chave] = escolhido;
          }
        });
        if (salvo.selection.viewport === "mobile" || salvo.selection.viewport === "desktop") {
          estado.selection.viewport = salvo.selection.viewport;
        }
      }
    }
  } catch (_err) {}

  function persistir() {
    try { window.localStorage.setItem(STORAGE_KEY, JSON.stringify(estado)); } catch (_err) {}
  }

  var toastTimer = null;
  function mostrarToast(msg) {
    var el = document.getElementById("toast");
    if (!el) return;
    el.textContent = msg;
    el.hidden = false;
    if (toastTimer) window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () { el.hidden = true; }, 2200);
  }

  var nichoSelect = document.getElementById("nicho-select");
  perfis.forEach(function (p) {
    var opt = document.createElement("option");
    opt.value = p.id;
    opt.textContent = p.rotulo;
    nichoSelect.appendChild(opt);
  });
  nichoSelect.value = estado.selection.nicho;

  function ciclarNicho(delta) {
    if (!perfis.length) return;
    var idx = perfis.findIndex(function (p) { return p.id === estado.selection.nicho; });
    estado.selection.nicho = perfis[(idx + delta + perfis.length) % perfis.length].id;
    nichoSelect.value = estado.selection.nicho;
    persistir();
    renderizarPreview();
  }
  nichoSelect.addEventListener("change", function () {
    estado.selection.nicho = nichoSelect.value;
    persistir();
    renderizarPreview();
  });
  document.getElementById("nicho-prev").addEventListener("click", function () { ciclarNicho(-1); });
  document.getElementById("nicho-next").addEventListener("click", function () { ciclarNicho(1); });

  var stageEl = document.getElementById("preview-stage");
  var vpButtons = document.querySelectorAll("[data-vp]");
  function aplicarViewport(vp) {
    estado.selection.viewport = vp;
    stageEl.classList.toggle("is-mobile", vp === "mobile");
    vpButtons.forEach(function (b) { b.classList.toggle("ativo", b.getAttribute("data-vp") === vp); });
    persistir();
  }
  vpButtons.forEach(function (b) {
    b.addEventListener("click", function () { aplicarViewport(b.getAttribute("data-vp") || "desktop"); });
  });

  var slotsGrid = document.getElementById("slots-grid");
  var slotRefs = {};

  categorias.forEach(function (cat) {
    var card = document.createElement("div");
    card.className = "slot-card";

    var head = document.createElement("div");
    head.className = "slot-head";
    var title = document.createElement("span");
    title.className = "slot-title";
    var badge = document.createElement("span");
    badge.className = "slot-status st-pendente";
    head.appendChild(title);
    head.appendChild(badge);

    var picker = document.createElement("div");
    picker.className = "slot-picker";
    var btnPrev = document.createElement("button");
    btnPrev.type = "button";
    btnPrev.className = "btn btn-icon";
    btnPrev.textContent = "◀";
    btnPrev.title = "Anterior em " + cat.titulo;

    var sel = document.createElement("select");
    sel.className = "sel sel-mono";
    sel.setAttribute("aria-label", "Selecionar " + cat.titulo);
    cat.itens.forEach(function (it) {
      var o = document.createElement("option");
      o.value = it.id;
      o.textContent = it.id + " · " + it.nome;
      sel.appendChild(o);
    });

    var btnNext = document.createElement("button");
    btnNext.type = "button";
    btnNext.className = "btn btn-icon";
    btnNext.textContent = "▶";
    btnNext.title = "Próximo em " + cat.titulo;

    picker.appendChild(btnPrev);
    picker.appendChild(sel);
    picker.appendChild(btnNext);

    var triage = document.createElement("div");
    triage.className = "slot-triage";
    var triageBtns = [];
    ["Aprovar", "Ajustar", "Lixo"].forEach(function (st) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "btn-t";
      b.setAttribute("data-status", st);
      b.textContent = st;
      b.addEventListener("click", function () {
        var idAtual = estado.selection[cat.chave];
        var atual = estado.verdicts[idAtual] || { status: "", note: "" };
        if (atual.status === st) delete estado.verdicts[idAtual];
        else estado.verdicts[idAtual] = { status: st, note: atual.note || "" };
        persistir();
        atualizarControlesTriagem();
        if (st === "Ajustar" && !slotRefs[cat.chave].noteInput.hidden) slotRefs[cat.chave].noteInput.focus();
      });
      triage.appendChild(b);
      triageBtns.push(b);
    });

    var noteInput = document.createElement("input");
    noteInput.type = "text";
    noteInput.className = "note-input";
    noteInput.placeholder = "Nota curta de ajuste para este bloco...";
    noteInput.hidden = true;
    noteInput.addEventListener("input", function () {
      var idAtual = estado.selection[cat.chave];
      var atual = estado.verdicts[idAtual] || { status: "Ajustar", note: "" };
      estado.verdicts[idAtual] = { status: atual.status || "Ajustar", note: noteInput.value };
      persistir();
    });

    card.appendChild(head);
    card.appendChild(picker);
    card.appendChild(triage);
    card.appendChild(noteInput);
    slotsGrid.appendChild(card);

    slotRefs[cat.chave] = { cat: cat, title: title, badge: badge, sel: sel, triageBtns: triageBtns, noteInput: noteInput };

    function ciclarBloco(delta) {
      var idx = cat.itens.findIndex(function (it) { return it.id === estado.selection[cat.chave]; });
      estado.selection[cat.chave] = cat.itens[(idx + delta + cat.itens.length) % cat.itens.length].id;
      persistir();
      atualizarControlesTriagem();
      renderizarPreview();
    }
    btnPrev.addEventListener("click", function () { ciclarBloco(-1); });
    btnNext.addEventListener("click", function () { ciclarBloco(1); });
    sel.addEventListener("change", function () {
      estado.selection[cat.chave] = sel.value;
      persistir();
      atualizarControlesTriagem();
      renderizarPreview();
    });
  });

  function atualizarControlesTriagem() {
    var totalBlocos = 0;
    var totalAvaliados = 0;
    categorias.forEach(function (cat) {
      totalBlocos += cat.itens.length;
      cat.itens.forEach(function (it) {
        if (estado.verdicts[it.id] && estado.verdicts[it.id].status) totalAvaliados += 1;
      });
      var ref = slotRefs[cat.chave];
      var idAtual = estado.selection[cat.chave];
      var idx = Math.max(0, cat.itens.findIndex(function (it) { return it.id === idAtual; }));
      ref.title.textContent = cat.titulo + " (" + (idx + 1) + "/" + cat.itens.length + ")";
      ref.sel.value = idAtual;

      var v = estado.verdicts[idAtual] || null;
      var st = v ? v.status : "";
      ref.badge.textContent = st || "Pendente";
      ref.badge.className = "slot-status " + (
        st === "Aprovar" ? "st-aprovar" : st === "Ajustar" ? "st-ajustar" : st === "Lixo" ? "st-lixo" : "st-pendente"
      );
      ref.triageBtns.forEach(function (b) { b.classList.toggle("ativo", b.getAttribute("data-status") === st); });
      ref.noteInput.hidden = st !== "Ajustar";
      ref.noteInput.value = (v && v.note) ? v.note : "";
    });
    var prog = document.getElementById("progress-tag");
    if (prog) prog.textContent = totalAvaliados + " / " + totalBlocos + " avaliados";
  }

  function montarDocumentoSite(perfil) {
    var hHtml = (perfil.blocos.header && perfil.blocos.header[estado.selection.header]) || "";
    var heroHtml = (perfil.blocos.hero && perfil.blocos.hero[estado.selection.hero]) || "";
    var srvHtml = (perfil.blocos.servicos && perfil.blocos.servicos[estado.selection.servicos]) || "";
    var fHtml = (perfil.blocos.footer && perfil.blocos.footer[estado.selection.footer]) || "";
    var varsCss = ":root{" + perfil.css_vars + "}";
    var fontLink = perfil.google_fonts_url
      ? '<link rel="preconnect" href="https://fonts.googleapis.com" /><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin /><link rel="stylesheet" href="' + perfil.google_fonts_url + '" />'
      : "";
    return [
      "<!doctype html>",
      '<html lang="pt-BR" data-dna="' + perfil.dna_id + '">',
      '<head><meta charset="UTF-8" /><meta name="viewport" content="width=device-width, initial-scale=1.0" />',
      fontLink,
      "<style>", compiledCss, "\n", varsCss, "</style></head>",
      '<body class="antialiased"><div id="topo"></div>',
      hHtml, "<main>", heroHtml, srvHtml, "</main>", fHtml,
      "</body></html>"
    ].join("");
  }

  var frameEl = document.getElementById("preview-frame");
  function renderizarPreview() {
    var perfil = perfisMap[estado.selection.nicho] || perfis[0];
    if (!perfil || !frameEl) return;
    frameEl.srcdoc = montarDocumentoSite(perfil);
  }

  function gerarTextoRelatorio() {
    var linhas = ["RELATÓRIO DE TRIAGEM — TEMPLATES SGS v3", ""];
    categorias.forEach(function (cat) {
      linhas.push("## " + cat.titulo);
      cat.itens.forEach(function (it) {
        var v = estado.verdicts[it.id];
        var st = (v && v.status) ? v.status : "Pendente";
        var nota = (v && v.note) ? v.note.trim() : "";
        linhas.push("- " + it.id + ": " + st + (nota ? " — Obs: " + nota : ""));
      });
      linhas.push("");
    });
    return linhas.join("\n").trim() + "\n";
  }

  function copiarTexto(texto) {
    function ok() { mostrarToast("Relatório copiado para a área de transferência!"); }
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      navigator.clipboard.writeText(texto).then(ok, function () { fallbackCopiar(texto, ok); });
    } else {
      fallbackCopiar(texto, ok);
    }
  }

  function fallbackCopiar(texto, cb) {
    try {
      var ta = document.createElement("textarea");
      ta.value = texto;
      ta.setAttribute("readonly", "");
      ta.style.cssText = "position:fixed;opacity:0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
      cb();
    } catch (_e) {
      mostrarToast("Abra 'Ver Relatório' para copiar manualmente.");
    }
  }

  var reportPanel = document.getElementById("report-panel");
  var reportArea = document.getElementById("report-area");
  document.getElementById("btn-copiar-relatorio").addEventListener("click", function () {
    var txt = gerarTextoRelatorio();
    reportArea.value = txt;
    copiarTexto(txt);
  });
  document.getElementById("btn-copiar-modal").addEventListener("click", function () {
    copiarTexto(reportArea.value || gerarTextoRelatorio());
  });
  document.getElementById("btn-ver-relatorio").addEventListener("click", function () {
    reportArea.value = gerarTextoRelatorio();
    reportPanel.hidden = !reportPanel.hidden;
  });
  document.getElementById("btn-fechar-modal").addEventListener("click", function () {
    reportPanel.hidden = true;
  });

  var limparBtn = document.getElementById("btn-limpar-triagem");
  var limparArmado = false;
  var limparTimer = null;
  limparBtn.addEventListener("click", function () {
    if (!limparArmado) {
      limparArmado = true;
      limparBtn.textContent = "Confirmar?";
      limparTimer = window.setTimeout(function () { limparArmado = false; limparBtn.textContent = "Limpar"; }, 2800);
      return;
    }
    if (limparTimer) window.clearTimeout(limparTimer);
    limparArmado = false;
    limparBtn.textContent = "Limpar";
    estado.verdicts = {};
    persistir();
    atualizarControlesTriagem();
    mostrarToast("Marcações de triagem limpas.");
  });

  aplicarViewport(estado.selection.viewport);
  atualizarControlesTriagem();
  renderizarPreview();
})();
""".strip()


def _json_seguro_script(payload: Any) -> str:
    """Serializa JSON seguro para embutir em `<script type="application/json">`."""
    return json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")


def montar_html_combinador(
    *,
    compiled_css: str,
    catalogo_payload: dict[str, Any],
) -> str:
    """Gera a página única autossuficiente `preview_combinador.html` (abre direto no Chrome)."""
    css_json = _json_seguro_script(compiled_css)
    data_json = _json_seguro_script(catalogo_payload)

    return f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Combinador Visual Real — Templates SGS v3</title>
  <style>{_SHELL_CSS}</style>
</head>
<body>
  <header class="toolbar">
    <div class="bar-top">
      <div class="brand-group">
        <span class="brand-title">Combinador Visual SGS v3</span>
        <span id="progress-tag" class="progress-tag">0 / 15 avaliados</span>
      </div>
      <div class="ctrl-group">
        <span class="lbl-inline">Nicho / Paleta</span>
        <button type="button" class="btn btn-icon" id="nicho-prev" title="Nicho anterior">◀</button>
        <select id="nicho-select" class="sel" aria-label="Selecionar nicho e paleta"></select>
        <button type="button" class="btn btn-icon" id="nicho-next" title="Próximo nicho">▶</button>
      </div>
      <div class="actions-group">
        <button type="button" class="btn btn-seg ativo" data-vp="desktop">Desktop (100%)</button>
        <button type="button" class="btn btn-seg" data-vp="mobile">Celular (390px)</button>
        <button type="button" class="btn btn-primary" id="btn-copiar-relatorio">Copiar Relatório</button>
        <button type="button" class="btn" id="btn-ver-relatorio">Ver Relatório</button>
        <button type="button" class="btn" id="btn-limpar-triagem" title="Zerar marcações">Limpar</button>
      </div>
    </div>
    <div class="slots-grid" id="slots-grid"></div>
  </header>

  <main class="stage" id="preview-stage">
    <iframe id="preview-frame" class="preview-frame" title="Preview completo do site SGS v3"></iframe>
  </main>

  <section id="report-panel" class="report-panel" hidden>
    <div class="report-head">
      <strong style="font-size:13px;">Relatório de Triagem (15 blocos)</strong>
      <div class="actions-group">
        <button type="button" class="btn btn-primary" id="btn-copiar-modal">Copiar</button>
        <button type="button" class="btn" id="btn-fechar-modal">Fechar</button>
      </div>
    </div>
    <textarea id="report-area" class="report-area" readonly></textarea>
  </section>

  <div id="toast" class="toast" hidden></div>
  <script id="sgs-compiled-css" type="application/json">{css_json}</script>
  <script id="sgs-catalog-data" type="application/json">{data_json}</script>
  <script>{_COMBINADOR_JS}</script>
</body>
</html>
"""

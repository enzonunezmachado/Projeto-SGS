/* Fase 4 — Estúdio de Edição Pós-Venda (prévia em tempo real sem sobrescrever, rascunho/descartar e deploy) */
(function () {
  "use strict";

  var root = document.getElementById("estudio-root");
  if (!root) return;

  var live = window.SGSEstudioLive || null;
  var controlesCol = root.querySelector('[data-est-col="controles"]');
  var slug = root.getAttribute("data-slug") || "";
  var feedbackEl = document.getElementById("est-feedback");
  var deployFeedbackEl = document.getElementById("est-deploy-feedback");
  var previewFrame = document.getElementById("est-preview-frame");
  var previewEmpty = document.getElementById("est-preview-empty");
  var viewportLabel = document.getElementById("est-viewport-label");
  var openTabLink = document.getElementById("est-open-tab");
  var cssKbEl = document.getElementById("est-css-kb");
  var cfProjectInput = document.getElementById("est-cf-project");
  var btnSalvarPreview = document.getElementById("btn-est-salvar-preview");
  var btnDescartar = document.getElementById("btn-est-descartar");
  var btnPublicar = document.getElementById("btn-est-publicar");
  var btnWpp = document.getElementById("btn-est-whatsapp");
  var draftBar = document.getElementById("est-draft-bar");
  var draftStatusEl = document.getElementById("est-draft-status");
  var compareBtns = document.querySelectorAll("[data-est-modo-preview]");

  var fontesMapa = live ? live.parseFontesMapa() : { presets: {}, dnas: {} };
  var urlOficialAtual = "/preview/" + encodeURIComponent(slug) + "/";
  var urlRascunhoAtual = "";
  var viewportAtual = "mobile";
  var modoPreview = "oficial";
  var temAlteracoes = false;
  var debounceTimer = null;
  var draftAbort = null;
  var scrollPendente = null;

  function mostrarAlerta(el, tipo, msg) {
    if (!el) return;
    el.className = "alert alert-" + (tipo === "ok" ? "ok" : "error");
    el.textContent = msg;
    el.style.display = "block";
  }

  /* 1. Sub-abas de controles + alternador mobile Controles/Preview */
  var subtabs = document.querySelectorAll("[data-est-tab]");
  var panels = document.querySelectorAll("[data-est-panel]");
  subtabs.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var alvo = btn.getAttribute("data-est-tab");
      subtabs.forEach(function (b) {
        var ativa = b === btn;
        b.classList.toggle("ativa", ativa);
        b.setAttribute("aria-selected", ativa ? "true" : "false");
      });
      panels.forEach(function (p) {
        p.hidden = p.getAttribute("data-est-panel") !== alvo;
      });
    });
  });

  root.setAttribute("data-mobile-pane", "controles");
  var mobileTabs = document.querySelectorAll("[data-est-pane]");
  function ativarMobilePane(pane) {
    root.setAttribute("data-mobile-pane", pane);
    mobileTabs.forEach(function (b) {
      var ativa = b.getAttribute("data-est-pane") === pane;
      b.classList.toggle("ativa", ativa);
      b.setAttribute("aria-selected", ativa ? "true" : "false");
    });
  }
  mobileTabs.forEach(function (btn) {
    btn.addEventListener("click", function () {
      ativarMobilePane(btn.getAttribute("data-est-pane") || "controles");
    });
  });

  /* 2. Alternador Celular (390px) / Computador (100%) + Prints */
  var printCtrl = window.SGSPreviewPrint
    ? window.SGSPreviewPrint.iniciar({
        slug: slug,
        iframe: previewFrame,
        feedbackEl: feedbackEl,
        getViewport: function () { return viewportAtual; },
        getOrigem: function () { return (temAlteracoes && modoPreview === "rascunho") ? "rascunho" : "oficial"; },
        antesDeCapturar: async function () {
          if (temAlteracoes && modoPreview === "rascunho" && (!urlRascunhoAtual || debounceTimer)) {
            if (debounceTimer) { clearTimeout(debounceTimer); debounceTimer = null; }
            await gerarPreviaRascunhoServidor();
          }
        },
      })
    : null;

  var vpBtns = document.querySelectorAll("[data-est-viewport]");
  vpBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var modo = btn.getAttribute("data-est-viewport") || "mobile";
      viewportAtual = modo === "desktop" ? "desktop" : "mobile";
      vpBtns.forEach(function (b) { b.classList.toggle("ativo", b === btn); });
      if (previewFrame) {
        previewFrame.classList.toggle("is-mobile", viewportAtual === "mobile");
        previewFrame.classList.toggle("is-desktop", viewportAtual === "desktop");
      }
      if (viewportLabel) viewportLabel.textContent = viewportAtual === "mobile" ? "390px" : "100%";
      if (printCtrl) printCtrl.atualizarDicas();
    });
  });

  /* 3. Sincronia Color Picker <-> Hex + Limpar Auto + Radios visuais */
  [
    ["est-cor-primaria-picker", "est-cor-primaria-hex"],
    ["est-cor-secundaria-picker", "est-cor-secundaria-hex"],
    ["est-cor-header-picker", "est-cor-header-hex"],
  ].forEach(function (par) {
    var picker = document.getElementById(par[0]);
    var hex = document.getElementById(par[1]);
    if (!picker || !hex) return;
    picker.addEventListener("input", function () {
      hex.value = picker.value.toUpperCase();
      aoAlterarControle(true);
    });
    hex.addEventListener("input", function () {
      var v = hex.value.trim();
      if (/^#[0-9A-Fa-f]{6}$/.test(v)) picker.value = v;
    });
  });

  document.querySelectorAll("[data-clear-color]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var target = document.getElementById(btn.getAttribute("data-clear-color") || "");
      if (target) {
        target.value = "";
        aoAlterarControle(true);
      }
    });
  });

  function sincronizarCardsRadio(nome, cls) {
    document.querySelectorAll('input[name="' + nome + '"]').forEach(function (inp) {
      inp.addEventListener("change", function () {
        document.querySelectorAll('input[name="' + nome + '"]').forEach(function (outro) {
          var card = outro.closest(cls);
          if (card) card.classList.toggle("ativa", outro.checked);
        });
      });
    });
  }
  sincronizarCardsRadio("est_dna", ".est-choice-card");
  sincronizarCardsRadio("est_fonte_preset", ".est-font-card");
  sincronizarCardsRadio("est_tamanho_logo", ".est-seg-btn");

  /* 4. Contadores de caracteres */
  document.querySelectorAll("[data-count-for]").forEach(function (badge) {
    var campo = document.getElementById(badge.getAttribute("data-count-for") || "");
    var max = badge.getAttribute("data-max") || "";
    if (!campo) return;
    function atualizar() { badge.textContent = campo.value.length + "/" + max; }
    campo.addEventListener("input", atualizar);
    atualizar();
  });

  function radioSelecionado(nome, padrao) {
    var el = document.querySelector('input[name="' + nome + '"]:checked');
    return el ? el.value : padrao;
  }

  function valor(id) {
    var el = document.getElementById(id);
    return el ? el.value.trim() : "";
  }

  function marcado(id) {
    var el = document.getElementById(id);
    return Boolean(el && el.checked);
  }

  function coletarServicosCards() {
    var lista = [];
    document.querySelectorAll("#est-servicos-cards .est-srv-card").forEach(function (card) {
      var titulo = (card.querySelector(".est-srv-titulo") || {}).value || "";
      var desc = (card.querySelector(".est-srv-desc") || {}).value || "";
      var destaque = (card.querySelector(".est-srv-destaque") || {}).value || "";
      var icone = card.getAttribute("data-srv-icone") || "wrench";
      if (titulo.trim()) {
        lista.push({ titulo: titulo.trim(), descricao: desc.trim(), destaque_tecnico: destaque.trim(), icone: icone });
      }
    });
    return lista;
  }

  function montarPayload() {
    return {
      cloudflare_project_name: valor("est-cf-project"),
      visual: {
        dna: radioSelecionado("est_dna", "clean"),
        fonte_preset: radioSelecionado("est_fonte_preset", "auto"),
        logo_modo: valor("est-logo-modo") || "auto",
        tamanho_logo: radioSelecionado("est_tamanho_logo", "M"),
        cor_primaria: valor("est-cor-primaria-hex"),
        cor_secundaria: valor("est-cor-secundaria-hex"),
        cor_header_override: valor("est-cor-header-hex"),
        secoes_visiveis: {
          galeria: marcado("est-sec-galeria"),
          qualificador_orcamento: marcado("est-sec-qualificador"),
          mapa: marcado("est-sec-mapa"),
          avaliacoes: marcado("est-sec-avaliacoes"),
        },
      },
      textos: {
        headline: valor("est-headline"),
        subheadline: valor("est-subheadline"),
        cta_label: valor("est-cta-label"),
        servicos_titulo: valor("est-servicos-titulo"),
        servicos_cards: coletarServicosCards(),
        cta_final_headline: valor("est-cta-final-head"),
        cta_final_subtext: valor("est-cta-final-sub"),
      },
      contato: {
        nome_empresa: valor("est-nome-empresa"),
        whatsapp_e164: valor("est-whatsapp"),
        telefone_exibicao: valor("est-telefone"),
        horario_funcionamento: valor("est-horario"),
        cidade: valor("est-cidade"),
        bairro: valor("est-bairro"),
        endereco_completo: valor("est-endereco"),
        cnpj: valor("est-cnpj"),
        anos_experiencia: valor("est-anos-exp"),
        instagram_url: valor("est-instagram"),
        facebook_url: valor("est-facebook"),
        email_contato: valor("est-email"),
        modo_demonstracao: marcado("est-modo-demo"),
      },
    };
  }

  var snapshotSalvo = live ? live.capturarSnapshot(controlesCol) : {};

  function lerScrollIframe() {
    try {
      return previewFrame && previewFrame.contentWindow ? previewFrame.contentWindow.scrollY || 0 : 0;
    } catch (_err) {
      return 0;
    }
  }

  if (previewFrame) {
    previewFrame.addEventListener("load", function () {
      if (scrollPendente !== null) {
        var alvoY = scrollPendente;
        scrollPendente = null;
        try {
          if (previewFrame.contentWindow) previewFrame.contentWindow.scrollTo(0, alvoY);
        } catch (_err) {
          /* ignora se bloqueado */
        }
      }
      if (temAlteracoes && modoPreview === "rascunho" && live) {
        live.aplicarVisualInstantaneo(previewFrame, montarPayload(), fontesMapa);
      }
    });
  }

  function atualizarUIRascunho(statusTexto) {
    if (draftBar) draftBar.hidden = !temAlteracoes;
    if (btnDescartar) {
      btnDescartar.hidden = !temAlteracoes;
      btnDescartar.disabled = !temAlteracoes;
    }
    if (draftStatusEl && statusTexto) draftStatusEl.textContent = statusTexto;
    compareBtns.forEach(function (b) {
      var ativo = b.getAttribute("data-est-modo-preview") === modoPreview;
      b.classList.toggle("ativo", ativo);
      b.setAttribute("aria-pressed", ativo ? "true" : "false");
    });
    if (openTabLink) {
      openTabLink.href = (modoPreview === "rascunho" && urlRascunhoAtual) ? urlRascunhoAtual : urlOficialAtual;
    }
  }

  async function gerarPreviaRascunhoServidor() {
    if (!temAlteracoes) return;
    if (draftAbort) draftAbort.abort();
    draftAbort = typeof AbortController !== "undefined" ? new AbortController() : null;
    atualizarUIRascunho("Renderizando prévia completa...");

    try {
      var resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/estudio/previa-rascunho", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: draftAbort ? draftAbort.signal : undefined,
        body: JSON.stringify(montarPayload()),
      });
      var data = {};
      try {
        data = await resp.json();
      } catch (_parseErr) {
        data = { ok: false, erro: "Resposta inesperada ao montar rascunho." };
      }
      if (!resp.ok || !data.ok) {
        atualizarUIRascunho(data.erro || "Ajuste inválido na prévia.");
        return;
      }
      urlRascunhoAtual = data.preview_url || "";
      if (cssKbEl && data.css_kb) cssKbEl.textContent = "CSS: " + data.css_kb;
      if (modoPreview === "rascunho" && previewFrame && urlRascunhoAtual) {
        scrollPendente = lerScrollIframe();
        previewFrame.hidden = false;
        previewFrame.src = urlRascunhoAtual;
        if (previewEmpty) previewEmpty.hidden = true;
      }
      atualizarUIRascunho("Prévia em rascunho pronta (" + (data.duracao_ms || 0) + " ms) — site oficial intacto.");
    } catch (err) {
      if (err && err.name === "AbortError") return;
      atualizarUIRascunho("Prévia visual aplicada (aguardando servidor).");
    }
  }

  function aoAlterarControle(imediato) {
    var atualSnap = live ? live.capturarSnapshot(controlesCol) : {};
    temAlteracoes = live ? live.snapshotsDiferentes(snapshotSalvo, atualSnap) : true;

    if (!temAlteracoes) {
      modoPreview = "oficial";
      atualizarUIRascunho("");
      if (previewFrame && urlRascunhoAtual) {
        scrollPendente = lerScrollIframe();
        previewFrame.src = urlOficialAtual + "?v=" + Date.now();
      }
      return;
    }

    modoPreview = "rascunho";
    if (live && previewFrame && !previewFrame.hidden) {
      live.aplicarVisualInstantaneo(previewFrame, montarPayload(), fontesMapa);
    }
    atualizarUIRascunho("Prévia atualizada em tempo real (não salvo)");

    if (debounceTimer) clearTimeout(debounceTimer);
    debounceTimer = setTimeout(gerarPreviaRascunhoServidor, imediato ? 320 : 520);
  }

  if (controlesCol) {
    controlesCol.addEventListener("change", function (ev) {
      var t = ev.target;
      if (!t || t.type === "file") return;
      aoAlterarControle(true);
    });
    controlesCol.addEventListener("input", function (ev) {
      var t = ev.target;
      if (!t || t.type === "file" || t.type === "color" || t.type === "radio" || t.type === "checkbox") return;
      aoAlterarControle(false);
    });
  }

  compareBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var alvo = btn.getAttribute("data-est-modo-preview") || "rascunho";
      if (alvo === modoPreview) return;
      modoPreview = alvo;
      if (previewFrame && !previewFrame.hidden) {
        scrollPendente = lerScrollIframe();
        if (modoPreview === "oficial") {
          previewFrame.src = urlOficialAtual + "?v=" + Date.now();
          atualizarUIRascunho("Vendo site oficial salvo (seu rascunho continua preservado).");
        } else if (urlRascunhoAtual) {
          previewFrame.src = urlRascunhoAtual;
          atualizarUIRascunho("Vendo prévia em rascunho (não salvo).");
        } else {
          if (live) live.aplicarVisualInstantaneo(previewFrame, montarPayload(), fontesMapa);
          atualizarUIRascunho("Vendo prévia em rascunho (não salvo).");
        }
      } else {
        atualizarUIRascunho();
      }
    });
  });

  async function descartarAlteracoes() {
    if (debounceTimer) clearTimeout(debounceTimer);
    if (draftAbort) draftAbort.abort();
    if (live) live.restaurarSnapshot(controlesCol, snapshotSalvo);
    temAlteracoes = false;
    modoPreview = "oficial";
    urlRascunhoAtual = "";
    atualizarUIRascunho("");

    try {
      await fetch("/api/clientes/" + encodeURIComponent(slug) + "/estudio/previa-rascunho", { method: "DELETE" });
    } catch (_err) {
      /* limpeza opcional */
    }
    if (previewFrame && root.getAttribute("data-tem-dist") === "1") {
      scrollPendente = lerScrollIframe();
      previewFrame.src = urlOficialAtual + "?v=" + Date.now();
    }
    mostrarAlerta(feedbackEl, "ok", "Alterações descartadas. Preview restaurado para o site oficial salvo.");
  }

  if (btnDescartar) btnDescartar.addEventListener("click", descartarAlteracoes);

  /* 5. Salvar e Substituir Site oficial (sem chamar IA) */
  async function salvarESubstituirSite() {
    if (!btnSalvarPreview) return;
    if (debounceTimer) clearTimeout(debounceTimer);
    if (draftAbort) draftAbort.abort();

    btnSalvarPreview.disabled = true;
    btnSalvarPreview.textContent = "Salvando e substituindo...";

    try {
      var resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/estudio/salvar-e-gerar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(montarPayload()),
      });
      var data = await resp.json();
      if (!resp.ok || !data.ok) {
        mostrarAlerta(feedbackEl, "error", data.erro || "Não foi possível salvar o site.");
        return;
      }
      if (live) snapshotSalvo = live.capturarSnapshot(controlesCol);
      temAlteracoes = false;
      modoPreview = "oficial";
      urlRascunhoAtual = "";
      root.setAttribute("data-tem-dist", "1");
      atualizarUIRascunho("");

      mostrarAlerta(feedbackEl, "ok", data.resumo || "Site oficial salvo e substituído com sucesso.");
      if (cssKbEl && data.css_kb) cssKbEl.textContent = "CSS: " + data.css_kb;
      if (cfProjectInput && data.cloudflare_project_name) cfProjectInput.value = data.cloudflare_project_name;
      if (previewFrame && data.preview_url) {
        scrollPendente = lerScrollIframe();
        previewFrame.hidden = false;
        previewFrame.src = data.preview_url;
      }
      if (previewEmpty) previewEmpty.hidden = true;
      if (window.innerWidth <= 860) ativarMobilePane("preview");
    } catch (_err) {
      mostrarAlerta(feedbackEl, "error", "Falha de comunicação com o servidor local.");
    } finally {
      btnSalvarPreview.disabled = false;
      btnSalvarPreview.textContent = "Salvar e Substituir Site";
    }
  }

  if (btnSalvarPreview) btnSalvarPreview.addEventListener("click", salvarESubstituirSite);

  /* 6. Publicar Alterações no projeto Cloudflare travado */
  if (btnPublicar) {
    btnPublicar.addEventListener("click", async function () {
      btnPublicar.disabled = true;
      btnPublicar.textContent = "Publicando...";
      var projectName = (cfProjectInput ? cfProjectInput.value.trim().toLowerCase() : "") || slug;
      var controller = typeof AbortController !== "undefined" ? new AbortController() : null;
      var timer = controller ? setTimeout(function () { controller.abort(); }, 120000) : null;

      try {
        var resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/deploy", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          signal: controller ? controller.signal : undefined,
          body: JSON.stringify({ project_name: projectName, modo_subpasta: false }),
        });
        var data = {};
        try {
          data = await resp.json();
        } catch (_parseErr) {
          data = { ok: false, erro: "Resposta inesperada do servidor (HTTP " + resp.status + ")." };
        }
        if (!resp.ok || !data.ok) {
          mostrarAlerta(deployFeedbackEl, "error", data.erro || "Falha ao publicar alterações.");
          return;
        }
        mostrarAlerta(deployFeedbackEl, "ok", "Site publicado em " + (data.deploy_url || projectName));
        if (btnWpp && data.deploy_url) {
          var wppDigits = valor("est-whatsapp").replace(/\D+/g, "");
          if (/^55\d{10,11}$/.test(wppDigits)) {
            var txt = "Olá! Atualizei o site da " + (valor("est-nome-empresa") || slug) + ": " + data.deploy_url;
            btnWpp.href = "https://wa.me/" + wppDigits + "?text=" + encodeURIComponent(txt);
            btnWpp.hidden = false;
          }
        }
      } catch (err) {
        var msg = err && err.name === "AbortError"
          ? "Tempo limite atingido aguardando resposta do Cloudflare Pages."
          : "Erro ao conectar para publicar.";
        mostrarAlerta(deployFeedbackEl, "error", msg);
      } finally {
        if (timer) clearTimeout(timer);
        btnPublicar.disabled = false;
        btnPublicar.textContent = "Publicar Alterações";
      }
    });
  }
})();

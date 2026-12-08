(function () {
  "use strict";

  var raiz = document.getElementById("galeria-raiz");
  var btnGerar = document.getElementById("btn-gerar-matriz");
  var btnGerarLogos = document.getElementById("btn-gerar-logos");
  var btnGerarTopo = document.getElementById("btn-gerar-topo");
  var btnGerarBlocos = document.getElementById("btn-gerar-blocos");
  var btnGerarCardapio30 = document.getElementById("btn-gerar-cardapio30");
  var feedbackEl = document.getElementById("galeria-feedback");
  if (!raiz) return;

  var params = new URLSearchParams(window.location.search || "");
  var abaParam = params.get("aba");
  var abasValidas = ["dnas", "logos", "topo", "blocos", "cardapio30"];
  var abaInicial = abasValidas.indexOf(abaParam) !== -1 ? abaParam : "dnas";

  var estado = {
    aba: abaInicial,
    viewport: "desktop",
    filtroPerfil: "todos",
    filtroDna: "todos",
    dnaBancada: raiz.getAttribute("data-dna-bancada") || "clean",
    bancadaCarregada: Number(raiz.getAttribute("data-bancada-prontos") || "0") >= 12,
  };

  function mostrarFeedback(tipo, texto) {
    if (!feedbackEl) return;
    feedbackEl.className = "alert " + (tipo === "erro" ? "alert-err" : tipo === "warn" ? "alert-warn" : "alert-ok");
    feedbackEl.textContent = texto;
    feedbackEl.style.display = "block";
  }

  function recalcularEscalasDesktop() {
    var shells = document.querySelectorAll(".dna-frame-shell.mode-desktop");
    shells.forEach(function (shell) {
      var largura = shell.clientWidth;
      if (!largura) return;
      var escala = Math.max(0.24, Math.min(0.6, largura / 1440));
      shell.style.setProperty("--frame-scale", escala.toFixed(4));
    });
  }

  function aplicarViewport(vp) {
    estado.viewport = vp;
    document.querySelectorAll("[data-vp]").forEach(function (btn) {
      btn.classList.toggle("ativo", btn.getAttribute("data-vp") === vp);
    });
    document.querySelectorAll("[data-frame-shell]").forEach(function (shell) {
      shell.classList.toggle("mode-desktop", vp === "desktop");
      shell.classList.toggle("mode-mobile", vp === "mobile");
    });
    if (vp === "desktop") {
      recalcularEscalasDesktop();
    }
    document.dispatchEvent(new CustomEvent("sgs:galeria-viewport", { detail: { viewport: vp } }));
  }

  function aplicarFiltros() {
    document.querySelectorAll("[data-perfil-bloco]").forEach(function (sec) {
      var p = sec.getAttribute("data-perfil-bloco");
      var visivel = estado.filtroPerfil === "todos" || estado.filtroPerfil === p;
      sec.classList.toggle("is-hidden", !visivel);
    });
    document.querySelectorAll("[data-card-dna]").forEach(function (card) {
      var d = card.getAttribute("data-card-dna");
      var visivel = estado.filtroDna === "todos" || estado.filtroDna === d;
      card.classList.toggle("is-hidden", !visivel);
    });
    if (estado.viewport === "desktop") {
      recalcularEscalasDesktop();
    }
  }

  function aplicarAba(aba) {
    estado.aba = abasValidas.indexOf(aba) !== -1 ? aba : "dnas";
    document.querySelectorAll("[data-aba-btn]").forEach(function (btn) {
      var ativo = btn.getAttribute("data-aba-btn") === estado.aba;
      btn.classList.toggle("ativo", ativo);
      btn.setAttribute("aria-selected", ativo ? "true" : "false");
    });
    document.querySelectorAll("[data-aba-panel]").forEach(function (panel) {
      panel.classList.toggle("is-hidden", panel.getAttribute("data-aba-panel") !== estado.aba);
    });
    document.querySelectorAll("[data-only-aba]").forEach(function (grp) {
      grp.classList.toggle("is-hidden", grp.getAttribute("data-only-aba") !== estado.aba);
    });
    document.querySelectorAll("[data-hide-aba]").forEach(function (grp) {
      var lista = (grp.getAttribute("data-hide-aba") || "").split(",");
      grp.classList.toggle("is-hidden", lista.indexOf(estado.aba) !== -1);
    });
    if (btnGerar) btnGerar.classList.toggle("is-hidden", estado.aba !== "dnas");
    if (btnGerarLogos) btnGerarLogos.classList.toggle("is-hidden", estado.aba !== "logos");
    if (btnGerarTopo) btnGerarTopo.classList.toggle("is-hidden", estado.aba !== "topo");
    if (btnGerarBlocos) btnGerarBlocos.classList.toggle("is-hidden", estado.aba !== "blocos");
    if (btnGerarCardapio30) btnGerarCardapio30.classList.toggle("is-hidden", estado.aba !== "cardapio30");

    recalcularEscalasDesktop();
    if (estado.aba === "logos" && !estado.bancadaCarregada) {
      estado.bancadaCarregada = true;
      dispararGeracaoLogos({ dna: estado.dnaBancada }, btnGerarLogos);
    }
    document.dispatchEvent(new CustomEvent("sgs:galeria-aba", { detail: { aba: estado.aba } }));
  }

  function criarMetricas(container, itens) {
    container.textContent = "";
    itens.forEach(function (item, idx) {
      if (idx > 0) {
        var sep = document.createElement("span");
        sep.textContent = "·";
        container.appendChild(sep);
      }
      var sp = document.createElement("span");
      if (item.mono) sp.className = "mono";
      sp.textContent = item.texto;
      container.appendChild(sp);
    });
  }

  function atualizarCardDna(cel) {
    var seletor = '[data-card-perfil="' + cel.perfil + '"][data-card-dna="' + cel.dna + '"]';
    var card = document.querySelector(seletor);
    if (!card) return;

    var swSurf = card.querySelector('[data-swatch="surface"]');
    var swBrand = card.querySelector('[data-swatch="brand"]');
    var swAcc = card.querySelector('[data-swatch="accent"]');
    if (swSurf) { swSurf.style.background = cel.surface; swSurf.title = "Surface: " + cel.surface; }
    if (swBrand) { swBrand.style.background = cel.brand; swBrand.title = "Brand: " + cel.brand; }
    if (swAcc) { swAcc.style.background = cel.accent; swAcc.title = "Accent: " + cel.accent; }

    var metrics = card.querySelector("[data-metrics]");
    if (metrics) {
      criarMetricas(metrics, [
        { texto: "CSS " + cel.css_kb, mono: true },
        { texto: "Botão " + cel.contraste_botao + ":1", mono: true },
        { texto: "Fundo " + cel.contraste_surface + ":1", mono: true },
        { texto: (cel.logo_modo || (cel.usar_wordmark ? "wordmark" : "logo")) + " · " + cel.fotos_galeria + " fotos", mono: false },
      ]);
    }

    var shell = card.querySelector("[data-frame-shell]");
    if (shell) {
      shell.textContent = "";
      var iframe = document.createElement("iframe");
      iframe.className = "dna-iframe";
      iframe.src = cel.url + "?t=" + Date.now();
      iframe.title = "Preview " + cel.perfil + " — DNA " + cel.dna_nome;
      shell.appendChild(iframe);
    }
  }

  function atualizarCardLogo(cel) {
    var seletor = '[data-logo-card-perfil="' + cel.perfil + '"][data-logo-card-modo="' + cel.modo + '"]';
    var card = document.querySelector(seletor);
    if (!card) return;

    card.classList.toggle("dna-card-rec", Boolean(cel.eh_recomendado));
    var badge = card.querySelector("[data-logo-rec-badge]");
    if (badge) badge.classList.toggle("is-hidden", !cel.eh_recomendado);

    var chip = card.querySelector("[data-borda-chip]");
    if (chip) {
      chip.textContent = "";
      if (cel.cor_borda_hex) {
        var sw = document.createElement("span");
        sw.className = "swatch";
        sw.style.background = cel.cor_borda_hex;
        sw.title = "Cor da borda: " + cel.cor_borda_hex;
        var hex = document.createElement("span");
        hex.className = "mono";
        hex.textContent = cel.cor_borda_hex;
        chip.appendChild(sw);
        chip.appendChild(hex);
      } else {
        var vazio = document.createElement("span");
        vazio.className = "mono";
        vazio.textContent = "Sem borda";
        chip.appendChild(vazio);
      }
    }

    var metrics = card.querySelector("[data-logo-metrics]");
    if (metrics) {
      criarMetricas(metrics, [
        { texto: "CSS " + cel.css_kb, mono: true },
        { texto: "ΔE " + cel.delta_e_medio, mono: true },
        { texto: "Efetivo: " + cel.modo_efetivo, mono: true },
      ]);
    }

    var openLink = card.querySelector("[data-logo-open-link]");
    if (openLink) openLink.href = cel.url;

    var shell = card.querySelector("[data-frame-shell]");
    if (shell) {
      shell.textContent = "";
      var iframe = document.createElement("iframe");
      iframe.className = "dna-iframe";
      iframe.src = cel.url + "?t=" + Date.now();
      iframe.title = "Bancada Logo " + cel.perfil + " — Modo " + cel.modo_titulo;
      shell.appendChild(iframe);
    }
  }

  function dispararGeracaoDnas(payload, botao) {
    if (botao) botao.disabled = true;
    if (btnGerar) btnGerar.disabled = true;
    mostrarFeedback("warn", "Compilando previews da Matriz 4 DNAs localmente (0 tokens de IA)...");

    fetch("/api/galeria-teste/gerar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload || {}),
    })
      .then(function (resp) {
        return resp.json().then(function (data) { return { ok: resp.ok, data: data }; });
      })
      .then(function (res) {
        if (!res.ok || !res.data.ok) {
          mostrarFeedback("erro", (res.data && res.data.erro) || "Falha ao gerar Matriz 4 DNAs.");
          return;
        }
        (res.data.celulas || []).forEach(atualizarCardDna);
        recalcularEscalasDesktop();
        mostrarFeedback("ok", res.data.resumo || "Previews de DNA atualizados.");
      })
      .catch(function (err) {
        mostrarFeedback("erro", "Erro de conexão ao gerar Matriz 4 DNAs: " + String(err));
      })
      .finally(function () {
        if (botao) botao.disabled = false;
        if (btnGerar) btnGerar.disabled = false;
      });
  }

  function dispararGeracaoLogos(payload, botao) {
    if (botao) botao.disabled = true;
    if (btnGerarLogos) btnGerarLogos.disabled = true;
    var reqBody = Object.assign({ dna: estado.dnaBancada }, payload || {});
    mostrarFeedback("warn", "Compilando Bancada de Logo (4 modos CIELAB) no DNA '" + reqBody.dna + "'...");

    fetch("/api/galeria-teste/gerar-logos", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(reqBody),
    })
      .then(function (resp) {
        return resp.json().then(function (data) { return { ok: resp.ok, data: data }; });
      })
      .then(function (res) {
        if (!res.ok || !res.data.ok) {
          mostrarFeedback("erro", (res.data && res.data.erro) || "Falha ao gerar Bancada de Logo.");
          return;
        }
        (res.data.celulas || []).forEach(atualizarCardLogo);
        recalcularEscalasDesktop();
        mostrarFeedback("ok", res.data.resumo || "Bancada de Logo atualizada.");
      })
      .catch(function (err) {
        mostrarFeedback("erro", "Erro de conexão ao gerar Bancada de Logo: " + String(err));
      })
      .finally(function () {
        if (botao) botao.disabled = false;
        if (btnGerarLogos) btnGerarLogos.disabled = false;
      });
  }

  document.querySelectorAll("[data-aba-btn]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      aplicarAba(btn.getAttribute("data-aba-btn") || "dnas");
    });
  });

  document.querySelectorAll("[data-vp]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      aplicarViewport(btn.getAttribute("data-vp") || "desktop");
    });
  });

  document.querySelectorAll("[data-filter-perfil]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      estado.filtroPerfil = btn.getAttribute("data-filter-perfil") || "todos";
      document.querySelectorAll("[data-filter-perfil]").forEach(function (b) {
        b.classList.toggle("ativo", b === btn);
      });
      aplicarFiltros();
    });
  });

  document.querySelectorAll("[data-filter-dna]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      estado.filtroDna = btn.getAttribute("data-filter-dna") || "todos";
      document.querySelectorAll("[data-filter-dna]").forEach(function (b) {
        b.classList.toggle("ativo", b === btn);
      });
      aplicarFiltros();
    });
  });

  document.querySelectorAll("[data-bancada-dna]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var novoDna = btn.getAttribute("data-bancada-dna") || "clean";
      estado.dnaBancada = novoDna;
      document.querySelectorAll("[data-bancada-dna]").forEach(function (b) {
        b.classList.toggle("ativo", b === btn);
      });
      dispararGeracaoLogos({ dna: novoDna }, btn);
    });
  });

  if (btnGerar) {
    btnGerar.addEventListener("click", function () {
      dispararGeracaoDnas({}, btnGerar);
    });
  }

  if (btnGerarLogos) {
    btnGerarLogos.addEventListener("click", function () {
      dispararGeracaoLogos({ dna: estado.dnaBancada }, btnGerarLogos);
    });
  }

  document.querySelectorAll("[data-regerar-perfil]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      dispararGeracaoDnas({ perfil: btn.getAttribute("data-regerar-perfil") }, btn);
    });
  });

  document.querySelectorAll("[data-regerar-celula]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      dispararGeracaoDnas(
        { perfil: btn.getAttribute("data-perfil"), dna: btn.getAttribute("data-dna") },
        btn
      );
    });
  });

  document.querySelectorAll("[data-regerar-logo-perfil]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      dispararGeracaoLogos({ perfil: btn.getAttribute("data-regerar-logo-perfil") }, btn);
    });
  });

  document.querySelectorAll("[data-regerar-logo-celula]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      dispararGeracaoLogos(
        { perfil: btn.getAttribute("data-perfil"), modo: btn.getAttribute("data-modo") },
        btn
      );
    });
  });

  window.addEventListener("resize", recalcularEscalasDesktop);
  aplicarAba(estado.aba);

  var prontos = Number(raiz.getAttribute("data-total-prontos") || "0");
  var total = Number(raiz.getAttribute("data-total-celulas") || "12");
  if (estado.aba === "dnas" && prontos < total) {
    dispararGeracaoDnas({}, btnGerar);
  }
})();

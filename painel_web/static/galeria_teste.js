(function () {
  "use strict";

  var raiz = document.getElementById("galeria-raiz");
  var btnGerar = document.getElementById("btn-gerar-matriz");
  var feedbackEl = document.getElementById("galeria-feedback");
  if (!raiz) return;

  var estado = {
    viewport: "desktop",
    filtroPerfil: "todos",
    filtroDna: "todos",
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
      var largura = shell.clientWidth || 540;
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

  function atualizarCard(cel) {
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
      metrics.textContent = "";
      var partes = [
        "CSS " + cel.css_kb,
        "Botão " + cel.contraste_botao + ":1",
        "Fundo " + cel.contraste_surface + ":1",
        (cel.usar_wordmark ? "Wordmark" : "Logo") + " · " + cel.fotos_galeria + " fotos",
      ];
      partes.forEach(function (txt, idx) {
        if (idx > 0) {
          var sep = document.createElement("span");
          sep.textContent = "·";
          metrics.appendChild(sep);
        }
        var sp = document.createElement("span");
        if (idx < 3) sp.className = "mono";
        sp.textContent = txt;
        metrics.appendChild(sp);
      });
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

  function dispararGeracao(payload, botao) {
    if (botao) botao.disabled = true;
    if (btnGerar) btnGerar.disabled = true;
    mostrarFeedback("warn", "Compilando previews da Galeria de Teste localmente (0 tokens de IA)...");

    fetch("/api/galeria-teste/gerar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload || {}),
    })
      .then(function (resp) {
        return resp.json().then(function (data) {
          return { ok: resp.ok, data: data };
        });
      })
      .then(function (res) {
        if (!res.ok || !res.data.ok) {
          mostrarFeedback("erro", (res.data && res.data.erro) || "Falha ao gerar Galeria de Teste.");
          return;
        }
        (res.data.celulas || []).forEach(atualizarCard);
        recalcularEscalasDesktop();
        mostrarFeedback("ok", res.data.resumo || "Previews atualizados.");
      })
      .catch(function (err) {
        mostrarFeedback("erro", "Erro de conexão ao gerar Galeria de Teste: " + String(err));
      })
      .finally(function () {
        if (botao) botao.disabled = false;
        if (btnGerar) btnGerar.disabled = false;
      });
  }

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

  if (btnGerar) {
    btnGerar.addEventListener("click", function () {
      dispararGeracao({}, btnGerar);
    });
  }

  document.querySelectorAll("[data-regerar-perfil]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      dispararGeracao({ perfil: btn.getAttribute("data-regerar-perfil") }, btn);
    });
  });

  document.querySelectorAll("[data-regerar-celula]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      dispararGeracao(
        {
          perfil: btn.getAttribute("data-perfil"),
          dna: btn.getAttribute("data-dna"),
        },
        btn
      );
    });
  });

  window.addEventListener("resize", recalcularEscalasDesktop);
  recalcularEscalasDesktop();

  var prontos = Number(raiz.getAttribute("data-total-prontos") || "0");
  var total = Number(raiz.getAttribute("data-total-celulas") || "12");
  if (prontos < total) {
    dispararGeracao({}, btnGerar);
  }
})();

(function () {
  "use strict";

  var raiz = document.getElementById("galeria-raiz");
  var btnGerarTopo = document.getElementById("btn-gerar-topo");
  var feedbackEl = document.getElementById("galeria-feedback");
  if (!raiz) return;

  var estado = {
    dna: raiz.getAttribute("data-dna-topo") || "clean",
    perfil: raiz.getAttribute("data-perfil-topo") || "teste-ideal",
    carregado: Number(raiz.getAttribute("data-topo-prontos") || "0") >= 8,
  };

  function mostrarFeedback(tipo, texto) {
    if (!feedbackEl) return;
    feedbackEl.className = "alert " + (tipo === "erro" ? "alert-err" : tipo === "warn" ? "alert-warn" : "alert-ok");
    feedbackEl.textContent = texto;
    feedbackEl.style.display = "block";
  }

  function recalcularEscalas() {
    document.querySelectorAll("#painel-aba-topo .dna-frame-shell.mode-desktop").forEach(function (shell) {
      var largura = shell.clientWidth;
      if (!largura) return;
      var escala = Math.max(0.24, Math.min(0.6, largura / 1440));
      shell.style.setProperty("--frame-scale", escala.toFixed(4));
    });
  }

  function atualizarCardTopo(cel) {
    var sel = '[data-topo-card-tipo="' + cel.tipo + '"][data-topo-card-var="' + cel.variante + '"]';
    var card = document.querySelector(sel);
    if (!card) return;

    var fbBadge = card.querySelector("[data-topo-fallback-badge]");
    if (fbBadge) {
      fbBadge.classList.toggle("is-hidden", !cel.rebaixado);
      if (cel.rebaixado) {
        fbBadge.textContent = "Rebaixado → " + cel.variante_efetiva;
      }
    }

    var metrics = card.querySelector("[data-topo-metrics]");
    if (metrics) {
      metrics.textContent = "";
      var itens =
        cel.tipo === "header"
          ? ["CSS " + cel.css_kb, "Família: " + cel.familia_layout, "CTAs: " + cel.ctas_count]
          : ["CSS " + cel.css_kb, "Capa " + cel.hero_dimensoes, "Efetivo: " + cel.variante_efetiva];
      itens.forEach(function (txt, idx) {
        if (idx > 0) {
          var sep = document.createElement("span");
          sep.textContent = "·";
          metrics.appendChild(sep);
        }
        var sp = document.createElement("span");
        sp.className = "mono";
        sp.textContent = txt;
        metrics.appendChild(sp);
      });
    }

    var openLink = card.querySelector("[data-topo-open-link]");
    if (openLink) openLink.href = cel.url;

    var shell = card.querySelector("[data-frame-shell]");
    if (shell) {
      shell.textContent = "";
      var iframe = document.createElement("iframe");
      iframe.className = "dna-iframe";
      iframe.src = cel.url + "?t=" + Date.now();
      iframe.title = cel.tipo + " " + cel.variante_nome;
      shell.appendChild(iframe);
    }
  }

  function gerarTopo(payload, botao) {
    if (botao) botao.disabled = true;
    if (btnGerarTopo) btnGerarTopo.disabled = true;
    var corpo = Object.assign({ dna: estado.dna, perfil: estado.perfil }, payload || {});
    mostrarFeedback(
      "warn",
      "Compilando peças de Topo (" + corpo.dna + " · " + corpo.perfil + ") com 0 tokens de IA..."
    );

    fetch("/api/galeria-teste/gerar-topo", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(corpo),
    })
      .then(function (resp) {
        return resp.json().then(function (data) { return { ok: resp.ok, data: data }; });
      })
      .then(function (res) {
        if (!res.ok || !res.data.ok) {
          mostrarFeedback("erro", (res.data && res.data.erro) || "Falha ao gerar peças de Topo.");
          return;
        }
        (res.data.celulas || []).forEach(atualizarCardTopo);
        recalcularEscalas();
        mostrarFeedback("ok", res.data.resumo || "Peças de Topo atualizadas.");
      })
      .catch(function (err) {
        mostrarFeedback("erro", "Erro de conexão ao gerar Topo: " + String(err));
      })
      .finally(function () {
        if (botao) botao.disabled = false;
        if (btnGerarTopo) btnGerarTopo.disabled = false;
      });
  }

  document.querySelectorAll("[data-topo-dna]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      estado.dna = btn.getAttribute("data-topo-dna") || "clean";
      document.querySelectorAll("[data-topo-dna]").forEach(function (b) {
        b.classList.toggle("ativo", b === btn);
      });
      gerarTopo({}, btn);
    });
  });

  document.querySelectorAll("[data-topo-perfil]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      estado.perfil = btn.getAttribute("data-topo-perfil") || "teste-ideal";
      document.querySelectorAll("[data-topo-perfil]").forEach(function (b) {
        b.classList.toggle("ativo", b === btn);
      });
      gerarTopo({}, btn);
    });
  });

  if (btnGerarTopo) {
    btnGerarTopo.addEventListener("click", function () {
      gerarTopo({}, btnGerarTopo);
    });
  }

  document.querySelectorAll("[data-regerar-topo-tipo]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      gerarTopo({ tipo: btn.getAttribute("data-regerar-topo-tipo") }, btn);
    });
  });

  document.querySelectorAll("[data-regerar-topo-celula]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      gerarTopo(
        { tipo: btn.getAttribute("data-tipo"), variante: btn.getAttribute("data-variante") },
        btn
      );
    });
  });

  document.addEventListener("sgs:galeria-aba", function (ev) {
    var aba = ev && ev.detail ? ev.detail.aba : "";
    if (aba === "topo") {
      recalcularEscalas();
      if (!estado.carregado) {
        estado.carregado = true;
        gerarTopo({}, btnGerarTopo);
      }
    }
  });

  var params = new URLSearchParams(window.location.search || "");
  if (params.get("aba") === "topo" && !estado.carregado) {
    estado.carregado = true;
    gerarTopo({}, btnGerarTopo);
  }
})();

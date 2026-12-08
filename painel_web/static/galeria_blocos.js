(function () {
  "use strict";

  var raiz = document.getElementById("galeria-raiz");
  var btnGerarBlocos = document.getElementById("btn-gerar-blocos");
  var feedbackEl = document.getElementById("galeria-feedback");
  if (!raiz) return;

  var estado = {
    dna: raiz.getAttribute("data-dna-blocos") || "clean",
    perfil: raiz.getAttribute("data-perfil-blocos") || "teste-texturizado",
    filtroCat: "todas",
    carregado: Number(raiz.getAttribute("data-blocos-prontos") || "0") >= 16,
  };

  function mostrarFeedback(tipo, texto) {
    if (!feedbackEl) return;
    feedbackEl.className = "alert " + (tipo === "erro" ? "alert-err" : tipo === "warn" ? "alert-warn" : "alert-ok");
    feedbackEl.textContent = texto;
    feedbackEl.style.display = "block";
  }

  function recalcularEscalas() {
    document.querySelectorAll("#painel-aba-blocos .dna-frame-shell.mode-desktop").forEach(function (shell) {
      var largura = shell.clientWidth;
      if (!largura) return;
      var escala = Math.max(0.24, Math.min(0.6, largura / 1440));
      shell.style.setProperty("--frame-scale", escala.toFixed(4));
    });
  }

  function aplicarFiltroCategoria(cat) {
    estado.filtroCat = cat || "todas";
    document.querySelectorAll("[data-blocos-cat-filter]").forEach(function (btn) {
      btn.classList.toggle("ativo", btn.getAttribute("data-blocos-cat-filter") === estado.filtroCat);
    });
    document.querySelectorAll("[data-blocos-cat-sec]").forEach(function (sec) {
      var id = sec.getAttribute("data-blocos-cat-sec");
      var visivel = estado.filtroCat === "todas" || estado.filtroCat === id;
      sec.classList.toggle("is-hidden", !visivel);
    });
    recalcularEscalas();
  }

  function atualizarCardBloco(cel) {
    var sel = '[data-bloco-card-cat="' + cel.categoria + '"][data-bloco-card-var="' + cel.variante + '"]';
    var card = document.querySelector(sel);
    if (!card) return;

    var metrics = card.querySelector("[data-bloco-metrics]");
    if (metrics) {
      metrics.textContent = "";
      var itens = ["CSS " + cel.css_kb, "Família: " + cel.familia_layout];
      if (cel.categoria === "galeria") {
        itens.push(String(cel.fotos_galeria || 0) + " fotos");
      } else {
        itens.push("CTAs: " + cel.ctas_count);
      }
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

    var ancora = cel.ancora || "";
    var urlComCache = (cel.url || "") + "?t=" + Date.now() + ancora;
    var openLink = card.querySelector("[data-bloco-open-link]");
    if (openLink) openLink.href = cel.url_ancora || urlComCache;

    var shell = card.querySelector("[data-frame-shell]");
    if (shell) {
      shell.textContent = "";
      var iframe = document.createElement("iframe");
      iframe.className = "dna-iframe";
      iframe.src = urlComCache;
      iframe.title = cel.categoria + " — " + cel.variante_nome;
      shell.appendChild(iframe);
    }
  }

  function gerarBlocos(payload, botao) {
    if (botao) botao.disabled = true;
    if (btnGerarBlocos) btnGerarBlocos.disabled = true;
    var corpo = Object.assign({ dna: estado.dna, perfil: estado.perfil }, payload || {});
    mostrarFeedback(
      "warn",
      "Compilando blocos de corpo (" + corpo.dna + " · " + corpo.perfil + ") com 0 tokens de IA..."
    );

    fetch("/api/galeria-teste/gerar-blocos", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(corpo),
    })
      .then(function (resp) {
        return resp.json().then(function (data) { return { ok: resp.ok, data: data }; });
      })
      .then(function (res) {
        if (!res.ok || !res.data.ok) {
          mostrarFeedback("erro", (res.data && res.data.erro) || "Falha ao gerar blocos de corpo.");
          return;
        }
        (res.data.celulas || []).forEach(atualizarCardBloco);
        recalcularEscalas();
        mostrarFeedback("ok", res.data.resumo || "Blocos de corpo atualizados.");
      })
      .catch(function (err) {
        mostrarFeedback("erro", "Erro de conexão ao gerar blocos: " + String(err));
      })
      .finally(function () {
        if (botao) botao.disabled = false;
        if (btnGerarBlocos) btnGerarBlocos.disabled = false;
      });
  }

  document.querySelectorAll("[data-blocos-dna]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      estado.dna = btn.getAttribute("data-blocos-dna") || "clean";
      document.querySelectorAll("[data-blocos-dna]").forEach(function (b) {
        b.classList.toggle("ativo", b === btn);
      });
      var payload = estado.filtroCat !== "todas" ? { categoria: estado.filtroCat } : {};
      gerarBlocos(payload, btn);
    });
  });

  document.querySelectorAll("[data-blocos-perfil]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      estado.perfil = btn.getAttribute("data-blocos-perfil") || "teste-texturizado";
      document.querySelectorAll("[data-blocos-perfil]").forEach(function (b) {
        b.classList.toggle("ativo", b === btn);
      });
      var payload = estado.filtroCat !== "todas" ? { categoria: estado.filtroCat } : {};
      gerarBlocos(payload, btn);
    });
  });

  document.querySelectorAll("[data-blocos-cat-filter]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      aplicarFiltroCategoria(btn.getAttribute("data-blocos-cat-filter") || "todas");
    });
  });

  if (btnGerarBlocos) {
    btnGerarBlocos.addEventListener("click", function () {
      var payload = estado.filtroCat !== "todas" ? { categoria: estado.filtroCat } : {};
      gerarBlocos(payload, btnGerarBlocos);
    });
  }

  document.querySelectorAll("[data-regerar-bloco-cat]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      gerarBlocos({ categoria: btn.getAttribute("data-regerar-bloco-cat") }, btn);
    });
  });

  document.querySelectorAll("[data-regerar-bloco-celula]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      gerarBlocos(
        { categoria: btn.getAttribute("data-cat"), variante: btn.getAttribute("data-variante") },
        btn
      );
    });
  });

  document.addEventListener("sgs:galeria-aba", function (ev) {
    var aba = ev && ev.detail ? ev.detail.aba : "";
    if (aba === "blocos") {
      recalcularEscalas();
      if (!estado.carregado) {
        estado.carregado = true;
        gerarBlocos({}, btnGerarBlocos);
      }
    }
  });

  var params = new URLSearchParams(window.location.search || "");
  if (params.get("aba") === "blocos" && !estado.carregado) {
    estado.carregado = true;
    gerarBlocos({}, btnGerarBlocos);
  }
})();

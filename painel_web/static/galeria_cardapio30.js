(function () {
  "use strict";

  var raiz = document.getElementById("galeria-raiz");
  var gridEl = document.getElementById("c30-galeria-grid");
  var btnGerar = document.getElementById("btn-gerar-cardapio30");
  var btnNovoLote = document.getElementById("c30-btn-novo-lote");
  var btnVerProibidos = document.getElementById("c30-btn-ver-proibidos");
  var proibidosPanel = document.getElementById("c30-proibidos-panel");
  var proibidosLista = document.getElementById("c30-proibidos-lista");
  var proibidosCount = document.getElementById("c30-proibidos-count");
  var seedLabel = document.getElementById("c30-seed-label");
  var faixaLabel = document.getElementById("c30-faixa-label");
  var feedbackEl = document.getElementById("galeria-feedback");
  if (!raiz || !gridEl) return;

  var estado = {
    perfil: "teste-ideal",
    pagina: 1,
    baseSeed: 1001,
    viewport: "desktop",
    carregado: false,
    carregando: false,
  };

  function mostrarFeedback(tipo, texto) {
    if (!feedbackEl) return;
    feedbackEl.className = "alert " + (tipo === "erro" ? "alert-err" : tipo === "warn" ? "alert-warn" : "alert-ok");
    feedbackEl.textContent = texto;
    feedbackEl.style.display = "block";
  }

  function urlSegura(url) {
    return typeof url === "string" && url.charAt(0) === "/" && url.indexOf("//") !== 0 ? url : "/";
  }

  function recalcularEscalas() {
    gridEl.querySelectorAll(".dna-frame-shell.mode-desktop").forEach(function (shell) {
      var largura = shell.clientWidth;
      if (!largura) return;
      var escala = Math.max(0.24, Math.min(0.6, largura / 1440));
      shell.style.setProperty("--frame-scale", escala.toFixed(4));
    });
  }

  function atualizarPaginadores() {
    document.querySelectorAll("[data-c30-page]").forEach(function (btn) {
      btn.classList.toggle("ativo", Number(btn.getAttribute("data-c30-page")) === estado.pagina);
    });
    document.querySelectorAll('[data-c30-nav="prev"]').forEach(function (btn) {
      btn.disabled = estado.pagina <= 1 || estado.carregando;
    });
    document.querySelectorAll('[data-c30-nav="next"]').forEach(function (btn) {
      btn.disabled = estado.pagina >= 5 || estado.carregando;
    });
    if (seedLabel) seedLabel.textContent = "#" + String(estado.baseSeed);
    if (faixaLabel) {
      var ini = (estado.pagina - 1) * 6 + 1;
      var fim = estado.pagina * 6;
      faixaLabel.textContent = "Mostrando " + ini + "–" + fim + " de 30";
    }
  }

  function criarCard(item) {
    var card = document.createElement("article");
    card.className = "dna-card";
    card.setAttribute("data-c30-card", String(item.indice));

    var head = document.createElement("header");
    head.className = "dna-card-head";

    var info = document.createElement("div");
    info.className = "dna-card-info";

    var titleRow = document.createElement("div");
    titleRow.className = "dna-card-title-row";

    var title = document.createElement("strong");
    title.textContent = "#" + item.indice + " · " + (item.dna_nome || item.dna);
    titleRow.appendChild(title);

    var tag = document.createElement("span");
    tag.className = "dna-scheme-tag " + (item.esquema === "dark" ? "dark" : "light");
    tag.textContent = item.esquema === "dark" ? "Escuro" : "Claro";
    titleRow.appendChild(tag);

    var ordemTag = document.createElement("span");
    ordemTag.className = "topo-guard-tag mono";
    ordemTag.textContent = "Ordem " + (item.ordem || "A") + " · Seed " + item.seed;
    titleRow.appendChild(ordemTag);

    var sub = document.createElement("span");
    sub.className = "dna-font-sub";
    var bl = item.blocos || {};
    sub.textContent =
      (bl.header ? bl.header.nome : "") +
      " · " +
      (bl.hero ? bl.hero.nome : "") +
      " · " +
      (bl.servicos ? bl.servicos.nome : "") +
      " · " +
      (bl.galeria ? bl.galeria.nome : "");

    info.appendChild(titleRow);
    info.appendChild(sub);
    head.appendChild(info);
    card.appendChild(head);

    var metrics = document.createElement("div");
    metrics.className = "dna-metrics";
    var itensMet = [
      "CSS " + (item.css_kb || "—"),
      "Aval.: " + (bl.avaliacoes ? bl.avaliacoes.nome : "—"),
      "Qualif.: " + (bl.qualificador ? bl.qualificador.nome : "—"),
      "Rodapé: " + (bl.rodape ? bl.rodape.nome : "—"),
    ];
    itensMet.forEach(function (txt, idx) {
      if (idx > 0) {
        var sep = document.createElement("span");
        sep.textContent = "·";
        metrics.appendChild(sep);
      }
      var sp = document.createElement("span");
      sp.className = idx === 0 ? "mono" : "";
      sp.textContent = txt;
      metrics.appendChild(sp);
    });
    card.appendChild(metrics);

    var shell = document.createElement("div");
    shell.className = "dna-frame-shell " + (estado.viewport === "mobile" ? "mode-mobile" : "mode-desktop");
    shell.setAttribute("data-frame-shell", "");
    var iframe = document.createElement("iframe");
    iframe.className = "dna-iframe";
    iframe.loading = "lazy";
    iframe.src = urlSegura(item.url) + "?t=" + Date.now();
    iframe.title = "Cardápio #" + item.indice + " — " + (item.dna_nome || item.dna);
    shell.appendChild(iframe);
    card.appendChild(shell);

    var foot = document.createElement("footer");
    foot.className = "dna-card-foot";

    var openLink = document.createElement("a");
    openLink.className = "btn btn-sm";
    openLink.href = urlSegura(item.url);
    openLink.target = "_blank";
    openLink.rel = "noopener noreferrer";
    openLink.textContent = "Abrir tela cheia";
    foot.appendChild(openLink);

    var btnBanir = document.createElement("button");
    btnBanir.type = "button";
    btnBanir.className = "btn btn-sm btn-danger-soft";
    btnBanir.textContent = "Banir combinação";
    btnBanir.addEventListener("click", function () {
      banirCombinacao(item, card, btnBanir);
    });
    foot.appendChild(btnBanir);

    card.appendChild(foot);
    return card;
  }

  function banirCombinacao(item, cardEl, btnEl) {
    btnEl.disabled = true;
    var bl = item.blocos || {};
    var payload = {
      dna: item.dna,
      hero: bl.hero ? bl.hero.id : "",
      servicos: bl.servicos ? bl.servicos.id : "",
      galeria: bl.galeria ? bl.galeria.id : "",
      motivo: "Banido na Folha de 30 (card #" + item.indice + ")",
    };
    fetch("/api/galeria-teste/banir-combinacao", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    })
      .then(function (resp) {
        return resp.json().then(function (data) { return { ok: resp.ok, data: data }; });
      })
      .then(function (res) {
        if (!res.ok || !res.data.ok) {
          btnEl.disabled = false;
          mostrarFeedback("erro", (res.data && res.data.erro) || "Não foi possível banir a combinação.");
          return;
        }
        btnEl.textContent = "Banida";
        cardEl.classList.add("dna-card-banned");
        if (proibidosCount) proibidosCount.textContent = String(res.data.total_proibidos || 0);
        mostrarFeedback("ok", res.data.resumo || "Combinação banida com sucesso.");
        if (proibidosPanel && !proibidosPanel.classList.contains("is-hidden")) {
          carregarListaProibidos();
        }
      })
      .catch(function (err) {
        btnEl.disabled = false;
        mostrarFeedback("erro", "Erro ao banir combinação: " + String(err));
      });
  }

  function carregarListaProibidos() {
    if (!proibidosLista) return;
    proibidosLista.textContent = "Carregando regras banidas...";
    fetch("/api/galeria-teste/proibidos")
      .then(function (resp) { return resp.json(); })
      .then(function (data) {
        proibidosLista.textContent = "";
        var itens = (data && data.proibidos) || [];
        if (proibidosCount) proibidosCount.textContent = String(itens.length);
        if (!itens.length) {
          var p = document.createElement("p");
          p.className = "field-hint";
          p.style.margin = "0";
          p.textContent = "Nenhuma combinação banida ainda.";
          proibidosLista.appendChild(p);
          return;
        }
        itens.forEach(function (regra) {
          var row = document.createElement("div");
          row.className = "proibido-item";

          var desc = document.createElement("div");
          var partes = [];
          ["dna", "header", "hero", "servicos", "galeria", "avaliacoes", "qualificador", "rodape", "ordem"].forEach(function (k) {
            if (regra[k]) partes.push(k + "=" + regra[k]);
          });
          var code = document.createElement("span");
          code.className = "mono";
          code.textContent = partes.join(" · ");
          desc.appendChild(code);

          var btnRem = document.createElement("button");
          btnRem.type = "button";
          btnRem.className = "btn btn-sm";
          btnRem.textContent = "Remover";
          btnRem.addEventListener("click", function () {
            fetch("/api/galeria-teste/proibidos/" + encodeURIComponent(regra.id), { method: "DELETE" })
              .then(function () { carregarListaProibidos(); });
          });

          row.appendChild(desc);
          row.appendChild(btnRem);
          proibidosLista.appendChild(row);
        });
      })
      .catch(function () {
        proibidosLista.textContent = "Não foi possível carregar as combinações banidas.";
      });
  }

  function carregarPagina(pagina, force) {
    if (estado.carregando) return;
    estado.pagina = Math.max(1, Math.min(5, Number(pagina) || 1));
    estado.carregando = true;
    atualizarPaginadores();
    if (btnGerar) btnGerar.disabled = true;
    if (btnNovoLote) btnNovoLote.disabled = true;

    mostrarFeedback(
      "warn",
      "Compilando página " + estado.pagina + "/5 (6 previews · lote #" + estado.baseSeed + ") com 0 tokens de IA..."
    );

    fetch("/api/galeria-teste/cardapio-30", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        perfil: estado.perfil,
        pagina: estado.pagina,
        base_seed: estado.baseSeed,
        force: Boolean(force),
      }),
    })
      .then(function (resp) {
        return resp.json().then(function (data) { return { ok: resp.ok, data: data }; });
      })
      .then(function (res) {
        if (!res.ok || !res.data.ok) {
          mostrarFeedback("erro", (res.data && res.data.erro) || "Falha ao gerar página do Cardápio de 30.");
          return;
        }
        estado.carregado = true;
        if (proibidosCount && typeof res.data.total_proibidos === "number") {
          proibidosCount.textContent = String(res.data.total_proibidos);
        }
        gridEl.textContent = "";
        (res.data.cards || []).forEach(function (item) {
          gridEl.appendChild(criarCard(item));
        });
        recalcularEscalas();
        mostrarFeedback("ok", res.data.resumo || "Página carregada.");
      })
      .catch(function (err) {
        mostrarFeedback("erro", "Erro de conexão no Cardápio de 30: " + String(err));
      })
      .finally(function () {
        estado.carregando = false;
        if (btnGerar) btnGerar.disabled = false;
        if (btnNovoLote) btnNovoLote.disabled = false;
        atualizarPaginadores();
      });
  }

  document.querySelectorAll("[data-c30-page]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      carregarPagina(Number(btn.getAttribute("data-c30-page") || "1"), false);
    });
  });

  document.querySelectorAll("[data-c30-nav]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var dir = btn.getAttribute("data-c30-nav") === "prev" ? -1 : 1;
      carregarPagina(estado.pagina + dir, false);
    });
  });

  document.querySelectorAll("[data-c30-perfil]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      estado.perfil = btn.getAttribute("data-c30-perfil") || "teste-ideal";
      document.querySelectorAll("[data-c30-perfil]").forEach(function (b) {
        b.classList.toggle("ativo", b === btn);
      });
      carregarPagina(1, false);
    });
  });

  if (btnGerar) {
    btnGerar.addEventListener("click", function () {
      carregarPagina(estado.pagina, true);
    });
  }

  if (btnNovoLote) {
    btnNovoLote.addEventListener("click", function () {
      estado.baseSeed = Math.floor(10000 + Math.random() * 890000);
      carregarPagina(1, false);
    });
  }

  if (btnVerProibidos && proibidosPanel) {
    btnVerProibidos.addEventListener("click", function () {
      var abrindo = proibidosPanel.classList.contains("is-hidden");
      proibidosPanel.classList.toggle("is-hidden", !abrindo);
      btnVerProibidos.setAttribute("aria-expanded", abrindo ? "true" : "false");
      if (abrindo) carregarListaProibidos();
    });
  }

  document.addEventListener("sgs:galeria-viewport", function (ev) {
    estado.viewport = ev && ev.detail && ev.detail.viewport === "mobile" ? "mobile" : "desktop";
    recalcularEscalas();
  });

  document.addEventListener("sgs:galeria-aba", function (ev) {
    if (ev && ev.detail && ev.detail.aba === "cardapio30") {
      recalcularEscalas();
      if (!estado.carregado) {
        carregarPagina(1, false);
      }
    }
  });

  var params = new URLSearchParams(window.location.search || "");
  if (params.get("aba") === "cardapio30" && !estado.carregado) {
    carregarPagina(1, false);
  }
})();

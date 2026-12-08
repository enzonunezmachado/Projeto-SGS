(function () {
  "use strict";

  var raiz = document.getElementById("c30c-raiz");
  var gridEl = document.getElementById("c30c-grid");
  var feedbackEl = document.getElementById("c30c-feedback");
  var seedLabel = document.getElementById("c30c-seed-label");
  var faixaLabel = document.getElementById("c30c-faixa-label");
  var btnNovoLote = document.getElementById("btn-c30c-novo-lote");
  var btnRegerar = document.getElementById("btn-c30c-regerar");
  var btnGerarIa = document.getElementById("btn-c30c-gerar-ia");
  var boxSemCache = document.getElementById("c30c-sem-cache");
  if (!raiz || !gridEl) return;

  var slug = raiz.getAttribute("data-slug") || "";
  var estado = {
    pagina: Number(raiz.getAttribute("data-pagina") || "1") || 1,
    baseSeed: Number(raiz.getAttribute("data-seed") || "1001") || 1001,
    temCache: raiz.getAttribute("data-tem-cache") === "1",
    viewport: "desktop",
    carregando: false,
    escolhendo: false,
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

  function aplicarViewport(vp) {
    estado.viewport = vp === "mobile" ? "mobile" : "desktop";
    document.querySelectorAll("[data-c30c-vp]").forEach(function (btn) {
      btn.classList.toggle("ativo", btn.getAttribute("data-c30c-vp") === estado.viewport);
    });
    gridEl.querySelectorAll("[data-frame-shell]").forEach(function (shell) {
      shell.classList.toggle("mode-desktop", estado.viewport === "desktop");
      shell.classList.toggle("mode-mobile", estado.viewport === "mobile");
    });
    if (estado.viewport === "desktop") recalcularEscalas();
  }

  function atualizarPaginadores() {
    document.querySelectorAll("[data-c30c-page]").forEach(function (btn) {
      btn.classList.toggle("ativo", Number(btn.getAttribute("data-c30c-page")) === estado.pagina);
      btn.disabled = estado.carregando || estado.escolhendo;
    });
    document.querySelectorAll('[data-c30c-nav="prev"]').forEach(function (btn) {
      btn.disabled = estado.pagina <= 1 || estado.carregando || estado.escolhendo;
    });
    document.querySelectorAll('[data-c30c-nav="next"]').forEach(function (btn) {
      btn.disabled = estado.pagina >= 5 || estado.carregando || estado.escolhendo;
    });
    if (seedLabel) seedLabel.textContent = "#" + String(estado.baseSeed);
    if (faixaLabel) {
      var ini = (estado.pagina - 1) * 6 + 1;
      var fim = estado.pagina * 6;
      faixaLabel.textContent = "Mostrando " + ini + "–" + fim + " de 30";
    }
  }

  function escolherCard(item, btnEl) {
    if (estado.escolhendo) return;
    estado.escolhendo = true;
    btnEl.disabled = true;
    btnEl.textContent = "Travando modelo...";
    atualizarPaginadores();
    mostrarFeedback(
      "warn",
      "Travando Modelo #" + item.indice + " (" + (item.dna_nome || item.dna) + "), compilando site definitivo e limpando os outros 29..."
    );

    fetch("/api/clientes/" + encodeURIComponent(slug) + "/cardapio-30/escolher", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ indice: item.indice, base_seed: estado.baseSeed }),
    })
      .then(function (resp) {
        return resp.json().then(function (data) { return { ok: resp.ok, data: data }; });
      })
      .then(function (res) {
        if (!res.ok || !res.data.ok) {
          estado.escolhendo = false;
          btnEl.disabled = false;
          btnEl.textContent = "Escolher este";
          atualizarPaginadores();
          mostrarFeedback("erro", (res.data && res.data.erro) || "Falha ao travar o modelo escolhido.");
          return;
        }
        mostrarFeedback("ok", res.data.resumo || "Modelo travado! Redirecionando...");
        var destino = urlSegura(res.data.redirect_url || ("/clientes/" + encodeURIComponent(slug)));
        window.location.assign(destino);
      })
      .catch(function (err) {
        estado.escolhendo = false;
        btnEl.disabled = false;
        btnEl.textContent = "Escolher este";
        atualizarPaginadores();
        mostrarFeedback("erro", "Erro de conexão ao escolher modelo: " + String(err));
      });
  }

  function criarCard(item) {
    var card = document.createElement("article");
    card.className = "dna-card";
    card.setAttribute("data-c30c-card", String(item.indice));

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
    iframe.title = "Preview #" + item.indice + " — " + (item.dna_nome || item.dna);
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

    var btnEscolher = document.createElement("button");
    btnEscolher.type = "button";
    btnEscolher.className = "btn btn-primary btn-sm";
    btnEscolher.textContent = "Escolher este";
    btnEscolher.addEventListener("click", function () {
      escolherCard(item, btnEscolher);
    });
    foot.appendChild(btnEscolher);

    card.appendChild(foot);
    return card;
  }

  function carregarPagina(pagina, force) {
    if (estado.carregando || estado.escolhendo) return;
    estado.pagina = Math.max(1, Math.min(5, Number(pagina) || 1));
    estado.carregando = true;
    atualizarPaginadores();
    if (btnNovoLote) btnNovoLote.disabled = true;
    if (btnRegerar) btnRegerar.disabled = true;

    mostrarFeedback(
      "warn",
      "Compilando página " + estado.pagina + "/5 (6 previews · lote #" + estado.baseSeed + ") com 0 tokens de IA..."
    );

    fetch("/api/clientes/" + encodeURIComponent(slug) + "/cardapio-30", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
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
          mostrarFeedback("erro", (res.data && res.data.erro) || "Falha ao carregar Cardápio de 30.");
          return;
        }
        estado.temCache = true;
        if (boxSemCache) boxSemCache.classList.add("is-hidden");
        gridEl.textContent = "";
        (res.data.cards || []).forEach(function (item) {
          gridEl.appendChild(criarCard(item));
        });
        recalcularEscalas();
        mostrarFeedback("ok", res.data.resumo || "Página pronta.");
      })
      .catch(function (err) {
        mostrarFeedback("erro", "Erro de conexão ao gerar Cardápio de 30: " + String(err));
      })
      .finally(function () {
        estado.carregando = false;
        if (btnNovoLote) btnNovoLote.disabled = false;
        if (btnRegerar) btnRegerar.disabled = false;
        atualizarPaginadores();
      });
  }

  document.querySelectorAll("[data-c30c-vp]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      aplicarViewport(btn.getAttribute("data-c30c-vp") || "desktop");
    });
  });

  document.querySelectorAll("[data-c30c-page]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      carregarPagina(Number(btn.getAttribute("data-c30c-page") || "1"), false);
    });
  });

  document.querySelectorAll("[data-c30c-nav]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var dir = btn.getAttribute("data-c30c-nav") === "prev" ? -1 : 1;
      carregarPagina(estado.pagina + dir, false);
    });
  });

  if (btnNovoLote) {
    btnNovoLote.addEventListener("click", function () {
      estado.baseSeed = Math.floor(10000 + Math.random() * 890000);
      carregarPagina(1, false);
    });
  }

  if (btnRegerar) {
    btnRegerar.addEventListener("click", function () {
      carregarPagina(estado.pagina, true);
    });
  }

  if (btnGerarIa) {
    btnGerarIa.addEventListener("click", function () {
      btnGerarIa.disabled = true;
      btnGerarIa.textContent = "Gerando textos com IA...";
      mostrarFeedback("warn", "Gerando textos com IA (1 chamada) e salvando no cache...");
      fetch("/api/clientes/" + encodeURIComponent(slug) + "/gerar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ usar_ia: true }),
      })
        .then(function (resp) {
          return resp.json().then(function (data) { return { ok: resp.ok, data: data }; });
        })
        .then(function (res) {
          if (!res.ok || !res.data.ok) {
            btnGerarIa.disabled = false;
            btnGerarIa.textContent = "Gerar textos com IA agora (1 chamada)";
            mostrarFeedback("erro", (res.data && res.data.erro) || "Falha ao gerar textos com IA.");
            return;
          }
          estado.temCache = true;
          if (boxSemCache) boxSemCache.classList.add("is-hidden");
          carregarPagina(1, false);
        })
        .catch(function (err) {
          btnGerarIa.disabled = false;
          btnGerarIa.textContent = "Gerar textos com IA agora (1 chamada)";
          mostrarFeedback("erro", "Erro ao gerar textos: " + String(err));
        });
    });
  }

  window.addEventListener("resize", recalcularEscalas);
  atualizarPaginadores();
  if (estado.temCache) {
    carregarPagina(estado.pagina, false);
  }
})();

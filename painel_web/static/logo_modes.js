(function () {
  "use strict";

  var container = document.getElementById("logo-modos-container");
  if (!container) return;
  var slug = container.getAttribute("data-slug");
  if (!slug) return;

  var salvando = false;
  var ultimoEstado = null;

  function corEscura(hex) {
    if (!hex || !/^#[0-9a-fA-F]{6}$/.test(hex)) return false;
    var r = parseInt(hex.slice(1, 3), 16);
    var g = parseInt(hex.slice(3, 5), 16);
    var b = parseInt(hex.slice(5, 7), 16);
    var lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
    return lum < 0.52;
  }

  function sincronizarCheckboxes(modoEfetivo) {
    var cbWm = document.getElementById("ed-wm");
    var cbFundo = document.getElementById("ed-manter-fundo");
    if (cbWm) cbWm.checked = modoEfetivo === "wordmark";
    if (cbFundo) cbFundo.checked = modoEfetivo === "integrar_fundo" || modoEfetivo === "selo";
  }

  function construirMiniPreview(modoId, dados) {
    var prev = document.createElement("div");
    prev.className = "lm-preview";

    var corBorda = (dados.analise && dados.analise.cor_borda_hex) || "#1E293B";
    if (modoId === "integrar_fundo") {
      prev.style.background = corBorda;
      if (corEscura(corBorda)) prev.classList.add("lm-preview-dark");
    }

    var slotLogo = document.createElement("div");
    slotLogo.className = "lm-preview-logo";
    var temLogoValida = Boolean(dados.logo_url && dados.analise && dados.analise.valida);

    if (modoId === "wordmark" || !temLogoValida) {
      var wm = document.createElement("div");
      wm.className = "lm-wordmark";
      if (modoId === "integrar_fundo" && corEscura(corBorda)) {
        wm.style.color = "#F8FAFC";
      }
      var badge = document.createElement("span");
      badge.className = "lm-wm-badge";
      var nomeEmp = (dados.nome_empresa || "Marca").trim();
      badge.textContent = nomeEmp.charAt(0).toUpperCase() || "M";
      var txt = document.createElement("span");
      txt.textContent = nomeEmp.length > 16 ? nomeEmp.slice(0, 15) + "…" : nomeEmp;
      wm.appendChild(badge);
      wm.appendChild(txt);
      slotLogo.appendChild(wm);
    } else if (modoId === "selo") {
      var selo = document.createElement("span");
      selo.className = "lm-selo";
      var imgSelo = document.createElement("img");
      imgSelo.className = "lm-preview-img";
      imgSelo.src = dados.logo_url + "?t=" + Date.now();
      imgSelo.alt = "Prévia selo";
      selo.appendChild(imgSelo);
      slotLogo.appendChild(selo);
    } else {
      var img = document.createElement("img");
      img.className = "lm-preview-img" + (modoId === "integrar_fundo" ? " lm-feathered" : "");
      img.src = dados.logo_url + "?t=" + Date.now();
      img.alt = "Prévia " + modoId;
      slotLogo.appendChild(img);
    }

    var nav = document.createElement("div");
    nav.className = "lm-nav-mock";
    for (var i = 0; i < 2; i += 1) {
      var bar = document.createElement("span");
      bar.className = "lm-bar";
      nav.appendChild(bar);
    }
    var cta = document.createElement("span");
    cta.className = "lm-cta-bar";
    nav.appendChild(cta);

    prev.appendChild(slotLogo);
    prev.appendChild(nav);
    return prev;
  }

  function renderizar(dados, mensagemFeedback, tipoFeedback) {
    ultimoEstado = dados;
    container.textContent = "";

    var head = document.createElement("div");
    head.className = "lm-head";

    var titleWrap = document.createElement("div");
    titleWrap.className = "lm-title-wrap";
    var h3 = document.createElement("h3");
    h3.className = "lm-title";
    h3.textContent = "Modo da logo no cabeçalho (1 clique — sem mudar o layout)";

    var sub = document.createElement("div");
    sub.className = "lm-sub";
    var an = dados.analise || {};
    if (an.valida) {
      if (an.cor_borda_hex) {
        var dot = document.createElement("span");
        dot.className = "lm-borda-dot";
        dot.style.background = an.cor_borda_hex;
        sub.appendChild(dot);
      }
      var info = document.createElement("span");
      info.textContent =
        "CIELAB: " +
        (an.borda_transparente ? "PNG transparente" : "borda " + (an.cor_borda_hex || "—") + " · ΔE " + an.delta_e_medio) +
        " · Recomendado: " + an.modo_recomendado +
        (dados.logo_modo === "auto" ? " (Automático ativo)" : " (Fixado manualmente)");
      sub.appendChild(info);
    } else {
      var sem = document.createElement("span");
      sem.textContent = "Sem logo de alta resolução enviada — Wordmark tipográfico recomendado automaticamente.";
      sub.appendChild(sem);
    }

    titleWrap.appendChild(h3);
    titleWrap.appendChild(sub);

    var actions = document.createElement("div");
    actions.className = "lm-head-actions";
    var btnAuto = document.createElement("button");
    btnAuto.type = "button";
    btnAuto.className = dados.logo_modo === "auto" ? "btn btn-sm btn-primary" : "btn btn-sm";
    btnAuto.textContent = dados.logo_modo === "auto" ? "Automático (ativo)" : "Usar Automático (CIELAB)";
    btnAuto.disabled = salvando;
    btnAuto.addEventListener("click", function () { salvarModo("auto"); });
    actions.appendChild(btnAuto);

    head.appendChild(titleWrap);
    head.appendChild(actions);
    container.appendChild(head);

    var grid = document.createElement("div");
    grid.className = "lm-grid";
    (dados.modos || []).forEach(function (modo) {
      var ehAtivo = dados.modo_efetivo === modo.id;
      var card = document.createElement("button");
      card.type = "button";
      card.className = "lm-card" + (ehAtivo ? " lm-ativo" : "");
      card.setAttribute("data-logo-modo-btn", modo.id);
      card.setAttribute("aria-pressed", ehAtivo ? "true" : "false");
      card.disabled = salvando;

      card.appendChild(construirMiniPreview(modo.id, dados));

      var body = document.createElement("div");
      body.className = "lm-body";

      var top = document.createElement("div");
      top.className = "lm-card-top";
      var titulo = document.createElement("span");
      titulo.className = "lm-card-title";
      titulo.textContent = modo.titulo;
      top.appendChild(titulo);

      if (ehAtivo) {
        var tagAtivo = document.createElement("span");
        tagAtivo.className = "lm-tag-ativo";
        tagAtivo.textContent = "Ativo";
        top.appendChild(tagAtivo);
      } else if (modo.recomendado) {
        var tagRec = document.createElement("span");
        tagRec.className = "lm-tag-rec";
        tagRec.textContent = "Recomendado";
        top.appendChild(tagRec);
      }

      var desc = document.createElement("span");
      desc.className = "lm-card-desc";
      desc.textContent = modo.descricao;

      body.appendChild(top);
      body.appendChild(desc);
      card.appendChild(body);

      card.addEventListener("click", function () {
        salvarModo(modo.id);
      });
      grid.appendChild(card);
    });
    container.appendChild(grid);

    if (mensagemFeedback) {
      var fb = document.createElement("div");
      fb.className = "alert lm-feedback " + (tipoFeedback === "erro" ? "alert-err" : "alert-ok");
      fb.textContent = mensagemFeedback;
      container.appendChild(fb);
    }
  }

  function salvarModo(modoId) {
    if (salvando) return;
    salvando = true;
    if (ultimoEstado) renderizar(ultimoEstado, "Salvando modo da logo...", "ok");

    fetch("/api/clientes/" + encodeURIComponent(slug) + "/logo-modo", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ logo_modo: modoId }),
    })
      .then(function (resp) {
        return resp.json().then(function (data) { return { ok: resp.ok, data: data }; });
      })
      .then(function (res) {
        salvando = false;
        if (!res.ok || !res.data.ok) {
          if (ultimoEstado) {
            renderizar(ultimoEstado, (res.data && res.data.erro) || "Falha ao salvar modo da logo.", "erro");
          }
          return;
        }
        sincronizarCheckboxes(res.data.modo_efetivo);
        carregar(res.data.resumo || "Modo de logo atualizado.");
      })
      .catch(function () {
        salvando = false;
        if (ultimoEstado) {
          renderizar(ultimoEstado, "Erro de comunicação ao salvar modo da logo.", "erro");
        }
      });
  }

  function carregar(mensagemPosCarga) {
    fetch("/api/clientes/" + encodeURIComponent(slug) + "/logo-modos")
      .then(function (resp) { return resp.ok ? resp.json() : null; })
      .then(function (data) {
        if (!data || !data.ok) return;
        renderizar(data, mensagemPosCarga || "", "ok");
      })
      .catch(function () {
        // Falha silenciosa se cliente ainda não tiver mídia pronta
      });
  }

  document.addEventListener("sgs:logo-updated", function () {
    carregar("");
  });

  carregar("");
})();

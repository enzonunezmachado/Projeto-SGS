(function () {
  "use strict";

  var painel = document.getElementById("painel-compositor-v3");
  var btnAleatorizar = document.getElementById("btn-v3-aleatorizar");
  var fbEl = document.getElementById("v3-comp-feedback");
  var badgeMotor = document.getElementById("v3-badge-motor");
  var badgeSeed = document.getElementById("v3-badge-seed");
  var statCss = document.getElementById("stat-css-kb");
  var statStatus = document.getElementById("stat-status");
  if (!painel || !btnAleatorizar) return;

  var slug = painel.getAttribute("data-slug") || "";

  function mostrarFeedback(tipo, texto) {
    if (!fbEl) return;
    fbEl.className = "alert " + (tipo === "erro" ? "alert-err" : tipo === "warn" ? "alert-warn" : "alert-ok");
    fbEl.textContent = texto;
    fbEl.style.display = "block";
  }

  function coletarTravas() {
    var travas = [];
    painel.querySelectorAll("[data-v3-trava]").forEach(function (btn) {
      if (btn.getAttribute("aria-pressed") === "true") {
        var chave = btn.getAttribute("data-v3-trava");
        if (chave) travas.push(chave);
      }
    });
    return travas;
  }

  function atualizarBotaoTrava(btn, travado) {
    btn.setAttribute("aria-pressed", travado ? "true" : "false");
    btn.textContent = travado ? "Travado" : "Livre";
    var card = btn.closest("[data-v3-slot-card]");
    if (card) card.classList.toggle("travado", travado);
  }

  function atualizarResumo(receita) {
    if (!receita) return;
    if (badgeMotor) {
      badgeMotor.textContent = "Motor v3 Modular ativo";
      badgeMotor.classList.add("v3-badge-active");
    }
    if (badgeSeed) badgeSeed.textContent = "Seed #" + String(receita.seed || "—");

    var bl = receita.blocos || {};
    var mapa = {
      dna: receita.dna_nome || receita.dna || "—",
      ordem: "Ordem " + (receita.ordem || "A"),
      header: bl.header ? bl.header.nome : "—",
      hero: bl.hero ? bl.hero.nome : "—",
      servicos: bl.servicos ? bl.servicos.nome : "—",
      galeria: bl.galeria ? bl.galeria.nome : "—",
      avaliacoes: bl.avaliacoes ? bl.avaliacoes.nome : "—",
      qualificador: bl.qualificador ? bl.qualificador.nome : "—",
      rodape: bl.rodape ? bl.rodape.nome : "—",
    };

    Object.keys(mapa).forEach(function (chave) {
      var el = painel.querySelector('[data-v3-slot-val="' + chave + '"]');
      if (el) el.textContent = mapa[chave];
    });
  }

  painel.querySelectorAll("[data-v3-trava]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var ativo = btn.getAttribute("aria-pressed") === "true";
      atualizarBotaoTrava(btn, !ativo);
    });
  });

  btnAleatorizar.addEventListener("click", function () {
    var travas = coletarTravas();
    btnAleatorizar.disabled = true;
    btnAleatorizar.textContent = "Sorteando...";
    mostrarFeedback("warn", "Sorteando nova composição v3 respeitando seus cadeados (0 tokens)...");

    fetch("/api/clientes/" + encodeURIComponent(slug) + "/aleatorizar-v3", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ travas: travas }),
    })
      .then(function (resp) {
        return resp.json().then(function (data) { return { ok: resp.ok, data: data }; });
      })
      .then(function (res) {
        if (!res.ok || !res.data.ok) {
          mostrarFeedback("erro", (res.data && res.data.erro) || "Falha ao aleatorizar composição.");
          return;
        }
        atualizarResumo(res.data.receita);
        if (res.data.build_ok && res.data.css_kb && statCss) {
          statCss.textContent = res.data.css_kb;
        }
        if (res.data.build_ok && statStatus) {
          statStatus.textContent = "Gerado";
        }
        mostrarFeedback("ok", res.data.resumo || "Composição atualizada.");
      })
      .catch(function (err) {
        mostrarFeedback("erro", "Erro de conexão ao aleatorizar: " + String(err));
      })
      .finally(function () {
        btnAleatorizar.disabled = false;
        btnAleatorizar.textContent = "Aleatorizar destravados (0 tokens)";
      });
  });
})();

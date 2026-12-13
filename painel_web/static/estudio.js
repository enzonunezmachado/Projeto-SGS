/* Fase 4 — Estúdio de Edição Pós-Venda (controles seguros, preview ao vivo e deploy) */
(function () {
  "use strict";

  var root = document.getElementById("estudio-root");
  if (!root) return;

  var slug = root.getAttribute("data-slug") || "";
  var feedbackEl = document.getElementById("est-feedback");
  var deployFeedbackEl = document.getElementById("est-deploy-feedback");
  var previewFrame = document.getElementById("est-preview-frame");
  var previewEmpty = document.getElementById("est-preview-empty");
  var viewportLabel = document.getElementById("est-viewport-label");
  var cssKbEl = document.getElementById("est-css-kb");
  var cfProjectInput = document.getElementById("est-cf-project");
  var btnSalvarPreview = document.getElementById("btn-est-salvar-preview");
  var btnPublicar = document.getElementById("btn-est-publicar");
  var btnWpp = document.getElementById("btn-est-whatsapp");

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

  /* 2. Alternador Celular (390px) / Computador (100%) */
  var vpBtns = document.querySelectorAll("[data-est-viewport]");
  vpBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var modo = btn.getAttribute("data-est-viewport") || "mobile";
      vpBtns.forEach(function (b) { b.classList.toggle("ativo", b === btn); });
      if (previewFrame) {
        previewFrame.classList.toggle("is-mobile", modo === "mobile");
        previewFrame.classList.toggle("is-desktop", modo === "desktop");
      }
      if (viewportLabel) viewportLabel.textContent = modo === "mobile" ? "390px" : "100%";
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
    picker.addEventListener("input", function () { hex.value = picker.value.toUpperCase(); });
    hex.addEventListener("input", function () {
      var v = hex.value.trim();
      if (/^#[0-9A-Fa-f]{6}$/.test(v)) picker.value = v;
    });
  });

  document.querySelectorAll("[data-clear-color]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var target = document.getElementById(btn.getAttribute("data-clear-color") || "");
      if (target) target.value = "";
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

  /* 5. Salvar e Atualizar Preview (sem chamar IA) */
  async function salvarEAtualizarPreview() {
    if (!btnSalvarPreview) return;
    btnSalvarPreview.disabled = true;
    btnSalvarPreview.textContent = "Atualizando preview...";

    var payload = {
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
        instagram_url: valor("est-instagram"),
        facebook_url: valor("est-facebook"),
        email_contato: valor("est-email"),
        modo_demonstracao: marcado("est-modo-demo"),
      },
    };

    try {
      var resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/estudio/salvar-e-gerar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      var data = await resp.json();
      if (!resp.ok || !data.ok) {
        mostrarAlerta(feedbackEl, "error", data.erro || "Não foi possível atualizar o preview.");
        return;
      }
      mostrarAlerta(feedbackEl, "ok", data.resumo || "Preview atualizado.");
      if (cssKbEl && data.css_kb) cssKbEl.textContent = "CSS: " + data.css_kb;
      if (cfProjectInput && data.cloudflare_project_name) cfProjectInput.value = data.cloudflare_project_name;
      if (previewFrame && data.preview_url) {
        previewFrame.hidden = false;
        previewFrame.src = data.preview_url;
      }
      if (previewEmpty) previewEmpty.hidden = true;
      if (window.innerWidth <= 860) ativarMobilePane("preview");
    } catch (err) {
      mostrarAlerta(feedbackEl, "error", "Falha de comunicação com o servidor local.");
    } finally {
      btnSalvarPreview.disabled = false;
      btnSalvarPreview.textContent = "Salvar e Atualizar Preview";
    }
  }

  if (btnSalvarPreview) btnSalvarPreview.addEventListener("click", salvarEAtualizarPreview);

  /* 6. Publicar Alterações no projeto Cloudflare travado */
  if (btnPublicar) {
    btnPublicar.addEventListener("click", async function () {
      btnPublicar.disabled = true;
      btnPublicar.textContent = "Publicando...";
      var projectName = (cfProjectInput ? cfProjectInput.value.trim().toLowerCase() : "") || slug;

      try {
        var resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/deploy", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ project_name: projectName, modo_subpasta: false }),
        });
        var data = await resp.json();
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
        mostrarAlerta(deployFeedbackEl, "error", "Erro ao conectar para publicar.");
      } finally {
        btnPublicar.disabled = false;
        btnPublicar.textContent = "Publicar Alterações";
      }
    });
  }
})();

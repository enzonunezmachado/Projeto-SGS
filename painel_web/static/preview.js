(function () {
  const frame = document.getElementById("preview-frame");
  const indicador = document.getElementById("viewport-indicador");
  const botoesViewport = Array.from(document.querySelectorAll("[data-viewport]"));
  const painelDeploy = document.getElementById("painel-deploy");
  const fbPrint = document.getElementById("print-feedback");
  let viewportAtual = "desktop";

  const printCtrl = window.SGSPreviewPrint && painelDeploy
    ? window.SGSPreviewPrint.iniciar({
        slug: painelDeploy.dataset.slug || "",
        iframe: frame,
        feedbackEl: fbPrint,
        getViewport: function () { return viewportAtual; },
        getOrigem: function () { return "oficial"; },
      })
    : null;

  for (const btn of botoesViewport) {
    btn.addEventListener("click", function () {
      const modo = btn.dataset.viewport === "mobile" ? "mobile" : "desktop";
      viewportAtual = modo;
      for (const b of botoesViewport) b.classList.toggle("ativo", b === btn);
      if (frame) {
        frame.classList.toggle("viewport-mobile", modo === "mobile");
        frame.classList.toggle("viewport-desktop", modo === "desktop");
      }
      if (indicador) {
        indicador.textContent = modo === "mobile" ? "Largura ativa: 390px" : "Largura ativa: 1440px";
      }
      if (printCtrl) printCtrl.atualizarDicas();
    });
  }

  const btnDeploy = document.getElementById("btn-deploy");
  const inputProjeto = document.getElementById("deploy-project-name");
  const chkSubpasta = document.getElementById("deploy-modo-subpasta");
  const urlPreview = document.getElementById("deploy-url-preview");
  const fbDeploy = document.getElementById("deploy-feedback");
  const logDeploy = document.getElementById("deploy-log");
  if (!painelDeploy || !btnDeploy) return;

  const slug = painelDeploy.dataset.slug;

  function atualizarUrlPreview() {
    if (!urlPreview) return;
    const proj = (inputProjeto && inputProjeto.value.trim()) ? inputProjeto.value.trim().toLowerCase() : slug;
    const sub = Boolean(chkSubpasta && chkSubpasta.checked);
    urlPreview.textContent = sub
      ? "Destino: https://" + proj + ".pages.dev/" + slug + "/"
      : "Destino: https://" + proj + ".pages.dev";
  }

  if (inputProjeto) inputProjeto.addEventListener("input", atualizarUrlPreview);
  if (chkSubpasta) chkSubpasta.addEventListener("change", atualizarUrlPreview);
  atualizarUrlPreview();

  function mostrarDeployAlerta(classe, texto, urlPublicada, urlPreviewExtra) {
    fbDeploy.className = "alert " + classe;
    fbDeploy.textContent = texto + " ";
    var rePages = /^https:\/\/[a-zA-Z0-9.-]+\.pages\.dev(\/[a-z0-9-]+\/?)?$/;
    if (urlPublicada && rePages.test(urlPublicada)) {
      const link = document.createElement("a");
      link.href = urlPublicada;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = urlPublicada;
      fbDeploy.appendChild(link);
    }
    if (urlPreviewExtra && urlPreviewExtra !== urlPublicada && rePages.test(urlPreviewExtra)) {
      fbDeploy.appendChild(document.createTextNode(" · Preview: "));
      const linkPrev = document.createElement("a");
      linkPrev.href = urlPreviewExtra;
      linkPrev.target = "_blank";
      linkPrev.rel = "noopener noreferrer";
      linkPrev.textContent = urlPreviewExtra;
      fbDeploy.appendChild(linkPrev);
    }
    fbDeploy.style.display = "";
  }

  btnDeploy.addEventListener("click", async function () {
    fbDeploy.style.display = "none";
    logDeploy.style.display = "none";
    btnDeploy.disabled = true;
    const textoOriginal = btnDeploy.textContent;
    btnDeploy.textContent = "Publicando...";
    const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
    const timer = controller ? setTimeout(function () { controller.abort(); }, 120000) : null;

    try {
      const resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/deploy", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller ? controller.signal : undefined,
        body: JSON.stringify({
          project_name: inputProjeto ? inputProjeto.value.trim() : slug,
          modo_subpasta: Boolean(chkSubpasta && chkSubpasta.checked),
        }),
      });
      let data = {};
      try {
        data = await resp.json();
      } catch (_parseErr) {
        data = { ok: false, erro: "Resposta inesperada do servidor (HTTP " + resp.status + ")." };
      }
      if (!resp.ok || !data.ok) {
        mostrarDeployAlerta("alert-err", data.erro || data.detail || "Falha ao publicar.", null, null);
        if (data.saida) {
          logDeploy.textContent = data.saida;
          logDeploy.style.display = "";
        }
        return;
      }
      mostrarDeployAlerta("alert-ok", "Site publicado no Cloudflare Pages:", data.deploy_url, data.preview_url);
      if (data.saida) {
        logDeploy.textContent = data.saida;
        logDeploy.style.display = "";
      }
    } catch (err) {
      const msg = err && err.name === "AbortError"
        ? "Tempo limite atingido aguardando resposta do deploy no Cloudflare Pages."
        : "Erro de comunicação ao publicar no Cloudflare Pages.";
      mostrarDeployAlerta("alert-err", msg, null, null);
    } finally {
      if (timer) clearTimeout(timer);
      btnDeploy.disabled = false;
      btnDeploy.textContent = textoOriginal;
    }
  });
})();

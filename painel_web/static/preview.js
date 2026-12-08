(function () {
  const frame = document.getElementById("preview-frame");
  const indicador = document.getElementById("viewport-indicador");
  const botoesViewport = Array.from(document.querySelectorAll("[data-viewport]"));

  for (const btn of botoesViewport) {
    btn.addEventListener("click", function () {
      const modo = btn.dataset.viewport === "mobile" ? "mobile" : "desktop";
      for (const b of botoesViewport) b.classList.toggle("ativo", b === btn);
      if (frame) {
        frame.classList.toggle("viewport-mobile", modo === "mobile");
        frame.classList.toggle("viewport-desktop", modo === "desktop");
      }
      if (indicador) {
        indicador.textContent = modo === "mobile" ? "Largura ativa: 390px" : "Largura ativa: 1440px";
      }
    });
  }

  const painelDeploy = document.getElementById("painel-deploy");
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

  function mostrarDeployAlerta(classe, texto, urlPublicada) {
    fbDeploy.className = "alert " + classe;
    fbDeploy.textContent = texto + " ";
    if (urlPublicada && /^https:\/\/[a-zA-Z0-9.-]+\.pages\.dev(\/[a-z0-9-]+\/?)?$/.test(urlPublicada)) {
      const link = document.createElement("a");
      link.href = urlPublicada;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = urlPublicada;
      fbDeploy.appendChild(link);
    }
    fbDeploy.style.display = "";
  }

  btnDeploy.addEventListener("click", async function () {
    fbDeploy.style.display = "none";
    logDeploy.style.display = "none";
    btnDeploy.disabled = true;
    const textoOriginal = btnDeploy.textContent;
    btnDeploy.textContent = "Publicando...";

    try {
      const resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/deploy", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          project_name: inputProjeto ? inputProjeto.value.trim() : slug,
          modo_subpasta: Boolean(chkSubpasta && chkSubpasta.checked),
        }),
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        mostrarDeployAlerta("alert-err", data.erro || data.detail || "Falha ao publicar.", null);
        if (data.saida) {
          logDeploy.textContent = data.saida;
          logDeploy.style.display = "";
        }
        return;
      }
      mostrarDeployAlerta("alert-ok", "Site publicado no Cloudflare Pages:", data.deploy_url);
      if (data.saida) {
        logDeploy.textContent = data.saida;
        logDeploy.style.display = "";
      }
    } catch (_err) {
      mostrarDeployAlerta("alert-err", "Erro de comunicação ao publicar no Cloudflare Pages.", null);
    } finally {
      btnDeploy.disabled = false;
      btnDeploy.textContent = textoOriginal;
    }
  });
})();

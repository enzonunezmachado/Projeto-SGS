(function () {
  const painel = document.getElementById("painel-custom-v3");
  const btnSalvar = document.getElementById("btn-custom-salvar");
  const txtCss = document.getElementById("custom-css");
  const txtHead = document.getElementById("custom-head");
  const txtBody = document.getElementById("custom-body");
  const badge = document.getElementById("custom-status-badge");
  const fb = document.getElementById("custom-feedback");
  if (!painel || !btnSalvar || !txtCss || !txtHead || !txtBody || !fb) return;

  const slug = painel.dataset.slug;

  function mostrarAlerta(classe, texto) {
    fb.className = "alert " + classe;
    fb.textContent = texto;
    fb.style.display = "";
  }

  btnSalvar.addEventListener("click", async function () {
    fb.style.display = "none";
    btnSalvar.disabled = true;
    const rotuloOriginal = btnSalvar.textContent;
    btnSalvar.textContent = "Salvando custom/...";

    try {
      const resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/custom", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          css_text: txtCss.value,
          head_html: txtHead.value,
          body_html: txtBody.value,
        }),
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        mostrarAlerta("alert-err", data.erro || "Falha ao salvar arquivos custom/.");
        return;
      }
      if (badge) {
        badge.textContent = data.ativo ? "Ativo" : "Vazio";
      }
      mostrarAlerta("alert-ok", data.resumo || "Arquivos custom/ atualizados com sucesso.");
    } catch (_err) {
      mostrarAlerta("alert-err", "Erro de comunicação com o servidor local.");
    } finally {
      btnSalvar.disabled = false;
      btnSalvar.textContent = rotuloOriginal;
    }
  });
})();

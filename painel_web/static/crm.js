(function () {
  const lista = document.getElementById("lista-clientes");
  const busca = document.getElementById("busca-clientes");
  const botoes = Array.from(document.querySelectorAll(".filter-tab"));
  const filtroVendaEl = document.getElementById("filtro-venda");
  const fb = document.getElementById("crm-feedback");

  const cardTotal = document.getElementById("crm-total");
  const cardEnviados = document.getElementById("crm-enviados");
  const cardResp = document.getElementById("crm-respondeu-bem");
  const cardVendidos = document.getElementById("crm-vendidos");
  const cardFat = document.getElementById("crm-faturamento");

  let filtroStatus = "todos";

  function mostrarAlerta(tipo, texto) {
    if (!fb) return;
    fb.className = "alert " + tipo;
    fb.textContent = texto;
    fb.style.display = "";
  }

  function atualizarCards(resumo) {
    if (!resumo) return;
    if (cardTotal) cardTotal.textContent = String(resumo.total);
    if (cardEnviados) cardEnviados.textContent = String(resumo.enviado);
    if (cardResp) cardResp.textContent = String(resumo.respondeu_bem);
    if (cardVendidos) cardVendidos.textContent = String(resumo.vendido);
    if (cardFat) cardFat.textContent = resumo.faturamento_fechado_fmt || "R$ 0,00";
  }

  function aplicarFiltros() {
    if (!lista) return;
    const linhas = Array.from(lista.querySelectorAll("tr"));
    const termo = busca ? busca.value.trim().toLowerCase() : "";
    const vendaAlvo = filtroVendaEl ? filtroVendaEl.value : "todos";

    for (const tr of linhas) {
      const bateTexto = !termo || (tr.dataset.busca || "").includes(termo);
      const bateStatus = filtroStatus === "todos" || tr.dataset.status === filtroStatus;
      const bateVenda = vendaAlvo === "todos" || tr.dataset.venda === vendaAlvo;
      tr.style.display = bateTexto && bateStatus && bateVenda ? "" : "none";
    }
  }

  if (busca) busca.addEventListener("input", aplicarFiltros);
  if (filtroVendaEl) filtroVendaEl.addEventListener("change", aplicarFiltros);

  for (const btn of botoes) {
    btn.addEventListener("click", function () {
      filtroStatus = btn.dataset.filtro || "todos";
      for (const b of botoes) b.classList.toggle("ativo", b === btn);
      aplicarFiltros();
    });
  }

  async function salvarVenda(slug, tr, payload) {
    if (fb) fb.style.display = "none";
    try {
      const resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/venda", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        mostrarAlerta("alert-err", data.erro || data.detail || "Não foi possível atualizar a etapa comercial.");
        return;
      }
      tr.dataset.venda = data.status_venda;
      atualizarCards(data.resumo_crm);
      aplicarFiltros();
    } catch (_err) {
      mostrarAlerta("alert-err", "Erro de comunicação ao atualizar venda.");
    }
  }

  if (lista) {
    for (const sel of lista.querySelectorAll(".crm-status-select")) {
      sel.addEventListener("change", function () {
        const slug = sel.dataset.slug;
        const tr = sel.closest("tr");
        if (!slug || !tr) return;
        const valInput = tr.querySelector(".crm-val-input");
        const payload = { status_venda: sel.value };
        if (valInput) payload.valor_venda = valInput.value.trim() || null;
        salvarVenda(slug, tr, payload);
      });
    }

    for (const inp of lista.querySelectorAll(".crm-val-input")) {
      inp.addEventListener("change", function () {
        const slug = inp.dataset.slug;
        const tr = inp.closest("tr");
        if (!slug || !tr) return;
        const sel = tr.querySelector(".crm-status-select");
        const payload = { valor_venda: inp.value.trim() || null };
        if (sel) payload.status_venda = sel.value;
        salvarVenda(slug, tr, payload);
      });
    }

    for (const btnDel of lista.querySelectorAll("[data-excluir-slug]")) {
      btnDel.addEventListener("click", async function () {
        const slug = btnDel.dataset.excluirSlug;
        const nome = btnDel.dataset.nome || slug;
        if (!slug) return;
        if (!window.confirm("Excluir permanentemente '" + nome + "' (" + slug + ") e seu site gerado?")) {
          return;
        }
        if (fb) fb.style.display = "none";
        btnDel.disabled = true;
        try {
          const resp = await fetch("/api/clientes/" + encodeURIComponent(slug), { method: "DELETE" });
          const data = await resp.json();
          if (!resp.ok || !data.ok) {
            mostrarAlerta("alert-err", data.erro || data.detail || "Falha ao excluir cliente.");
            btnDel.disabled = false;
            return;
          }
          const tr = btnDel.closest("tr");
          if (tr) tr.remove();
          atualizarCards(data.resumo_crm);
          mostrarAlerta("alert-ok", "Cliente '" + nome + "' removido com sucesso.");
        } catch (_err) {
          mostrarAlerta("alert-err", "Erro de comunicação ao excluir cliente.");
          btnDel.disabled = false;
        }
      });
    }
  }
})();

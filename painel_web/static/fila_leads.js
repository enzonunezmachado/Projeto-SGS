/* Fila da Planilha (Google Sheets + CSV offline) e alternância de abas na Home */
(function () {
  const tabBtns = Array.from(document.querySelectorAll("[data-home-tab]"));
  const tabSalvos = document.getElementById("aba-clientes-salvos");
  const tabFila = document.getElementById("aba-fila-planilha");
  const countFilaEl = document.getElementById("tab-count-fila");

  const formCfg = document.getElementById("form-sheets-config");
  const inputUrl = document.getElementById("input-sheets-url");
  const btnSalvarUrl = document.getElementById("btn-salvar-sheets-url");
  const btnRecarregar = document.getElementById("btn-recarregar-sheets");
  const inputCsv = document.getElementById("input-csv-offline");
  const fb = document.getElementById("sheets-feedback");
  const metaLine = document.getElementById("sheets-meta-resumo");
  const tbody = document.getElementById("tbody-fila-leads");

  const buscaEl = document.getElementById("busca-leads-sheets");
  const loteEl = document.getElementById("filtro-lote-sheets");
  const nichoEl = document.getElementById("filtro-nicho-sheets");
  const siteEl = document.getElementById("filtro-site-sheets");
  const statusEl = document.getElementById("filtro-status-sheets");

  if (!tabBtns.length || !tabSalvos || !tabFila) return;

  let filaCarregada = false;
  let filtroTimer = null;

  function mostrarFeedback(tipo, texto) {
    if (!fb) return;
    if (!texto) {
      fb.style.display = "none";
      return;
    }
    fb.className = "alert " + tipo;
    fb.textContent = texto;
    fb.style.display = "";
  }

  function ativarAba(nome) {
    const ehFila = nome === "fila";
    tabSalvos.hidden = ehFila;
    tabFila.hidden = !ehFila;
    for (const btn of tabBtns) {
      const ativo = btn.dataset.homeTab === nome;
      btn.classList.toggle("ativa", ativo);
      btn.setAttribute("aria-selected", ativo ? "true" : "false");
    }
    if (ehFila && !filaCarregada) {
      carregarConfigELeads();
    }
  }

  for (const btn of tabBtns) {
    btn.addEventListener("click", function () {
      const alvo = btn.dataset.homeTab || "salvos";
      ativarAba(alvo);
      try {
        const url = new URL(window.location.href);
        url.searchParams.set("aba", alvo);
        window.history.replaceState(null, "", url.toString());
      } catch (_err) {
        // Ignora ambientes restritos
      }
    });
  }

  function criarTexto(tag, texto, classe) {
    const el = document.createElement(tag);
    if (classe) el.className = classe;
    el.textContent = texto;
    return el;
  }

  function urlHttpSegura(url) {
    return typeof url === "string" && (url.startsWith("https://") || url.startsWith("http://"));
  }

  function atualizarOpcoesLote(lotes) {
    if (!loteEl) return;
    const selecionado = loteEl.value;
    const lista = Array.isArray(lotes) ? lotes.filter(Boolean) : [];
    loteEl.textContent = "";

    const optTodos = document.createElement("option");
    optTodos.value = "";
    optTodos.textContent = "Lote: Todos";
    loteEl.appendChild(optTodos);

    for (const nomeLote of lista) {
      const opt = document.createElement("option");
      opt.value = nomeLote;
      opt.textContent = nomeLote;
      loteEl.appendChild(opt);
    }

    if (selecionado && lista.includes(selecionado)) {
      loteEl.value = selecionado;
    }
  }

  function classeBadgeLote(lote) {
    if (/atrasado|retomar/i.test(lote)) return "lote-badge lote-badge-atrasado";
    if (/hoje/i.test(lote)) return "lote-badge lote-badge-hoje";
    return "lote-badge";
  }

  async function importarEAbrir(lead, btn) {
    mostrarFeedback("", "");
    btn.disabled = true;
    const textoOrig = btn.textContent;
    btn.textContent = "Abrindo...";
    try {
      const resp = await fetch("/api/sheets/importar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          lead_source_id: lead.lead_source_id,
          slug_sugerido: lead.slug_sugerido,
        }),
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        mostrarFeedback("alert-err", data.erro || "Não foi possível importar o lead.");
        btn.disabled = false;
        btn.textContent = textoOrig;
        return;
      }
      window.location.href = data.url_cliente || ("/clientes/" + encodeURIComponent(data.slug));
    } catch (_err) {
      mostrarFeedback("alert-err", "Erro de comunicação ao abrir o lead.");
      btn.disabled = false;
      btn.textContent = textoOrig;
    }
  }

  function renderizarLeads(payload) {
    if (!tbody) return;
    tbody.textContent = "";

    atualizarOpcoesLote(payload.lotes_disponiveis);

    const leads = Array.isArray(payload.leads) ? payload.leads : [];
    if (countFilaEl) countFilaEl.textContent = String(payload.total_leads || 0);

    if (metaLine) {
      metaLine.textContent = "";
      const fonteTxt = payload.fonte === "google_sheets"
        ? "Google Sheets ao vivo"
        : (payload.fonte === "csv_offline" ? "CSV offline local" : "Nenhuma planilha conectada");
      const partes = [
        "Fonte: " + fonteTxt,
        "Total na fila: " + (payload.total_leads || 0),
        "Já salvos: " + (payload.total_ja_salvos || 0),
        "Exibindo: " + leads.length,
      ];
      partes.forEach(function (parte, idx) {
        if (idx > 0) metaLine.appendChild(criarTexto("span", "·", "meta-sep"));
        metaLine.appendChild(criarTexto("span", parte, "tabular"));
      });
    }

    if (payload.erro) {
      mostrarFeedback("alert-warn", payload.erro);
    } else if (payload.aviso) {
      mostrarFeedback("alert-warn", payload.aviso);
    }

    if (!leads.length) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 4;
      td.className = "empty-state";
      td.textContent = payload.fonte === "nao_configurado" || payload.fonte === "nenhuma"
        ? "Cole o link do seu Google Sheets acima ou envie um arquivo .csv para carregar sua fila."
        : "Nenhum lead encontrado com os filtros atuais.";
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }

    for (const lead of leads) {
      const tr = document.createElement("tr");

      // Coluna 1: Empresa + Dono/Atendimento + Localização + Proposta
      const tdEmp = document.createElement("td");
      tdEmp.appendChild(criarTexto("div", lead.nome, "lead-name"));
      const subPartes = [];
      if (lead.nome_dono) subPartes.push("Dono: " + lead.nome_dono);
      if (lead.quem_atendeu && lead.quem_atendeu !== lead.nome_dono) {
        subPartes.push("Atendeu: " + lead.quem_atendeu);
      }
      if (lead.subnicho) subPartes.push(lead.subnicho);
      else if (lead.nicho) subPartes.push(lead.nicho);
      const local = [lead.bairro, lead.cidade, lead.uf].filter(Boolean).join(", ");
      if (local) subPartes.push(local);
      else if (lead.endereco) subPartes.push(lead.endereco);
      if (lead.telefone_bruto) subPartes.push(lead.telefone_bruto);
      if (lead.valor_proposta) subPartes.push("Proposta: " + lead.valor_proposta);
      if (subPartes.length) {
        tdEmp.appendChild(criarTexto("div", subPartes.join(" · "), "lead-sub"));
      }
      tr.appendChild(tdEmp);

      // Coluna 2: Nota Google + Tem Site + Prévia
      const tdGoogle = document.createElement("td");
      tdGoogle.dataset.label = "Google / Site";
      const gPartes = [];
      if (typeof lead.nota_google === "number") {
        const avTxt = typeof lead.total_avaliacoes === "number" ? " (" + lead.total_avaliacoes + " aval.)" : "";
        gPartes.push("Nota " + lead.nota_google.toFixed(1) + avTxt);
      }
      if (gPartes.length) {
        tdGoogle.appendChild(criarTexto("div", gPartes.join(" "), "tabular"));
      }
      const siteRow = document.createElement("div");
      siteRow.className = "lead-sub";
      const temSite = lead.tem_site || "—";
      const ehOport = /n[aã]o|ruim|instagram/i.test(temSite);
      siteRow.appendChild(criarTexto("span", "Site: " + temSite, ehOport ? "site-flag-oportunidade" : "site-flag-neutro"));
      if (urlHttpSegura(lead.link_previa)) {
        siteRow.appendChild(criarTexto("span", " · ", "meta-sep"));
        const aPrev = document.createElement("a");
        aPrev.href = lead.link_previa;
        aPrev.target = "_blank";
        aPrev.rel = "noopener noreferrer";
        aPrev.textContent = "Prévia";
        siteRow.appendChild(aPrev);
      }
      tdGoogle.appendChild(siteRow);
      tr.appendChild(tdGoogle);

      // Coluna 3: Lote de Prospecção + Status + Follow-up
      const tdStatus = document.createElement("td");
      tdStatus.dataset.label = "Status";
      if (lead.lote_prospeccao) {
        tdStatus.appendChild(criarTexto("div", lead.lote_prospeccao, classeBadgeLote(lead.lote_prospeccao)));
      }
      const stPrincipal = lead.ja_salvo
        ? ("Salvo no painel (" + (lead.status_local || "rascunho") + ")")
        : (lead.status_planilha || "Novo na fila");
      tdStatus.appendChild(criarTexto("div", stPrincipal, lead.ja_salvo ? "followup-ok" : ""));
      if (lead.alerta_followup) {
        const ehAtraso = /atrasado/i.test(lead.alerta_followup);
        tdStatus.appendChild(
          criarTexto("div", "Follow-up: " + lead.alerta_followup, ehAtraso ? "followup-flag" : "lead-sub")
        );
      }
      const datas = [];
      if (lead.proximo_followup) datas.push("Próx: " + lead.proximo_followup);
      if (lead.ultimo_contato) datas.push("Último: " + lead.ultimo_contato);
      if (datas.length) {
        tdStatus.appendChild(criarTexto("div", datas.join(" · "), "lead-sub tabular"));
      }
      tr.appendChild(tdStatus);

      // Coluna 4: Ações rápidas (Google Maps + Abrir WhatsApp + Criar/Abrir Site)
      const tdAcoes = document.createElement("td");
      tdAcoes.className = "num-col";
      tdAcoes.dataset.label = "Ações";
      const wrap = document.createElement("div");
      wrap.className = "row-actions";

      if (urlHttpSegura(lead.link_maps)) {
        const aMaps = document.createElement("a");
        aMaps.className = "btn btn-sm";
        aMaps.href = lead.link_maps;
        aMaps.target = "_blank";
        aMaps.rel = "noopener noreferrer";
        aMaps.textContent = "Google Maps";
        wrap.appendChild(aMaps);
      }

      if (urlHttpSegura(lead.whatsapp_abordagem_url)) {
        const aWpp = document.createElement("a");
        aWpp.className = "btn btn-sm btn-accent";
        aWpp.href = lead.whatsapp_abordagem_url;
        aWpp.target = "_blank";
        aWpp.rel = "noopener noreferrer";
        aWpp.textContent = "Abrir WhatsApp";
        wrap.appendChild(aWpp);
      }

      if (lead.ja_salvo && lead.slug_local) {
        const aAbrir = document.createElement("a");
        aAbrir.className = "btn btn-sm btn-primary";
        aAbrir.href = "/clientes/" + encodeURIComponent(lead.slug_local);
        aAbrir.textContent = "Abrir Wizard";
        wrap.appendChild(aAbrir);
      } else {
        const btnCriar = document.createElement("button");
        btnCriar.type = "button";
        btnCriar.className = "btn btn-sm btn-primary";
        btnCriar.textContent = "Criar Site";
        btnCriar.addEventListener("click", function () { importarEAbrir(lead, btnCriar); });
        wrap.appendChild(btnCriar);
      }

      tdAcoes.appendChild(wrap);
      tr.appendChild(tdAcoes);
      tbody.appendChild(tr);
    }
  }

  async function carregarLeads() {
    const params = new URLSearchParams();
    if (buscaEl && buscaEl.value.trim()) params.set("q", buscaEl.value.trim());
    if (loteEl && loteEl.value) params.set("lote", loteEl.value);
    if (nichoEl && nichoEl.value) params.set("nicho", nichoEl.value);
    if (siteEl && siteEl.value) params.set("tem_site", siteEl.value);
    if (statusEl && statusEl.value) params.set("status", statusEl.value);

    if (btnRecarregar) btnRecarregar.disabled = true;
    try {
      const resp = await fetch("/api/sheets/leads?" + params.toString());
      const data = await resp.json();
      filaCarregada = true;
      renderizarLeads(data);
    } catch (_err) {
      mostrarFeedback("alert-err", "Não foi possível carregar a fila da planilha.");
    } finally {
      if (btnRecarregar) btnRecarregar.disabled = false;
    }
  }

  async function carregarConfigELeads() {
    try {
      const resp = await fetch("/api/sheets/config");
      const cfg = await resp.json();
      if (cfg.ok && inputUrl && cfg.sheets_url) {
        inputUrl.value = cfg.sheets_url;
      }
    } catch (_err) {
      // Segue para carregar leads
    }
    await carregarLeads();
  }

  if (formCfg) {
    formCfg.addEventListener("submit", async function (ev) {
      ev.preventDefault();
      mostrarFeedback("", "");
      if (btnSalvarUrl) btnSalvarUrl.disabled = true;
      try {
        const resp = await fetch("/api/sheets/config", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ sheets_url: inputUrl ? inputUrl.value.trim() : "" }),
        });
        const data = await resp.json();
        if (!resp.ok || !data.ok) {
          mostrarFeedback("alert-err", data.erro || "Link de planilha inválido.");
          return;
        }
        if (inputUrl && data.sheets_url) inputUrl.value = data.sheets_url;
        mostrarFeedback("alert-ok", data.sheets_url ? "Link do Google Sheets salvo! Sincronizando fila..." : "Link removido.");
        await carregarLeads();
      } catch (_err) {
        mostrarFeedback("alert-err", "Erro ao salvar configuração da planilha.");
      } finally {
        if (btnSalvarUrl) btnSalvarUrl.disabled = false;
      }
    });
  }

  if (btnRecarregar) {
    btnRecarregar.addEventListener("click", function () {
      mostrarFeedback("", "");
      carregarLeads();
    });
  }

  if (inputCsv) {
    inputCsv.addEventListener("change", async function () {
      const file = inputCsv.files && inputCsv.files[0];
      if (!file) return;
      mostrarFeedback("", "");
      const fd = new FormData();
      fd.append("arquivo", file);
      try {
        const resp = await fetch("/api/sheets/upload", { method: "POST", body: fd });
        const data = await resp.json();
        if (!resp.ok || !data.ok) {
          mostrarFeedback("alert-err", data.erro || "Falha ao processar arquivo CSV.");
          return;
        }
        mostrarFeedback("alert-ok", "CSV offline carregado com " + data.total_leads + " lead(s).");
        renderizarLeads(data);
      } catch (_err) {
        mostrarFeedback("alert-err", "Erro ao enviar CSV offline.");
      } finally {
        inputCsv.value = "";
      }
    });
  }

  function agendarFiltro() {
    window.clearTimeout(filtroTimer);
    filtroTimer = window.setTimeout(carregarLeads, 180);
  }

  if (buscaEl) buscaEl.addEventListener("input", agendarFiltro);
  if (loteEl) loteEl.addEventListener("change", carregarLeads);
  if (nichoEl) nichoEl.addEventListener("change", carregarLeads);
  if (siteEl) siteEl.addEventListener("change", carregarLeads);
  if (statusEl) statusEl.addEventListener("change", carregarLeads);

  // Atualiza contador da fila em background e abre aba certa via ?aba=fila
  const abaInicial = new URLSearchParams(window.location.search).get("aba");
  if (abaInicial === "fila") {
    ativarAba("fila");
  } else {
    fetch("/api/sheets/leads")
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (countFilaEl && typeof data.total_leads === "number") {
          countFilaEl.textContent = String(data.total_leads);
        }
      })
      .catch(function () {});
  }
})();

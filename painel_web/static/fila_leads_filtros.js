/* Filtros instantâneos, contagem de lotes, atalhos rápidos e ocultação múltipla de status */
(function () {
  const STORAGE_OCULTOS_KEY = "sgs_fila_ocultar_status_v1";
  const CHAVE_VAZIO = "__vazio__";

  function normTexto(txt) {
    return String(txt || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .trim()
      .replace(/\s+/g, " ");
  }

  function statusChaveLead(lead) {
    const bruto = String((lead && lead.status_planilha) || "").trim();
    if (!bruto || bruto === "-" || bruto === "—" || bruto === "–") return CHAVE_VAZIO;
    return normTexto(bruto);
  }

  function carregarOcultosSalvos() {
    try {
      const raw = window.localStorage && window.localStorage.getItem(STORAGE_OCULTOS_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      if (Array.isArray(parsed)) return new Set(parsed.map(String).filter(Boolean));
    } catch (_err) {
      // Ignora ambientes sem localStorage
    }
    return new Set();
  }

  function salvarOcultos(conjunto) {
    try {
      if (window.localStorage) {
        window.localStorage.setItem(STORAGE_OCULTOS_KEY, JSON.stringify(Array.from(conjunto)));
      }
    } catch (_err) {
      // Ignora ambientes sem localStorage
    }
  }

  function criarTexto(tag, texto, classe) {
    const el = document.createElement(tag);
    if (classe) el.className = classe;
    el.textContent = texto;
    return el;
  }

  function contarPorLote(leads) {
    const mapa = new Map();
    for (const lead of leads) {
      const chave = normTexto(lead.lote_prospeccao);
      if (chave) mapa.set(chave, (mapa.get(chave) || 0) + 1);
    }
    return mapa;
  }

  function prioridadeOcultar(chave) {
    if (chave.includes("sem interesse") || chave.includes("recus") || chave.includes("nao quer")) return 0;
    if (chave === CHAVE_VAZIO || chave === "nada") return 1;
    if (chave.includes("perdid") || chave.includes("descart") || chave.includes("fechado") || chave.includes("vendido")) return 2;
    return 3;
  }

  function coletarStatusOcultaveis(leads) {
    const mapa = new Map();
    for (const lead of leads) {
      const chave = statusChaveLead(lead);
      const rotulo = chave === CHAVE_VAZIO ? "Sem status (vazio)" : String(lead.status_planilha || "").trim();
      const atual = mapa.get(chave);
      if (atual) atual.qtd += 1;
      else mapa.set(chave, { key: chave, label: rotulo, qtd: 1 });
    }
    return Array.from(mapa.values()).sort(function (a, b) {
      const pa = prioridadeOcultar(a.key);
      const pb = prioridadeOcultar(b.key);
      return pa !== pb ? pa - pb : b.qtd - a.qtd;
    });
  }

  function preencherSelect(selectEl, rotuloTodos, itens) {
    if (!selectEl) return;
    const atual = selectEl.value;
    selectEl.textContent = "";

    const optTodos = document.createElement("option");
    optTodos.value = "";
    optTodos.textContent = rotuloTodos;
    selectEl.appendChild(optTodos);

    const valores = [];
    for (const item of itens) {
      const opt = document.createElement("option");
      opt.value = item.value;
      opt.textContent = item.label;
      selectEl.appendChild(opt);
      valores.push(item.value);
    }
    selectEl.value = atual && valores.includes(atual) ? atual : "";
  }

  function sincronizarOpcoes(els, payload) {
    const todosLeads = Array.isArray(payload.leads) ? payload.leads : [];
    const lotes = Array.isArray(payload.lotes_disponiveis) ? payload.lotes_disponiveis.filter(Boolean) : [];
    const contLote = contarPorLote(todosLeads);

    preencherSelect(
      els.loteEl,
      "Todos os lotes (" + todosLeads.length + ")",
      lotes.map(function (nome) {
        const qtd = contLote.get(normTexto(nome)) || 0;
        return { value: nome, label: nome + " (" + qtd + ")" };
      })
    );

    const statusMap = new Map();
    for (const lead of todosLeads) {
      const st = (lead.status_planilha || "").trim();
      const k = normTexto(st);
      if (st && k !== "novo" && k !== "salvo" && !statusMap.has(k)) statusMap.set(k, st);
    }
    const statusItens = [
      { value: "novo", label: "Novos (não salvos)" },
      { value: "salvo", label: "Já salvos no painel" },
    ];
    for (const st of statusMap.values()) statusItens.push({ value: st, label: st });
    preencherSelect(els.statusEl, "Todos os status", statusItens);

    const sitePadrao = [
      { value: "não", label: "Sem site (Não)" },
      { value: "site ruim", label: "Site Ruim" },
      { value: "instagram", label: "Só Instagram" },
      { value: "sim", label: "Já tem site (Sim)" },
    ];
    for (const lead of todosLeads) {
      const ts = (lead.tem_site || "").trim();
      const k = normTexto(ts);
      const jaCoberto = sitePadrao.some(function (it) {
        const base = normTexto(it.value);
        return k === base || k.includes(base);
      });
      if (ts && !jaCoberto) sitePadrao.push({ value: ts, label: ts });
    }
    preencherSelect(els.siteEl, "Todos", sitePadrao);
  }

  function renderizarAtalhosLote(els, payload, onChange) {
    if (!els.loteStrip || !payload) return;
    const todosLeads = Array.isArray(payload.leads) ? payload.leads : [];
    const lotes = Array.isArray(payload.lotes_disponiveis) ? payload.lotes_disponiveis.filter(Boolean) : [];
    els.loteStrip.textContent = "";

    if (!lotes.length) {
      els.loteStrip.hidden = true;
      return;
    }

    els.loteStrip.hidden = false;
    const contLote = contarPorLote(todosLeads);
    const atual = els.loteEl ? els.loteEl.value : "";

    function criarBotao(valor, texto, qtd, extraClasse) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "lote-btn" + (extraClasse ? " " + extraClasse : "") + (atual === valor ? " ativo" : "");
      btn.setAttribute("aria-pressed", atual === valor ? "true" : "false");
      btn.appendChild(criarTexto("span", texto));
      btn.appendChild(criarTexto("span", String(qtd), "lote-btn-count"));
      btn.addEventListener("click", function () {
        if (els.loteEl) els.loteEl.value = valor;
        onChange();
      });
      return btn;
    }

    els.loteStrip.appendChild(criarBotao("", "Todos", todosLeads.length, ""));
    for (const nomeLote of lotes) {
      const qtd = contLote.get(normTexto(nomeLote)) || 0;
      const cls = /atrasado|retomar/i.test(nomeLote) ? "atrasado" : (/hoje/i.test(nomeLote) ? "hoje" : "");
      els.loteStrip.appendChild(criarBotao(nomeLote, nomeLote, qtd, cls));
    }
  }

  function renderizarOcultarStatus(els, payload, ocultosSet, onChange) {
    if (!els.ocultarWrap || !els.ocultarStrip || !payload) return;
    const todosLeads = Array.isArray(payload.leads) ? payload.leads : [];
    const opcoes = coletarStatusOcultaveis(todosLeads);
    els.ocultarStrip.textContent = "";

    if (!opcoes.length) {
      els.ocultarWrap.hidden = true;
      return;
    }

    els.ocultarWrap.hidden = false;
    for (const item of opcoes) {
      const oculto = ocultosSet.has(item.key);
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "ocultar-btn" + (oculto ? " ativo" : "");
      btn.setAttribute("aria-pressed", oculto ? "true" : "false");
      btn.title = oculto ? "Clique para voltar a mostrar este status" : "Clique para ocultar leads com este status";
      btn.appendChild(criarTexto("span", (oculto ? "× " : "") + item.label));
      btn.appendChild(criarTexto("span", String(item.qtd), "lote-btn-count"));
      btn.addEventListener("click", function () {
        if (ocultosSet.has(item.key)) ocultosSet.delete(item.key);
        else ocultosSet.add(item.key);
        salvarOcultos(ocultosSet);
        onChange();
      });
      els.ocultarStrip.appendChild(btn);
    }
  }

  function atualizarEstadoVisual(els, ocultosSet) {
    let ativos = 0;
    for (const sel of [els.loteEl, els.statusEl, els.siteEl, els.nichoEl]) {
      if (!sel) continue;
      const ligado = Boolean(sel.value);
      sel.classList.toggle("ativo", ligado);
      if (ligado) ativos += 1;
    }
    if (els.buscaEl && els.buscaEl.value.trim()) ativos += 1;
    if (ocultosSet && ocultosSet.size > 0) ativos += ocultosSet.size;
    if (els.btnLimpar) {
      els.btnLimpar.hidden = ativos === 0;
      els.btnLimpar.textContent = ativos > 1 ? "Limpar filtros (" + ativos + ")" : "Limpar filtros";
    }
  }

  function filtrarLeads(els, leads, ocultosSet) {
    const termo = normTexto(els.buscaEl ? els.buscaEl.value : "");
    const loteF = normTexto(els.loteEl ? els.loteEl.value : "");
    const nichoF = normTexto(els.nichoEl ? els.nichoEl.value : "");
    const siteF = normTexto(els.siteEl ? els.siteEl.value : "");
    const statusF = normTexto(els.statusEl ? els.statusEl.value : "");
    const loteExato = Boolean(loteF) && leads.some(function (it) { return normTexto(it.lote_prospeccao) === loteF; });

    return leads.filter(function (lead) {
      if (ocultosSet && ocultosSet.size > 0) {
        const chaveSt = statusChaveLead(lead);
        const chaveLocal = normTexto(lead.status_venda_local);
        if (ocultosSet.has(chaveSt) || (chaveLocal && ocultosSet.has(chaveLocal))) return false;
      }
      if (nichoF && normTexto(lead.nicho) !== nichoF) return false;
      if (siteF && !normTexto(lead.tem_site).includes(siteF)) return false;
      if (loteF) {
        const lLead = normTexto(lead.lote_prospeccao);
        if (!lLead) return false;
        if (loteExato && lLead !== loteF) return false;
        if (!loteExato && !lLead.includes(loteF)) return false;
      }
      if (statusF) {
        if (statusF === "salvo" && !lead.ja_salvo) return false;
        if (statusF === "novo" && lead.ja_salvo) return false;
        if (statusF !== "salvo" && statusF !== "novo") {
          const stPlan = normTexto(lead.status_planilha);
          const stLocal = normTexto(lead.status_venda_local);
          if (!stPlan.includes(statusF) && !stLocal.includes(statusF)) return false;
        }
      }
      if (termo) {
        const blob = normTexto([
          lead.planilha_id, lead.nome, lead.nome_dono, lead.quem_atendeu, lead.lote_prospeccao,
          lead.cidade, lead.bairro, lead.endereco, lead.nicho, lead.subnicho, lead.telefone_bruto,
          lead.tem_site, lead.alerta_followup, lead.proximo_followup, lead.ultimo_contato,
          lead.valor_proposta, lead.status_planilha, lead.observacoes,
        ].join(" "));
        if (!blob.includes(termo)) return false;
      }
      return true;
    });
  }

  window.SGSFilaFiltros = {
    CHAVE_VAZIO: CHAVE_VAZIO,
    carregarOcultosSalvos: carregarOcultosSalvos,
    salvarOcultos: salvarOcultos,
    sincronizarOpcoes: sincronizarOpcoes,
    renderizarAtalhosLote: renderizarAtalhosLote,
    renderizarOcultarStatus: renderizarOcultarStatus,
    atualizarEstadoVisual: atualizarEstadoVisual,
    filtrarLeads: filtrarLeads,
  };
})();

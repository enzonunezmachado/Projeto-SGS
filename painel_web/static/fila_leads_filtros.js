/* Filtros instantâneos estilo Excel/Sheets (checklist multi-status, lote, site e nicho) */
(function () {
  const STORAGE_OCULTOS_KEY = "sgs_fila_ocultar_status_v1";
  const CHAVE_VAZIO = "__vazio__";

  const FUNIL_STATUS_PADRAO = [
    { key: "novo", label: "Novo" },
    { key: "mensagem enviada", label: "Mensagem enviada" },
    { key: "nao atendeu", label: "Não atendeu" },
    { key: "retornar pro dono", label: "Retornar pro dono" },
    { key: "previa enviada", label: "Prévia enviada" },
    { key: "em negociacao", label: "Em negociação" },
    { key: "aguardando pagamento", label: "Aguardando pagamento" },
    { key: "fechado", label: "Fechado" },
    { key: "sem interesse", label: "Sem interesse" },
  ];
  const ORDEM_FUNIL = FUNIL_STATUS_PADRAO.map(function (st) { return st.key; });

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

  function coletarStatusDisponiveis(leads) {
    const mapa = new Map();
    for (const st of FUNIL_STATUS_PADRAO) {
      mapa.set(st.key, { key: st.key, label: st.label, qtd: 0 });
    }
    for (const lead of leads) {
      const chave = statusChaveLead(lead);
      const rotulo = chave === CHAVE_VAZIO ? "(Em branco)" : String(lead.status_planilha || "").trim();
      const atual = mapa.get(chave);
      if (atual) atual.qtd += 1;
      else mapa.set(chave, { key: chave, label: rotulo, qtd: 1 });
    }
    return Array.from(mapa.values()).sort(function (a, b) {
      if (a.key === CHAVE_VAZIO) return 1;
      if (b.key === CHAVE_VAZIO) return -1;
      const ia = ORDEM_FUNIL.indexOf(a.key);
      const ib = ORDEM_FUNIL.indexOf(b.key);
      if (ia !== -1 && ib !== -1) return ia - ib;
      if (ia !== -1) return -1;
      if (ib !== -1) return 1;
      return a.label.localeCompare(b.label, "pt-BR");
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
      "Lote: Todos (" + todosLeads.length + ")",
      lotes.map(function (nome) {
        const qtd = contLote.get(normTexto(nome)) || 0;
        return { value: nome, label: nome + " (" + qtd + ")" };
      })
    );

    const sitePadrao = [
      { value: "não", label: "Sem site (Não)" },
      { value: "só instagram", label: "Só Instagram" },
      { value: "site ruim", label: "Site Ruim" },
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
    preencherSelect(els.siteEl, "Site: Todos", sitePadrao);

    if (els.nichoEl) {
      const nichoMap = new Map();
      for (const opt of Array.from(els.nichoEl.options)) {
        if (!opt.value) continue;
        nichoMap.set(normTexto(opt.value), { value: opt.value, label: opt.textContent.trim() });
      }
      for (const lead of todosLeads) {
        const n = (lead.nicho || "").trim();
        const k = normTexto(n);
        if (n && !nichoMap.has(k)) nichoMap.set(k, { value: n, label: n });
      }
      preencherSelect(els.nichoEl, "Nicho: Todos", Array.from(nichoMap.values()));
    }
  }

  function contarOcultosRelevantes(opcoes, ocultosSet) {
    let qtd = 0;
    for (const item of opcoes) {
      if (ocultosSet.has(item.key)) qtd += 1;
    }
    return qtd;
  }

  function renderizarChecklistStatus(els, payload, ocultosSet, onChange) {
    if (!els.statusChecklist || !payload) return;
    const todosLeads = Array.isArray(payload.leads) ? payload.leads : [];
    const opcoes = coletarStatusDisponiveis(todosLeads);
    const buscaSt = normTexto(els.statusBuscaEl ? els.statusBuscaEl.value : "");
    const scrollAnterior = els.statusChecklist.scrollTop;

    els.statusChecklist.textContent = "";

    const visiveisLista = [];
    const marcadosLista = [];
    let qtdOcultos = 0;

    for (const item of opcoes) {
      const marcado = !ocultosSet.has(item.key);
      if (marcado) marcadosLista.push(item.label);
      else qtdOcultos += 1;
      if (!buscaSt || normTexto(item.label).includes(buscaSt)) visiveisLista.push({ item: item, marcado: marcado });
    }

    for (const entry of visiveisLista) {
      const item = entry.item;
      const marcado = entry.marcado;

      const row = document.createElement("label");
      row.className = "status-opt" + (marcado ? "" : " oculto");

      const left = document.createElement("span");
      left.className = "status-opt-left";
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = marcado;
      cb.addEventListener("change", function () {
        if (cb.checked) ocultosSet.delete(item.key);
        else ocultosSet.add(item.key);
        salvarOcultos(ocultosSet);
        onChange();
      });
      left.appendChild(cb);
      left.appendChild(criarTexto("span", item.label, "status-opt-name"));
      row.appendChild(left);
      row.appendChild(criarTexto("span", String(item.qtd), "status-opt-count"));
      els.statusChecklist.appendChild(row);
    }

    if (!visiveisLista.length) {
      els.statusChecklist.appendChild(
        criarTexto("div", opcoes.length ? "Nenhum status encontrado." : "Nenhum status carregado.", "lead-sub status-empty")
      );
    }
    els.statusChecklist.scrollTop = scrollAnterior;

    if (els.statusCountEl) {
      els.statusCountEl.textContent = opcoes.length ? (marcadosLista.length + "/" + opcoes.length) : "";
    }

    if (els.statusLabelEl && els.statusBtn) {
      const total = opcoes.length;
      const filtrando = total > 0 && qtdOcultos > 0;
      els.statusBtn.classList.toggle("ativo", filtrando);
      if (!filtrando) {
        els.statusLabelEl.textContent = "Status: Todos";
      } else if (marcadosLista.length === 0) {
        els.statusLabelEl.textContent = "Status: Nenhum";
      } else if (marcadosLista.length === 1) {
        els.statusLabelEl.textContent = "Status: " + marcadosLista[0];
      } else {
        els.statusLabelEl.textContent = "Status: " + marcadosLista.length + "/" + total + " (-" + qtdOcultos + ")";
      }
    }
  }

  function vincularPopoverStatus(els, getPayload, ocultosSet, onChange) {
    if (!els.statusBtn || !els.statusPopover) return;
    function setAberto(aberto) {
      els.statusPopover.hidden = !aberto;
      els.statusBtn.setAttribute("aria-expanded", aberto ? "true" : "false");
      if (aberto && els.statusBuscaEl) els.statusBuscaEl.focus();
    }
    els.statusBtn.addEventListener("click", function (ev) {
      ev.stopPropagation();
      setAberto(els.statusPopover.hidden);
    });
    if (els.statusFecharBtn) {
      els.statusFecharBtn.addEventListener("click", function () {
        setAberto(false);
      });
    }
    if (els.statusTodosBtn) {
      els.statusTodosBtn.addEventListener("click", function () {
        ocultosSet.clear();
        salvarOcultos(ocultosSet);
        onChange();
      });
    }
    if (els.statusNenhumBtn) {
      els.statusNenhumBtn.addEventListener("click", function () {
        const payload = getPayload();
        const leads = payload && Array.isArray(payload.leads) ? payload.leads : [];
        for (const item of coletarStatusDisponiveis(leads)) ocultosSet.add(item.key);
        salvarOcultos(ocultosSet);
        onChange();
      });
    }
    if (els.statusBuscaEl) {
      els.statusBuscaEl.addEventListener("input", function () {
        renderizarChecklistStatus(els, getPayload(), ocultosSet, onChange);
      });
    }
    document.addEventListener("click", function (ev) {
      if (!els.statusPopover.hidden && !els.statusPopover.contains(ev.target) && !els.statusBtn.contains(ev.target)) {
        setAberto(false);
      }
    });
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && !els.statusPopover.hidden) setAberto(false);
    });
  }

  function atualizarEstadoVisual(els, payload, ocultosSet) {
    let ativos = 0;
    for (const sel of [els.loteEl, els.siteEl, els.nichoEl]) {
      if (!sel) continue;
      const ligado = Boolean(sel.value);
      sel.classList.toggle("ativo", ligado);
      if (ligado) ativos += 1;
    }
    if (els.buscaEl && els.buscaEl.value.trim()) ativos += 1;
    const todosLeads = payload && Array.isArray(payload.leads) ? payload.leads : [];
    const opcoes = coletarStatusDisponiveis(todosLeads);
    if (ocultosSet && contarOcultosRelevantes(opcoes, ocultosSet) > 0) ativos += 1;

    if (els.btnLimpar) {
      els.btnLimpar.hidden = ativos === 0;
      els.btnLimpar.textContent = ativos > 1 ? "Limpar (" + ativos + ")" : "Limpar";
    }
  }

  function filtrarLeads(els, leads, ocultosSet) {
    const termo = normTexto(els.buscaEl ? els.buscaEl.value : "");
    const loteF = normTexto(els.loteEl ? els.loteEl.value : "");
    const nichoF = normTexto(els.nichoEl ? els.nichoEl.value : "");
    const siteF = normTexto(els.siteEl ? els.siteEl.value : "");
    const loteExato = Boolean(loteF) && leads.some(function (it) { return normTexto(it.lote_prospeccao) === loteF; });

    return leads.filter(function (lead) {
      if (ocultosSet && ocultosSet.size > 0) {
        const chaveSt = statusChaveLead(lead);
        if (ocultosSet.has(chaveSt)) return false;
      }
      if (nichoF && normTexto(lead.nicho) !== nichoF) return false;
      if (siteF) {
        const tsNorm = normTexto(lead.tem_site);
        if (!tsNorm || !tsNorm.includes(siteF)) return false;
      }
      if (loteF) {
        const lLead = normTexto(lead.lote_prospeccao);
        if (!lLead) return false;
        if (loteExato && lLead !== loteF) return false;
        if (!loteExato && !lLead.includes(loteF)) return false;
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
    coletarStatusDisponiveis: coletarStatusDisponiveis,
    sincronizarOpcoes: sincronizarOpcoes,
    renderizarChecklistStatus: renderizarChecklistStatus,
    vincularPopoverStatus: vincularPopoverStatus,
    atualizarEstadoVisual: atualizarEstadoVisual,
    filtrarLeads: filtrarLeads,
  };
})();

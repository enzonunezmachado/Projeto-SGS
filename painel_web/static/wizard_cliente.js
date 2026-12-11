/* Controlador do Wizard de 4 Etapas, Coletor Maps HD, Checklist Anti-Erro e Envio WhatsApp */
(function () {
  const bar = document.getElementById("wizard-cliente-bar");
  if (!bar) return;
  const slug = bar.dataset.slug;

  const stepBtns = Array.from(document.querySelectorAll("[data-wizard-go]"));
  const stepPanes = Array.from(document.querySelectorAll("[data-wizard-step]"));
  const btnVerTudo = document.getElementById("btn-wizard-ver-tudo");
  const btnPrev = document.getElementById("btn-wizard-prev");
  const btnNext = document.getElementById("btn-wizard-next");
  const navIndicator = document.getElementById("wizard-step-indicator");

  let etapaAtual = 1;
  let verTudo = false;

  function aplicarVisibilidadeWizard() {
    for (const pane of stepPanes) {
      const st = Number(pane.dataset.wizardStep || "1");
      pane.hidden = !verTudo && st !== etapaAtual;
    }
    for (const btn of stepBtns) {
      const st = Number(btn.dataset.wizardGo || "1");
      const ativo = !verTudo && st === etapaAtual;
      btn.classList.toggle("ativo", ativo);
      btn.setAttribute("aria-selected", ativo ? "true" : "false");
    }
    if (btnVerTudo) {
      btnVerTudo.classList.toggle("btn-primary", verTudo);
      btnVerTudo.setAttribute("aria-pressed", verTudo ? "true" : "false");
      btnVerTudo.textContent = verTudo ? "Modo Wizard (4 etapas)" : "Ver tudo";
    }
    if (btnPrev) btnPrev.disabled = verTudo || etapaAtual <= 1;
    if (btnNext) {
      btnNext.disabled = verTudo || etapaAtual >= 4;
      btnNext.textContent = etapaAtual >= 4 ? "Última etapa" : "Próxima etapa →";
    }
    if (navIndicator) {
      navIndicator.textContent = verTudo ? "Exibindo todas as 4 etapas" : ("Etapa " + etapaAtual + " de 4");
    }
    if (etapaAtual === 4 || verTudo) {
      carregarChecklist();
    }
  }

  function irParaEtapa(num, rolar) {
    etapaAtual = Math.max(1, Math.min(4, Number(num) || 1));
    verTudo = false;
    aplicarVisibilidadeWizard();
    try {
      window.history.replaceState(null, "", "#etapa-" + etapaAtual);
    } catch (_err) {
      // Ignora
    }
    if (rolar) {
      bar.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  for (const btn of stepBtns) {
    btn.addEventListener("click", function () {
      irParaEtapa(btn.dataset.wizardGo, false);
    });
  }
  if (btnVerTudo) {
    btnVerTudo.addEventListener("click", function () {
      verTudo = !verTudo;
      aplicarVisibilidadeWizard();
    });
  }
  if (btnPrev) btnPrev.addEventListener("click", function () { irParaEtapa(etapaAtual - 1, true); });
  if (btnNext) btnNext.addEventListener("click", function () { irParaEtapa(etapaAtual + 1, true); });

  function mostrarBox(el, tipo, texto) {
    if (!el) return;
    if (!texto) {
      el.style.display = "none";
      return;
    }
    el.className = "alert " + tipo;
    el.textContent = texto;
    el.style.display = "";
  }

  // --- Etapa 1: Coletor Google Maps HD ---
  const inputMapsWizard = document.getElementById("wizard-link-maps");
  const inputMapsForm = document.getElementById("ed-link-maps");
  const btnBuscarMaps = document.getElementById("btn-buscar-maps-hd");
  const btnAplicarMaps = document.getElementById("btn-aplicar-maps-hd");
  const mapsFb = document.getElementById("maps-hd-feedback");
  const mapsAcoes = document.getElementById("maps-hd-acoes");
  const mapsResumo = document.getElementById("maps-hd-resumo");
  const mapsGrade = document.getElementById("maps-hd-grade");

  if (inputMapsWizard && inputMapsForm) {
    inputMapsWizard.addEventListener("input", function () { inputMapsForm.value = inputMapsWizard.value; });
    inputMapsForm.addEventListener("input", function () { inputMapsWizard.value = inputMapsForm.value; });
  }

  function rotuloOrientacao(orient) {
    if (orient === "horizontal") return "Horizontal (ideal capa)";
    if (orient === "quadrada") return "Quadrada";
    return "Vertical (galeria)";
  }

  function renderizarFotosMaps(data) {
    if (!mapsGrade) return;
    mapsGrade.textContent = "";
    const fotos = Array.isArray(data.fotos) ? data.fotos : [];
    if (!fotos.length) {
      if (mapsAcoes) mapsAcoes.style.display = "none";
      return;
    }
    if (mapsAcoes) mapsAcoes.style.display = "";
    if (mapsResumo) {
      mapsResumo.textContent =
        fotos.length + " foto(s) HD baixada(s). Escolha 1 Capa (Hero) e marque as fotos da Galeria.";
    }

    const heroPadrao = data.hero_sugerido || fotos[0].filename;
    for (const foto of fotos) {
      const card = document.createElement("div");
      card.className = foto.filename === heroPadrao ? "maps-card selecionada-hero" : "maps-card";
      card.dataset.mapsFilename = foto.filename;

      const img = document.createElement("img");
      img.src = foto.url + "?t=" + Date.now();
      img.alt = foto.filename;
      img.className = "maps-card-img";
      card.appendChild(img);

      const body = document.createElement("div");
      body.className = "maps-card-body";

      const orientEl = document.createElement("div");
      orientEl.className = foto.orientation === "horizontal" ? "maps-orient-ok" : "maps-orient-warn";
      orientEl.textContent = rotuloOrientacao(foto.orientation);
      body.appendChild(orientEl);

      const metaEl = document.createElement("div");
      metaEl.className = "maps-card-meta";
      metaEl.textContent = foto.width + "x" + foto.height + "px · " + foto.filename;
      body.appendChild(metaEl);

      const ctrls = document.createElement("div");
      ctrls.className = "maps-card-controls";

      const lblHero = document.createElement("label");
      const radHero = document.createElement("input");
      radHero.type = "radio";
      radHero.name = "maps_hero_escolha";
      radHero.value = foto.filename;
      radHero.checked = foto.filename === heroPadrao;
      radHero.addEventListener("change", function () {
        for (const c of mapsGrade.querySelectorAll(".maps-card")) {
          c.classList.toggle("selecionada-hero", c.dataset.mapsFilename === foto.filename);
        }
      });
      lblHero.appendChild(radHero);
      lblHero.appendChild(document.createTextNode("Capa"));

      const lblGal = document.createElement("label");
      const chkGal = document.createElement("input");
      chkGal.type = "checkbox";
      chkGal.name = "maps_galeria_escolha";
      chkGal.value = foto.filename;
      chkGal.checked = true;
      lblGal.appendChild(chkGal);
      lblGal.appendChild(document.createTextNode("Galeria"));

      ctrls.appendChild(lblHero);
      ctrls.appendChild(lblGal);
      body.appendChild(ctrls);
      card.appendChild(body);
      mapsGrade.appendChild(card);
    }
  }

  async function carregarFotosMapsSalvas() {
    try {
      const resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/maps-fotos");
      if (!resp.ok) return;
      const data = await resp.json();
      if (data.ok) renderizarFotosMaps(data);
    } catch (_err) {
      // Silencioso
    }
  }

  if (btnBuscarMaps) {
    btnBuscarMaps.addEventListener("click", async function () {
      mostrarBox(mapsFb, "", "");
      const link = (inputMapsWizard ? inputMapsWizard.value : "").trim();
      if (!link) {
        mostrarBox(mapsFb, "alert-warn", "Cole o link do Google Maps acima antes de buscar fotos.");
        return;
      }
      btnBuscarMaps.disabled = true;
      btnBuscarMaps.textContent = "Buscando fotos em HD...";
      try {
        const resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/maps-fotos/coletar", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ link_maps: link, max_fotos: 12 }),
        });
        const data = await resp.json();
        if (!resp.ok || !data.ok) {
          mostrarBox(
            mapsFb,
            "alert-warn",
            data.erro || "Não foi possível coletar do Maps agora. Você pode subir fotos manualmente abaixo."
          );
          if (data.fotos && data.fotos.length) renderizarFotosMaps(data);
          return;
        }
        renderizarFotosMaps(data);
        mostrarBox(
          mapsFb,
          "alert-ok",
          data.total + " foto(s) em HD coletada(s)! Revise a Capa e clique em 'Otimizar (.webp) e Aplicar'."
        );
      } catch (_err) {
        mostrarBox(mapsFb, "alert-err", "Erro ao consultar o coletor Maps HD. Suba fotos manualmente abaixo.");
      } finally {
        btnBuscarMaps.disabled = false;
        btnBuscarMaps.textContent = "Buscar Fotos do Maps (HD)";
      }
    });
  }

  if (btnAplicarMaps) {
    btnAplicarMaps.addEventListener("click", async function () {
      mostrarBox(mapsFb, "", "");
      const heroRad = mapsGrade ? mapsGrade.querySelector('input[name="maps_hero_escolha"]:checked') : null;
      const galChecks = mapsGrade
        ? Array.from(mapsGrade.querySelectorAll('input[name="maps_galeria_escolha"]:checked'))
        : [];
      const hero = heroRad ? heroRad.value : null;
      const galeria = galChecks.map(function (c) { return c.value; });
      if (!hero && !galeria.length) {
        mostrarBox(mapsFb, "alert-warn", "Marque ao menos uma foto de Capa ou Galeria.");
        return;
      }
      btnAplicarMaps.disabled = true;
      btnAplicarMaps.textContent = "Otimizando .webp...";
      try {
        const resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/maps-fotos/aplicar", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ hero: hero, galeria: galeria }),
        });
        const data = await resp.json();
        if (!resp.ok || !data.ok) {
          mostrarBox(mapsFb, "alert-err", data.erro || "Falha ao otimizar fotos.");
          return;
        }
        mostrarBox(mapsFb, "alert-ok", data.resumo || "Fotos otimizadas e aplicadas!");
        window.location.hash = "#etapa-1";
        window.location.reload();
      } catch (_err) {
        mostrarBox(mapsFb, "alert-err", "Erro de comunicação ao aplicar fotos.");
      } finally {
        btnAplicarMaps.disabled = false;
        btnAplicarMaps.textContent = "Otimizar (.webp) e Aplicar Selecionadas";
      }
    });
  }

  // --- Etapa 4: Checklist Anti-Erro + Deploy + Envio WhatsApp ---
  const checklistGrade = document.getElementById("checklist-grade");
  const checklistSub = document.getElementById("checklist-resumo-sub");
  const btnAtualizarChk = document.getElementById("btn-atualizar-checklist");
  const inputCfProject = document.getElementById("etapa4-cf-project");
  const btnDeploy = document.getElementById("btn-etapa4-deploy");
  const linkPublicado = document.getElementById("link-etapa4-publicado");
  const etapa4Fb = document.getElementById("etapa4-feedback");
  const wppMsgEl = document.getElementById("etapa4-wpp-msg");
  const btnWppAbrir = document.getElementById("btn-etapa4-wpp-abrir");
  const btnCopiarMsg = document.getElementById("btn-etapa4-copiar-msg");
  const btnMarcarEnv = document.getElementById("btn-etapa4-marcar-enviado");

  let wppNumeroBase = "";

  function atualizarLinkWhatsappDinamico() {
    if (!btnWppAbrir || !wppMsgEl) return;
    if (!wppNumeroBase) {
      btnWppAbrir.style.display = "none";
      return;
    }
    const texto = wppMsgEl.value.trim();
    btnWppAbrir.href = "https://wa.me/" + wppNumeroBase + "?text=" + encodeURIComponent(texto);
    btnWppAbrir.style.display = "";
  }

  if (wppMsgEl) {
    wppMsgEl.addEventListener("input", atualizarLinkWhatsappDinamico);
  }

  async function carregarChecklist() {
    if (!checklistGrade) return;
    try {
      const resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/checklist");
      if (!resp.ok) return;
      const data = await resp.json();
      if (!data.ok) return;

      if (checklistSub) {
        checklistSub.textContent =
          data.resumo + (data.tem_dist ? " · Build local pronto." : " · Gere o site abaixo antes de publicar.");
      }

      checklistGrade.textContent = "";
      for (const item of data.itens || []) {
        const box = document.createElement("div");
        box.className = "checklist-item nivel-" + (item.nivel || "aviso");

        const info = document.createElement("div");
        const tit = document.createElement("div");
        tit.className = "checklist-titulo";
        tit.textContent = (item.ok ? "[OK] " : "[Revisar] ") + item.titulo;
        const det = document.createElement("div");
        det.className = "checklist-detalhe";
        det.textContent = item.detalhe || "";
        info.appendChild(tit);
        info.appendChild(det);
        box.appendChild(info);

        if (!item.ok && item.etapa) {
          const btnIr = document.createElement("button");
          btnIr.type = "button";
          btnIr.className = "btn btn-sm";
          btnIr.textContent = "Etapa " + item.etapa;
          btnIr.addEventListener("click", function () { irParaEtapa(item.etapa, true); });
          box.appendChild(btnIr);
        }
        checklistGrade.appendChild(box);
      }

      if (inputCfProject && data.cloudflare_project_name && !inputCfProject.value.trim()) {
        inputCfProject.value = data.cloudflare_project_name;
      }
      if (linkPublicado && data.deploy_url && data.deploy_url.startsWith("http")) {
        linkPublicado.href = data.deploy_url;
        linkPublicado.style.display = "";
      }
      if (wppMsgEl && data.mensagem_previa) {
        wppMsgEl.value = data.mensagem_previa;
      }
      if (data.whatsapp_previa_url) {
        const m = data.whatsapp_previa_url.match(/wa\.me\/(\d+)/);
        wppNumeroBase = m ? m[1] : "";
      }
      atualizarLinkWhatsappDinamico();
    } catch (_err) {
      // Silencioso
    }
  }

  if (btnAtualizarChk) btnAtualizarChk.addEventListener("click", carregarChecklist);

  if (btnDeploy) {
    btnDeploy.addEventListener("click", async function () {
      mostrarBox(etapa4Fb, "", "");
      const proj = (inputCfProject ? inputCfProject.value : "").trim().toLowerCase() || slug;
      btnDeploy.disabled = true;
      btnDeploy.textContent = "Publicando...";
      try {
        const resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/deploy", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ project_name: proj, modo_subpasta: false }),
        });
        const data = await resp.json();
        if (!resp.ok || !data.ok) {
          mostrarBox(etapa4Fb, "alert-err", data.erro || "Falha ao publicar no Cloudflare Pages.");
          return;
        }
        mostrarBox(etapa4Fb, "alert-ok", "Site publicado em " + data.deploy_url + "!");
        await carregarChecklist();
      } catch (_err) {
        mostrarBox(etapa4Fb, "alert-err", "Erro de comunicação ao disparar deploy.");
      } finally {
        btnDeploy.disabled = false;
        btnDeploy.textContent = "Publicar no Cloudflare Pages";
      }
    });
  }

  if (btnCopiarMsg && wppMsgEl) {
    btnCopiarMsg.addEventListener("click", async function () {
      try {
        await navigator.clipboard.writeText(wppMsgEl.value);
        mostrarBox(etapa4Fb, "alert-ok", "Mensagem copiada para a área de transferência.");
      } catch (_err) {
        mostrarBox(etapa4Fb, "alert-warn", "Selecione e copie o texto diretamente da caixa acima.");
      }
    });
  }

  if (btnMarcarEnv) {
    btnMarcarEnv.addEventListener("click", async function () {
      mostrarBox(etapa4Fb, "", "");
      btnMarcarEnv.disabled = true;
      try {
        const resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/venda", {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ status_venda: "enviado" }),
        });
        const data = await resp.json();
        if (!resp.ok || !data.ok) {
          mostrarBox(etapa4Fb, "alert-err", data.erro || "Não foi possível marcar como Enviado.");
          return;
        }
        mostrarBox(etapa4Fb, "alert-ok", "Marcado como 'Enviado'! O painel avisará o follow-up em 2 dias.");
      } catch (_err) {
        mostrarBox(etapa4Fb, "alert-err", "Erro de comunicação ao atualizar status comercial.");
      } finally {
        btnMarcarEnv.disabled = false;
      }
    });
  }

  // Inicialização: respeita #etapa-N ou ?modelo_escolhido=N
  const hashMatch = (window.location.hash || "").match(/etapa-([1-4])/);
  const temModelo = new URLSearchParams(window.location.search).has("modelo_escolhido");
  if (hashMatch) {
    etapaAtual = Number(hashMatch[1]);
  } else if (temModelo) {
    etapaAtual = 2;
  }
  aplicarVisibilidadeWizard();
  carregarFotosMapsSalvas();
})();

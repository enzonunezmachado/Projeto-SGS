(function () {
  const sec = document.getElementById("secao-midia");
  if (!sec) return;
  const slug = sec.dataset.slug;

  const dzLogo = document.getElementById("dropzone-logo");
  const inputLogo = document.getElementById("input-logo");
  const logoPreview = document.getElementById("logo-preview");
  const dzFotos = document.getElementById("dropzone-fotos");
  const inputFotos = document.getElementById("input-fotos");
  const grade = document.getElementById("galeria-grade");
  const heroBox = document.getElementById("hero-atual-box");
  const contador = document.getElementById("galeria-contador");
  const midiaFeedback = document.getElementById("midia-feedback");
  const midiaResumoStat = document.getElementById("midia-resumo-stat");

  const btnSemIa = document.getElementById("btn-gerar-sem-ia");
  const btnComIa = document.getElementById("btn-gerar-com-ia");
  const buildFeedback = document.getElementById("build-feedback");
  const statStatus = document.getElementById("stat-status");
  const statBuild = document.getElementById("stat-ultimo-build");
  const statCss = document.getElementById("stat-css-kb");

  function mostrarAlerta(el, tipo, texto) {
    el.className = "alert " + tipo;
    el.textContent = texto;
    el.style.display = "";
  }

  function formatarKb(bytes) {
    return (bytes / 1024).toFixed(1).replace(".", ",") + " KB";
  }

  function renderizarEstado(estado) {
    logoPreview.textContent = "";
    if (estado.logo) {
      const box = document.createElement("div");
      box.className = "logo-box";
      const img = document.createElement("img");
      img.src = estado.logo.url + "?t=" + Date.now();
      img.alt = "Logo atual";
      img.className = "logo-thumb";
      const info = document.createElement("div");
      info.className = "thumb-meta";
      const nome = document.createElement("span");
      nome.className = "mono";
      nome.textContent = estado.logo.nome + " (" + formatarKb(estado.logo.tamanho_bytes) + ")";
      const btnDel = document.createElement("button");
      btnDel.type = "button";
      btnDel.className = "btn btn-sm";
      btnDel.textContent = "Remover logo";
      btnDel.addEventListener("click", function () { removerArquivo(estado.logo.nome); });
      info.appendChild(nome);
      info.appendChild(btnDel);
      box.appendChild(img);
      box.appendChild(info);
      logoPreview.appendChild(box);
    } else {
      const vazio = document.createElement("p");
      vazio.className = "field-hint";
      vazio.textContent = "Nenhuma logo enviada. Sem logo, o site exibe um wordmark limpo.";
      logoPreview.appendChild(vazio);
    }

    contador.textContent = estado.total + " / " + estado.limite + " fotos";
    if (midiaResumoStat) {
      midiaResumoStat.textContent = (estado.logo ? "Logo ok" : "Sem logo") + " · " + estado.total + " foto(s)";
    }
    document.dispatchEvent(new CustomEvent("sgs:logo-updated", { detail: estado }));

    if (heroBox) {
      heroBox.textContent = "";
      if (estado.hero) {
        const banner = document.createElement("div");
        banner.className = "hero-banner-card";
        const esq = document.createElement("div");
        esq.style.display = "flex";
        esq.style.alignItems = "center";
        esq.style.gap = "10px";
        const thumb = document.createElement("img");
        thumb.src = estado.hero.url + "?t=" + Date.now();
        thumb.alt = "Capa do Hero";
        thumb.style.width = "64px";
        thumb.style.height = "44px";
        thumb.style.objectFit = "cover";
        thumb.style.borderRadius = "6px";
        const txt = document.createElement("span");
        txt.style.fontSize = "13px";
        txt.style.fontWeight = "600";
        txt.textContent = estado.hero_origem_nome
          ? "Capa do Hero definida: " + estado.hero_origem_nome
          : "Capa do Hero definida: " + estado.hero.nome;
        esq.appendChild(thumb);
        esq.appendChild(txt);
        const btnDelHero = document.createElement("button");
        btnDelHero.type = "button";
        btnDelHero.className = "btn btn-sm";
        btnDelHero.textContent = "Remover capa";
        btnDelHero.addEventListener("click", function () { removerArquivo(estado.hero.nome); });
        banner.appendChild(esq);
        banner.appendChild(btnDelHero);
        heroBox.appendChild(banner);
      }
    }

    grade.textContent = "";
    if (!estado.fotos.length) {
      const p = document.createElement("p");
      p.className = "field-hint";
      p.textContent = "Nenhuma foto na galeria ainda.";
      grade.appendChild(p);
      return;
    }

    for (const foto of estado.fotos) {
      const card = document.createElement("div");
      card.className = foto.eh_capa ? "thumb-card thumb-card-capa" : "thumb-card";
      const img = document.createElement("img");
      img.src = foto.url + "?t=" + Date.now();
      img.alt = foto.nome;
      img.className = "thumb-img";
      card.appendChild(img);

      if (foto.eh_capa) {
        const badge = document.createElement("span");
        badge.className = "thumb-badge-capa";
        badge.textContent = "Capa do Hero";
        card.appendChild(badge);
      }

      const rodape = document.createElement("div");
      rodape.className = "thumb-foot";
      const label = document.createElement("span");
      label.className = "mono thumb-name";
      label.textContent = foto.nome;
      rodape.appendChild(label);
      card.appendChild(rodape);

      const acoes = document.createElement("div");
      acoes.className = "thumb-actions";
      const btnCapa = document.createElement("button");
      btnCapa.type = "button";
      btnCapa.className = foto.eh_capa ? "btn btn-sm btn-primary" : "btn btn-sm";
      btnCapa.textContent = foto.eh_capa ? "Capa atual" : "Usar como capa";
      btnCapa.disabled = Boolean(foto.eh_capa);
      btnCapa.addEventListener("click", function () { definirCapaHero(foto.nome); });

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-sm";
      btn.textContent = "Remover";
      btn.addEventListener("click", function () { removerArquivo(foto.nome); });
      acoes.appendChild(btnCapa);
      acoes.appendChild(btn);
      card.appendChild(acoes);
      grade.appendChild(card);
    }
  }

  async function carregarMidia() {
    try {
      const resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/midia");
      if (!resp.ok) return;
      renderizarEstado(await resp.json());
    } catch (_err) {
      mostrarAlerta(midiaFeedback, "alert-err", "Não foi possível carregar as imagens.");
    }
  }

  async function enviarLogo(file) {
    if (!file) return;
    midiaFeedback.style.display = "none";
    const fd = new FormData();
    fd.append("arquivo", file);
    try {
      const resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/midia/logo", {
        method: "POST",
        body: fd,
      });
      const data = await resp.json();
      if (!resp.ok) {
        mostrarAlerta(midiaFeedback, "alert-err", data.detail || data.erro || "Falha ao enviar logo.");
        return;
      }
      renderizarEstado(data);
      if (data.aviso) {
        mostrarAlerta(midiaFeedback, "alert-warn", data.aviso);
      } else {
        mostrarAlerta(midiaFeedback, "alert-ok", "Logo atualizada com sucesso.");
      }
    } catch (_err) {
      mostrarAlerta(midiaFeedback, "alert-err", "Erro de comunicação ao enviar logo.");
    }
  }

  async function enviarFotos(fileList) {
    if (!fileList || !fileList.length) return;
    midiaFeedback.style.display = "none";
    const fd = new FormData();
    for (const f of fileList) fd.append("arquivos", f);
    try {
      const resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/midia/fotos", {
        method: "POST",
        body: fd,
      });
      const data = await resp.json();
      if (!resp.ok) {
        mostrarAlerta(midiaFeedback, "alert-err", data.detail || data.erro || "Falha ao enviar fotos.");
        return;
      }
      renderizarEstado(data);
      mostrarAlerta(midiaFeedback, "alert-ok", fileList.length + " foto(s) adicionada(s) à galeria.");
    } catch (_err) {
      mostrarAlerta(midiaFeedback, "alert-err", "Erro de comunicação ao enviar fotos.");
    }
  }

  async function removerArquivo(nomeArquivo) {
    midiaFeedback.style.display = "none";
    try {
      const resp = await fetch(
        "/api/clientes/" + encodeURIComponent(slug) + "/midia/" + encodeURIComponent(nomeArquivo),
        { method: "DELETE" }
      );
      const data = await resp.json();
      if (!resp.ok) {
        mostrarAlerta(midiaFeedback, "alert-err", data.detail || data.erro || "Não foi possível remover.");
        return;
      }
      renderizarEstado(data);
      mostrarAlerta(midiaFeedback, "alert-ok", "Arquivo '" + nomeArquivo + "' removido.");
    } catch (_err) {
      mostrarAlerta(midiaFeedback, "alert-err", "Erro ao remover arquivo.");
    }
  }

  async function definirCapaHero(nomeArquivo) {
    midiaFeedback.style.display = "none";
    try {
      const resp = await fetch(
        "/api/clientes/" + encodeURIComponent(slug) + "/midia/hero/" + encodeURIComponent(nomeArquivo),
        { method: "POST" }
      );
      const data = await resp.json();
      if (!resp.ok) {
        mostrarAlerta(midiaFeedback, "alert-err", data.detail || data.erro || "Não foi possível definir capa.");
        return;
      }
      renderizarEstado(data);
      mostrarAlerta(midiaFeedback, "alert-ok", "Foto '" + nomeArquivo + "' definida como capa do Hero.");
    } catch (_err) {
      mostrarAlerta(midiaFeedback, "alert-err", "Erro ao definir capa do Hero.");
    }
  }

  function configurarDropzone(zona, input, aoSelecionar) {
    zona.addEventListener("click", function () { input.click(); });
    zona.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        input.click();
      }
    });
    input.addEventListener("change", function () {
      aoSelecionar(input.files);
      input.value = "";
    });
    zona.addEventListener("dragover", function (ev) {
      ev.preventDefault();
      zona.classList.add("dropzone-ativa");
    });
    zona.addEventListener("dragleave", function () { zona.classList.remove("dropzone-ativa"); });
    zona.addEventListener("drop", function (ev) {
      ev.preventDefault();
      zona.classList.remove("dropzone-ativa");
      if (ev.dataTransfer && ev.dataTransfer.files.length) aoSelecionar(ev.dataTransfer.files);
    });
  }

  configurarDropzone(dzLogo, inputLogo, function (files) { enviarLogo(files[0]); });
  configurarDropzone(dzFotos, inputFotos, enviarFotos);

  async function dispararBuild(usarIa) {
    buildFeedback.style.display = "none";
    btnSemIa.disabled = true;
    btnComIa.disabled = true;
    const ativo = usarIa ? btnComIa : btnSemIa;
    const textoOriginal = ativo.textContent;
    ativo.textContent = "Gerando site...";

    const presetMarcado = document.querySelector('input[name="preset"]:checked');
    const presetVal = presetMarcado ? presetMarcado.value : null;

    try {
      const resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/gerar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ usar_ia: usarIa, preset: presetVal }),
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        mostrarAlerta(buildFeedback, "alert-err", data.erro || data.detail || "Falha ao gerar site.");
        return;
      }
      const temLogoEnviada = Boolean(logoPreview.querySelector("img"));
      const caiuWordmarkComLogo = Boolean(data.usar_wordmark && temLogoEnviada);
      buildFeedback.className = caiuWordmarkComLogo ? "alert alert-warn" : "alert alert-ok";
      buildFeedback.textContent = "";

      const origemTexto = {
        manual: "manual",
        logo: "extraída da logo",
        paleta_nicho: "paleta do nicho",
      };
      const resumoDiag = [];
      if (data.tema_brand) {
        const orig = origemTexto[data.tema_origem] || data.tema_origem || "";
        resumoDiag.push("Cor: " + data.tema_brand + (orig ? " (" + orig + ")" : ""));
      }
      if (typeof data.fotos_galeria === "number") {
        resumoDiag.push("Galeria: " + data.fotos_galeria + " foto(s)");
      }
      resumoDiag.push(data.usar_wordmark ? "Cabeçalho: Wordmark" : "Cabeçalho: Logo aplicada");

      const msgBuild = document.createElement("div");
      msgBuild.textContent =
        "Site gerado! Preset: " + data.preset +
        " · styles.css: " + data.css_kb +
        " (" + data.css_bytes + " bytes) · " + data.duracao_ms + " ms.";

      const msgDiag = document.createElement("div");
      msgDiag.style.marginTop = "4px";
      msgDiag.style.fontSize = "13px";
      msgDiag.textContent = caiuWordmarkComLogo
        ? "Aviso: a logo enviada não pôde ser aplicada (resolução baixa ou recorte falhou) e virou wordmark. Tente reenviar PNG maior ou marcar 'Não remover fundo da logo'. · " + resumoDiag.join(" · ")
        : resumoDiag.join(" · ");

      const acoesBuild = document.createElement("div");
      acoesBuild.className = "feedback-actions";

      const btnPreview = document.createElement("a");
      btnPreview.className = "btn btn-primary btn-sm";
      btnPreview.href = "/clientes/" + encodeURIComponent(slug) + "/preview";
      btnPreview.textContent = "Abrir Preview agora";

      const btnNovaAba = document.createElement("a");
      btnNovaAba.className = "btn btn-sm";
      btnNovaAba.href = "/preview/" + encodeURIComponent(slug) + "/";
      btnNovaAba.target = "_blank";
      btnNovaAba.rel = "noopener noreferrer";
      btnNovaAba.textContent = "Abrir site em nova aba";

      acoesBuild.appendChild(btnPreview);
      acoesBuild.appendChild(btnNovaAba);
      buildFeedback.appendChild(msgBuild);
      buildFeedback.appendChild(msgDiag);
      buildFeedback.appendChild(acoesBuild);
      buildFeedback.style.display = "";

      if (statStatus) {
        statStatus.textContent = "Gerado";
        statStatus.className = "stat-value status-gerado";
      }
      if (statBuild) statBuild.textContent = "Agora mesmo";
      if (statCss) statCss.textContent = data.css_kb;
    } catch (_err) {
      mostrarAlerta(buildFeedback, "alert-err", "Erro de comunicação ao gerar o site.");
    } finally {
      btnSemIa.disabled = false;
      btnComIa.disabled = false;
      ativo.textContent = textoOriginal;
    }
  }

  if (btnSemIa) btnSemIa.addEventListener("click", function () { dispararBuild(false); });
  if (btnComIa) btnComIa.addEventListener("click", function () { dispararBuild(true); });

  let alvoPaste = "galeria";
  const botoesPaste = Array.from(document.querySelectorAll("[data-paste-alvo]"));
  for (const btn of botoesPaste) {
    btn.addEventListener("click", function () {
      alvoPaste = btn.dataset.pasteAlvo === "logo" ? "logo" : "galeria";
      for (const b of botoesPaste) {
        const ativo = b === btn;
        b.classList.toggle("ativo", ativo);
        b.setAttribute("aria-pressed", ativo ? "true" : "false");
      }
    });
  }

  function normalizarArquivoColado(file, idx) {
    if (!file) return null;
    if (/\.(jpe?g|png|webp)$/i.test(file.name || "")) return file;
    const extPorMime = {
      "image/png": ".png",
      "image/jpeg": ".jpg",
      "image/jpg": ".jpg",
      "image/webp": ".webp",
    };
    const ext = extPorMime[(file.type || "").toLowerCase()];
    if (!ext) return file;
    return new File([file], "colagem_" + (idx + 1) + ext, { type: file.type });
  }

  function extrairImagensClipboard(clipboardData) {
    if (!clipboardData) return [];
    const imagens = [];
    if (clipboardData.items && clipboardData.items.length) {
      for (const item of clipboardData.items) {
        if (item.kind === "file" && item.type && item.type.startsWith("image/")) {
          const arq = item.getAsFile();
          if (arq) imagens.push(normalizarArquivoColado(arq, imagens.length));
        }
      }
    } else if (clipboardData.files && clipboardData.files.length) {
      for (const arq of clipboardData.files) {
        if (arq.type && arq.type.startsWith("image/")) {
          imagens.push(normalizarArquivoColado(arq, imagens.length));
        }
      }
    }
    return imagens.filter(Boolean);
  }

  document.addEventListener("paste", function (ev) {
    const imagens = extrairImagensClipboard(ev.clipboardData);
    const foco = document.activeElement;
    const emCampoTexto =
      foco && (foco.tagName === "INPUT" || foco.tagName === "TEXTAREA" || foco.isContentEditable);
    if (!imagens.length) {
      if (emCampoTexto) return;
      return;
    }

    ev.preventDefault();
    if (alvoPaste === "logo") {
      enviarLogo(imagens[0]);
      return;
    }
    enviarFotos(imagens);
  });

  carregarMidia();
})();

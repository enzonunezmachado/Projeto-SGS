/* Fase 4 — Estúdio Pós-Venda: gestão segura de Fotos, Capa, Reordenação, Upload e Maps */
(function () {
  "use strict";

  var root = document.getElementById("estudio-root");
  if (!root) return;

  var slug = root.getAttribute("data-slug") || "";
  var midiaFeedbackEl = document.getElementById("est-midia-feedback");
  var heroBox = document.getElementById("est-hero-box");
  var galeriaLista = document.getElementById("est-galeria-lista");
  var fotosCountEl = document.getElementById("est-fotos-count");
  var inputFotos = document.getElementById("est-input-fotos");
  var inputLogo = document.getElementById("est-input-logo");
  var btnMaps = document.getElementById("est-btn-maps");
  var mapsWrap = document.getElementById("est-maps-wrap");
  var mapsGrid = document.getElementById("est-maps-grid");
  var mapsPaginacao = document.getElementById("est-maps-paginacao");
  var mapsResumo = document.getElementById("est-maps-resumo");
  var btnMapsAplicar = document.getElementById("est-btn-maps-aplicar");

  var estadoMidia = { fotos: [], hero: null };

  function mostrarAlerta(tipo, msg) {
    if (!midiaFeedbackEl) return;
    midiaFeedbackEl.className = "alert alert-" + (tipo === "ok" ? "ok" : "error");
    midiaFeedbackEl.textContent = msg;
    midiaFeedbackEl.style.display = "block";
  }

  function limpar(node) {
    while (node && node.firstChild) node.removeChild(node.firstChild);
  }

  function criar(tag, cls, texto) {
    var el = document.createElement(tag);
    if (cls) el.className = cls;
    if (texto !== undefined && texto !== null) el.textContent = String(texto);
    return el;
  }

  function renderMidia() {
    var fotos = estadoMidia.fotos || [];
    if (fotosCountEl) fotosCountEl.textContent = "(" + fotos.length + ")";

    if (heroBox) {
      limpar(heroBox);
      if (estadoMidia.hero) {
        var wrap = criar("div", "est-hero-preview");
        var img = criar("img");
        img.src = estadoMidia.hero.url + "?t=" + Date.now();
        img.alt = "Capa atual";
        var info = criar("div");
        info.appendChild(criar("strong", "", "Capa (Hero) ativa"));
        info.appendChild(criar("div", "field-hint mono", estadoMidia.hero.nome));
        wrap.appendChild(img);
        wrap.appendChild(info);
        heroBox.appendChild(wrap);
      } else {
        heroBox.appendChild(criar("p", "field-hint", "Nenhuma foto definida como Capa ainda. Escolha uma foto abaixo."));
      }
    }

    if (!galeriaLista) return;
    limpar(galeriaLista);
    if (!fotos.length) {
      galeriaLista.appendChild(criar("p", "field-hint", "Nenhuma foto na galeria. Suba fotos do PC ou busque do Maps abaixo."));
      return;
    }

    fotos.forEach(function (foto, idx) {
      var row = criar("div", "est-foto-item");
      var img = criar("img");
      img.src = foto.url + "?t=" + Date.now();
      img.alt = foto.nome;
      var info = criar("div", "est-foto-info");
      info.appendChild(criar("span", "est-foto-name mono", foto.nome));
      info.appendChild(criar("span", "field-hint", foto.eh_capa ? "Usada como Capa" : "Posição #" + (idx + 1)));

      var acoes = criar("div", "est-foto-actions");
      var btnUp = criar("button", "btn btn-sm", "↑");
      btnUp.type = "button";
      btnUp.disabled = idx === 0;
      btnUp.title = "Subir posição";
      btnUp.addEventListener("click", function () { moverFoto(idx, idx - 1); });

      var btnDown = criar("button", "btn btn-sm", "↓");
      btnDown.type = "button";
      btnDown.disabled = idx === fotos.length - 1;
      btnDown.title = "Descer posição";
      btnDown.addEventListener("click", function () { moverFoto(idx, idx + 1); });

      var btnCapa = criar("button", "btn btn-sm", foto.eh_capa ? "Capa" : "Virar capa");
      btnCapa.type = "button";
      btnCapa.disabled = Boolean(foto.eh_capa);
      btnCapa.addEventListener("click", function () { definirCapa(foto.nome); });

      var btnDel = criar("button", "btn btn-sm btn-danger", "Remover");
      btnDel.type = "button";
      btnDel.addEventListener("click", function () { removerFoto(foto.nome); });

      acoes.appendChild(btnUp);
      acoes.appendChild(btnDown);
      acoes.appendChild(btnCapa);
      acoes.appendChild(btnDel);

      row.appendChild(img);
      row.appendChild(info);
      row.appendChild(acoes);
      galeriaLista.appendChild(row);
    });
  }

  async function carregarMidia() {
    try {
      var resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/midia");
      var data = await resp.json();
      if (resp.ok && data.ok) {
        estadoMidia = data;
        renderMidia();
      }
    } catch (err) {
      // silencioso no carregamento inicial
    }
  }

  async function moverFoto(de, para) {
    var nomes = (estadoMidia.fotos || []).map(function (f) { return f.nome; });
    if (para < 0 || para >= nomes.length) return;
    var tmp = nomes[de];
    nomes[de] = nomes[para];
    nomes[para] = tmp;
    var resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/midia/reordenar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ordem: nomes }),
    });
    var data = await resp.json();
    if (resp.ok && data.ok) {
      estadoMidia = data;
      renderMidia();
      mostrarAlerta("ok", "Ordem atualizada. Clique em 'Salvar e Atualizar Preview'.");
    } else {
      mostrarAlerta("error", data.erro || "Erro ao reordenar fotos.");
    }
  }

  async function definirCapa(nome) {
    var resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/midia/hero/" + encodeURIComponent(nome), {
      method: "POST",
    });
    var data = await resp.json();
    if (resp.ok && data.ok) {
      estadoMidia = data;
      renderMidia();
      mostrarAlerta("ok", "Nova Capa definida. Clique em 'Salvar e Atualizar Preview'.");
    }
  }

  async function removerFoto(nome) {
    var resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/midia/" + encodeURIComponent(nome), {
      method: "DELETE",
    });
    var data = await resp.json();
    if (resp.ok && data.ok) {
      estadoMidia = data;
      renderMidia();
      mostrarAlerta("ok", "Foto removida.");
    }
  }

  if (inputFotos) {
    inputFotos.addEventListener("change", async function () {
      if (!inputFotos.files || !inputFotos.files.length) return;
      var fd = new FormData();
      Array.prototype.forEach.call(inputFotos.files, function (arq) { fd.append("arquivos", arq); });
      var resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/midia/fotos", { method: "POST", body: fd });
      var data = await resp.json();
      inputFotos.value = "";
      if (resp.ok && data.ok) {
        estadoMidia = data;
        renderMidia();
        mostrarAlerta("ok", "Fotos adicionadas. Clique em 'Salvar e Atualizar Preview'.");
      } else {
        mostrarAlerta("error", data.detail || data.erro || "Falha ao subir fotos.");
      }
    });
  }

  if (inputLogo) {
    inputLogo.addEventListener("change", async function () {
      if (!inputLogo.files || !inputLogo.files[0]) return;
      var fd = new FormData();
      fd.append("arquivo", inputLogo.files[0]);
      var resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/midia/logo", { method: "POST", body: fd });
      var data = await resp.json();
      inputLogo.value = "";
      if (resp.ok && data.ok) {
        mostrarAlerta("ok", data.aviso || "Logo atualizada. Clique em 'Salvar e Atualizar Preview'.");
      } else {
        mostrarAlerta("error", data.detail || data.erro || "Falha ao subir logo.");
      }
    });
  }

  var paginadorMaps =
    window.SGSMapsPaginador && mapsGrid
      ? window.SGSMapsPaginador.criar({
          gradeEl: mapsGrid,
          paginacaoEl: mapsPaginacao,
          resumoEl: mapsResumo,
          modo: "estudio",
          porPagina: 6,
          maxSelecionadas: 12,
          onLimiteAtingido: function (msg) { mostrarAlerta("error", msg); },
          onChange: function (st) { if (mapsWrap) mapsWrap.hidden = st.totalColetadas === 0; },
        })
      : null;

  async function carregarMapsSalvas() {
    if (!paginadorMaps) return;
    try {
      var resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/maps-fotos");
      var data = await resp.json();
      if (resp.ok && data.ok && data.fotos && data.fotos.length) {
        paginadorMaps.setFotos(data.fotos, data.hero_sugerido);
      }
    } catch (err) {
      // silencioso
    }
  }

  if (btnMaps) {
    btnMaps.addEventListener("click", async function () {
      var linkMaps = root.getAttribute("data-link-maps") || "";
      if (!linkMaps) {
        mostrarAlerta("error", "Este cliente não tem Link do Google Maps salvo. Adicione na Etapa 1 do Wizard.");
        return;
      }
      btnMaps.disabled = true;
      btnMaps.textContent = "Coletando...";
      try {
        var resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/maps-fotos/coletar", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ link_maps: linkMaps, max_fotos: 48 }),
        });
        var data = await resp.json();
        var lista = data.fotos || [];
        if (paginadorMaps && lista.length) {
          paginadorMaps.setFotos(lista, data.hero_sugerido);
        }
        mostrarAlerta(
          data.ok ? "ok" : "error",
          data.ok ? (lista.length + " foto(s) coletada(s) do Maps. Navegue pelas páginas e escolha até 12.") : (data.erro || "Não foi possível coletar fotos.")
        );
      } catch (err) {
        mostrarAlerta("error", "Falha ao coletar fotos do Maps.");
      } finally {
        btnMaps.disabled = false;
        btnMaps.textContent = "Buscar fotos no Maps";
      }
    });
  }

  if (btnMapsAplicar) {
    btnMapsAplicar.addEventListener("click", async function () {
      var sel = paginadorMaps ? paginadorMaps.obterSelecao() : { hero: null, galeria: [], totalUnicas: 0 };
      if (!sel.hero && !sel.galeria.length) {
        mostrarAlerta("error", "Marque ao menos 1 foto do Maps para aplicar.");
        return;
      }
      if (sel.totalUnicas > 12) {
        mostrarAlerta("error", "Selecione no máximo 12 fotos no total (incluindo a Capa).");
        return;
      }
      var resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/maps-fotos/aplicar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ hero: sel.hero, galeria: sel.galeria }),
      });
      var data = await resp.json();
      if (resp.ok && data.ok) {
        mostrarAlerta("ok", data.resumo || "Fotos do Maps aplicadas.");
        carregarMidia();
      } else {
        mostrarAlerta("error", data.erro || "Falha ao aplicar fotos.");
      }
    });
  }

  var btnAvMaps = document.getElementById("est-btn-av-maps");
  var avResumoEl = document.getElementById("est-av-resumo");
  var estFeedbackEl = document.getElementById("est-feedback");

  function mostrarAlertaEstudio(tipo, msg) {
    var alvo = estFeedbackEl || midiaFeedbackEl;
    if (!alvo) return;
    alvo.className = "alert alert-" + (tipo === "ok" ? "ok" : "error");
    alvo.textContent = msg;
    alvo.style.display = "block";
  }

  if (btnAvMaps) {
    btnAvMaps.addEventListener("click", async function () {
      var linkMaps = root.getAttribute("data-link-maps") || "";
      if (!linkMaps) {
        mostrarAlertaEstudio("error", "Este cliente não tem Link do Google Maps salvo. Adicione na Etapa 1 do Wizard.");
        return;
      }
      btnAvMaps.disabled = true;
      btnAvMaps.textContent = "Buscando avaliações...";
      try {
        var resp = await fetch("/api/clientes/" + encodeURIComponent(slug) + "/avaliacoes/coletar-maps", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ link_maps: linkMaps, substituir: false }),
        });
        var data = await resp.json();
        if (resp.ok && data.ok) {
          var qtd = Array.isArray(data.avaliacoes) ? data.avaliacoes.length : 0;
          if (avResumoEl) avResumoEl.textContent = qtd + "/6 depoimentos reais do Google Maps";
          var chkAv = document.getElementById("est-sec-avaliacoes");
          if (chkAv) chkAv.checked = true;
          mostrarAlertaEstudio("ok", data.resumo || "Avaliações importadas do Google Maps.");
        } else {
          mostrarAlertaEstudio("error", data.erro || "Não foi possível coletar avaliações do Google Maps.");
        }
      } catch (err) {
        mostrarAlertaEstudio("error", "Falha ao coletar avaliações do Google Maps.");
      } finally {
        btnAvMaps.disabled = false;
        btnAvMaps.textContent = "Buscar avaliações do Google Maps";
      }
    });
  }

  carregarMidia();
  carregarMapsSalvas();
})();

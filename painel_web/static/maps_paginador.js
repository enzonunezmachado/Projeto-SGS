/* Paginador compartilhado de fotos do Google Maps (6 por página, seleção persistente até 12) */
(function (global) {
  "use strict";

  function limpar(node) {
    while (node && node.firstChild) node.removeChild(node.firstChild);
  }

  function criar(tag, cls, texto) {
    var el = document.createElement(tag);
    if (cls) el.className = cls;
    if (texto !== undefined && texto !== null) el.textContent = String(texto);
    return el;
  }

  function rotuloOrientacao(orient) {
    if (orient === "horizontal") return "Horizontal (ideal capa)";
    if (orient === "quadrada") return "Quadrada";
    return "Vertical (galeria)";
  }

  function paginasVisiveis(atual, total) {
    if (total <= 7) {
      var todas = [];
      for (var i = 1; i <= total; i++) todas.push(i);
      return todas;
    }
    var set = [1, total, atual - 1, atual, atual + 1].filter(function (n) {
      return n >= 1 && n <= total;
    });
    set.sort(function (a, b) { return a - b; });
    var unicas = [];
    for (var j = 0; j < set.length; j++) {
      if (j === 0 || set[j] !== set[j - 1]) unicas.push(set[j]);
    }
    var saida = [];
    for (var k = 0; k < unicas.length; k++) {
      if (k > 0 && unicas[k] - unicas[k - 1] > 1) saida.push("...");
      saida.push(unicas[k]);
    }
    return saida;
  }

  function criarPaginador(opts) {
    var gradeEl = opts.gradeEl;
    var paginacaoEl = opts.paginacaoEl;
    var resumoEl = opts.resumoEl || null;
    var modo = opts.modo === "estudio" ? "estudio" : "wizard";
    var porPagina = Math.max(1, Number(opts.porPagina || 6));
    var maxSel = Math.max(1, Number(opts.maxSelecionadas || 12));
    var onLimite = typeof opts.onLimiteAtingido === "function" ? opts.onLimiteAtingido : function () {};
    var onChange = typeof opts.onChange === "function" ? opts.onChange : function () {};

    var fotos = [];
    var hero = null;
    var galeriaSet = new Set();
    var paginaAtual = 1;
    var filtro = "todas";
    var cacheBust = Date.now();

    function totalUnicasSelecionadas() {
      var u = new Set(galeriaSet);
      if (hero) u.add(hero);
      return u.size;
    }

    function listaFiltrada() {
      if (filtro !== "selecionadas") return fotos;
      return fotos.filter(function (f) {
        return f.filename === hero || galeriaSet.has(f.filename);
      });
    }

    function atualizarResumo() {
      var totalSel = totalUnicasSelecionadas();
      if (resumoEl) {
        resumoEl.textContent =
          fotos.length +
          " foto(s) coletada(s) do Maps · " +
          totalSel +
          " / " +
          maxSel +
          " selecionada(s) (escolha 1 Capa e até " +
          maxSel +
          " no total).";
      }
      onChange({ hero: hero, galeria: Array.from(galeriaSet), totalUnicas: totalSel, totalColetadas: fotos.length });
    }

    function criarCardWizard(foto) {
      var ehHero = foto.filename === hero;
      var card = criar("div", ehHero ? "maps-card selecionada-hero" : "maps-card");
      card.dataset.mapsFilename = foto.filename;

      var img = criar("img", "maps-card-img");
      img.src = foto.url + "?t=" + cacheBust;
      img.alt = foto.filename;
      img.loading = "lazy";
      card.appendChild(img);

      var body = criar("div", "maps-card-body");
      body.appendChild(
        criar("div", foto.orientation === "horizontal" ? "maps-orient-ok" : "maps-orient-warn", rotuloOrientacao(foto.orientation))
      );
      body.appendChild(criar("div", "maps-card-meta", foto.width + "x" + foto.height + "px · " + foto.filename));

      var ctrls = criar("div", "maps-card-controls");
      var lblHero = criar("label");
      var radHero = criar("input");
      radHero.type = "radio";
      radHero.name = "maps_hero_escolha";
      radHero.value = foto.filename;
      radHero.checked = ehHero;
      radHero.addEventListener("change", function () { selecionarHero(foto.filename); });
      lblHero.appendChild(radHero);
      lblHero.appendChild(document.createTextNode("Capa"));

      var lblGal = criar("label");
      var chkGal = criar("input");
      chkGal.type = "checkbox";
      chkGal.name = "maps_galeria_escolha";
      chkGal.value = foto.filename;
      chkGal.checked = galeriaSet.has(foto.filename);
      chkGal.addEventListener("change", function () { alternarGaleria(foto.filename, chkGal); });
      lblGal.appendChild(chkGal);
      lblGal.appendChild(document.createTextNode("Galeria"));

      ctrls.appendChild(lblHero);
      ctrls.appendChild(lblGal);
      body.appendChild(ctrls);
      card.appendChild(body);
      return card;
    }

    function criarCardEstudio(foto) {
      var ehHero = foto.filename === hero;
      var card = criar("div", ehHero ? "est-maps-card ativa" : "est-maps-card");
      var img = criar("img");
      img.src = foto.url + "?t=" + cacheBust;
      img.alt = foto.filename;
      img.loading = "lazy";
      card.appendChild(img);

      var ctrls = criar("div", "est-maps-card-ctrls");
      var lblHero = criar("label", "est-check-inline");
      var radHero = criar("input");
      radHero.type = "radio";
      radHero.name = "est_maps_hero";
      radHero.value = foto.filename;
      radHero.checked = ehHero;
      radHero.addEventListener("change", function () { selecionarHero(foto.filename); });
      lblHero.appendChild(radHero);
      lblHero.appendChild(criar("span", "", "Capa"));

      var lblGal = criar("label", "est-check-inline");
      var chk = criar("input");
      chk.type = "checkbox";
      chk.className = "est-maps-gal";
      chk.value = foto.filename;
      chk.checked = galeriaSet.has(foto.filename);
      chk.addEventListener("change", function () { alternarGaleria(foto.filename, chk); });
      lblGal.appendChild(chk);
      lblGal.appendChild(criar("span", "", "Usar"));

      ctrls.appendChild(lblHero);
      ctrls.appendChild(lblGal);
      card.appendChild(ctrls);
      card.appendChild(criar("div", "est-maps-orient", foto.orientation));
      return card;
    }

    function selecionarHero(filename) {
      var jaEstava = filename === hero || galeriaSet.has(filename);
      if (!jaEstava && totalUnicasSelecionadas() >= maxSel) {
        if (hero && !galeriaSet.has(hero)) {
          hero = filename;
        } else {
          onLimite("Limite máximo de " + maxSel + " fotos atingido. Desmarque uma foto antes de escolher outra Capa.");
          render();
          return;
        }
      } else {
        hero = filename;
      }
      render();
    }

    function alternarGaleria(filename, chkEl) {
      if (chkEl.checked) {
        var jaContada = filename === hero || galeriaSet.has(filename);
        if (!jaContada && totalUnicasSelecionadas() >= maxSel) {
          chkEl.checked = false;
          onLimite("Limite máximo de " + maxSel + " fotos atingido. Desmarque alguma foto para escolher outra.");
          return;
        }
        galeriaSet.add(filename);
      } else {
        galeriaSet.delete(filename);
      }
      atualizarResumo();
      renderPaginacao();
    }

    function renderPaginacao() {
      if (!paginacaoEl) return;
      limpar(paginacaoEl);
      if (!fotos.length) return;

      var lista = listaFiltrada();
      var totalPaginas = Math.max(1, Math.ceil(lista.length / porPagina));
      if (paginaAtual > totalPaginas) paginaAtual = totalPaginas;
      var totalSel = totalUnicasSelecionadas();

      var barraTopo = criar("div", "maps-pager-meta");
      var filtros = criar("div", "maps-pager-filters");

      var btnTodas = criar("button", "btn btn-sm" + (filtro === "todas" ? " btn-primary" : ""), "Todas (" + fotos.length + ")");
      btnTodas.type = "button";
      btnTodas.addEventListener("click", function () { filtro = "todas"; paginaAtual = 1; render(); });

      var btnSel = criar("button", "btn btn-sm" + (filtro === "selecionadas" ? " btn-primary" : ""), "Selecionadas (" + totalSel + "/" + maxSel + ")");
      btnSel.type = "button";
      btnSel.addEventListener("click", function () { filtro = "selecionadas"; paginaAtual = 1; render(); });

      var btnLimpar = criar("button", "btn btn-sm", "Limpar seleção");
      btnLimpar.type = "button";
      btnLimpar.disabled = totalSel === 0;
      btnLimpar.addEventListener("click", function () {
        hero = null;
        galeriaSet.clear();
        if (filtro === "selecionadas") filtro = "todas";
        paginaAtual = 1;
        render();
      });

      filtros.appendChild(btnTodas);
      filtros.appendChild(btnSel);
      filtros.appendChild(btnLimpar);
      barraTopo.appendChild(filtros);

      var ini = lista.length ? (paginaAtual - 1) * porPagina + 1 : 0;
      var fim = Math.min(lista.length, paginaAtual * porPagina);
      barraTopo.appendChild(
        criar("span", "field-hint tabular", "Página " + paginaAtual + " de " + totalPaginas + " · Mostrando " + ini + "–" + fim + " de " + lista.length)
      );
      paginacaoEl.appendChild(barraTopo);

      if (totalPaginas <= 1) return;

      var nav = criar("nav", "maps-pager-nav");
      nav.setAttribute("aria-label", "Paginação das fotos do Google Maps");

      var btnPrev = criar("button", "maps-page-btn", "← Anterior");
      btnPrev.type = "button";
      btnPrev.disabled = paginaAtual <= 1;
      btnPrev.addEventListener("click", function () {
        if (paginaAtual > 1) { paginaAtual -= 1; render(); }
      });
      nav.appendChild(btnPrev);

      paginasVisiveis(paginaAtual, totalPaginas).forEach(function (item) {
        if (item === "...") {
          nav.appendChild(criar("span", "maps-page-ellipsis", "…"));
          return;
        }
        var btnNum = criar("button", "maps-page-btn" + (item === paginaAtual ? " ativa" : ""), String(item));
        btnNum.type = "button";
        if (item === paginaAtual) btnNum.setAttribute("aria-current", "page");
        btnNum.addEventListener("click", function () {
          paginaAtual = item;
          render();
        });
        nav.appendChild(btnNum);
      });

      var btnNext = criar("button", "maps-page-btn", "Próxima →");
      btnNext.type = "button";
      btnNext.disabled = paginaAtual >= totalPaginas;
      btnNext.addEventListener("click", function () {
        if (paginaAtual < totalPaginas) { paginaAtual += 1; render(); }
      });
      nav.appendChild(btnNext);
      paginacaoEl.appendChild(nav);
    }

    function render() {
      if (!gradeEl) return;
      limpar(gradeEl);
      var lista = listaFiltrada();
      var totalPaginas = Math.max(1, Math.ceil(lista.length / porPagina));
      if (paginaAtual > totalPaginas) paginaAtual = totalPaginas;

      if (!lista.length) {
        gradeEl.appendChild(
          criar("p", "field-hint", filtro === "selecionadas" ? "Nenhuma foto marcada ainda. Volte para 'Todas' para escolher." : "Nenhuma foto disponível.")
        );
      } else {
        var inicio = (paginaAtual - 1) * porPagina;
        var fatia = lista.slice(inicio, inicio + porPagina);
        fatia.forEach(function (foto) {
          gradeEl.appendChild(modo === "estudio" ? criarCardEstudio(foto) : criarCardWizard(foto));
        });
      }
      atualizarResumo();
      renderPaginacao();
    }

    return {
      setFotos: function (novasFotos, heroSugerido) {
        fotos = Array.isArray(novasFotos) ? novasFotos : [];
        cacheBust = Date.now();
        paginaAtual = 1;
        filtro = "todas";
        galeriaSet.clear();
        hero = null;
        if (fotos.length) {
          hero = heroSugerido && fotos.some(function (f) { return f.filename === heroSugerido; })
            ? heroSugerido
            : fotos[0].filename;
          var padraoQtd = Math.min(porPagina, maxSel, fotos.length);
          for (var i = 0; i < fotos.length && totalUnicasSelecionadas() < padraoQtd; i++) {
            galeriaSet.add(fotos[i].filename);
          }
        }
        render();
      },
      obterSelecao: function () {
        return {
          hero: hero,
          galeria: Array.from(galeriaSet),
          totalUnicas: totalUnicasSelecionadas(),
        };
      },
    };
  }

  global.SGSMapsPaginador = { criar: criarPaginador };
})(window);

(function () {
  "use strict";

  var painel = document.getElementById("painel-avaliacoes-reais");
  if (!painel) return;

  var slug = painel.getAttribute("data-slug") || "";
  var inputAutor = document.getElementById("av-autor");
  var selectNota = document.getElementById("av-nota");
  var inputData = document.getElementById("av-data");
  var inputTexto = document.getElementById("av-texto");
  var btnAdd = document.getElementById("btn-av-adicionar");
  var inputLinkMaps = document.getElementById("av-link-maps");
  var chkSubstituir = document.getElementById("av-substituir");
  var btnBuscarMaps = document.getElementById("btn-av-buscar-maps");
  var listaEl = document.getElementById("av-lista");
  var contadorEl = document.getElementById("av-contador");
  var fbEl = document.getElementById("av-feedback");

  function mostrarFb(tipo, texto) {
    if (!fbEl) return;
    fbEl.className = "alert " + (tipo === "erro" ? "alert-err" : "alert-ok");
    fbEl.textContent = texto;
    fbEl.style.display = "block";
  }

  function renderLista(avaliacoes) {
    if (!listaEl) return;
    listaEl.textContent = "";
    if (contadorEl) contadorEl.textContent = String(avaliacoes.length) + "/6 salvas";

    if (!avaliacoes.length) {
      var vazio = document.createElement("p");
      vazio.className = "field-hint";
      vazio.style.margin = "0";
      vazio.textContent = "Nenhuma avaliação cadastrada ainda. Cole a primeira acima.";
      listaEl.appendChild(vazio);
      return;
    }

    avaliacoes.forEach(function (rev, idx) {
      var item = document.createElement("article");
      item.className = "av-item";
      item.style.display = "flex";
      item.style.alignItems = "flex-start";
      item.style.justifyContent = "space-between";
      item.style.gap = "12px";
      item.style.padding = "12px";
      item.style.border = "1px solid var(--border, #d8dee6)";
      item.style.borderRadius = "8px";

      var body = document.createElement("div");
      var head = document.createElement("div");
      head.style.fontSize = "13px";
      head.style.fontWeight = "600";
      var estrelas = "★".repeat(Math.max(4, Math.min(5, Number(rev.nota) || 5)));
      head.textContent = rev.autor + " · " + estrelas + (rev.data_relativa ? " · " + rev.data_relativa : "");

      var p = document.createElement("p");
      p.style.margin = "4px 0 0";
      p.style.fontSize = "13px";
      p.style.lineHeight = "1.45";
      p.textContent = "“" + rev.texto + "”";

      body.appendChild(head);
      body.appendChild(p);

      var btnRem = document.createElement("button");
      btnRem.type = "button";
      btnRem.className = "btn btn-sm";
      btnRem.setAttribute("data-av-remover", String(idx));
      btnRem.textContent = "Remover";
      btnRem.addEventListener("click", function () {
        removerAvaliacao(idx, btnRem);
      });

      item.appendChild(body);
      item.appendChild(btnRem);
      listaEl.appendChild(item);
    });
  }

  function removerAvaliacao(idx, botao) {
    if (botao) botao.disabled = true;
    fetch("/api/clientes/" + encodeURIComponent(slug) + "/avaliacoes/" + idx, {
      method: "DELETE",
    })
      .then(function (r) {
        return r.json().then(function (d) { return { ok: r.ok, data: d }; });
      })
      .then(function (res) {
        if (!res.ok || !res.data.ok) {
          mostrarFb("erro", (res.data && res.data.erro) || "Falha ao remover avaliação.");
          return;
        }
        renderLista(res.data.avaliacoes || []);
        mostrarFb("ok", res.data.resumo || "Avaliação removida.");
      })
      .catch(function () {
        mostrarFb("erro", "Erro de conexão ao remover avaliação.");
      })
      .finally(function () {
        if (botao) botao.disabled = false;
      });
  }

  function adicionarAvaliacao() {
    var autor = (inputAutor ? inputAutor.value : "").trim();
    var texto = (inputTexto ? inputTexto.value : "").trim();
    var nota = Number(selectNota ? selectNota.value : 5) || 5;
    var dataRel = (inputData ? inputData.value : "").trim();

    if (autor.length < 2 || texto.length < 10) {
      mostrarFb("erro", "Informe o nome do cliente (mín. 2 letras) e o depoimento (mín. 10 caracteres).");
      return;
    }

    if (btnAdd) btnAdd.disabled = true;
    fetch("/api/clientes/" + encodeURIComponent(slug) + "/avaliacoes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ autor: autor, nota: nota, texto: texto, data_relativa: dataRel }),
    })
      .then(function (r) {
        return r.json().then(function (d) { return { ok: r.ok, data: d }; });
      })
      .then(function (res) {
        if (!res.ok || !res.data.ok) {
          mostrarFb("erro", (res.data && res.data.erro) || "Não foi possível salvar a avaliação.");
          return;
        }
        renderLista(res.data.avaliacoes || []);
        if (inputAutor) inputAutor.value = "";
        if (inputData) inputData.value = "";
        if (inputTexto) inputTexto.value = "";
        if (inputAutor) inputAutor.focus();
        mostrarFb("ok", res.data.resumo || "Avaliação adicionada.");
      })
      .catch(function () {
        mostrarFb("erro", "Erro de conexão ao salvar avaliação.");
      })
      .finally(function () {
        if (btnAdd) btnAdd.disabled = false;
      });
  }

  function buscarAvaliacoesMaps() {
    var link = (inputLinkMaps ? inputLinkMaps.value : "").trim();
    if (!link) {
      var edMaps = document.getElementById("ed-link-maps") || document.getElementById("wizard-link-maps");
      if (edMaps && edMaps.value.trim()) {
        link = edMaps.value.trim();
        if (inputLinkMaps) inputLinkMaps.value = link;
      }
    }
    if (!link) {
      mostrarFb("erro", "Cole o link do Google Maps da empresa antes de buscar as avaliações.");
      return;
    }
    if (btnBuscarMaps) {
      btnBuscarMaps.disabled = true;
      btnBuscarMaps.textContent = "Buscando no Maps...";
    }
    fetch("/api/clientes/" + encodeURIComponent(slug) + "/avaliacoes/coletar-maps", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        link_maps: link,
        substituir: Boolean(chkSubstituir && chkSubstituir.checked),
      }),
    })
      .then(function (r) {
        return r.json().then(function (d) { return { ok: r.ok, data: d }; });
      })
      .then(function (res) {
        if (!res.ok || !res.data.ok) {
          mostrarFb("erro", (res.data && res.data.erro) || "Não foi possível buscar avaliações do Google Maps.");
          return;
        }
        renderLista(res.data.avaliacoes || []);
        var edNota = document.getElementById("ed-nota");
        var edTotal = document.getElementById("ed-total");
        if (edNota && res.data.nota_google != null) edNota.value = String(res.data.nota_google);
        if (edTotal && res.data.total_avaliacoes != null) edTotal.value = String(res.data.total_avaliacoes);
        mostrarFb("ok", res.data.resumo || "Avaliações importadas do Google Maps.");
      })
      .catch(function () {
        mostrarFb("erro", "Erro de conexão ao coletar avaliações do Google Maps.");
      })
      .finally(function () {
        if (btnBuscarMaps) {
          btnBuscarMaps.disabled = false;
          btnBuscarMaps.textContent = "Buscar do Google Maps";
        }
      });
  }

  if (btnAdd) btnAdd.addEventListener("click", adicionarAvaliacao);
  if (btnBuscarMaps) btnBuscarMaps.addEventListener("click", buscarAvaliacoesMaps);

  listaEl.querySelectorAll("[data-av-remover]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var idx = Number(btn.getAttribute("data-av-remover"));
      if (!Number.isNaN(idx)) removerAvaliacao(idx, btn);
    });
  });
})();

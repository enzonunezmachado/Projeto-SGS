/* Captura de print (tela visível ou página inteira) com cópia automática + download PNG */
(function () {
  "use strict";

  async function copiarImagemParaClipboard(blob) {
    if (!navigator.clipboard || typeof navigator.clipboard.write !== "function" || typeof ClipboardItem === "undefined") {
      return false;
    }
    try {
      await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
      return true;
    } catch (_err) {
      return false;
    }
  }

  function baixarBlobPng(blob, nomeArquivo) {
    var url = URL.createObjectURL(blob);
    var link = document.createElement("a");
    link.href = url;
    link.download = nomeArquivo || "preview-site.png";
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1500);
  }

  function lerScrollIframe(iframe) {
    try {
      if (iframe && iframe.contentWindow) {
        return Math.max(0, Math.round(iframe.contentWindow.scrollY || 0));
      }
    } catch (_err) {
      /* ignora se indisponível */
    }
    return 0;
  }

  function mostrarMensagem(el, tipo, texto) {
    if (!el) return;
    el.className = "alert " + (tipo === "ok" ? "alert-ok" : "alert-err");
    el.textContent = texto;
    el.style.display = "block";
  }

  function iniciar(opts) {
    if (!opts || !opts.slug) return;
    var botoes = Array.from(document.querySelectorAll(opts.selectorBotoes || "[data-print-modo]"));
    if (!botoes.length) return;

    function obterViewport() {
      return typeof opts.getViewport === "function" ? opts.getViewport() : "desktop";
    }

    function obterOrigem() {
      return typeof opts.getOrigem === "function" ? opts.getOrigem() : "oficial";
    }

    function atualizarDicas() {
      var vp = obterViewport() === "mobile" ? "Celular (390px)" : "PC (1440px)";
      botoes.forEach(function (btn) {
        var modo = btn.getAttribute("data-print-modo") === "full" ? "full" : "viewport";
        btn.title = modo === "full"
          ? "Print da página inteira de cima a baixo no formato " + vp + " (copia e baixa PNG)"
          : "Print apenas da tela visível no formato " + vp + " (copia e baixa PNG)";
      });
    }

    botoes.forEach(function (btn) {
      btn.addEventListener("click", async function () {
        var modo = btn.getAttribute("data-print-modo") === "full" ? "full" : "viewport";
        var textoOriginal = btn.textContent;
        botoes.forEach(function (b) { b.disabled = true; });
        btn.textContent = modo === "full" ? "Capturando página..." : "Capturando tela...";

        var controller = typeof AbortController !== "undefined" ? new AbortController() : null;
        var timer = controller ? setTimeout(function () { controller.abort(); }, 45000) : null;

        try {
          if (typeof opts.antesDeCapturar === "function") {
            await opts.antesDeCapturar();
          }

          var viewport = obterViewport() === "mobile" ? "mobile" : "desktop";
          var origem = obterOrigem() === "rascunho" ? "rascunho" : "oficial";
          var scrollY = modo === "full" ? 0 : lerScrollIframe(opts.iframe);

          var resp = await fetch("/api/clientes/" + encodeURIComponent(opts.slug) + "/preview/print", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            signal: controller ? controller.signal : undefined,
            body: JSON.stringify({
              viewport: viewport,
              modo: modo,
              origem: origem,
              scroll_y: scrollY,
            }),
          });

          if (!resp.ok) {
            var errData = {};
            try {
              errData = await resp.json();
            } catch (_parseErr) {
              errData = { erro: "Erro HTTP " + resp.status + " ao gerar print." };
            }
            mostrarMensagem(opts.feedbackEl, "error", errData.erro || "Não foi possível gerar o print.");
            return;
          }

          var blob = await resp.blob();
          var nomePadrao = opts.slug + "-" + (viewport === "mobile" ? "celular" : "pc") + "-" + (modo === "full" ? "pagina-inteira" : "tela") + ".png";
          var nomeArquivo = resp.headers.get("X-SGS-Print-Filename") || nomePadrao;

          var copiado = await copiarImagemParaClipboard(blob);
          baixarBlobPng(blob, nomeArquivo);

          var msg = copiado
            ? "Print copiado (use Ctrl+V no WhatsApp/IA) e baixado: " + nomeArquivo
            : "Print baixado: " + nomeArquivo;
          mostrarMensagem(opts.feedbackEl, "ok", msg);
        } catch (err) {
          var erroMsg = err && err.name === "AbortError"
            ? "Tempo limite atingido ao capturar o print."
            : "Falha de comunicação ao gerar o print do preview.";
          mostrarMensagem(opts.feedbackEl, "error", erroMsg);
        } finally {
          if (timer) clearTimeout(timer);
          btn.textContent = textoOriginal;
          botoes.forEach(function (b) { b.disabled = false; });
          atualizarDicas();
        }
      });
    });

    atualizarDicas();
    return { atualizarDicas: atualizarDicas };
  }

  window.SGSPreviewPrint = { iniciar: iniciar };
})();

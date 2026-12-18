/* Prévia instantânea em tempo real (DOM/CSS sem gravação) + snapshot de rascunho do Estúdio */
(function () {
  "use strict";

  function parseFontesMapa() {
    var el = document.getElementById("est-fontes-mapa");
    if (!el) return { presets: {}, dnas: {} };
    try {
      var parsed = JSON.parse(el.textContent || "{}");
      return {
        presets: (parsed && parsed.presets) || {},
        dnas: (parsed && parsed.dnas) || {},
      };
    } catch (_err) {
      return { presets: {}, dnas: {} };
    }
  }

  function hexParaRgb(hex) {
    if (!/^#[0-9A-Fa-f]{6}$/.test(hex || "")) return null;
    return [
      parseInt(hex.slice(1, 3), 16),
      parseInt(hex.slice(3, 5), 16),
      parseInt(hex.slice(5, 7), 16),
    ];
  }

  function luminancia(hex) {
    var rgb = hexParaRgb(hex);
    if (!rgb) return 0;
    var lin = rgb.map(function (c) {
      var v = c / 255;
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
  }

  function contraste(hexA, hexB) {
    var l1 = luminancia(hexA);
    var l2 = luminancia(hexB);
    var hi = Math.max(l1, l2);
    var lo = Math.min(l1, l2);
    return (hi + 0.05) / (lo + 0.05);
  }

  function textoContraste(bgHex) {
    return contraste(bgHex, "#FFFFFF") >= contraste(bgHex, "#0F172A") ? "#FFFFFF" : "#0F172A";
  }

  function escurecerHex(hex, fator) {
    var rgb = hexParaRgb(hex);
    if (!rgb) return hex;
    var out = rgb.map(function (c) {
      var n = Math.max(0, Math.min(255, Math.round(c * fator)));
      return n.toString(16).padStart(2, "0");
    });
    return "#" + out.join("").toUpperCase();
  }

  function garantirGoogleFontNoIframe(doc, url) {
    if (!doc || !doc.head || !url) return;
    var link = doc.getElementById("sgs-live-font-link");
    if (!link) {
      link = doc.createElement("link");
      link.id = "sgs-live-font-link";
      link.rel = "stylesheet";
      doc.head.appendChild(link);
    }
    if (link.getAttribute("href") !== url) {
      link.setAttribute("href", url);
    }
  }

  function garantirEstiloLiveNoIframe(doc) {
    if (!doc || !doc.head) return;
    if (doc.getElementById("sgs-live-preview-style")) return;
    var st = doc.createElement("style");
    st.id = "sgs-live-preview-style";
    st.textContent =
      "html, body { font-family: var(--font-body) !important; }" +
      "h1, h2, h3, h4, .v3-display {" +
      " font-family: var(--font-display) !important;" +
      " font-weight: var(--heading-weight) !important;" +
      " text-transform: var(--heading-transform) !important;" +
      " letter-spacing: var(--heading-tracking) !important;" +
      "}";
    doc.head.appendChild(st);
  }

  function aplicarVisualInstantaneo(iframe, payload, fontesMapa) {
    if (!iframe || !payload) return false;
    var doc;
    try {
      doc = iframe.contentDocument || (iframe.contentWindow && iframe.contentWindow.document);
    } catch (_err) {
      return false;
    }
    if (!doc || !doc.documentElement) return false;

    var rootEl = doc.documentElement;
    var visual = payload.visual || {};
    var textos = payload.textos || {};
    var dnaId = visual.dna || rootEl.getAttribute("data-dna") || "clean";
    var fonteId = visual.fonte_preset || "auto";

    var mapa = fontesMapa || parseFontesMapa();
    var specFonte = fonteId !== "auto" && mapa.presets[fonteId]
      ? mapa.presets[fonteId]
      : (mapa.dnas[dnaId] || mapa.presets.moderna_clean || null);

    if (specFonte) {
      garantirGoogleFontNoIframe(doc, specFonte.google_fonts_url);
      garantirEstiloLiveNoIframe(doc);
      rootEl.setAttribute("data-fonte", fonteId);
      rootEl.style.setProperty("--font-display", specFonte.display);
      rootEl.style.setProperty("--font-body", specFonte.body);
      rootEl.style.setProperty("--default-font-family", specFonte.body);
      rootEl.style.setProperty("--heading-transform", specFonte.heading_transform || "none");
      rootEl.style.setProperty("--heading-weight", specFonte.heading_weight || "700");
      rootEl.style.setProperty("--heading-tracking", specFonte.heading_tracking || "-0.02em");
    }

    if (/^#[0-9A-Fa-f]{6}$/.test(visual.cor_primaria || "")) {
      var corP = visual.cor_primaria.toUpperCase();
      rootEl.style.setProperty("--brand", corP);
      rootEl.style.setProperty("--brand-ink", textoContraste(corP));
      rootEl.style.setProperty("--brand-hover", escurecerHex(corP, 0.84));
    } else {
      rootEl.style.removeProperty("--brand");
      rootEl.style.removeProperty("--brand-ink");
      rootEl.style.removeProperty("--brand-hover");
    }

    if (/^#[0-9A-Fa-f]{6}$/.test(visual.cor_secundaria || "")) {
      var corS = visual.cor_secundaria.toUpperCase();
      rootEl.style.setProperty("--accent", corS);
      rootEl.style.setProperty("--accent-ink", textoContraste(corS));
    } else {
      rootEl.style.removeProperty("--accent");
      rootEl.style.removeProperty("--accent-ink");
    }

    if (/^#[0-9A-Fa-f]{6}$/.test(visual.cor_header_override || "")) {
      var corH = visual.cor_header_override.toUpperCase();
      var claro = contraste(corH, "#FFFFFF") >= contraste(corH, "#0F172A");
      rootEl.style.setProperty("--header-bg", corH);
      rootEl.style.setProperty("--header-ink", claro ? "#FFFFFF" : "#0F172A");
      rootEl.style.setProperty("--header-muted", claro ? "#E2E8F0" : "#334155");
      rootEl.style.setProperty("--header-border", claro ? "rgba(255,255,255,0.16)" : "rgba(15,23,42,0.14)");
    } else {
      rootEl.style.removeProperty("--header-bg");
      rootEl.style.removeProperty("--header-ink");
      rootEl.style.removeProperty("--header-muted");
      rootEl.style.removeProperty("--header-border");
    }

    var sec = visual.secoes_visiveis || {};
    var mapaSecoes = [
      ["#galeria", sec.galeria],
      ["#orcamento", sec.qualificador_orcamento],
      ["#avaliacoes", sec.avaliacoes],
    ];
    mapaSecoes.forEach(function (par) {
      if (typeof par[1] !== "boolean") return;
      var el = doc.querySelector(par[0]);
      if (el) el.hidden = !par[1];
    });
    if (typeof sec.mapa === "boolean") {
      doc.querySelectorAll("[data-map-lazy]").forEach(function (m) {
        var box = m.closest("div") || m;
        box.hidden = !sec.mapa;
      });
    }

    if (textos.headline) {
      var h1 = doc.querySelector("main h1, h1");
      if (h1) h1.textContent = textos.headline;
    }

    return true;
  }

  function capturarSnapshot(controlsCol) {
    var snap = {};
    if (!controlsCol) return snap;
    var campos = controlsCol.querySelectorAll("input, textarea, select");
    campos.forEach(function (el, idx) {
      if (el.type === "file") return;
      var chave = el.id || (el.name ? el.name + "::" + el.value : "idx_" + idx);
      if (el.type === "checkbox" || el.type === "radio") {
        snap[chave] = Boolean(el.checked);
      } else {
        snap[chave] = el.value;
      }
    });
    return snap;
  }

  function restaurarSnapshot(controlsCol, snap) {
    if (!controlsCol || !snap) return;
    var campos = controlsCol.querySelectorAll("input, textarea, select");
    campos.forEach(function (el, idx) {
      if (el.type === "file") return;
      var chave = el.id || (el.name ? el.name + "::" + el.value : "idx_" + idx);
      if (!(chave in snap)) return;
      if (el.type === "checkbox" || el.type === "radio") {
        el.checked = Boolean(snap[chave]);
      } else {
        el.value = String(snap[chave]);
      }
    });
    [
      ["est_dna", ".est-choice-card"],
      ["est_fonte_preset", ".est-font-card"],
      ["est_tamanho_logo", ".est-seg-btn"],
    ].forEach(function (par) {
      controlsCol.querySelectorAll('input[name="' + par[0] + '"]').forEach(function (inp) {
        var card = inp.closest(par[1]);
        if (card) card.classList.toggle("ativa", inp.checked);
      });
    });
    controlsCol.querySelectorAll("[data-count-for]").forEach(function (badge) {
      var campo = document.getElementById(badge.getAttribute("data-count-for") || "");
      var max = badge.getAttribute("data-max") || "";
      if (campo) badge.textContent = campo.value.length + "/" + max;
    });
  }

  function snapshotsDiferentes(a, b) {
    var ka = Object.keys(a || {});
    var kb = Object.keys(b || {});
    if (ka.length !== kb.length) return true;
    for (var i = 0; i < ka.length; i += 1) {
      if (a[ka[i]] !== b[ka[i]]) return true;
    }
    return false;
  }

  window.SGSEstudioLive = {
    parseFontesMapa: parseFontesMapa,
    aplicarVisualInstantaneo: aplicarVisualInstantaneo,
    capturarSnapshot: capturarSnapshot,
    restaurarSnapshot: restaurarSnapshot,
    snapshotsDiferentes: snapshotsDiferentes,
  };
})();

(function () {
  const txtSolto = document.getElementById("preencher-ia-texto");
  const btnPreencher = document.getElementById("btn-preencher-ia");
  const fb = document.getElementById("preencher-ia-feedback");
  const formManual = document.getElementById("form-manual");
  if (!txtSolto || !btnPreencher || !fb || !formManual) return;

  const selNicho = document.getElementById("man-nicho");
  const inputSlug = document.getElementById("man-slug");

  function definirValor(name, valor) {
    const el = formManual.querySelector('[name="' + name + '"]');
    if (!el || valor === null || valor === undefined) return;
    const texto = String(valor).trim();
    if (!texto) return;
    el.value = texto;
  }

  function limparAvisosCampos() {
    for (const el of formManual.querySelectorAll(".field-error")) el.textContent = "";
    for (const el of formManual.querySelectorAll(".input-erro")) el.classList.remove("input-erro");
  }

  function exibirFeedback(classe, mensagem, faltantes, observacoes) {
    fb.className = "alert " + classe;
    fb.textContent = "";

    const pMain = document.createElement("p");
    pMain.style.margin = "0";
    pMain.textContent = mensagem;
    fb.appendChild(pMain);

    if (Array.isArray(faltantes) && faltantes.length > 0) {
      const pFalt = document.createElement("p");
      pFalt.style.margin = "6px 0 0";
      pFalt.textContent = "Complete manualmente os campos em destaque: " + faltantes.join(", ") + ".";
      fb.appendChild(pFalt);
    }

    if (Array.isArray(observacoes) && observacoes.length > 0) {
      const pObs = document.createElement("p");
      pObs.style.margin = "6px 0 0";
      pObs.textContent = "Observações da IA: " + observacoes.join(" | ");
      fb.appendChild(pObs);
    }

    fb.style.display = "";
  }

  btnPreencher.addEventListener("click", async function () {
    const texto = txtSolto.value.trim();
    if (!texto) {
      exibirFeedback(
        "alert-err",
        "Cole primeiro a ficha do Google Maps ou os dados do cliente na caixa acima.",
        [],
        []
      );
      txtSolto.focus();
      return;
    }

    fb.style.display = "none";
    limparAvisosCampos();
    btnPreencher.disabled = true;
    const textoOriginal = btnPreencher.textContent;
    btnPreencher.textContent = "Preenchendo com IA...";

    try {
      const resp = await fetch("/api/clientes/preencher-ia", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          nicho: selNicho ? selNicho.value : "serralheria",
          texto_bruto: texto,
        }),
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        exibirFeedback("alert-err", data.erro || "Não foi possível extrair os campos do texto.", [], []);
        return;
      }

      const d = data.dados || {};
      definirValor("nome_empresa", d.nome_empresa);
      if (data.slug_sugerido && inputSlug) {
        inputSlug.value = data.slug_sugerido;
      }
      if (d.nicho && selNicho) {
        const opt = Array.from(selNicho.options).find(function (o) {
          return o.value === d.nicho;
        });
        if (opt) selNicho.value = d.nicho;
      }
      definirValor("whatsapp_e164", d.whatsapp_e164);
      definirValor("telefone_exibicao", d.telefone_exibicao);
      definirValor("horario_funcionamento", d.horario_funcionamento);
      definirValor("cidade", d.cidade);
      definirValor("uf", d.uf);
      definirValor("bairro", d.bairro);
      definirValor("endereco_completo", d.endereco_completo);
      definirValor("nota_google", d.nota_google);
      definirValor("total_avaliacoes", d.total_avaliacoes);
      definirValor("anos_experiencia", d.anos_experiencia);
      definirValor("observacoes_dono", d.observacoes_dono);

      if (Array.isArray(d.servicos_brutos) && d.servicos_brutos.length > 0) {
        definirValor("servicos_brutos", d.servicos_brutos.join("\n"));
      }

      const faltantes = Array.isArray(data.campos_faltantes) ? data.campos_faltantes : [];
      for (const campo of faltantes) {
        const inp = formManual.querySelector('[name="' + campo + '"]');
        if (inp && !String(inp.value || "").trim()) {
          inp.classList.add("input-erro");
          const span = formManual.querySelector('[data-erro="' + campo + '"]');
          if (span) span.textContent = "Não encontrado no texto — preencha antes de salvar.";
        }
      }

      exibirFeedback(
        "alert-ok",
        "Campos preenchidos automaticamente! Revise os dados abaixo e clique em 'Criar cliente'.",
        faltantes,
        data.observacoes
      );
    } catch (_err) {
      exibirFeedback("alert-err", "Erro de comunicação com o servidor local ao chamar a IA.", [], []);
    } finally {
      btnPreencher.disabled = false;
      btnPreencher.textContent = textoOriginal;
    }
  });
})();

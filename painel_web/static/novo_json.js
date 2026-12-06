(function () {
  const selectNicho = document.getElementById("json-nicho");
  const inputSlug = document.getElementById("json-slug");
  const textareaJson = document.getElementById("json-bruto");
  const btnCopiar = document.getElementById("btn-copiar-prompt");
  const copiarStatus = document.getElementById("copiar-status");
  const formJson = document.getElementById("form-importar-json");
  const btnImportar = document.getElementById("btn-importar-json");
  const fbJson = document.getElementById("json-feedback");
  const listaErros = document.getElementById("json-erros");

  if (!formJson || !btnCopiar) return;

  function montarPromptModelo(nichoSlug) {
    const modelo = {
      nicho: nichoSlug || "serralheria",
      nome_empresa: "",
      whatsapp_e164: "",
      telefone_exibicao: "",
      cidade: "",
      uf: "",
      bairro: "",
      endereco_completo: "",
      horario_funcionamento: "",
      servicos_brutos: ["Serviço 1", "Serviço 2", "Serviço 3"],
      observacoes_dono: null,
      anos_experiencia: null,
      nota_google: null,
      total_avaliacoes: null,
      latitude: null,
      longitude: null,
      avaliacoes_reais: [],
      cor_primaria: null,
      cor_secundaria: null,
      preset: null,
    };

    return [
      "Extraia os dados factuais do cliente abaixo para um ÚNICO objeto JSON compatível com o modelo.",
      "",
      "REGRAS ANTI-ALUCINAÇÃO (OBRIGATÓRIAS):",
      "1. Use SOMENTE informações explícitas no texto fornecido.",
      "2. PROIBIDO inventar, estimar ou completar dados ausentes (não invente anos de experiência, nota do Google, avaliações, horários ou endereço).",
      '3. Se um campo opcional não aparecer claramente no texto, retorne null (ou [] em listas). NUNCA escreva "N/A", "Não informado" ou "".',
      '4. Formate whatsapp_e164 com "55" + DDD + número (somente dígitos, ex.: "5511999998888") e uf com 2 letras maiúsculas.',
      "5. Retorne apenas o bloco JSON, mantendo exatamente os nomes das chaves abaixo:",
      "",
      "```json",
      JSON.stringify(modelo, null, 2),
      "```",
      "",
      "[COLE AQUI OS DADOS BRUTOS DO CLIENTE: Google Maps / WhatsApp / anotações]",
    ].join("\n");
  }

  btnCopiar.addEventListener("click", async function () {
    const nicho = selectNicho ? selectNicho.value : "serralheria";
    const texto = montarPromptModelo(nicho);
    const rotuloOriginal = "Copiar prompt + modelo JSON";

    try {
      await navigator.clipboard.writeText(texto);
      btnCopiar.textContent = "Copiado!";
      if (copiarStatus) copiarStatus.textContent = "Prompt copiado para a área de transferência.";
      window.setTimeout(function () {
        btnCopiar.textContent = rotuloOriginal;
      }, 2200);
    } catch (_err) {
      if (copiarStatus) {
        copiarStatus.textContent = "Não foi possível acessar a área de transferência automaticamente.";
      }
    }
  });

  formJson.addEventListener("submit", async function (ev) {
    ev.preventDefault();
    fbJson.style.display = "none";
    listaErros.textContent = "";
    listaErros.style.display = "none";

    btnImportar.disabled = true;
    btnImportar.textContent = "Importando...";

    try {
      const resp = await fetch("/api/clientes/importar-json", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          nicho: selectNicho ? selectNicho.value : "serralheria",
          slug: inputSlug && inputSlug.value.trim() ? inputSlug.value.trim() : null,
          json_bruto: textareaJson ? textareaJson.value : "",
        }),
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        fbJson.className = "alert alert-err";
        fbJson.textContent = data.erro || "Não foi possível importar o JSON.";
        fbJson.style.display = "";

        if (Array.isArray(data.erros) && data.erros.length) {
          for (const item of data.erros) {
            const li = document.createElement("li");
            li.textContent = item.mensagem;
            listaErros.appendChild(li);
          }
          listaErros.style.display = "";
        }
        return;
      }

      window.location.href = data.redirect_url;
    } catch (_err) {
      fbJson.className = "alert alert-err";
      fbJson.textContent = "Erro de comunicação com o servidor local.";
      fbJson.style.display = "";
    } finally {
      btnImportar.disabled = false;
      btnImportar.textContent = "Criar rascunho pelo JSON";
    }
  });
})();

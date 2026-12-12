(() => {
  "use strict";

  const form = document.getElementById("lead-form");
  if (!form) return;

  const service = form.elements.namedItem("service");
  const context = form.elements.namedItem("context");
  let suggestedContext = "";
  context.addEventListener("input", () => { suggestedContext = ""; });

  for (const link of document.querySelectorAll("[data-lead-service]")) {
    link.addEventListener("click", (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      const choice = link.dataset.leadService;
      if (!Array.from(service.options).some((option) => option.value === choice)) return;
      service.value = choice;
      if (!context.value || context.value === suggestedContext) {
        suggestedContext = link.dataset.leadContext || "";
        context.value = suggestedContext;
      }
    });
  }

  const status = document.getElementById("lead-status");
  const submit = form.querySelector('button[type="submit"]');
  const submitLabel = submit.querySelector("span");
  const initialLabel = submitLabel.textContent;

  function showStatus(message, isError = false) {
    status.classList.toggle("is-error", isError);
    status.textContent = message;
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (submit.disabled || !form.reportValidity()) return;

    const data = new FormData(form);
    const payload = {
      name: String(data.get("name") || "").trim(),
      company: String(data.get("company") || "").trim(),
      email: String(data.get("email") || "").trim(),
      service: String(data.get("service") || "").trim(),
      context: String(data.get("context") || "").trim(),
      website: String(data.get("website") || "").trim(),
      consent: data.get("consent") === "on"
    };

    submit.disabled = true;
    submitLabel.textContent = "Enviando…";
    showStatus("");

    try {
      const response = await fetch(form.action, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        credentials: "omit",
        cache: "no-store"
      });

      // So HTTP 201 com {"ok": true} confirma a gravacao. Um 200 inesperado
      // (pagina de manutencao, fallback do proxy) nao pode apagar os campos.
      const confirmation = response.status === 201
        ? await response.json().catch(() => null)
        : null;

      if (response.status === 429) {
        showStatus("Muitos envios em pouco tempo. Tente novamente mais tarde.", true);
      } else if (confirmation?.ok !== true) {
        showStatus("Não foi possível concluir o envio. Revise os dados ou tente novamente.", true);
      } else {
        form.reset();
        showStatus("Pedido recebido. A VELAR poderá entrar em contato pelo e-mail informado após a análise.");
      }
    } catch {
      showStatus("Falha de conexão. Confira sua internet e tente novamente.", true);
    } finally {
      submit.disabled = false;
      submitLabel.textContent = initialLabel;
    }
  });

  submit.disabled = false;
})();

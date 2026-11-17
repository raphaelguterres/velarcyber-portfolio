(() => {
"use strict";
const form = document.querySelector("#lead-form");
if (!form) return;
const service = form.elements.namedItem("service");
for (const link of document.querySelectorAll("[data-lead-service]")) {
  link.addEventListener("click", event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const choice = link.dataset.leadService;
    if (Array.from(service.options).some(option => option.value === choice)) {
      service.value = choice;
    }
  });
}
const status = document.querySelector("#lead-status");
const submit = form.querySelector('button[type="submit"]');
const initialLabel = submit.innerHTML;
const say = (message, bad=false) => {
  status.textContent = message;
  status.classList.toggle("is-error", bad);
  status.setAttribute("role", bad ? "alert" : "status");
};
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!form.reportValidity()) return;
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
  submit.textContent = "Enviando...";
  say("");
  try {
    const response = await fetch("/api/lead", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify(payload),
      credentials: "omit",
      cache: "no-store"
    });
    if (response.status === 429) throw new Error("Muitos envios em pouco tempo. Tente novamente mais tarde.");
    if (!response.ok) throw new Error("Não foi possível concluir o envio. Revise os dados ou tente novamente.");
    form.reset();
    say("Pedido recebido. A VELAR poderá entrar em contato pelo e-mail informado após a análise.");
  } catch (error) {
    say(error.message || "Falha de conexão. Tente novamente.", true);
  } finally {
    submit.disabled = false;
    submit.innerHTML = initialLabel;
  }
});
})();
// Regressao do formulario de contato: so HTTP 201 com {"ok": true} confirma a
// gravacao. Qualquer outra resposta preserva os campos e mostra erro.
// Executar: node --test "tests/**/*.test.mjs"
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { runInNewContext } from "node:vm";

const source = readFileSync(new URL("../site/v7-form.js", import.meta.url), "utf8");

async function submitWith(response) {
  let onSubmit;
  let resets = 0;
  const label = { textContent: "Enviar" };
  const submit = { disabled: true, querySelector: () => label };
  const status = {
    textContent: "",
    isError: false,
    classList: { toggle(name, value) { if (name === "is-error") status.isError = value; } },
  };
  const field = { value: "", options: [], addEventListener() {} };
  const form = {
    action: "/api/lead",
    elements: { namedItem: () => field },
    querySelector: () => submit,
    addEventListener: (name, handler) => { if (name === "submit") onSubmit = handler; },
    reportValidity: () => true,
    reset: () => { resets += 1; },
  };
  const document = {
    getElementById: (id) => (id === "lead-form" ? form : status),
    querySelectorAll: () => [],
  };

  runInNewContext(source, {
    document,
    fetch: async () => response,
    FormData: class { get() { return null; } },
  });
  await onSubmit({ preventDefault() {} });
  assert.equal(submit.disabled, false);
  return { resets, isError: status.isError, message: status.textContent };
}

test("preserva os campos apos HTTP 200 inesperado", async () => {
  const result = await submitWith(new Response("<html>Manutencao</html>", { status: 200 }));
  assert.equal(result.resets, 0);
  assert.equal(result.isError, true);
});

test("preserva os campos apos HTTP 201 com JSON invalido", async () => {
  const result = await submitWith(new Response("nao e json", { status: 201 }));
  assert.equal(result.resets, 0);
  assert.equal(result.isError, true);
});

test("preserva os campos apos HTTP 201 sem confirmacao", async () => {
  const result = await submitWith(Response.json({ ok: false }, { status: 201 }));
  assert.equal(result.resets, 0);
  assert.equal(result.isError, true);
});

test("limpa o formulario apos HTTP 201 com ok true", async () => {
  const result = await submitWith(Response.json({ ok: true }, { status: 201 }));
  assert.equal(result.resets, 1);
  assert.equal(result.isError, false);
  assert.match(result.message, /Pedido recebido/);
});

test("preserva os campos e avisa do limite apos HTTP 429", async () => {
  const result = await submitWith(Response.json({ error: "rate_limited" }, { status: 429 }));
  assert.equal(result.resets, 0);
  assert.equal(result.isError, true);
  assert.match(result.message, /Muitos envios/);
});

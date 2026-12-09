const form = document.querySelector("#invite");
const result = document.querySelector("#invite-result");
const accesses = document.querySelector("#family-access-list");
const pairing = document.querySelector("#pairing");
const copyStatus = document.querySelector("#copy-status");
const error = document.querySelector("#invite-error");
const submit = form.querySelector("button");
const canInvite = form.dataset.ready === "true";
form.hidden = !canInvite;

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!canInvite || submit.disabled) return;
  submit.disabled = true;
  error.textContent = "";
  try {
    const response = await fetch(form.action, {
      method: "POST",
      headers: {"Content-Type": "application/x-www-form-urlencoded"},
      body: new URLSearchParams(new FormData(form)),
    });
    if (!response.ok) {
      error.textContent = await response.text();
      return;
    }
    pairing.value = JSON.stringify(await response.json());
    result.hidden = false;
    form.hidden = true;
    accesses.hidden = true;
    pairing.focus();
  } catch {
    error.textContent = "No se pudo confirmar la creación. Actualiza el panel antes de intentarlo de nuevo.";
  } finally {
    submit.disabled = false;
  }
});

document.querySelector("#copy-invite").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(pairing.value);
    copyStatus.textContent = "Invitación copiada.";
  } catch {
    pairing.select();
    copyStatus.textContent = "Copia el texto seleccionado.";
  }
});

window.addEventListener("pagehide", () => {
  pairing.value = "";
  copyStatus.textContent = "";
  result.hidden = true;
  form.hidden = !canInvite;
  accesses.hidden = false;
});

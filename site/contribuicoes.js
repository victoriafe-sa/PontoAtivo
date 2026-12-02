async function submitContribution(e) {
  e.preventDefault();
  const form = e.currentTarget, msg = form.querySelector("[data-contribution-status]"), button = form.querySelector('button[type="submit"]');
  if (button.disabled) return;
  for (const field of form.querySelectorAll("input[required], textarea[required]")) {
    field.value = field.value.trim();
  }
  if (!form.reportValidity()) return;
  const data = Object.fromEntries(new FormData(form));
  button.disabled = true;
  button.textContent = "Enviando…";
  form.setAttribute("aria-busy", "true");
  msg.hidden = false;
  msg.dataset.state = "pending";
  msg.textContent = "Enviando sua contribuição…";
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 20000);
  try {
    const response = await fetch(form.action, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(data),
      signal: controller.signal,
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok || result.success !== true) {
      msg.dataset.state = "error";
      msg.textContent = result.erro || "Não foi possível enviar. Seu texto foi mantido.";
      return;
    }
    msg.dataset.state = "success";
    msg.textContent = "Contribuição enviada para a equipe do PontoAtivo. Obrigado por ajudar a melhorar o mapa!";
    form.reset();
  } catch {
    msg.dataset.state = "error";
    msg.textContent = "Não foi possível confirmar o envio agora. Seu texto foi mantido. Tente novamente em instantes.";
  } finally {
    clearTimeout(timeout);
    button.disabled = false;
    button.textContent = "Enviar contribuição";
    form.removeAttribute("aria-busy");
  }
}

document.querySelectorAll('[data-contribution-form]').forEach((form) => {
  form.addEventListener('submit', submitContribution);
});

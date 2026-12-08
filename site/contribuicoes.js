import {ACC_KEYS_EXT} from "./app.js";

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

const mapContribution = document.getElementById("modal-contribuir");
const mapForm = document.getElementById("form-contribuir");
const mapMessage = document.getElementById("c-form-msg");
const mapSubmit = document.getElementById("btn-submit-modal");
const mapFields = {
  step_free_route: "rota", entry_barrier_free: "entrada", circulation: "circulacao",
  accessible_toilet: "banheiro", accessible_parking: "vaga", tactile_paving: "tatil",
};
let contributionTrigger;
let contributionInstance = 0;

function closeMapContribution() {
  mapContribution.hidden = true;
  contributionTrigger?.focus();
}

document.addEventListener("click", (event) => {
  const trigger = event.target.closest("[data-contribute-id]");
  if (!trigger) return;
  contributionTrigger = trigger;
  contributionInstance += 1;
  mapForm.reset();
  mapMessage.textContent = "";
  mapMessage.removeAttribute("data-state");
  document.getElementById("c-place-id").value = trigger.dataset.contributeId;
  document.getElementById("c-place-name").textContent = "Local: " + trigger.dataset.contributeName;
  mapContribution.hidden = false;
  document.getElementById("c-kind").focus();
});
document.getElementById("btn-close-modal").addEventListener("click", closeMapContribution);
document.getElementById("btn-cancel-modal").addEventListener("click", closeMapContribution);
mapContribution.addEventListener("click", event => {
  if (event.target === mapContribution) closeMapContribution();
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && !mapContribution.hidden) closeMapContribution();
});

async function contributionRequest(path, options) {
  const response = await fetch(path, options);
  const result = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(result.erro || "Não foi possível concluir. Tente novamente.");
  return result;
}

function encodeContributionPhoto(file) {
  if (file.size > 5 * 1024 * 1024) throw new Error("Escolha uma foto de até 5 MiB.");
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(",")[1]);
    reader.onerror = () => reject(new Error("Não foi possível ler a foto. Escolha o arquivo novamente."));
    reader.readAsDataURL(file);
  });
}

mapForm.addEventListener("submit", async event => {
  event.preventDefault();
  if (mapSubmit.disabled) return;
  const instance = contributionInstance;
  const fields = new FormData(mapForm);
  const submission = {
    place_id: document.getElementById("c-place-id").value,
    place_name: contributionTrigger.dataset.contributeName,
    kind: document.getElementById("c-kind").value,
    notes: document.getElementById("c-notes").value.trim(),
    consent: document.getElementById("c-consent").checked,
    answers: Object.fromEntries(Object.entries(mapFields).map(([key, name]) => [key, fields.get("ans_" + name)])),
  };
  const photo = document.getElementById("c-attachment").files[0];
  mapSubmit.disabled = true;
  mapMessage.dataset.state = "pending";
  mapMessage.textContent = "Enviando contribuição…";
  try {
    if (photo) submission.image = await encodeContributionPhoto(photo);
    const result = await contributionRequest("/api/contribuicoes/mapa", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(submission),
      signal: AbortSignal.timeout(30000),
    });
    if (!result.success) throw new Error("Não foi possível confirmar o envio. Tente novamente.");
    if (instance !== contributionInstance || mapContribution.hidden) return;
    mapForm.reset();
    document.getElementById("c-place-id").value = submission.place_id;
    mapMessage.dataset.state = "success";
    mapMessage.textContent = "Contribuição enviada para revisão.";
  } catch (error) {
    if (instance !== contributionInstance || mapContribution.hidden) return;
    mapMessage.dataset.state = "error";
    mapMessage.textContent = error.name === "TimeoutError" || error instanceof TypeError
      ? "Não foi possível confirmar o envio. Seus dados foram mantidos."
      : error.message;
  } finally {
    mapSubmit.disabled = false;
  }
});

(() => {
  const byId = id => document.getElementById(id);
  const menu = byId("account-contributions");
  const status = byId("admin-contributions-status");
  const list = byId("admin-contributions-list");
  const more = byId("admin-contributions-more");
  const path = "/api/admin/contribuicoes";
  const observations = {ok: "Sim", no: "Não", unknown: "Não observado"};
  let admin;
  let next;
  let request;

  function element(tag, content = "") {
    const node = document.createElement(tag);
    node.textContent = content;
    return node;
  }

  function card(item) {
    const entry = element("li");
    entry.className = "meeting-card";
    const kind = item.kind === "accessibility" ? "Acessibilidade física" : "Informar mudança";
    const date = new Date(item.submitted_at).toLocaleString("pt-BR", {timeZone: "America/Sao_Paulo"});
    entry.append(element("h3", item.place_name), element("p", [kind, date, "Pendente de revisão"].join(" · ")));
    if (item.notes) {
      const notes = element("p", item.notes);
      notes.className = "contribution-notes";
      entry.append(notes);
    }
    const details = element("details");
    const answers = element("ul");
    for (const field of Object.keys(mapFields)) {
      answers.append(element("li", ACC_KEYS_EXT[field] + " — " + observations[item.answers[field]]));
    }
    details.append(element("summary", "Respostas de acessibilidade"), answers);
    entry.append(details);
    if (item.has_image) {
      const button = element("button", "Ver foto");
      button.type = "button";
      button.addEventListener("click", async () => {
        button.disabled = true;
        try {
          const result = await contributionRequest(path + "?foto=" + item.id, {cache: "no-store"});
          const image = new Image();
          image.alt = "Foto enviada para " + item.place_name;
          image.src = "data:image/png;base64," + result.image;
          button.replaceWith(image);
        } catch (error) {
          if (button.isConnected) status.textContent = error.message;
          button.disabled = false;
        }
      });
      entry.append(button);
    }
    return entry;
  }

  async function load() {
    const controller = new AbortController();
    request = controller;
    more.disabled = true;
    status.textContent = "Carregando contribuições…";
    try {
      const result = await contributionRequest(next ? path + "?antes=" + next : path, {
        cache: "no-store", signal: controller.signal,
      });
      if (controller.signal.aborted) return;
      list.append(...result.contribuicoes.map(card));
      next = result.proxima;
      more.hidden = !next;
      status.textContent = list.childElementCount ? "" : "Nenhuma contribuição recebida.";
    } catch (error) {
      if (!controller.signal.aborted) status.textContent = error.message;
    } finally {
      if (request === controller) more.disabled = false;
    }
  }

  function update(screen) {
    request?.abort();
    list.replaceChildren();
    next = null;
    more.hidden = true;
    if (screen !== "contribuicoes") return;
    byId("admin-contributions-title").focus({preventScroll: true});
    if (admin) load();
    else status.textContent = "Entre com a conta de administrador para consultar contribuições.";
  }

  menu.addEventListener("click", () => window.PontoAtivoTelas.ir("contribuicoes"));
  more.addEventListener("click", load);
  document.addEventListener("pa:tela", event => update(event.detail));
  document.addEventListener("pa:conta", event => {
    admin = Boolean(event.detail?.admin);
    menu.hidden = !admin;
    update(window.PontoAtivoTelas.atual);
  });
})();

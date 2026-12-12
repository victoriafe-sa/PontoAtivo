/* Encontros compartilhados. A sessão permanece em cookie HttpOnly. */
import {montarPublicacao} from "./encontros-util.mjs";

(() => {
  const byId = (id) => document.getElementById(id);
  const section = byId("encontros");
  const list = byId("meeting-list");
  const filters = byId("meeting-filters");
  const dialog = byId("meeting-dialog");
  const form = byId("meeting-form");
  const authDialog = byId("meeting-auth-dialog");
  const authForm = byId("meeting-auth-form");
  const status = byId("meeting-status");
  const reportDialog = byId("meeting-report-dialog");
  const reportForm = byId("meeting-report-form");
  const reportStatus = byId("meeting-report-status");
  const notices = byId("meeting-notices");
  const reportsList = byId("admin-reports-list");
  const reportsDetail = byId("admin-report-detail");
  const reportsStatus = byId("admin-reports-status");
  const reportsMore = byId("admin-reports-more");
  const reportsFilter = byId("admin-reports-filter");
  const reportsState = byId("admin-reports-state");
  const locationWarning = "Escolha um local classificado como público. Este local não permite novos encontros.";
  const reportReasons = {conduta: "Conduta", local: "Local inadequado", spam: "Spam", outro: "Outro"};
  let reportButton = null;
  let reportVersion = 0;
  let queueVersion = 0;
  let detailVersion = 0;
  let queuePage = 1;
  const sportNames = [
    "Futebol", "Futsal", "Vôlei", "Vôlei de areia", "Basquete", "Tênis",
    "Beach tennis", "Futevôlei", "Caminhada", "Corrida", "Skate",
    "Exercícios no PEC", "Alongamento", "Natação", "Bocha paralímpica",
    "Goalball", "Atletismo", "Tênis em cadeira de rodas", "Basquete em cadeira de rodas",
  ];
  const labels = {
    iniciante: "Iniciante", intermediario: "Intermediário", avancado: "Avançado",
    todos: "Todos os níveis", dupla: "Dupla", trio: "Trio", grupo: "Grupo",
    aberto: "Aberto", lotado: "Lotado", cancelado: "Cancelado", passado: "Já começou",
  };
  const placeMap = new Map((window.PA_LOCAIS || []).map(p => [p.id, p]));
  const places = [...placeMap.values()];
  const normalize = text => text.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();
  const dateFormat = new Intl.DateTimeFormat("pt-BR", {
    timeZone: "America/Sao_Paulo", day: "2-digit", month: "2-digit",
    year: "numeric", hour: "2-digit", minute: "2-digit",
  });
  let user = null;
  let pushKey = null;
  let pushRegistration = null;
  let pushActive = false;
  let mine = false;
  let register = false;
  let returnToCreate = false;
  let listVersion = 0;
  let creating = false;
  let publication = null;
  let appliedPrefsFor = null; // aplica as preferências uma vez por login, sem sobrepor escolhas feitas depois
  const MAX_SPORTS = 5;

  function node(tag, text, className) {
    const element = document.createElement(tag);
    if (text !== undefined) element.textContent = text;
    if (className) element.className = className;
    return element;
  }

  const hoursPreview = byId("meeting-hours-preview");
  let publicHours = {};
  function previewHours() {
    const hours = publicHours[form.elements.local_id.value];
    const hour = form.elements.hora_inicio.value;
    hoursPreview.hidden = !hours || !hour || (hour >= hours.abre && hour < hours.fecha);
    if (!hoursPreview.hidden) hoursPreview.textContent = `O encontro começa fora do horário publicado (${hours.abre} às ${hours.fecha}). Confira com o local antes de publicar.`;
  }
  fetch("data/horarios-locais.json").then(r => r.ok ? r.json() : null).then(data => {
    publicHours = data?.locais || {};
    previewHours();
  }).catch(() => {});
  form.elements.hora_inicio.addEventListener("input", previewHours);
  function checkMeetingPlace() {
    const field = form.elements.local_id;
    const unavailable = field.value && placeMap.get(field.value)?.ownership !== "public";
    field.setCustomValidity(unavailable ? locationWarning : "");
    byId("meeting-place-status").textContent = unavailable ? locationWarning : "";
    previewHours();
  }
  form.elements.local_id.addEventListener("change", () => {
    form.elements.confirma_local_publico.checked = false;
    checkMeetingPlace();
  });

  function option(select, value, label) {
    const item = node("option", label);
    item.value = value;
    select.append(item);
  }

  async function api(path, {method = "GET", body} = {}) {
    const response = await fetch(path, {
      method, credentials: "same-origin",
      headers: body === undefined ? {} : {"Content-Type": "application/json"},
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (!response.headers.get("content-type")?.includes("application/json")) {
      throw new Error("Abra o PontoAtivo pelo servidor de encontros para usar esta etapa.");
    }
    const result = await response.json();
    if (!response.ok) {
      if (response.status === 401) setUser(null);
      throw new Error(result.erro || "Não foi possível concluir a ação.");
    }
    return result;
  }

  const pushButton = byId("meeting-push");
  const pushStatus = byId("meeting-push-status");

  function showPushState(active) {
    pushActive = active;
    pushButton.setAttribute("aria-pressed", String(active));
    pushButton.textContent = active ? "Desativar avisos no navegador" : "Ativar avisos no navegador";
  }

  async function setupPushControls() {
    pushButton.hidden = true;
    pushStatus.hidden = true;
    pushKey = null;
    const account = user?.id;
    if (!account || user.admin || !("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) return;
    try {
      const settings = await api("/api/push-clima");
      if (!settings.chave_publica || user?.id !== account) return;
      await navigator.serviceWorker.register("/push-clima.js");
      const registration = await navigator.serviceWorker.ready;
      const subscription = await registration.pushManager.getSubscription();
      if (user?.id !== account) return;
      pushRegistration = registration;
      pushKey = settings.chave_publica;
      showPushState(Boolean(subscription));
      pushButton.hidden = false;
    } catch (_) { /* os avisos continuam disponíveis na agenda */ }
  }

  async function unsubscribePush() {
    const subscription = await pushRegistration?.pushManager.getSubscription();
    if (!subscription) return;
    try {
      await api("/api/push-clima", {method: "DELETE", body: {endpoint: subscription.endpoint}});
    } finally {
      await subscription.unsubscribe();
      showPushState(false);
    }
  }

  pushButton.addEventListener("click", async () => {
    if (!pushKey || !pushRegistration || !user) return;
    pushButton.disabled = true;
    pushStatus.hidden = false;
    try {
      if (pushActive) {
        await unsubscribePush();
        pushStatus.textContent = "Avisos do navegador desativados.";
      } else {
        if (await Notification.requestPermission() !== "granted") {
          pushStatus.textContent = "Permita as notificações nas configurações do navegador para ativar os avisos.";
          return;
        }
        const raw = atob(pushKey.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(pushKey.length / 4) * 4, "="));
        const applicationServerKey = Uint8Array.from(raw, c => c.charCodeAt(0));
        const subscription = await pushRegistration.pushManager.subscribe({userVisibleOnly: true, applicationServerKey});
        try {
          await api("/api/push-clima", {method: "PUT", body: subscription.toJSON()});
        } catch (error) {
          await subscription.unsubscribe();
          throw error;
        }
        showPushState(true);
        pushStatus.textContent = "Avisos de mudança de previsão ativados neste navegador.";
      }
    } catch (error) {
      pushStatus.textContent = error.message || "Não foi possível alterar os avisos.";
    } finally {
      pushButton.disabled = false;
    }
  });

  function setUser(value) {
    if (user?.id !== value?.id) {
      reportDialog.close();
      notices.hidden = true;
      notices.replaceChildren();
      clearReports();
    }
    user = value;
    const admin = Boolean(user?.admin);
    document.body.classList.toggle("admin-account", admin);
    for (const id of ["meeting-create", "meeting-mine", "account-agenda", "account-friends", "account-security"]) {
      byId(id).hidden = admin;
    }
    byId("account-users").hidden = !admin;
    byId("account-reports").hidden = !admin;
    if (admin) mine = false;
    setupPushControls();
    byId("meeting-account-label").textContent = user
      ? "Sua conta · " + user.apelido
      : "Entre para organizar ou participar.";
    byId("meeting-account").hidden = Boolean(user);
    byId("account-menu").hidden = !user;
    byId("header-login").hidden = Boolean(user);
    // Outras partes do site (como a tela Amigos) acompanham quem está conectado.
    document.dispatchEvent(new CustomEvent("pa:conta", {detail: user}));
    if (user) {
      byId("account-name").textContent = user.apelido;
      byId("account-avatar").textContent = (user.apelido || "?").trim().charAt(0).toUpperCase();
      byId("account-btn").setAttribute("aria-label", "Menu da conta de " + user.apelido);
      byId("account-who-name").textContent = user.apelido;
      const prefs = user.preferencias || {};
      const info = [user.idade ? user.idade + " anos" : "", (prefs.esportes || []).join(", "), prefs.regiao || ""];
      byId("account-who-info").textContent = info.filter(Boolean).join(" · ");
    }
    byId("meeting-logout").hidden = !user;
    byId("meeting-prefs").hidden = !user || admin;
    if (!user || admin) {
      // Ao sair, os filtros que vieram das preferências não ficam para a próxima pessoa.
      if (appliedPrefsFor) document.dispatchEvent(new CustomEvent("pa:preferencias-limpas"));
      appliedPrefsFor = null;
      byId("meeting-pref-note").hidden = true;
    }
    loadAdminScreen(window.PontoAtivoTelas.atual);
    if (window.PontoAtivoTelas.atual === "relatos") loadReports();
  }

  // ---------- Preferências ----------
  function preferences() {
    return (user && user.preferencias) || {esportes: [], regiao: ""};
  }

  function fillPrefFields(fieldset, prefs) {
    const chosen = new Set(prefs.esportes);
    fieldset.querySelectorAll("[data-pref-sports] input").forEach(input => { input.checked = chosen.has(input.value); });
    fieldset.querySelector("[data-pref-region]").value = prefs.regiao || "";
    const gender = fieldset.querySelector("[data-pref-gender]");
    if (gender) gender.value = (user && user.genero) || "";
    fieldset.querySelector('[data-pref-gender-visible]').checked = Boolean(user?.genero_visivel);
    limitSports(fieldset);
  }

  function readPrefFields(fieldset, profile = fieldset) {
    return {
      esportes: [...fieldset.querySelectorAll("[data-pref-sports] input:checked")].map(input => input.value),
      regiao: fieldset.querySelector("[data-pref-region]").value,
      genero: profile.querySelector("[data-pref-gender]").value,
      genero_visivel: profile.querySelector("[data-pref-gender-visible]").checked,
    };
  }

  // Até 5 esportes: ao chegar no limite, os demais ficam indisponíveis.
  function limitSports(fieldset) {
    const inputs = [...fieldset.querySelectorAll("[data-pref-sports] input")];
    const full = inputs.filter(input => input.checked).length >= MAX_SPORTS;
    inputs.forEach(input => { input.disabled = full && !input.checked; });
  }

  function describePrefs(prefs) {
    return [prefs.regiao, prefs.esportes.join(", ")].filter(Boolean).join(" · ");
  }

  // Preenche os filtros dos encontros e avisa o mapa. Só pré-seleciona: nada é escondido sem aviso.
  function applyPreferences() {
    const prefs = preferences();
    const note = byId("meeting-pref-note");
    if (!user || user.admin || appliedPrefsFor === user.id) return;
    appliedPrefsFor = user.id;
    if (!prefs.esportes.length && !prefs.regiao) {
      note.hidden = true;
      document.dispatchEvent(new CustomEvent("pa:preferencias-limpas"));
      return;
    }
    if (prefs.regiao && [...filters.elements.regiao.options].some(o => o.value === prefs.regiao)) {
      filters.elements.regiao.value = prefs.regiao;
    }
    // Um esporte vira filtro; com vários, os encontros desses esportes ganham destaque.
    filters.elements.esporte.value = prefs.esportes.length === 1 ? prefs.esportes[0] : "";
    note.replaceChildren(
      node("span", "Filtros das suas preferências: " + describePrefs(prefs) + ". "),
      Object.assign(node("button", "Ver todos os encontros"), {type: "button", id: "meeting-pref-clear"}),
    );
    note.hidden = false;
    document.dispatchEvent(new CustomEvent("pa:preferencias", {detail: prefs}));
  }

  function showAuth(forCreate = false) {
    returnToCreate = forCreate;
    authForm.reset();
    byId("meeting-auth-status").textContent = "";
    authDialog.showModal();
  }

  function renderPlaces(query = "", chosen = "") {
    const select = byId("meeting-place");
    select.replaceChildren();
    option(select, "", "Selecione um local");
    const terms = normalize(query).split(/\s+/).filter(Boolean);
    const matches = places.filter(p => terms.every(t => normalize(p.n + " " + p.ra).includes(t)));
    const visible = matches.slice(0, 100);
    if (chosen && !visible.some(p => p.id === chosen) && placeMap.has(chosen)) {
      visible.unshift(placeMap.get(chosen));
    }
    for (const place of visible) {
      const label = place.n + " · " + (place.ra || "DF");
      option(select, place.id, label + (place.ownership === "public" ? "" : " · indisponível para encontros"));
    }
    select.value = chosen;
    form.elements.confirma_local_publico.checked = false;
    checkMeetingPlace();
  }

  function create(placeId) {
    if (user?.admin) return;
    if (creating) return;
    byId("meeting-form-status").textContent = "";
    form.elements.confirma_local_publico.checked = false;
    if (placeId) {
      const place = placeMap.get(placeId);
      if (!place) return;
      byId("meeting-place-query").value = "";
      renderPlaces("", placeId);
    }
    if (!user) {
      showAuth(true);
      return;
    }
    previewHours();
    dialog.showModal();
  }

  // Dia do encontro em Brasília: "Hoje", "Amanhã" ou "Sáb 13/12", mais a hora.
  const diaCurto = new Intl.DateTimeFormat("pt-BR", {timeZone: "America/Sao_Paulo", weekday: "short", day: "2-digit", month: "2-digit"});
  const horaCurta = new Intl.DateTimeFormat("pt-BR", {timeZone: "America/Sao_Paulo", hour: "2-digit", minute: "2-digit"});
  const chaveDia = new Intl.DateTimeFormat("en-CA", {timeZone: "America/Sao_Paulo"});
  function quandoCurto(inicio) {
    const data = new Date(inicio);
    const hoje = chaveDia.format(new Date());
    const amanha = chaveDia.format(new Date(Date.now() + 86400000));
    const dia = chaveDia.format(data);
    const rotulo = dia === hoje ? "Hoje" : dia === amanha ? "Amanhã" : diaCurto.format(data).replace(".", "").replace(",", "");
    return `${rotulo.charAt(0).toUpperCase() + rotulo.slice(1)} · ${horaCurta.format(data)}`;
  }

  // Partes do cartão que só aparecem no celular (no computador ficam escondidas).
  function partesCelular(event, item, header) {
    const selos = node("div", undefined, "mc-selos");
    selos.append(node("span", quandoCurto(event.inicio), "mc-selo mc-selo-quando"));
    const estado = event.estado === "aberto" ? (event.vagas === 1 ? "Última vaga" : "Vagas abertas") : labels[event.estado];
    const publico = event.publico === "mulheres" ? "Só mulheres · " : event.publico === "homens" ? "Só homens · " : "";
    selos.append(node("span", publico + estado, "mc-selo mc-selo-estado mc-estado-" + event.estado));
    item.insertBefore(selos, header);

    const regiao = event.local.regiao && !event.local.nome.toLowerCase().includes(event.local.regiao.toLowerCase()) ? " — " + event.local.regiao : "";
    const local = node("a", event.local.nome + regiao, "mc-local");
    local.href = "#place-" + event.local.id;
    local.dataset.meetingFocus = event.local.id;
    const org = node("p", undefined, "mc-org");
    const avatar = node("span", (event.organizador || "?").trim().charAt(0).toUpperCase(), "mc-avatar");
    avatar.setAttribute("aria-hidden", "true");
    org.append(avatar, node("span", event.organizador || "Organizador", "mc-org-nome"));
    if (event.organizador_nota) {
      org.append(node("span", `★ ${String(event.organizador_nota.media).replace(".", ",")} · ${event.organizador_nota.total} notas`, "mc-org-nota"));
    }
    const tags = node("p", undefined, "mc-tags");
    const age = event.idade === "todos" ? "Todos os adultos" : event.idade + " anos";
    [labels[event.nivel], labels[event.formato], age].filter(Boolean).forEach((t) => tags.append(node("span", t)));
    return [local, org, tags];
  }

  function eventCard(event) {
    const item = node("li", undefined, "meeting-card");
    const header = node("header");
    header.append(node("h3", event.esporte), node("span", labels[event.estado], "meeting-state meeting-state-" + event.estado));
    item.append(header);
    const celularPartes = partesCelular(event, item, header);
    item.append(...celularPartes);
    if (preferences().esportes.includes(event.esporte)) {
      item.classList.add("meeting-card-fav");
      item.append(node("p", "Um dos seus esportes", "meeting-fav"));
    }
    item.append(node("p", event.local.nome, "meeting-place-name"));
    item.append(node("p", event.local.regiao, "meta"));
    if (event.local_publico_confirmado !== undefined) {
      const confirmation = !event.local_publico_confirmado ? "Confirmação do local não registrada."
        : event.local.ownership !== "public" ? "Local público não confirmado no catálogo atual."
          : "Local público e horário confirmados por quem organizou.";
      item.append(node("p", confirmation, "meta"));
    }
    const time = node("time", dateFormat.format(new Date(event.inicio)) + " · Brasília");
    time.dateTime = event.inicio;
    item.append(time);
    // Feriado (BrasilAPI) e previsão do tempo (Open-Meteo) chegam depois, sem atrasar a lista.
    if (["aberto", "lotado"].includes(event.estado)) {
      const holiday = node("p", undefined, "meeting-holiday");
      const weather = node("p", undefined, "meeting-weather");
      holiday.hidden = weather.hidden = true;
      item.append(holiday, weather);
      enrichCard(event, holiday, weather);
    }
    const age = event.idade === "todos" ? "Todos os adultos" : event.idade + " anos";
    item.append(node("p", [labels[event.formato], labels[event.nivel], age].join(" · "), "meta"));
    if (event.publico && event.publico !== "misto") {
      item.append(node("p", event.publico === "mulheres" ? "Só para mulheres" : "Só para homens", "meeting-audience"));
    }
    // Alertas: horário e grupo agora; UV, chuva e luz natural são atualizados com a previsão do Open-Meteo.
    const alerts = node("ul", undefined, "meeting-alerts");
    alerts.setAttribute("aria-label", "Alertas deste encontro");
    for (const text of timeAlerts(event)) {
      const li = node("li", text); li.dataset.timeAlert = ""; alerts.append(li);
    }
    if (["aberto", "lotado"].includes(event.estado)) {
      const hours = event.funcionamento;
      if (hours) {
        const prefix = hours.fora_do_horario ? "O encontro começa fora do horário publicado." : "Horário regular publicado";
        const row = node("li", `${prefix} Das ${hours.abre} às ${hours.fecha}. ${hours.nota ? hours.nota + " " : ""}Confirme alterações e feriados. `);
        const source = node("a", "Brasília Ambiental");
        source.href = hours.fonte;
        source.target = "_blank";
        source.rel = "noopener";
        row.append(source);
        alerts.append(row);
      } else {
        alerts.append(node("li", "Horário de funcionamento não confirmado: consulte o local antes de ir."));
      }
    }
    if (event.previsao_alterada_em) {
      const aviso = node("li", `A previsão mudou em ${dateFormat.format(new Date(event.previsao_alterada_em))}. Confira os avisos atualizados antes de sair.`);
      aviso.setAttribute("role", "status");
      alerts.append(aviso);
    }
    if (event.alerta_regiao) {
      const r = event.alerta_regiao;
      const vezes = r.vezes_media_df.toFixed(1).replace(".", ",");
      alerts.append(node("li", `${r.regiao} teve em ${r.ano} cerca de ${vezes} vezes a média do DF em homicídios, roubos a pedestres e estupros por morador (SSP-DF). Prefira horários de movimento e vá acompanhado.`));
    }
    if (event.alerta_grupo) {
      alerts.append(node("li", "Grupo com mais homens que mulheres e com pessoas com quem você ainda não praticou. Se quiser, chame alguém de confiança ou combine em local movimentado."));
    }
    alerts.hidden = !alerts.children.length;
    item.append(alerts);
    item._alerts = alerts;
    const bar = node("div", undefined, "meeting-bar meeting-bar-" + event.estado);
    bar.setAttribute("aria-hidden", "true");
    const fill = node("i");
    fill.style.width = Math.min(100, Math.round(100 * event.participantes / event.capacidade)) + "%";
    bar.append(fill);
    item.append(bar);
    item.append(node("p", event.participantes + "/" + event.capacidade + " pessoas · " + event.vagas + (event.vagas === 1 ? " vaga" : " vagas"), "meeting-vacancies"));
    const by = node("p", undefined, "meeting-by");
    by.append(node("span", (event.organizador || "?").trim().charAt(0).toUpperCase(), "meeting-avatar"),
      document.createTextNode("Organizado por " + event.organizador));
    by.firstChild.setAttribute("aria-hidden", "true");
    item.append(by);
    if (event.organizador_nota) {
      const nota = event.organizador_nota;
      item.append(node("p", `★ ${String(nota.media).replace(".", ",")} · ${nota.total} notas de quem já praticou`, "meeting-rating"));
    }
    if (event.amigos && event.amigos.length) {
      item.classList.add("meeting-card-friends");
      const nomes = event.amigos.length > 2 ? `${event.amigos.slice(0, 2).join(", ")} e mais ${event.amigos.length - 2}` : event.amigos.join(" e ");
      item.append(node("p", `Amigos neste encontro: ${nomes}`, "meeting-friends"));
    }
    const pessoas = node("p", undefined, "mc-pessoas");
    pessoas.append(node("b", `${event.participantes} ${event.participantes === 1 ? "pessoa vai" : "pessoas vão"}`),
      node("small", event.vagas > 0 ? `${event.vagas} ${event.vagas === 1 ? "vaga restante" : "vagas restantes"}` : "Sem vagas"));
    item.append(pessoas);
    const actions = node("div", undefined, "place-actions");
    const future = ["aberto", "lotado"].includes(event.estado);
    if (user?.admin) {
      if ("organizado_pelo_usuario" in event) {
        item.append(node("p", event.organizado_pelo_usuario ? "Organizado pelo usuário" : "Participação do usuário"));
      }
    } else if (event.meu && future) {
      actionButton(actions, "Cancelar encontro", "cancelamento", event.id);
    } else if (event.participando && future) {
      actionButton(actions, "Sair do encontro", "sair", event.id);
    } else if (event.estado === "aberto") {
      actionButton(actions, "Participar", "participacao", event.id);
      actions.lastChild.classList.add("mc-participar");
    }
    if (event.posso_denunciar) {
      actionButton(actions, "Denunciar encontro", "denunciar", event.id);
    } else if (event.ja_denunciei) {
      actions.append(node("span", "Denúncia recebida", "meta"));
    }
    if (event.participando) {
      const participation = event.meu ? "Você organizou este encontro."
        : event.estado === "cancelado" ? "O encontro em que você participaria foi cancelado."
        : event.estado === "passado" ? "Este encontro está na sua agenda."
        : "Sua presença está confirmada.";
      item.append(node("p", participation, "meeting-confirmed"));
    }
    const route = node("a", "Ver local no mapa", "meeting-map-link");
    route.href = "#place-" + event.local.id;
    route.dataset.meetingFocus = event.local.id;
    actions.append(route);
    item.append(actions);
    return item;
  }

  // ---------- Feriado e tempo do encontro (pelo servidor: BrasilAPI e Open-Meteo) ----------
  const dayKey = new Intl.DateTimeFormat("en-CA", {timeZone: "America/Sao_Paulo"});
  const holidaysByYear = new Map();
  const weatherByKey = new Map();
  const FORECAST_DAYS = 15;

  function holidaysOf(year) {
    if (!holidaysByYear.has(year)) {
      holidaysByYear.set(year, api("/api/feriados?ano=" + year).then(r => r.feriados).catch(() => {
        holidaysByYear.delete(year);
        return null;
      }));
    }
    return holidaysByYear.get(year);
  }

  function weatherOf(place, inicio) {
    const key = [place.lat.toFixed(2), place.lon.toFixed(2), inicio.slice(0, 13), Math.floor(Date.now() / 1800000)].join("|");
    if (weatherByKey.size > 300) weatherByKey.clear();
    if (!weatherByKey.has(key)) {
      const query = new URLSearchParams({lat: place.lat, lon: place.lon, inicio});
      weatherByKey.set(key, api("/api/clima?" + query).catch(() => {
        weatherByKey.delete(key);
        return null;
      }));
    }
    return weatherByKey.get(key);
  }

  // Hora do encontro em Brasília (0 a 23).
  const hourFormat = new Intl.DateTimeFormat("pt-BR", {timeZone: "America/Sao_Paulo", hour: "2-digit", hourCycle: "h23"});
  const hourOf = (date) => Number(hourFormat.format(date));

  function timeAlerts(event) {
    if (!["aberto", "lotado"].includes(event.estado)) return [];
    const hour = hourOf(new Date(event.inicio));
    if (hour >= 20 || hour < 6) {
      return ["Encontro à noite: prefira locais iluminados e movimentados e combine com alguém a ida e a volta."];
    }
    return [];
  }

  function weatherAlerts(w, start) {
    const out = [];
    const hour = hourOf(start);
    const peak = hour >= 10 && hour < 16;
    if ((w.uv != null && w.uv >= 6) || (w.temperatura != null && w.temperatura >= 30)) {
      out.push(peak
        ? `Sol forte nesse horário (UV ${Math.round(w.uv ?? 0)}, ${Math.round(w.temperatura)} °C). Se puder, marque antes das 10h ou depois das 16h; use protetor e leve água.`
        : "Dia de sol forte: evite exercícios entre 10h e 16h, use protetor e leve água.");
    }
    if (w.chance_chuva != null && w.chance_chuva >= 50) {
      out.push(`Chance de chuva de ${w.chance_chuva}% nesse horário: combine com o grupo um plano B ou outra data.`);
    }
    return out;
  }

  function describeWeather(w) {
    const parts = [`${Math.round(w.temperatura)} °C`];
    if (w.condicao) parts[0] += ", " + w.condicao;
    if (w.chance_chuva != null) parts.push(`${w.chance_chuva}% de chance de chuva`);
    if (w.uv != null && w.uv >= 3) parts.push(`UV ${w.uv.toLocaleString("pt-BR", { maximumFractionDigits: 10 })} (${w.uv_nivel})`);
    if (w.qualidade_ar) parts.push(`ar ${w.qualidade_ar.nivel}`);
    const tips = [];
    if (w.chance_chuva >= 60) tips.push("pode chover");
    if (w.uv >= 8) tips.push("use protetor solar");
    if (w.qualidade_ar && w.qualidade_ar.indice > 100) tips.push("ar ruim para exercício intenso");
    if (w.temperatura >= 32) tips.push("leve água");
    return "Previsão: " + parts.join(" · ") + (tips.length ? ". Atenção: " + tips.join(", ") + "." : ".");
  }

  async function enrichCard(event, holidayEl, weatherEl) {
    const start = new Date(event.inicio);
    const day = dayKey.format(start);
    const holidays = await holidaysOf(Number(day.slice(0, 4)));
    const holiday = holidays?.find(h => h.data === day);
    if (holidays === null) {
      holidayEl.textContent = "Não foi possível consultar os feriados. Tente atualizar os encontros.";
      holidayEl.hidden = false;
    }
    if (holiday) {
      holidayEl.textContent = `Feriado: ${holiday.nome}. Confira se o local abre neste dia.`;
      holidayEl.hidden = false;
    }
    const place = placeMap.get(event.local.id);
    const daysAhead = (start - Date.now()) / 864e5;
    if (!place || place.lat == null || daysAhead < -0.1 || daysAhead > FORECAST_DAYS) return;
    const weather = await weatherOf(place, event.inicio);
    if (!weather) {
      weatherEl.textContent = "Previsão indisponível no momento. Tente atualizar os encontros.";
      weatherEl.hidden = false;
      return;
    }
    if (!weather.disponivel) return;
    weatherEl.textContent = describeWeather(weather);
    weatherEl.title = "Fonte: Open-Meteo";
    weatherEl.hidden = false;
    const alerts = weatherEl.closest(".meeting-card")?._alerts;
    if (alerts) {
      if (weather.nascer_sol && weather.por_sol) {
        const sunrise = new Date(weather.nascer_sol + "-03:00");
        const sunset = new Date(weather.por_sol + "-03:00");
        if (Number.isFinite(+sunrise) && Number.isFinite(+sunset)) {
          alerts.querySelectorAll("[data-time-alert]").forEach(el => el.remove());
          if (start < sunrise || start >= sunset) alerts.append(node("li", "Encontro sem luz do dia: prefira locais iluminados e combine a ida e a volta. Pôr do sol previsto às " + new Intl.DateTimeFormat("pt-BR", {timeZone: "America/Sao_Paulo", hour: "2-digit", minute: "2-digit"}).format(sunset) + " (Brasília)."));
        }
      }
      for (const text of weatherAlerts(weather, start)) alerts.append(node("li", text));
      alerts.hidden = !alerts.children.length;
    }
  }

  function actionButton(parent, text, action, id) {
    const button = node("button", text);
    button.type = "button";
    button.dataset.eventAction = action;
    button.dataset.eventId = id;
    parent.append(button);
  }

  // O mapa recebe todos os encontros futuros, sem os filtros da lista,
  // pelo evento "pa:encontros". Assim app.js não depende deste arquivo.
  let mapVersion = 0;
  async function syncMap() {
    const version = ++mapVersion;
    try {
      const result = await api("/api/encontros");
      if (version !== mapVersion) return;
      document.dispatchEvent(new CustomEvent("pa:encontros", {detail: {encontros: result.encontros}}));
    } catch {
      // Sem o servidor de encontros, o mapa continua funcionando sem os selos.
    }
  }

  async function refresh() {
    const version = ++listVersion;
    syncMap();
    if (user && !user.admin) refreshNotices(version);
    byId("meeting-all").setAttribute("aria-pressed", String(!mine));
    byId("meeting-mine").setAttribute("aria-pressed", String(mine));
    if (mine && !user) {
      list.replaceChildren();
      status.textContent = "Entre para ver os encontros da sua agenda.";
      return;
    }
    list.setAttribute("aria-busy", "true");
    try {
      const query = new URLSearchParams(new FormData(filters));
      const result = await api((mine ? "/api/encontros/meus" : "/api/encontros") + "?" + query);
      if (version !== listVersion) return;
      list.replaceChildren(...result.encontros.map(eventCard));
      status.textContent = result.encontros.length
        ? result.encontros.length + (result.encontros.length === 1 ? " encontro encontrado." : " encontros encontrados.")
        : mine ? "Sua agenda ainda não tem encontros com esses filtros."
          : user?.admin ? "Ainda não há encontros com esses filtros."
            : "Ainda não há encontros com esses filtros. Você pode marcar o primeiro.";
    } catch (error) {
      if (version === listVersion) status.textContent = error.message;
    } finally {
      if (version === listVersion) list.removeAttribute("aria-busy");
    }
  }

  for (const sport of sportNames) {
    option(byId("meeting-sport"), sport, sport);
    option(filters.elements.esporte, sport, sport);
  }
  const regions = [...new Set(places.map(p => p.ra).filter(Boolean))].sort((a, b) => a.localeCompare(b, "pt-BR"));
  for (const region of regions) option(filters.elements.regiao, region, region);
  document.querySelectorAll("[data-pref-fields]").forEach(fieldset => {
    const box = fieldset.querySelector("[data-pref-sports]");
    for (const sport of sportNames) {
      const label = node("label", undefined, "pref-sport");
      const input = Object.assign(document.createElement("input"), {type: "checkbox", name: "esportes", value: sport});
      label.append(input, document.createTextNode(" " + sport));
      box.append(label);
    }
    for (const region of regions) option(fieldset.querySelector("[data-pref-region]"), region, region);
    box.addEventListener("change", () => limitSports(fieldset));
  });
  const regFields = authForm.querySelector("[data-pref-fields]");
  regFields.disabled = true;
  renderPlaces();
  authForm.elements.apelido.disabled = true;
  authForm.elements.idade.disabled = true;
  byId("meeting-place-query").addEventListener("input", e => renderPlaces(e.target.value));
  byId("meeting-create").addEventListener("click", () => create());
  byId("header-login").addEventListener("click", () => showAuth());
  byId("meeting-all").addEventListener("click", () => { mine = false; refresh(); });
  byId("meeting-mine").addEventListener("click", () => {
    if (!user) { showAuth(); return; }
    mine = true;
    refresh();
  });
  byId("meeting-refresh").addEventListener("click", refresh);

  // ---------- Menu da conta no cabeçalho ----------
  const accountBtn = byId("account-btn");
  const accountPop = byId("account-pop");
  function openAccount(open) {
    accountPop.hidden = !open;
    accountBtn.setAttribute("aria-expanded", String(open));
  }
  accountBtn.addEventListener("click", () => openAccount(accountPop.hidden));
  accountPop.addEventListener("click", e => { if (e.target.closest("button")) openAccount(false); });
  document.addEventListener("click", e => { if (!e.target.closest("#account-menu")) openAccount(false); });
  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && !accountPop.hidden) { openAccount(false); accountBtn.focus(); }
  });
  // Bloquear ou desbloquear alguém muda quais encontros aparecem.
  document.addEventListener("pa:bloqueios", () => refresh());
  byId("account-agenda").addEventListener("click", () => {
    window.PontoAtivoTelas.ir("encontros");
    mine = true;
    refresh();
  });

  async function refreshNotices(version) {
    try {
      const result = await api("/api/encontros/avisos");
      if (version !== listVersion || !user || user.admin) return;
      notices.replaceChildren(...result.cancelamentos.map(event => node("li",
        `A administração cancelou o encontro de ${event.sport} de ${dateFormat.format(new Date(event.start))}.`)));
      notices.hidden = !result.cancelamentos.length;
    } catch {
      // A agenda continua disponível se a consulta de avisos falhar.
    }
  }

  async function openReport(button) {
    reportButton = button;
    const version = ++reportVersion;
    reportForm.reset();
    reportStatus.textContent = "Carregando pessoas do encontro…";
    const people = reportForm.elements.pessoa_id;
    people.replaceChildren();
    option(people, "", "Sem indicar pessoa");
    reportForm.querySelector('[type="submit"]').disabled = true;
    reportDialog.showModal();
    try {
      const result = await api(`/api/encontros/${button.dataset.eventId}/denuncias/pessoas`);
      if (version !== reportVersion) return;
      for (const person of result.pessoas) option(people, person.id, person.apelido);
      reportStatus.textContent = "";
      reportForm.querySelector('[type="submit"]').disabled = false;
    } catch (error) {
      if (version === reportVersion) reportStatus.textContent = error.message;
    }
  }

  byId("meeting-report-close").addEventListener("click", () => reportDialog.close());
  reportDialog.addEventListener("close", () => {
    reportVersion++;
    reportButton?.focus();
    reportButton = null;
  });
  reportForm.addEventListener("submit", async e => {
    e.preventDefault();
    if (!reportButton) return;
    const version = reportVersion;
    const submit = e.submitter;
    const {motivo, detalhes, pessoa_id} = Object.fromEntries(new FormData(reportForm));
    submit.disabled = true;
    reportStatus.textContent = "Enviando relato…";
    try {
      await api(`/api/encontros/${reportButton.dataset.eventId}/denuncias`, {
        method: "POST", body: {motivo, detalhes, pessoa_id: pessoa_id || null},
      });
      if (version !== reportVersion) return;
      reportDialog.close();
      await refresh();
      status.textContent = "Denúncia recebida pela administração.";
      byId("meetings-title").focus();
    } catch (error) {
      if (version === reportVersion) {
        reportStatus.textContent = error.message;
        submit.disabled = false;
      }
    }
  });

  function clearReports() {
    queueVersion++;
    detailVersion++;
    queuePage = 1;
    reportsList.replaceChildren();
    reportsDetail.replaceChildren();
    reportsStatus.textContent = "";
    reportsMore.hidden = true;
    reportsFilter.hidden = true;
    reportsMore.disabled = false;
  }

  async function loadReports({more = false} = {}) {
    if (!more) clearReports();
    if (!user?.admin) {
      reportsStatus.textContent = "Entre com a conta de administração para consultar os relatos.";
      return;
    }
    const version = ++queueVersion;
    reportsFilter.hidden = false;
    const state = reportsState.value;
    reportsMore.disabled = true;
    const page = more ? queuePage + 1 : 1;
    try {
      const result = await api(`/api/admin/denuncias?pagina=${page}&estado=${state}`);
      if (version !== queueVersion || !user?.admin) return;
      queuePage = page;
      for (const event of result.encontros) {
        const row = node("li", undefined, "meeting-card");
        row.append(node("h3", event.sport + " · " + event.local),
          node("p", `${dateFormat.format(new Date(event.start))} · ${event.organizador}`),
          node("p", event.decisao ? (event.decisao === "cancelar" ? "Encontro cancelado" : "Relatos arquivados")
          : `${event.total} ${event.total === 1 ? "relato" : "relatos"}${event.prioridade ? " · Prioridade" : ""}`));
        const button = node("button", "Analisar relatos", "btn btn-outline");
        button.type = "button";
        button.addEventListener("click", () => openReportCase(event.id));
        row.append(button);
        reportsList.append(row);
      }
      reportsStatus.textContent = reportsList.childElementCount ? "" : "Nenhum relato nesta lista.";
      reportsMore.hidden = !result.tem_mais;
    } catch (error) {
      if (version === queueVersion) reportsStatus.textContent = error.message;
    } finally {
      if (version === queueVersion) reportsMore.disabled = false;
    }
  }

  async function openReportCase(id) {
    const version = ++detailVersion;
    reportsDetail.replaceChildren();
    reportsStatus.textContent = "Carregando relato…";
    try {
      const {encontro, relatos, resolucao} = await api(`/api/admin/denuncias/${id}`);
      if (version !== detailVersion || !user?.admin) return;
      reportsStatus.textContent = "";
      const heading = node("h3", encontro.sport + " · " + encontro.local);
      heading.tabIndex = -1;
      const data = node("ul");
      for (const rel of relatos) {
        const item = node("li", `${reportReasons[rel.reason]} · ${dateFormat.format(new Date(rel.created_at * 1000))}`);
        if (rel.pessoa) item.append(node("p", "Pessoa indicada: " + rel.pessoa));
        if (rel.details) item.append(node("p", rel.details));
        data.append(item);
      }
      reportsDetail.append(heading, data);
      heading.focus();
      if (resolucao) {
        const action = resolucao.decision === "cancelar" ? "Cancelado" : "Arquivado";
        const time = dateFormat.format(new Date(resolucao.reviewed_at * 1000));
        reportsDetail.append(node("p", `${action} por ${resolucao.revisor} em ${time}. Motivo: ${resolucao.reason}`));
        return;
      }
      const reviewForm = node("form");
      const label = node("label", "Motivo da decisão");
      const reason = node("textarea");
      reason.required = true;
      reason.maxLength = 500;
      label.append(reason);
      const archive = node("button", "Arquivar", "btn btn-outline");
      archive.value = "arquivar";
      const cancel = node("button", "Cancelar encontro", "btn btn-primary");
      cancel.type = "button";
      const confirmation = node("div", undefined, "place-actions");
      const confirmCancel = node("button", "Confirmar cancelamento", "btn btn-primary");
      confirmCancel.value = "cancelar";
      const keep = node("button", "Manter encontro", "btn btn-outline");
      keep.type = "button";
      confirmation.append(node("p", "Ao confirmar, quem ainda participa recebe um aviso na agenda."),
                          confirmCancel, keep);
      confirmation.hidden = true;
      cancel.addEventListener("click", () => {
        if (!reviewForm.reportValidity()) return;
        cancel.hidden = true;
        confirmation.hidden = false;
        confirmCancel.focus();
      });
      keep.addEventListener("click", () => {
        confirmation.hidden = true;
        cancel.hidden = false;
        cancel.focus();
      });
      const canCancel = !encontro.cancelled && new Date(encontro.start) > new Date();
      reviewForm.append(label, archive);
      if (canCancel) reviewForm.append(cancel, confirmation);
      reportsDetail.append(reviewForm);
      reviewForm.addEventListener("submit", async e => {
        e.preventDefault();
        const decision = e.submitter.value;
        if (decision === "cancelar" && confirmation.hidden) return;
        archive.disabled = confirmCancel.disabled = keep.disabled = cancel.disabled = true;
        try {
          await api(`/api/admin/denuncias/${id}/resolucao`, {
            method: "POST", body: {decisao: decision, motivo: reason.value},
          });
          if (version !== detailVersion) return;
          await loadReports();
          if (user?.admin && window.PontoAtivoTelas.atual === "relatos") {
            reportsStatus.textContent = decision === "cancelar"
              ? "Encontro cancelado. O aviso está disponível na agenda dos participantes."
              : "Relatos arquivados.";
            byId("admin-reports-title").focus();
          }
        } catch (error) {
          if (version !== detailVersion) return;
          reportsStatus.textContent = error.message;
          archive.disabled = confirmCancel.disabled = keep.disabled = cancel.disabled = false;
        }
      });
    } catch (error) {
      if (version === detailVersion) reportsStatus.textContent = error.message;
    }
  }

  byId("account-reports").addEventListener("click", () => {
    if (user?.admin) window.PontoAtivoTelas.ir("relatos");
  });
  reportsMore.addEventListener("click", () => loadReports({more: true}));
  reportsState.addEventListener("change", () => loadReports());
  document.addEventListener("pa:tela", e => {
    if (e.detail === "relatos") {
      reportsState.value = "pendentes";
      loadReports();
    }
    else clearReports();
  });

  const adminList = byId("admin-users-list");
  const adminProfile = byId("admin-user-profile");
  let adminRequest = 0;

  async function loadAdminScreen(screen) {
    const request = ++adminRequest;
    adminList.replaceChildren();
    adminProfile.replaceChildren();
    const isList = screen === "usuarios";
    if (!isList && screen !== "perfil-usuario") return;
    const prefix = isList ? "admin-users" : "admin-profile";
    const heading = byId(prefix + "-title");
    const feedback = byId(prefix + "-status");
    if (!isList) heading.textContent = "Perfil do usuário";
    heading.focus({preventScroll: true});
    if (!user?.admin) {
      feedback.textContent = "Entre com a conta de administrador para consultar usuários.";
      return;
    }
    const id = /^#usuario-([a-f0-9]{32})$/.exec(location.hash)?.[1];
    if (!isList && !id) {
      feedback.textContent = "Escolha um usuário na lista.";
      return;
    }
    feedback.textContent = isList ? "Carregando usuários…" : "Carregando perfil…";
    try {
      const result = await api("/api/admin/usuarios" + (isList ? "" : "/" + id));
      if (request !== adminRequest) return;
      if (isList) {
        for (const profile of result.usuarios) {
          const item = node("li", undefined, "meeting-card");
          const link = node("a", profile.apelido);
          link.href = "#usuario-" + profile.id;
          item.append(link);
          adminList.append(item);
        }
        feedback.textContent = result.usuarios.length ? "" : "Nenhum usuário cadastrado.";
        return;
      }
      const {usuario, encontros} = result;
      const prefs = usuario.preferencias;
      const gender = {mulher: "Mulher", homem: "Homem", outro: "Outro"}[usuario.genero];
      heading.textContent = usuario.apelido;
      adminProfile.append(node("p", [
        usuario.idade + " anos", gender, prefs.regiao, ...prefs.esportes,
      ].filter(Boolean).join(" · ")), node("h3", "Encontros"));
      if (encontros.length) {
        const events = node("ul", undefined, "meetings-list");
        events.append(...encontros.map(eventCard));
        adminProfile.append(events);
      } else {
        adminProfile.append(node("p", "Nenhum encontro vinculado ao usuário."));
      }
      feedback.textContent = "";
    } catch (error) {
      if (request === adminRequest) feedback.textContent = error.message;
    }
  }

  byId("account-users").addEventListener("click", () => {
    if (user?.admin) {
      if (window.PontoAtivoTelas.atual === "usuarios") loadAdminScreen("usuarios");
      window.PontoAtivoTelas.ir("usuarios");
    }
  });
  document.addEventListener("pa:tela", e => loadAdminScreen(e.detail));

  adminProfile.addEventListener("click", e => {
    const focus = e.target.closest("[data-meeting-focus]");
    if (focus) {
      e.preventDefault();
      viewMeetingPlace(focus);
    }
  });

  filters.addEventListener("change", () => { byId("meeting-pref-note").hidden = true; refresh(); });

  // ---------- Topo dos encontros no celular ----------
  const dias = byId("m-enc-dias");
  if (dias) {
    const nomeDia = new Intl.DateTimeFormat("pt-BR", {timeZone: "America/Sao_Paulo", weekday: "short"});
    const numDia = new Intl.DateTimeFormat("pt-BR", {timeZone: "America/Sao_Paulo", day: "numeric"});
    const mesDia = new Intl.DateTimeFormat("pt-BR", {timeZone: "America/Sao_Paulo", month: "short"});
    for (let i = 0; i < 7; i++) {
      const d = new Date(Date.now() + i * 86400000);
      const rotulo = i === 0 ? "Hoje" : i === 1 ? "Amanhã" : nomeDia.format(d).replace(".", "");
      const extra = i < 2 ? `${numDia.format(d)} ${mesDia.format(d).replace(".", "")}` : numDia.format(d);
      const b = node("button", `${rotulo.charAt(0).toUpperCase() + rotulo.slice(1)} · ${extra}`);
      b.type = "button";
      b.dataset.dia = chaveDia.format(d);
      b.setAttribute("aria-pressed", "false");
      dias.append(b);
    }
    dias.addEventListener("click", (e) => {
      const b = e.target.closest("[data-dia]");
      if (!b) return;
      const ativo = b.getAttribute("aria-pressed") === "true";
      dias.querySelectorAll("[data-dia]").forEach((x) => x.setAttribute("aria-pressed", "false"));
      b.setAttribute("aria-pressed", String(!ativo));
      filters.elements.data.value = ativo ? "" : b.dataset.dia;
      filters.dispatchEvent(new Event("change"));
    });
    filters.elements.data.addEventListener("change", () => {
      dias.querySelectorAll("[data-dia]").forEach((x) => x.setAttribute("aria-pressed", String(x.dataset.dia === filters.elements.data.value)));
    });
    filters.addEventListener("reset", () => dias.querySelectorAll("[data-dia]").forEach((x) => x.setAttribute("aria-pressed", "false")));
    byId("m-enc-criar").addEventListener("click", () => byId("meeting-create").click());
    byId("m-enc-mais").addEventListener("click", (ev) => {
      const aberto = byId("encontros").classList.toggle("m-enc-mais-aberto");
      ev.currentTarget.setAttribute("aria-expanded", String(aberto));
    });
    // A busca filtra os cartões já carregados pelo texto (esporte, local, organizador).
    const busca = byId("m-enc-q");
    const filtrarBusca = () => {
      const q = busca.value.trim().toLocaleLowerCase("pt-BR");
      byId("meeting-list").querySelectorAll(":scope > .meeting-card").forEach((card) => {
        card.hidden = Boolean(q) && !card.textContent.toLocaleLowerCase("pt-BR").includes(q);
      });
    };
    busca.addEventListener("input", filtrarBusca);
    new MutationObserver(filtrarBusca).observe(byId("meeting-list"), {childList: true});
  }
  filters.addEventListener("submit", e => { e.preventDefault(); refresh(); });
  filters.addEventListener("reset", () => setTimeout(refresh, 0));
  form.elements.formato.addEventListener("change", () => {
    const group = form.elements.formato.value === "grupo";
    byId("meeting-capacity-label").hidden = !group;
    form.elements.capacidade.required = group;
    form.elements.capacidade.disabled = !group;
  });
  form.elements.capacidade.disabled = true;

  document.addEventListener("click", e => {
    const close = e.target.closest("[data-close-dialog]");
    if (close) close.closest("dialog").close();
    const button = e.target.closest("[data-meeting-place]");
    if (button) create(button.dataset.meetingPlace);
  });

  authDialog.addEventListener("close", () => {
    authForm.elements.senha.value = "";
    if (returnToCreate && user) { returnToCreate = false; create(); }
  });

  byId("meeting-auth-toggle").addEventListener("click", () => {
    register = !register;
    byId("meeting-registration").hidden = !register;
    authForm.elements.apelido.required = register;
    authForm.elements.idade.required = register;
    authForm.elements.apelido.disabled = !register;
    authForm.elements.idade.disabled = !register;
    authForm.elements.email.required = register;
    authForm.elements.email.disabled = !register;
    byId("meeting-forgot").hidden = register;
    regFields.disabled = !register;
    authForm.elements.genero.disabled = !register;
    authForm.querySelector("[data-pref-gender-visible]").disabled = !register;
    byId("meeting-password-hint").hidden = !register;
    authForm.elements.senha.minLength = register ? 8 : 1;
    authForm.elements.senha.maxLength = register ? 64 : 128;
    authForm.elements.senha.autocomplete = register ? "new-password" : "current-password";
    byId("meeting-auth-title").textContent = register ? "Criar conta" : "Entrar";
    byId("meeting-auth-submit").textContent = register ? "Criar conta" : "Entrar";
    byId("meeting-auth-toggle").textContent = register ? "Já tenho uma conta" : "Criar uma conta";
    byId("meeting-auth-status").textContent = "";
  });

  authDialog.addEventListener("click", e => {
    if (e.target !== authDialog) return;
    const { left, right, top, bottom } = authDialog.getBoundingClientRect();
    if (e.clientX < left || e.clientX > right || e.clientY < top || e.clientY > bottom) authDialog.close();
  });

  authForm.addEventListener("submit", async e => {
    e.preventDefault();
    const button = byId("meeting-auth-submit");
    button.disabled = true;
    byId("meeting-auth-status").textContent = "Conectando…";
    try {
      const body = Object.fromEntries(new FormData(authForm));
      if (register) Object.assign(body, readPrefFields(regFields, authForm));
      else delete body.esportes;
      const result = await api(register ? "/api/conta" : "/api/sessao", {method: "POST", body});
      authForm.reset();
      setUser(result.usuario);
      authDialog.close();
      applyPreferences();
      await refresh();
    } catch (error) {
      byId("meeting-auth-status").textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });

  // Esqueci a senha: pede o link por e-mail; o link volta com #redefinir-senha=<token>.
  const forgotDialog = byId("forgot-dialog");
  const resetDialog = byId("reset-dialog");
  let resetToken = "";
  byId("meeting-forgot").addEventListener("click", () => {
    const login = authForm.elements.login.value.trim();
    authDialog.close();
    byId("forgot-form").reset();
    byId("forgot-form").elements.identificacao.value = login;
    byId("forgot-status").textContent = "";
    forgotDialog.showModal();
  });
  byId("forgot-form").addEventListener("submit", async e => {
    e.preventDefault();
    const button = e.target.querySelector('[type="submit"]');
    button.disabled = true;
    byId("forgot-status").textContent = "Enviando…";
    try {
      const result = await api("/api/conta/esqueci-senha", {method: "POST", body: Object.fromEntries(new FormData(e.target))});
      byId("forgot-status").textContent = result.mensagem + " Confira também a caixa de spam.";
    } catch (error) {
      byId("forgot-status").textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });
  const resetMatch = location.hash.match(/^#redefinir-senha=([A-Za-z0-9_-]{20,100})$/);
  if (resetMatch) {
    resetToken = resetMatch[1];
    // Tira o token do endereço (e do histórico) assim que ele é lido.
    history.replaceState(null, "", location.pathname + location.search);
    byId("reset-status").textContent = "";
    resetDialog.showModal();
  }
  byId("reset-form").addEventListener("submit", async e => {
    e.preventDefault();
    const form = e.target;
    if (form.elements.senha_nova.value !== form.elements.repetir.value) {
      byId("reset-status").textContent = "As duas senhas não são iguais.";
      return;
    }
    const button = form.querySelector('[type="submit"]');
    button.disabled = true;
    byId("reset-status").textContent = "Salvando…";
    try {
      const result = await api("/api/conta/redefinir-senha", {method: "POST", body: {token: resetToken, senha_nova: form.elements.senha_nova.value}});
      form.reset();
      resetToken = "";
      setUser(result.usuario);
      resetDialog.close();
      applyPreferences();
      await refresh();
      alert("Senha nova salva. Você já entrou na sua conta.");
    } catch (error) {
      byId("reset-status").textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });

  byId("meeting-logout").addEventListener("click", async () => {
    try {
      if (pushActive) await unsubscribePush().catch(() => {});
      await api("/api/sessao", {method: "DELETE"});
      setUser(null);
      mine = false;
      await refresh();
    } catch (error) { status.textContent = error.message; }
  });

  form.addEventListener("submit", async e => {
    e.preventDefault();
    if (creating || !form.reportValidity()) return;
    creating = true;
    const button = form.querySelector('[type="submit"]');
    button.disabled = true;
    byId("meeting-form-status").textContent = "Publicando…";
    try {
      const data = montarPublicacao(Object.fromEntries(new FormData(form)), form.elements.confirma_local_publico.checked);
      const payload = JSON.stringify(data);
      if (!publication || publication.payload !== payload) {
        publication = {id: crypto.randomUUID(), payload};
      }
      data.request_id = publication.id;
      await api("/api/encontros", {method: "POST", body: data});
      publication = null;
      dialog.close();
      form.reset();
      form.elements.capacidade.disabled = true;
      byId("meeting-capacity-label").hidden = true;
      byId("meeting-place-query").value = "";
      renderPlaces();
      mine = true;
      filters.reset();
      await refresh();
      status.textContent = "Encontro publicado. Sua presença está confirmada.";
      window.PontoAtivoTelas.ir("encontros");
      byId("meetings-title").focus({preventScroll: true});
    } catch (error) {
      byId("meeting-form-status").textContent = error.message;
      if (!user) { dialog.close(); showAuth(true); }
    } finally {
      creating = false;
      button.disabled = false;
    }
  });

  function viewMeetingPlace(link) {
    const placeId = link.dataset.meetingFocus;
    const place = placeMap.get(placeId);
    if (place?.lat != null && window.PontoAtivoFocus) window.PontoAtivoFocus(placeId);
    else {
      window.PontoAtivoTelas.ir("encontros");
      status.textContent = "Esse local está com a localização exata pendente. Consulte o endereço no cadastro.";
    }
  }

  list.addEventListener("click", e => {
    const focus = e.target.closest("[data-meeting-focus]");
    if (focus) {
      e.preventDefault();
      viewMeetingPlace(focus);
      return;
    }
    const button = e.target.closest("[data-event-action]");
    if (button && !user?.admin) runAction(button);
  });

  // Botões "Participar" dentro dos balões e do painel de encontros do mapa.
  document.addEventListener("click", e => {
    const button = e.target.closest(".pop [data-event-action], .map-meet [data-event-action]");
    if (button) runAction(button, {fromMap: true});
  });

  async function runAction(button, {fromMap = false} = {}) {
    if (!user) { showAuth(); return; }
    const action = button.dataset.eventAction;
    if (action === "denunciar") { await openReport(button); return; }
    button.disabled = true;
    const operation = action === "sair" ? "participacao" : action;
    const say = message => {
      status.textContent = message;
      // O balão é redesenhado pelo mapa; a mensagem vai pelo estado dele, não pelo DOM.
      if (fromMap) {
        document.dispatchEvent(new CustomEvent("pa:aviso-encontro", {
          detail: {eventId: button.dataset.eventId, text: message},
        }));
      }
    };
    try {
      await api("/api/encontros/" + button.dataset.eventId + "/" + operation, {
        method: action === "sair" ? "DELETE" : action === "participacao" ? "PUT" : "POST",
        body: action === "sair" ? undefined : {},
      });
      await refresh();
      say(action === "sair" ? "Você saiu. A vaga foi liberada."
        : action === "cancelamento" ? "Encontro cancelado." : "Sua presença está confirmada.");
      if (!fromMap) byId("meetings-title").focus({preventScroll: true});
    } catch (error) {
      const message = error.message;
      await refresh();
      say(message);
      button.disabled = false;
    }
  }

  const prefDialog = byId("pref-dialog");
  const prefForm = byId("pref-form");
  const prefFields = prefForm.querySelector("[data-pref-fields]");

  async function savePreferences(prefs) {
    byId("pref-status").textContent = "Salvando…";
    try {
      const result = await api("/api/conta/preferencias", {method: "PUT", body: prefs});
      const {genero, genero_visivel, ...preferencias} = result.preferencias;
      setUser({...user, preferencias, ...(genero !== undefined ? {genero} : {}), ...(genero_visivel !== undefined ? {genero_visivel} : {})});
      appliedPrefsFor = null;
      filters.reset();
      prefDialog.close();
      applyPreferences();
      await refresh();
    } catch (error) {
      byId("pref-status").textContent = error.message;
    }
  }

  byId("meeting-prefs").addEventListener("click", () => {
    fillPrefFields(prefFields, preferences());
    byId("pref-status").textContent = "";
    prefDialog.showModal();
  });
  prefForm.addEventListener("submit", e => { e.preventDefault(); savePreferences(readPrefFields(prefFields)); });
  byId("pref-clear").addEventListener("click", () => savePreferences({esportes: [], regiao: ""}));
  byId("meeting-pref-note").addEventListener("click", e => {
    if (e.target.id !== "meeting-pref-clear") return;
    byId("meeting-pref-note").hidden = true;
    filters.reset();
    document.dispatchEvent(new CustomEvent("pa:preferencias-limpas"));
  });

  // Senha e exclusão da conta.
  const securityDialog = byId("security-dialog");
  byId("account-security").addEventListener("click", () => {
    for (const f of securityDialog.querySelectorAll("form")) f.reset();
    byId("password-status").textContent = "";
    byId("delete-account-status").textContent = "";
    byId("email-status").textContent = "";
    showEmail();
    securityDialog.showModal();
  });
  function showEmail() {
    const atual = user?.email || "";
    byId("email-atual").textContent = atual
      ? "E-mail cadastrado: " + atual
      : "Sua conta ainda não tem e-mail. Sem ele, não dá para recuperar a senha se você esquecer.";
    byId("email-form").elements.email.value = atual;
  }
  byId("email-form").addEventListener("submit", async e => {
    e.preventDefault();
    const button = e.target.querySelector('[type="submit"]');
    button.disabled = true;
    byId("email-status").textContent = "Salvando…";
    try {
      const result = await api("/api/conta/email", {method: "PUT", body: Object.fromEntries(new FormData(e.target))});
      if (user) user.email = result.email;
      e.target.elements.senha.value = "";
      showEmail();
      byId("email-status").textContent = "E-mail salvo.";
    } catch (error) {
      byId("email-status").textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });
  byId("password-form").addEventListener("submit", async e => {
    e.preventDefault();
    const button = e.target.querySelector('[type="submit"]');
    button.disabled = true;
    byId("password-status").textContent = "Trocando…";
    try {
      await api("/api/conta/senha", {method: "PUT", body: Object.fromEntries(new FormData(e.target))});
      e.target.reset();
      byId("password-status").textContent = "Senha trocada. As outras sessões foram encerradas.";
    } catch (error) {
      byId("password-status").textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });
  byId("delete-account-form").addEventListener("submit", async e => {
    e.preventDefault();
    if (!confirm("Excluir sua conta para sempre? Não dá para desfazer.")) return;
    const button = e.target.querySelector('[type="submit"]');
    button.disabled = true;
    byId("delete-account-status").textContent = "Excluindo…";
    try {
      if (pushActive) await unsubscribePush().catch(() => {});
      await api("/api/conta", {method: "DELETE", body: {senha: new FormData(e.target).get("senha")}});
      securityDialog.close();
      setUser(null);
      mine = false;
      await refresh();
      status.textContent = "Sua conta foi excluída.";
      alert("Sua conta foi excluída.");
    } catch (error) {
      byId("delete-account-status").textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });

  async function initialize() {
    try {
      const me = await api("/api/me");
      setUser(me.usuario);
    }
    catch (error) { status.textContent = error.message; return; }
    applyPreferences();
    await refresh();
  }
  initialize();
  setInterval(() => {
    if (!document.hidden && !dialog.open && !authDialog.open && !prefDialog.open && !reportDialog.open) refresh();
  }, 30000);
})();

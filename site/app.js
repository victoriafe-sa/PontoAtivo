import {km, norm} from "./mapa-util.mjs";

const {L} = window;

/* PontoAtivo – Mapa esportivo de Brasília/DF
 * Base de locais: data/locais.js (window.PA_LOCAIS), gerada a partir de fontes oficiais.
 * Cada registro traz fonte, link e data. Acessibilidade só é "verificada" com visita/fonte documentada.
 */

// ---------- Configuração dos tipos ----------
const TYPES = {
  piscina: { label: "Piscina", short: "Piscina", color: "#0891b2", ico: "🏊", featured: true },
  cop:       { label: "Centro Olímpico e Paralímpico", short: "COP", color: "#2f78c8", ico: "🏅", featured: true },
  para:      { label: "Paradesporto",                 short: "Paradesporto", color: "#1f5fb0", ico: "♿", featured: true },
  estadio:   { label: "Estádio, ginásio ou complexo", short: "Complexo", color: "#172649", ico: "🏟️", featured: true },
  clube:     { label: "Clube / academia privada",     short: "Clube", color: "#8b5cf6", ico: "🏊", featured: true },
  parque:    { label: "Parque",                       short: "Parque", color: "#0b6e4f", ico: "🌳", featured: true },
  praca:     { label: "Praça",                        short: "Praça", color: "#6d8f3a", ico: "🌿" },
  pec:       { label: "PEC – Ponto de Encontro Comunitário", short: "PEC", color: "#34a853", ico: "💪" },
  ginastica: { label: "Aparelhos de ginástica",       short: "Ginástica", color: "#0f9d8a", ico: "🤸" },
  quadra:    { label: "Quadra poliesportiva",         short: "Quadra", color: "#f39200", ico: "🏀" },
  areia:     { label: "Quadra de areia",              short: "Areia", color: "#d4a000", ico: "🏐" },
  tenis:     { label: "Quadra de tênis",              short: "Tênis", color: "#c0392b", ico: "🎾" },
  campo:     { label: "Campo de futebol",             short: "Campo", color: "#5a9e2f", ico: "⚽" },
  skate:     { label: "Pista de skate",               short: "Skate", color: "#8e44ad", ico: "🛹" },
  parquinho: { label: "Parquinho (parque infantil)",  short: "Parquinho", color: "#e8590c", ico: "🛝" },
};
const ORDER = Object.keys(TYPES);
const ACC_LABELS = { rota: "Rota sem degraus", banheiro: "Banheiro acessível", tatil: "Piso tátil", vaga: "Vaga PcD", adaptado: "Esporte adaptado / PcD" };
const ACC_KEYS_EXT = {
  step_free_route: "Rota sem degraus",
  entry_barrier_free: "Entrada acessível",
  circulation: "Circulação livre",
  accessible_toilet: "Banheiro acessível",
  accessible_parking: "Vaga PcD",
  tactile_paving: "Piso tátil",
  signage: "Sinalização",
  adapted_equipment: "Equipamento adaptado",
  human_support: "Apoio humano",
};
const STATUS_LABEL = { ok: "verificado", info: "informado pela fonte, não verificado", unk: "desconhecido" };
const EVIDENCE_LEVELS = {
  oficial: { label: "Oficial", badge: "ev-oficial" },
  organizacao: { label: "Declarado pela organização", badge: "ev-organizacao" },
  colaborativo: { label: "Colaborativo", badge: "ev-colaborativo" },
  campo: { label: "Verificado em campo", badge: "ev-campo" },
  divergente: { label: "Divergente", badge: "ev-divergente" },
  desconhecido: { label: "Não informado", badge: "ev-desconhecido" },
};
const OWNERSHIP_LABELS = {
  public: { label: "Público", cls: "ownership-public" },
  social: { label: "Organização social", cls: "ownership-social" },
  private: { label: "Privado", cls: "ownership-private" },
};

const MODALIDADES = [
  { n: "Caminhada", d: "Parques e pistas por todo o DF", i: "🚶", t: "pec" },
  { n: "Exercícios no PEC", d: "403 pontos cadastrados", i: "💪", t: "pec" },
  { n: "Alongamento", d: "Para todas as idades", i: "🧘", t: "pec" },
  { n: "Corrida", d: "Parque da Cidade e parques", i: "🏃", t: "conv" },
  { n: "Futebol de campo", d: "Campos públicos e society", i: "⚽", t: "conv" },
  { n: "Futsal", d: "Quadras poliesportivas", i: "🥅", t: "conv" },
  { n: "Vôlei", d: "Quadras e areia", i: "🏐", t: "conv" },
  { n: "Basquete", d: "Quadras poliesportivas", i: "🏀", t: "conv" },
  { n: "Futevôlei e beach tennis", d: "Quadras de areia", i: "🏖️", t: "conv" },
  { n: "Skate e patins", d: "Pistas de skate", i: "🛹", t: "conv" },
  { n: "Natação", d: "Centro Olímpico da UnB", i: "🏊", t: "conv" },
  { n: "Bocha paralímpica", d: "CETEFE e COPs", i: "🎯", t: "adap" },
  { n: "Goalball", d: "Para pessoas com deficiência visual", i: "🔔", t: "adap" },
  { n: "Atletismo paralímpico", d: "CETEFE e COPs", i: "🏅", t: "adap" },
  { n: "Tênis em cadeira de rodas", d: "Festivais nos COPs", i: "🎾", t: "adap" },
  { n: "Basquete em cadeira de rodas", d: "Equipes e federação no DF", i: "♿", t: "adap" },
  { n: "Modalidades nos COPs", d: "12 centros gratuitos", i: "🏟️", t: "adap" },
];
const TAG = { conv: ["Convencional", "tag-conv", "#e3f4e6"], adap: ["Adaptada / paralímpica", "tag-adap", "#e2eefb"], pec: ["PEC / ar livre", "tag-pec", "#fff1d0"] };

// ---------- Utilidades ----------
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const fmt = (n) => n.toLocaleString("pt-BR");

// ---------- Cabeçalho, menu, barra de acessibilidade ----------
const menuBtn = $(".menu-toggle");
menuBtn.addEventListener("click", () => {
  const open = $("#menu").classList.toggle("open");
  menuBtn.setAttribute("aria-expanded", open);
});
$$("#menu a").forEach((a) => a.addEventListener("click", () => { $("#menu").classList.remove("open"); menuBtn.setAttribute("aria-expanded", false); }));

// Cabeçalho: com zoom ou letra maior, logo, menu e conta podem não caber lado a lado.
// No computador a barra fica em uma linha: primeiro aproxima os itens, depois deixa só o
// ícone em "Entrar" e, por fim, reduz um pouco o texto da barra (até 85%). Só usa o menu ☰ se nem assim couber.
const siteHeader = $(".site-header");
const navMenu = $("#menu");
function cabecalhoCabe() {
  const marca = $(".brand").getBoundingClientRect();
  const links = [...navMenu.children].filter((el) => el.getClientRects().length);
  const conta = [...siteHeader.querySelectorAll(".account-login, .account-menu")]
    .find((el) => !el.hidden && el.getClientRects().length);
  const primeiro = links[0] && links[0].getBoundingClientRect();
  const ultimo = links.length && links[links.length - 1].getBoundingClientRect();
  const folga = 12;
  return !((primeiro && primeiro.left < marca.right + folga)
    || (ultimo && conta && ultimo.right > conta.getBoundingClientRect().left - folga)
    || (primeiro && ultimo && ultimo.top > primeiro.bottom));
}
function ajustarCabecalho() {
  siteHeader.classList.remove("linha", "apertado", "so-icone", "compacto");
  siteHeader.style.removeProperty("--cab");
  if (matchMedia("(max-width: 760px)").matches) return; // celular: menu ☰ do CSS
  const estreita = matchMedia("(max-width: 1220px)").matches;
  if (estreita) siteHeader.classList.add("linha");
  if (cabecalhoCabe()) return;
  siteHeader.classList.add("apertado");
  if (cabecalhoCabe()) return;
  siteHeader.classList.add("so-icone");
  for (let escala = 1; escala >= 0.849; escala -= 0.05) {
    siteHeader.style.setProperty("--cab", escala.toFixed(2));
    if (cabecalhoCabe()) return;
  }
  siteHeader.classList.remove("linha", "apertado", "so-icone");
  siteHeader.style.removeProperty("--cab");
  if (!estreita) siteHeader.classList.add("compacto");
}
let ajusteAgendado = 0;
const agendarAjuste = () => { clearTimeout(ajusteAgendado); ajusteAgendado = setTimeout(ajustarCabecalho, 30); };
if ("ResizeObserver" in window) {
  const observador = new ResizeObserver(agendarAjuste);
  observador.observe($(".header-inner"));
  siteHeader.querySelectorAll(".account-login, .account-menu").forEach((el) => observador.observe(el));
}
new MutationObserver(agendarAjuste).observe(siteHeader, { attributes: true, subtree: true, attributeFilter: ["hidden"] });
window.addEventListener("resize", agendarAjuste);
if (document.fonts && document.fonts.ready) document.fonts.ready.then(agendarAjuste);

let fontPx = parseInt(localStorage.getItem("pa-font") || "18", 10);
const applyFont = () => { document.documentElement.style.setProperty("--fs", fontPx + "px"); agendarAjuste(); };
applyFont();
const toggles = { contrast: "high-contrast", motion: "no-motion" };
// Painel flutuante de acessibilidade: abre no botão flutuante, fecha com Esc ou clicando fora.
const a11yToggle = $("#a11y-toggle");
const a11yPanel = $("#a11y-panel");
const openA11y = (open) => { a11yPanel.hidden = !open; a11yToggle.setAttribute("aria-expanded", String(open)); };
a11yToggle.addEventListener("click", () => openA11y(a11yPanel.hidden));
// O ícone de acessibilidade do cabeçalho (celular) também abre o painel: não conta como "clicar fora".
document.addEventListener("click", (e) => { if (!e.target.closest(".a11y-float, [data-m-a11y]")) openA11y(false); });
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !a11yPanel.hidden) { openA11y(false); a11yToggle.focus(); }
});
for (const [k, cls] of Object.entries(toggles)) {
  if (localStorage.getItem("pa-" + k) === "1") { document.body.classList.add(cls); $(`[data-a11y="${k}"]`).setAttribute("aria-pressed", "true"); }
}
$$("[data-a11y]").forEach((b) => b.addEventListener("click", () => {
  const k = b.dataset.a11y;
  if (k === "font-up") fontPx = Math.min(24, fontPx + 2);
  else if (k === "font-down") fontPx = Math.max(16, fontPx - 2);
  else {
    const on = document.body.classList.toggle(toggles[k]);
    b.setAttribute("aria-pressed", on);
    localStorage.setItem("pa-" + k, on ? "1" : "0");
    return;
  }
  localStorage.setItem("pa-font", fontPx);
  applyFont();
}));

// ---------- Palavra rotativa ----------
const words = ["jogar", "caminhar", "treinar no PEC", "jogar bola", "andar de skate", "correr", "jogar vôlei"];
let wi = 0;
const wordEl = $("#rotating-word");
// As frases ocupam a mesma célula. A mais alta define o espaço da animação.
for (const phrase of words) {
  const measure = document.createElement("span");
  measure.className = "rotator-measure";
  measure.setAttribute("aria-hidden", "true");
  measure.textContent = phrase;
  wordEl.parentElement.append(measure);
}
setInterval(() => {
  if (document.body.classList.contains("no-motion") || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  wordEl.classList.add("out");
  setTimeout(() => { wi = (wi + 1) % words.length; wordEl.textContent = words[wi]; wordEl.classList.remove("out"); }, 300);
}, 2400);

// ---------- Modalidades ----------
function modCard(m, hidden) {
  const [label, cls, bg] = TAG[m.t];
  return `<article class="mod-card"${hidden ? ' aria-hidden="true"' : ""}>
    <h3>${esc(m.n)}</h3><p>${esc(m.d)}</p><span class="tag ${cls}">${label}</span></article>`;
}
const half = Math.ceil(MODALIDADES.length / 2);
[[$("#mq1"), MODALIDADES.slice(0, half)], [$("#mq2"), MODALIDADES.slice(half)]].forEach(([el, list]) => {
  el.innerHTML = list.map((m) => modCard(m, false)).join("") + list.map((m) => modCard(m, true)).join("");
});

// ---------- Dados ----------
const LOCAIS = (window.PA_LOCAIS || []).map((r) => ({
  ...r,
  _s: norm([r.n, r.end, r.ra, (r.mods || []).join(" "), TYPES[r.t]?.label].join(" ")),
}));
const counts = LOCAIS.reduce((acc, r) => ((acc[r.t] = (acc[r.t] || 0) + 1), acc), {});
const RAS = [...new Set(LOCAIS.map((r) => r.ra).filter(Boolean))].sort((a, b) => a.localeCompare(b, "pt-BR"));
const pendentes = LOCAIS.filter((r) => r.lat == null).length;

$$("[data-count]").forEach((el) => {
  const k = el.dataset.count;
  const v = k === "quadras" ? (counts.quadra || 0) + (counts.areia || 0) + (counts.tenis || 0) : counts[k] || 0;
  if (v) el.textContent = fmt(v);
});
$("#mapa-sub").textContent = `${fmt(LOCAIS.length)} locais em ${RAS.length} regiões administrativas do DF. Filtre por tipo, região e condições; o mapa e a lista mostram os mesmos resultados.`;
$("#gap-pend").textContent = `${pendentes} parques da lista do Ibram ainda estão sem localização exata e aparecem só na lista.`;

// Cobertura na seção Fontes: tipos agrupados por tema, com o mesmo pino do mapa.
// Cada tipo abre o mapa já filtrado por ele.
const COBERTURA = [
  { titulo: "Esporte organizado", desc: "Centros com aulas, paradesporto e grandes equipamentos", tipos: ["cop", "para", "estadio", "clube"],
    nota: "Os Centros Olímpicos são gratuitos e têm vagas para pessoas com deficiência." },
  { titulo: "Exercício ao ar livre", desc: "PECs, aparelhos, parques e praças para treinar e caminhar", tipos: ["pec", "ginastica", "parque", "praca"] },
  { titulo: "Quadras, campos e pistas", desc: "Espaços para jogar em grupo ou andar de skate", tipos: ["campo", "quadra", "areia", "tenis", "skate"] },
  { titulo: "Para as crianças", desc: "Parques infantis do cadastro oficial", tipos: ["parquinho"],
    nota: "Levantamento oficial de 2015 e 2017: os brinquedos e o estado de cada parquinho podem ter mudado. " +
      "Confirme no local e, se puder, use “Colaborar” no mapa para atualizar." },
];
const totalTipos = ORDER.filter((t) => counts[t]).length;
const totalFontes = document.querySelectorAll("#fontes .source").length;
$("#stats").innerHTML = `
  <div class="cov-resumo">
    <div><strong>${fmt(LOCAIS.length)}</strong><span>locais no mapa</span></div>
    <div><strong>${RAS.length}</strong><span>regiões administrativas</span></div>
    <div><strong>${totalTipos}</strong><span>tipos de espaço</span></div>
    <div><strong>${totalFontes}</strong><span>grupos de fontes</span></div>
  </div>
  <div class="cov-grupos">${COBERTURA.map((g) => {
    const tipos = g.tipos.filter((t) => counts[t]);
    if (!tipos.length) return "";
    const soma = tipos.reduce((n, t) => n + counts[t], 0);
    const maior = Math.max(...tipos.map((t) => counts[t]));
    return `<section class="cov-grupo" aria-label="${esc(g.titulo)}">
      <header><h3>${esc(g.titulo)}</h3><span class="cov-soma">${fmt(soma)}</span></header>
      <p>${esc(g.desc)}</p>
      <ul>${tipos.map((t) => `<li><button type="button" class="cov-tipo" data-cov-tipo="${t}" title="Ver ${esc(TYPES[t].label)} no mapa">
        <span class="cov-pino" style="--pin:${TYPES[t].color}" aria-hidden="true"><span></span></span>
        <span class="cov-nome">${esc(TYPES[t].label)}</span>
        <strong>${fmt(counts[t])}</strong>
        <span class="cov-barra" aria-hidden="true"><i style="width:${Math.max(4, Math.round((counts[t] / maior) * 100))}%;background:${TYPES[t].color}"></i></span>
      </button></li>`).join("")}</ul>
      ${g.nota ? `<p class="cov-nota">${esc(g.nota)}</p>` : ""}
    </section>`;
  }).join("")}</div>
  <p class="cov-dica">Toque em um tipo para ver só esses locais no mapa.</p>`;
$("#stats").addEventListener("click", (e) => {
  const btn = e.target.closest("[data-cov-tipo]");
  if (!btn) return;
  document.querySelectorAll("#f-tipos input").forEach((i) => (i.checked = i.value === btn.dataset.covTipo));
  update();
  window.PontoAtivoTelas.ir("mapa");
});

// ---------- Filtros ----------
$("#f-tipos").innerHTML = ORDER.filter((t) => counts[t]).map((t) =>
  `<label><input type="checkbox" name="tipo" value="${t}" checked /> <i class="sw" style="background:${TYPES[t].color}"></i> ${TYPES[t].label} <small>(${fmt(counts[t])})</small></label>`).join("");
RAS.forEach((ra) => $("#f-ra").insertAdjacentHTML("beforeend", `<option>${esc(ra)}</option>`));
$("#f-all").addEventListener("click", () => { $$('#f-tipos input').forEach((i) => (i.checked = true)); update(); });
$("#f-none").addEventListener("click", () => { $$('#f-tipos input').forEach((i) => (i.checked = false)); update(); });

// ---------- Barra de filtros ----------
// "Tipo de espaço" e "Mais filtros" abrem painéis; um painel aberto fecha o outro,
// e clicar fora ou apertar Esc fecha os dois.
$$(".fb-pop").forEach((d) => d.addEventListener("toggle", () => {
  if (d.open) $$(".fb-pop[open]").forEach((o) => { if (o !== d) o.open = false; });
}));
document.addEventListener("click", (e) => {
  $$(".fb-pop[open]").forEach((d) => { if (!d.contains(e.target)) d.open = false; });
});
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  $$(".fb-pop[open]").forEach((d) => { d.open = false; d.querySelector("summary").focus(); });
});

// Resumo do que está escolhido em cada painel, mostrado no próprio botão.
function syncFilterSummary() {
  const boxes = $$("#f-tipos input");
  const on = boxes.filter((i) => i.checked);
  const name = (i) => i.closest("label").textContent.replace(/\(\s*[\d.]+\s*\)\s*$/, "").trim();
  $("#f-tipos-resumo").textContent = on.length === boxes.length ? "Todos os tipos"
    : on.length === 0 ? "Nenhum tipo" : on.length === 1 ? name(on[0]) : `${on.length} tipos`;
  const f = getFilters();
  const active = $$("#f-origem input").filter((i) => !i.checked).length + (f.evidencia ? 1 : 0) +
    [f.gratis, f.luz, f.bom, f.pcd].filter(Boolean).length;
  $("#f-mais-resumo").textContent = active
    ? `${active} ${active === 1 ? "filtro ativo" : "filtros ativos"}` : "Origem, evidência e condições";
}

function getFilters() {
  return {
    tipos: new Set($$('#f-tipos input:checked').map((i) => i.value)),
    origens: new Set($$('#f-origem input:checked').map((i) => i.value)),
    evidencia: $("#f-evidencia") ? $("#f-evidencia").value : "",
    ra: $("#f-ra").value,
    q: norm($("#f-q").value.trim()),
    gratis: $("#f-gratis").checked,
    luz: $("#f-luz").checked,
    bom: $("#f-bom").checked,
    pcd: $("#f-pcd").checked,
  };
}
function applyFilters(f) {
  const terms = f.q ? f.q.split(/\s+/) : [];
  return LOCAIS.filter((r) => {
    if (!f.tipos.has(r.t)) return false;
    const orig = r.ownership || (r.t === "para" ? "social" : "public");
    if (f.origens && f.origens.size && !f.origens.has(orig)) return false;
    if (f.evidencia) {
      const levs = r.evidence ? Object.values(r.evidence).map((e) => e && e.level).filter(Boolean) : [];
      if (!levs.includes(f.evidencia)) return false;
    }
    if (f.ra && r.ra !== f.ra) return false;
    if (terms.length && !terms.every((t) => r._s.includes(t))) return false;
    if (f.gratis && !r.gratis) return false;
    if (f.luz && r.luz !== true) return false;
    if (f.bom && norm(r.cons) !== "bom") return false;
    if (f.pcd) {
      const hasPcd = (r.acc && r.acc.adaptado) ||
        (r.evidence && r.evidence.accessibility_attributes && r.evidence.accessibility_attributes.adapted_equipment && r.evidence.accessibility_attributes.adapted_equipment.value);
      if (!hasPcd) return false;
    }
    return true;
  });
}

// ---------- Mapa ----------
const DF_BOUNDS = [[-16.08, -48.32], [-15.47, -47.28]];
const START_VIEW = { center: [-15.80, -47.92], zoom: 11 };
const SAFETY_PANE = "indicadores-seguranca";
let map, cluster, userLayer, meetLayer, userPos = null;
let askSetPos = false;

function definirReferenciaDaConsulta(pos) {
  if (pos) {
    userPos = pos;
    askSetPos = true;
  } else if (askSetPos) {
    userPos = null;
    askSetPos = false;
  }
}
let refLayer = null;

function mostrarReferenciaDaConsulta(ref, locais) {
  if (!map) return;
  if (refLayer) { refLayer.remove(); refLayer = null; }
  if (ref) refLayer = L.marker(ref.pos, {title: "Referência", icon: L.divIcon({
    className: "", iconSize: [26, 26], iconAnchor: [13, 13], html: '<span class="mk-ref">★</span>',
  })}).bindPopup(`Referência: ${esc(ref.label)}`).addTo(map);
  const pontos = locais.map(r => [r.lat, r.lon]);
  if (ref) pontos.push(ref.pos);
  map.fitBounds(pontos, {padding: [40, 40], maxZoom: 16});
}
const markerById = new Map();
const placeByMarkerId = new Map();
// Encontros futuros por local, recebidos de encontros.js pelo evento "pa:encontros".
const meetupsByPlace = new Map();
const meetupDate = new Intl.DateTimeFormat("pt-BR", {
  timeZone: "America/Sao_Paulo", weekday: "short", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit",
});

function loadBasemap() {
  const status = $("#map-basemap-status");
  const showError = () => {
    status.textContent = "O fundo do mapa está indisponível. Você ainda pode consultar os locais pelos pinos ou pela lista.";
    status.hidden = false;
  };
  if (!L.maplibreGL || !window.maplibregl) {
    showError();
    return;
  }
  const basemap = L.maplibreGL({ style: "https://tiles.openfreemap.org/styles/liberty" });
  const removeBasemap = basemap.onRemove;
  // O adaptador 0.1.3 tenta remover o renderizador mesmo quando o WebGL falha na inicialização.
  basemap.onRemove = function (leafletMap) {
    if (this.getMaplibreMap()) removeBasemap.call(this, leafletMap);
    else this.getContainer()?.remove();
  };
  try {
    basemap.addTo(map);
    const renderer = basemap.getMaplibreMap();
    renderer.once("error", showError);
    renderer.once("load", () => {
      renderer.off("error", showError);
      status.hidden = true;
    });
  } catch {
    basemap.remove();
    showError();
  }
}

function initMap() {
  if (!window.L) { $("#map").innerHTML = '<p style="padding:1rem">Não foi possível carregar o mapa. Use a lista abaixo.</p>'; return; }
  map = L.map("map", { scrollWheelZoom: false, maxBounds: DF_BOUNDS, maxBoundsViscosity: 0.8, minZoom: 9, maxZoom: 19 }).setView(START_VIEW.center, START_VIEW.zoom);
  map.createPane(SAFETY_PANE).style.zIndex = "450";
  map.on("focus", () => map.scrollWheelZoom.enable());
  map.on("blur", () => map.scrollWheelZoom.disable());
  // O mapa ocupa quase a janela: depois de um clique nele, a rodinha daria zoom
  // até a pessoa clicar fora, e a página parecia travada. Ao sair com o mouse,
  // a rolagem volta para a página; um novo clique no mapa religa o zoom.
  map.on("mouseout", () => map.scrollWheelZoom.disable());
  map.on("mousedown", () => map.scrollWheelZoom.enable());
  // No celular o mapa ocupa quase a tela: com um dedo, a página rola; com dois,
  // o mapa se move e aproxima (o Leaflet desloca o mapa durante a pinça).
  if (L.Browser.mobile) {
    map.dragging.disable();
    const container = map.getContainer();
    let avisoTimer = null;
    container.addEventListener("touchmove", (e) => {
      // Com um balão aberto o mapa está pausado: rolar o texto do balão não é "mover o mapa".
      if (e.touches.length !== 1 || container.classList.contains("map-pausado")) return;
      container.classList.add("map-aviso-dois-dedos");
      clearTimeout(avisoTimer);
      avisoTimer = setTimeout(() => container.classList.remove("map-aviso-dois-dedos"), 1500);
    }, { passive: true });
  }
  cluster = L.markerClusterGroup
    ? L.markerClusterGroup({ chunkedLoading: true, showCoverageOnHover: false, maxClusterRadius: 45, disableClusteringAtZoom: 16 })
    : L.layerGroup();
  map.addLayer(cluster);
  // Locais com encontros ficam fora dos agrupamentos, sempre visíveis.
  meetLayer = L.layerGroup().addTo(map);
  userLayer = L.layerGroup().addTo(map);
  const ClearControl = L.Control.extend({
    options: { position: "topright" },
    onAdd() {
      const button = L.DomUtil.create("button", "map-clear");
      button.type = "button";
      button.hidden = true;
      button.dataset.clearSearch = "";
      button.textContent = "✕ Limpar busca";
      L.DomEvent.disableClickPropagation(button);
      return button;
    },
  });
  map.addControl(new ClearControl());
  watchPopupFit();
  iniciarMapaCelular();
  if (map.attributionControl) {
    // Créditos sem o prefixo "Leaflet". No celular ficam escondidos atrás de um botão ⓘ
    // (a licença do OpenStreetMap exige o crédito). O botão fica fora da caixa de
    // créditos, que o Leaflet reescreve a cada camada nova.
    map.attributionControl.setPrefix(false);
    const InfoCreditos = L.Control.extend({
      options: { position: "bottomright" },
      onAdd() {
        const info = L.DomUtil.create("button", "map-creditos-info");
        info.type = "button";
        info.textContent = "i";
        info.setAttribute("aria-label", "Créditos do mapa");
        info.setAttribute("aria-expanded", "false");
        L.DomEvent.disableClickPropagation(info);
        info.addEventListener("click", () => {
          const caixa = map.attributionControl.getContainer();
          const aberto = caixa.classList.toggle("map-creditos-aberto");
          info.setAttribute("aria-expanded", String(aberto));
        });
        return info;
      },
    });
    map.addControl(new InfoCreditos());
  }
  loadSafetyLayer();
  loadBasemap();
}

function loadSafetyLayer() {
  try {
    const data = window.PA_SEGURANCA_RAS;
    if (!data) throw new Error("Camada indisponível");
    const color = p => p.taxa_100mil == null ? "#888888" : p.alerta ? "#b45309" : "#2563eb";
    const layer = L.geoJSON(data, {
      pane: SAFETY_PANE,
      style: feature => ({color: color(feature.properties), weight: 1, fillOpacity: 0.23}),
      onEachFeature(feature, polygon) {
        const p = feature.properties;
        polygon.bindPopup(`<strong>${esc(p.nome)}</strong><p>${p.taxa_100mil == null ? "Sem dado comparável nesta RA." : `${esc(p.taxa_100mil)} ocorrências por 100 mil moradores (${esc(p.ano)}). ${p.alerta ? "Acima do limiar de alerta." : "Abaixo do limiar de alerta; não significa ausência de risco."}`}</p><p>Indicador anual por RA: C.V.L.I., roubo a transeunte e estupro. Não mede risco individual nem tem recorte por mulheres.</p><p>SSP-DF / IPEDF; limites IDE-DF. Consulta: ${esc(data.consultado_em)}.</p><p>${esc(data.observacao)}</p>`);
      },
    });
    // Caixa minimalista no canto inferior esquerdo (recolhida por padrão para não cobrir o mapa nem balões).
    const controls = L.control.layers(null, {"Indicador anual por RA · SSP-DF 2025": layer}, {position: "bottomleft", collapsed: true}).addTo(map);
    map.on("overlayadd overlayremove", fecharListaDeCamadasDepois);
    const controlsContainer = controls.getContainer();
    if (controlsContainer) {
      controlsContainer.classList.add("safety-layers-minimal");
      const toggle = controlsContainer.querySelector(".leaflet-control-layers-toggle");
      if (toggle) toggle.setAttribute("title", "Camadas de segurança (SSP-DF)");
    }
    const indicadores = [
      {arquivo: "violencia-domestica-ras", titulo: "Violência doméstica e familiar", cor: "#7c3aed", tom: "Roxo",
        limites: [300, 1000], contexto: "Registros no recorte da Lei Maria da Penha."},
      {arquivo: "importunacao-sexual-ras", titulo: "Importunação sexual", cor: "#be185d", tom: "Rosa",
        limites: [20, 60], contexto: "A distribuição por RA inclui todas as vítimas e ambientes."},
    ];
    for (const indicador of indicadores) addReportedIncidentsLayer(data, controls, indicador);
    const legend = L.control({position: "bottomleft"});
    legend.onAdd = () => {
      const el = L.DomUtil.create("div", "safety-legend");
      el.textContent = "SSP-DF 2025 · Laranja: ≥1,5× média DF · Azul: abaixo do limiar · Cinza: sem dado. Dado anual, sem recorte por gênero.";
      L.DomEvent.disableClickPropagation(el);
      legendaPassageira(el);
      return el;
    };
    map.on("overlayadd", event => { if (event.layer === layer) legend.addTo(map); });
    map.on("overlayremove", event => { if (event.layer === layer) legend.remove(); });
  } catch (_) {
    // O mapa de locais continua disponível se a camada opcional não carregar.
    const notice = L.control({position: "bottomleft"});
    notice.onAdd = () => { const el = L.DomUtil.create("div", "safety-legend"); el.textContent = "Indicador por RA indisponível."; return el; };
    notice.addTo(map);
  }
}

// No celular as legendas cobriam o mapa: aparecem ao ligar a camada, ficam alguns
// segundos para explicar as cores e somem (tocar nelas fecha na hora). Ligar a
// camada de novo mostra outra vez.
const NO_CELULAR = matchMedia("(max-width: 760px)");
function legendaPassageira(el) {
  if (!NO_CELULAR.matches) return;
  const sumir = () => {
    el.classList.add("safety-legend-saindo");
    setTimeout(() => { el.hidden = true; }, 400);
  };
  const espera = setTimeout(sumir, 6000);
  el.addEventListener("click", () => { clearTimeout(espera); sumir(); });
}

// A lista de camadas também fecha sozinha no celular, 3 s depois da última escolha.
let fecharCamadas = null;
function fecharListaDeCamadasDepois() {
  if (!NO_CELULAR.matches) return;
  clearTimeout(fecharCamadas);
  fecharCamadas = setTimeout(() => {
    document.querySelector(".safety-layers-minimal")?.classList.remove("leaflet-control-layers-expanded");
  }, 3000);
}

function addReportedIncidentsLayer(boundaries, controls, indicador) {
  const data = window.PA_INDICADORES_SSP?.[indicador.arquivo];
  if (!data) return;
  const key = value => norm(value).replace(/[^a-z0-9]/g, "");
  const counts = new Map(Object.entries(data.regioes).map(([name, count]) => [key(name), count]));
  const aliases = {scia: "sciaestrutural", solnascenteepordosol: "solnascentepordosol"};
  const countFor = feature => {
    const name = key(feature.properties.nome);
    return counts.get(aliases[name] || name);
  };
  const [baixo, alto] = indicador.limites;
  const layer = L.geoJSON(boundaries, {
    pane: SAFETY_PANE,
    style: feature => {
      const count = countFor(feature);
      return {color: count == null ? "#777" : indicador.cor, weight: 1,
        fillOpacity: count == null ? 0.17 : count < baixo ? 0.20 : count < alto ? 0.36 : 0.54};
    },
    onEachFeature(feature, polygon) {
      const count = countFor(feature);
      const profile = data.vitimas_df
        ? `<p>No DF como um todo, ${fmt(data.vitimas_df.sexo_feminino)} das ${fmt(data.vitimas_df.total)} vítimas eram do sexo feminino. O relatório não cruza sexo, via pública e RA.</p>` : "";
      polygon.bindPopup(`<strong>${esc(feature.properties.nome)} · ${esc(indicador.titulo)}</strong><p>${count == null ? "Sem dado separado nesta região." : `${fmt(count)} ocorrências registradas em ${esc(data.ano)}.`}</p><p>${esc(indicador.contexto)} As contagens anuais não estimam o risco em ruas, parques ou encontros.</p>${profile}<a href="${esc(data.fonte)}" target="_blank" rel="noopener">Relatório da SSP-DF, tabela 1</a>`);
    },
  });
  controls.addOverlay(layer, `${indicador.titulo} · SSP-DF ${data.ano}`);
  const legend = L.control({position: "bottomleft"});
  legend.onAdd = () => {
    const el = L.DomUtil.create("div", "safety-legend");
    el.textContent = `${indicador.titulo} · SSP-DF ${data.ano} · ${indicador.tom} claro: menos de ${fmt(baixo)} registros · Médio: ${fmt(baixo)}–${fmt(alto - 1)} · Escuro: ${fmt(alto)} ou mais · Cinza: sem dado separado. As contagens não medem risco em espaços esportivos.`;
    L.DomEvent.disableClickPropagation(el);
    legendaPassageira(el);
    return el;
  };
  map.on("overlayadd", event => { if (event.layer === layer) legend.addTo(map); });
  map.on("overlayremove", event => { if (event.layer === layer) legend.remove(); });
}

function meetupCount(r) {
  return (meetupsByPlace.get(r.id) || []).length;
}

function icon(r) {
  const t = TYPES[r.t];
  const n = meetupCount(r);
  // Gota girada 45°: a ponta fica a meio lado + meia diagonal do topo (≈ 1,21 × tamanho).
  const pin = (size, extra = "") => L.divIcon({
    className: "", iconSize: [size, size], iconAnchor: [size / 2, Math.round(size * 1.21)],
    popupAnchor: [0, -Math.round(size * 1.1)],
    html: `<span class="mk-pin ${extra}" style="--pin:${t.color}"><span aria-hidden="true">${t.ico}</span></span>` +
      (n ? `<span class="mk-badge">${n}</span>` : ""),
  });
  if (n) return pin(38, "mk-pin-meet");
  return t.featured ? pin(34) : pin(26, "mk-pin-sm");
}

function accTags(r) {
  return Object.entries(ACC_LABELS).map(([k, label]) => {
    const st = (r.acc && r.acc[k]) || "unk";
    const sym = st === "ok" ? "✓" : st === "info" ? "!" : "?";
    return `<span class="${st}" title="${label}: ${STATUS_LABEL[st]}">${label} ${sym}<span class="sr-only"> (${STATUS_LABEL[st]})</span></span>`;
  }).join("");
}
const routeUrl = (r, from) => `https://www.google.com/maps/dir/?api=1${from ? `&origin=${from[0]},${from[1]}` : ""}&destination=${r.lat},${r.lon}`;
const wazeUrl = (r) => `https://waze.com/ul?ll=${r.lat},${r.lon}&navigate=yes`;
const routeLinks = (r, from) => `<a class="go go-gmaps" href="${routeUrl(r, from)}" target="_blank" rel="noopener" aria-label="Abrir rota no Google Maps para ${esc(r.n)}">Google Maps</a><a class="go go-waze" href="${wazeUrl(r)}" target="_blank" rel="noopener" aria-label="Abrir rota no Waze para ${esc(r.n)}">Waze</a>`;

// A acessibilidade fica recolhida em "Ver acessibilidade", com o resumo do que é conhecido.
function accMore(inner, known, total) {
  const resumo = known ? `${known} de ${total} informados` : "nada verificado ainda";
  return `<details class="acc-more"><summary>Ver acessibilidade <small>(${resumo})</small></summary>${inner}</details>`;
}

function renderAccessibilityMatrix(r) {
  const attrs = (r.evidence && r.evidence.accessibility_attributes) || {};
  const hasAttrs = Object.keys(attrs).length > 0;
  if (!hasAttrs) {
    const keys = Object.keys(ACC_LABELS);
    const known = keys.filter((k) => r.acc && r.acc[k] && r.acc[k] !== "unk").length;
    return accMore(`<div class="acc-tags">${accTags(r)}</div>`, known, keys.length);
  }
  const cells = Object.entries(ACC_KEYS_EXT).map(([k, label]) => {
    const item = attrs[k] || { level: "desconhecido", value: null };
    const val = item.value;
    const isOk = val === "ok" || val === true;
    const isInfo = val === "info";
    const stCls = isOk ? "status-ok" : isInfo ? "status-info" : "status-unk";
    const stSym = isOk ? "✓" : isInfo ? "!" : "?";
    const lev = item.level || "desconhecido";
    const badgeCls = EVIDENCE_LEVELS[lev]?.badge || "ev-desconhecido";
    return `<div class="acc-cell ${stCls}">
      <span class="acc-name">${label}</span>
      <span class="acc-status">
        <strong>${stSym}</strong>
        <span class="badge-ev ${badgeCls}">${lev}</span>
      </span>
    </div>`;
  }).join("");
  const keys = Object.keys(ACC_KEYS_EXT);
  const known = keys.filter((k) => attrs[k] && (attrs[k].value === "ok" || attrs[k].value === true || attrs[k].value === "info")).length;
  return accMore(`<div class="acc-matrix" role="group" aria-label="Atributos de acessibilidade">${cells}</div>`, known, keys.length);
}

let paradasProximas = null;
fetch("data/paradas-proximas.json").then(r => r.ok ? r.json() : null).then(data => {
  paradasProximas = data;
  for (const slot of $$("[data-parada-local]")) slot.innerHTML = paradaHtml({id: slot.dataset.paradaLocal});
}).catch(() => {});
function paradaHtml(r) {
  const stop = paradasProximas?.locais?.[r.id];
  if (!stop) return '<p class="meta">Parada próxima não confirmada. <a href="https://dfnoponto.semob.df.gov.br/" target="_blank" rel="noopener">Consultar ônibus no DF no Ponto</a>.</p>';
  return `<p class="meta">Transporte: ${esc(stop.nome)}${stop.codigo ? ` · Parada ${esc(stop.codigo)}` : ""} · ${esc(stop.distancia_m)} m em linha reta. <a href="${esc(paradasProximas.fonte)}" target="_blank" rel="noopener">${esc(paradasProximas.fonte_nome || "Fonte dos dados")}</a> · Dados: ${esc(paradasProximas.data_fonte)}.</p>`;
}

function details(r) {
  const t = TYPES[r.t] || { label: r.t, color: "#172649", short: r.t };
  const orig = r.ownership || (r.t === "para" ? "social" : "public");
  const origInfo = OWNERSHIP_LABELS[orig] || { label: orig, cls: "ownership-public" };
  const meta = [r.ra, r.dist != null ? `${r.dist.toFixed(1)} km` : null, r.custo].filter(Boolean).map(esc).join(" · ");
  const cond = [
    r.cons ? `Conservação: ${esc(r.cons)}` : null,
    r.luz === true ? "Com iluminação pública" : r.luz === false ? "Sem iluminação pública" : null,
  ].filter(Boolean).join(" · ");
  const revDate = r.reviewed_at ? ` · Revisado em: ${esc(r.reviewed_at)}` : "";
  const isRep = r.geo && r.geo.includes("representativo");
  return `
    <div class="pop-summary"><p class="meta">${meta}</p><span class="ownership-badge ${origInfo.cls}">${origInfo.label}</span></div>
    <div class="pop-info">
    ${r.end ? `<p class="meta"><strong>Endereço</strong> ${esc(r.end)}${isRep ? " <em>(ponto representativo da área)</em>" : r.aprox ? " <em>(posição aproximada)</em>" : ""}</p>` : ""}
    ${r.mods ? `<p class="meta"><strong>Modalidades</strong> ${esc(r.mods.join(", "))}${r.mods_inferidas ? ' <em title="Deduzidas pelo tipo de equipamento">(pelo tipo de equipamento)</em>' : ""}</p>` : ""}
    ${cond ? `<p class="meta">${cond}</p>` : ""}
    ${r.tel ? `<p class="meta">Telefone: ${esc(r.tel)}</p>` : ""}
    </div>
    ${r.obs ? `<p class="meta obs">${esc(r.obs)}</p>` : ""}
    <div class="pop-transit" data-parada-local="${esc(r.id)}">${paradaHtml(r)}</div>
    ${renderAccessibilityMatrix(r)}
    <p class="src"><strong>Fonte</strong> <a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.fonte)}</a>${r.data ? ` · Dados de ${esc(r.data)}` : ""}${r.lat == null ? " · <strong>Localização exata pendente</strong>" : ""}${revDate}</p>`;
}

function meetupsHtml(r) {
  const events = meetupsByPlace.get(r.id) || [];
  if (!events.length) return "";
  const shown = events.slice(0, 3);
  const items = shown.map((e) => {
    const vagas = e.estado === "lotado" ? "Lotado" : `${e.vagas} ${e.vagas === 1 ? "vaga" : "vagas"}`;
    const action = e.meu ? '<span class="pop-meet-mine">Você organiza</span>'
      : e.participando ? '<span class="pop-meet-mine">Você vai</span>'
      : e.estado === "aberto" ? `<button type="button" data-event-action="participacao" data-event-id="${esc(e.id)}">Participar</button>`
      : "";
    const publico = AUDIENCE_LABEL[e.publico] ? ` · <span class="pop-audience">${AUDIENCE_LABEL[e.publico]}</span>` : "";
    return `<li><span><b>${esc(e.esporte)}</b> · ${esc(meetupDate.format(new Date(e.inicio)))}<br>
      <small>${esc(vagas)} · ${e.participantes}/${e.capacidade} pessoas${publico}</small></span>${action}</li>`;
  }).join("");
  const more = events.length > shown.length ? `<p class="meta">+ ${events.length - shown.length} no mesmo local</p>` : "";
  const notice = meetupNotice && meetupNotice.until > Date.now() && events.some((e) => e.id === meetupNotice.eventId)
    ? meetupNotice.text : "";
  return `<div class="pop-meet"><p class="pop-meet-title">${events.length === 1 ? "1 encontro marcado" : `${events.length} encontros marcados`}</p>
    <ul>${items}</ul>${more}<p class="pop-meet-status" role="status" aria-live="polite">${esc(notice)}</p>
    <a href="#encontros">Ver todos os encontros</a></div>`;
}

// Encontros esportivos são para maiores de 18 anos; parquinhos ficam fora da agenda.
const podeMarcarEncontro = (r) => r.t !== "parquinho" && r.ownership === "public";

function popupHtml(r) {
  return `<div class="pop"><div class="pop-head"><div><b>${esc(r.n)}</b><br><small style="color:${TYPES[r.t].color};font-weight:700">${TYPES[r.t].label}</small></div>
      ${podeMarcarEncontro(r) ? `<button type="button" class="pop-meet-add" data-meeting-place="${esc(r.id)}" title="Marcar um encontro esportivo neste local">Marcar encontro</button>` : ""}</div>
    ${meetupsHtml(r)}
    ${details(r)}
    ${r.lat != null && rotasDisponiveis ? `<div class="pop-rotas" role="group" aria-label="Traçar rota até ${esc(r.n)}">
      <button type="button" data-rota="${esc(r.id)}" data-perfil="cadeira_de_rodas">Rota para cadeira de rodas</button>
      <button type="button" data-rota="${esc(r.id)}" data-perfil="a_pe">Rota a pé</button>
    </div>` : ""}
    <div class="place-actions">
      ${r.lat != null ? routeLinks(r) : ""}
      <button type="button" class="btn-contribute" data-contribute-id="${esc(r.id)}" data-contribute-name="${esc(r.n)}">Colaborar</button>
    </div></div>`;
}

// ---------- Rotas a pé e para cadeira de rodas (openrouteservice, pelo servidor) ----------
// A origem é a localização da pessoa: só é usada depois que ela permite, e vai
// para o servidor no corpo da requisição, nunca na URL.
let rotasDisponiveis = false;
let routeLayer = null;
fetch("/api/servicos", { headers: { Accept: "application/json" } })
  .then((r) => (r.ok ? r.json() : {}))
  .then((d) => {
    rotasDisponiveis = Boolean(d.rotas);
    // Sem modelo de visão no servidor (ex.: na nuvem), a leitura de cartazes some
    // em vez de falhar depois do envio da imagem.
    if (d.leitura_cartaz === false) {
      window.PA_SEM_CARTAZ = true;
      for (const id of ["duv-attach", "duv-img-hint"]) {
        const el = document.getElementById(id);
        if (el) el.hidden = true;
      }
    }
  })
  .catch(() => {});

function askLocation() {
  if (userPos && !askSetPos) return Promise.resolve(userPos);
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) { reject(new Error("Seu navegador não informa a localização.")); return; }
    navigator.geolocation.getCurrentPosition(
      (pos) => resolve([pos.coords.latitude, pos.coords.longitude]),
      () => reject(new Error("Sem permissão de localização, não dá para traçar a rota.")),
      { timeout: 10000 });
  });
}

function fmtDist(m) { return m >= 1000 ? `${(m / 1000).toFixed(1).replace(".", ",")} km` : `${m} m`; }
function fmtTempo(s) { const min = Math.max(1, Math.round(s / 60)); return min >= 60 ? `${Math.floor(min / 60)} h ${min % 60} min` : `${min} min`; }

function showRouteInfo(html) {
  let box = $("#route-info");
  if (!box) {
    box = document.createElement("div");
    box.id = "route-info";
    box.className = "route-info";
    box.setAttribute("role", "status");
    box.setAttribute("aria-live", "polite");
    $("#map").parentElement.append(box);
  }
  box.innerHTML = html;
  box.hidden = false;
}

function clearRoute() {
  if (routeLayer) { routeLayer.remove(); routeLayer = null; }
  const box = $("#route-info");
  if (box) box.hidden = true;
}

async function traceRoute(placeId, perfil) {
  const r = LOCAIS.find((x) => x.id === placeId);
  if (!r || r.lat == null || !map) return;
  const nome = perfil === "cadeira_de_rodas" ? "para cadeira de rodas" : "a pé";
  showRouteInfo(`<p>Pedindo sua localização para traçar a rota ${nome}…</p>`);
  try {
    const origem = await askLocation();
    showRouteInfo(`<p>Traçando a rota ${nome} até ${esc(r.n)}…</p>`);
    const response = await fetch("/api/rota", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ de: origem, para: [r.lat, r.lon], perfil }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.erro || "Não foi possível traçar a rota agora.");
    clearRoute();
    routeLayer = L.layerGroup([
      L.polyline(data.linha, { color: perfil === "cadeira_de_rodas" ? "#1f5fb0" : "#0f6e2b", weight: 6, opacity: .85 }),
      L.circleMarker(origem, { radius: 8, color: "#fff", fillColor: "#2f78c8", fillOpacity: 1, weight: 3 }).bindTooltip("Você"),
    ]).addTo(map);
    map.closePopup();
    map.fitBounds(L.latLngBounds(data.linha), { padding: [40, 40] });
    const passos = data.passos.map((p) => `<li>${esc(p.instrucao)} <small>(${fmtDist(p.distancia_m)})</small></li>`).join("");
    showRouteInfo(`<div class="route-head"><strong>Rota ${nome} até ${esc(r.n)}</strong>
        <button type="button" data-route-clear aria-label="Apagar a rota">✕</button></div>
      <p>${fmtDist(data.distancia_m)} · cerca de ${fmtTempo(data.duracao_s)}</p>
      ${passos ? `<details><summary>Ver o passo a passo</summary><ol>${passos}</ol></details>` : ""}
      <p class="route-src">Rota calculada pelo openrouteservice com dados do OpenStreetMap. ${perfil === "cadeira_de_rodas" ? "Confira o trajeto: calçadas e rampas podem não estar mapeadas." : ""}</p>`);
  } catch (error) {
    showRouteInfo(`<div class="route-head"><strong>Rota ${nome}</strong><button type="button" data-route-clear aria-label="Fechar">✕</button></div><p>${esc(error.message)}</p>`);
  }
}

document.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-rota]");
  if (btn) { traceRoute(btn.dataset.rota, btn.dataset.perfil); return; }
  if (e.target.closest("[data-route-clear]")) clearRoute();
});

// O balão nunca passa da altura do mapa: o que não couber rola por dentro dele.
// Desconta o pino, a seta do balão e uma folga para o mapa não precisar se mover tanto.
function popupOptions() {
  const size = map ? map.getSize() : { x: 360, y: 430 };
  // Em celulares estreitos, 300 px de balão não cabiam ao lado dos botões de zoom e o
  // nome do local saía cortado: a largura acompanha o mapa. Os 40 px são as bordas e
  // a margem interna do balão.
  const maxWidth = Math.max(180, Math.min(300, size.x - POPUP_PAD_LEFT - POPUP_PAD - 40));
  // autoPan desligado: o deslocamento é feito por fitPopupInMap, respeitando os limites do DF.
  return { maxWidth, minWidth: Math.min(200, maxWidth), maxHeight: Math.max(200, size.y - 110), autoPan: false };
}

// O mapa fica preso aos limites do DF, então nem sempre consegue se mover para
// mostrar o balão inteiro. Depois que ele termina de se mover, o balão encolhe
// para o espaço que sobrou acima do pino e o resto rola por dentro.
const POPUP_PAD = 12;
const POPUP_PAD_LEFT = 52; // deixa livres os botões + e − do zoom

function popupOverflow(el) {
  const m = map.getContainer().getBoundingClientRect();
  const p = el.getBoundingClientRect();
  return {
    x: p.left < m.left + POPUP_PAD_LEFT ? p.left - m.left - POPUP_PAD_LEFT : p.right > m.right - POPUP_PAD ? p.right - m.right + POPUP_PAD : 0,
    y: p.top < m.top + POPUP_PAD ? p.top - m.top - POPUP_PAD : 0,
  };
}

// Ao abrir um balão, o mapa desliza até deixá-lo no centro (ou com o topo à
// vista, se o balão for mais alto que o mapa), sem sair dos limites do DF.
function shrinkPopupIfNeeded(popup) {
  const el = popup.getElement();
  if (!el || !map) return;
  // Se ainda faltar espaço acima, o balão encolhe e o resto rola por dentro.
  const rest = popupOverflow(el).y;
  if (rest < 0) {
    popup.options.maxHeight = Math.max(160, popup.options.maxHeight + rest);
    popup.update();
  }
}

function fitPopupInMap(popup) {
  const el = popup.getElement();
  if (!el || !map) return;
  const m = map.getContainer().getBoundingClientRect();
  const p = el.getBoundingClientRect();
  const dx = p.left + p.width / 2 - (m.left + m.width / 2);
  const tall = p.height > m.height - 2 * POPUP_PAD;
  const dy = tall ? p.top - m.top - POPUP_PAD : p.top + p.height / 2 - (m.top + m.height / 2);
  const zoom = map.getZoom();
  const target = map.containerPointToLatLng(map.getSize().divideBy(2).add([dx, dy]));
  const center = map.options.maxBounds && map._limitCenter
    ? map._limitCenter(target, zoom, map.options.maxBounds) : target;
  const shift = map.latLngToContainerPoint(center).distanceTo(map.getSize().divideBy(2));
  const calm = document.body.classList.contains("no-motion") || matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (shift > 4) {
    map.once("moveend", () => shrinkPopupIfNeeded(popup));
    map.panTo(center, { animate: !calm, duration: 0.35 });
  } else {
    shrinkPopupIfNeeded(popup);
  }
  // Se o mapa não estiver inteiro na tela, a página rola até ele.
  if (m.top < 0 || m.bottom > innerHeight) {
    map.getContainer().scrollIntoView({ block: "center", behavior: calm ? "auto" : "smooth" });
  }
}

// No celular, com o balão aberto, os gestos do mapa (pinça, toque duplo) ficam
// pausados: antes, tocar no balão ou rolar o texto dele também mexia no mapa e o
// balão saía do lugar. Fechar o balão (×, ou tocar no mapa) devolve os gestos.
const GESTOS_MAPA = ["touchZoom", "doubleClickZoom", "boxZoom"];
function pausarMapa(pausar) {
  if (!map || !L.Browser.mobile) return;
  GESTOS_MAPA.forEach((g) => map[g] && (pausar ? map[g].disable() : map[g].enable()));
  map.getContainer().classList.toggle("map-pausado", pausar);
}

function watchPopupFit() {
  map.on("popupopen", (e) => {
    const opts = popupOptions();
    e.popup.options.maxHeight = opts.maxHeight;
    e.popup.options.maxWidth = opts.maxWidth;
    e.popup.options.minWidth = opts.minWidth;
    e.popup.update();
    const el = e.popup.getElement();
    if (el) { L.DomEvent.disableClickPropagation(el); L.DomEvent.disableScrollPropagation(el); }
    pausarMapa(true);
    // setTimeout em vez de requestAnimationFrame: este último fica pausado em abas em segundo plano.
    setTimeout(() => fitPopupInMap(e.popup), 0);
  });
  map.on("popupclose", () => pausarMapa(false));
}

function makeMarker(r) {
  const n = meetupCount(r);
  const title = n ? `${r.n} · ${n === 1 ? "1 encontro marcado" : `${n} encontros marcados`}` : r.n;
  const m = L.marker([r.lat, r.lon], { icon: icon(r), title, alt: title, keyboard: false,
    zIndexOffset: n ? 2000 : TYPES[r.t].featured ? 1000 : 0 });
  m.bindPopup(() => popupHtml(r), popupOptions());
  m._paPlace = r; // o cartão do local no celular usa os dados do pino
  markerById.set(r.id, m);
  placeByMarkerId.set(r.id, r);
  return m;
}

function drawMarkers(list) {
  if (!map) return;
  cluster.clearLayers();
  meetLayer.clearLayers();
  markerById.clear();
  placeByMarkerId.clear();
  const ms = [];
  for (const r of list) {
    if (r.lat == null) continue;
    const m = makeMarker(r);
    if (meetupCount(r)) meetLayer.addLayer(m); else ms.push(m);
  }
  cluster.addLayers ? cluster.addLayers(ms) : ms.forEach((m) => cluster.addLayer(m));
}

// Atualiza só os pinos cujos encontros mudaram, sem redesenhar o mapa inteiro.
function signature(events) {
  return JSON.stringify((events || []).map((e) => [e.id, e.estado, e.vagas, e.participando, e.meu]));
}

document.addEventListener("pa:encontros", (event) => {
  const next = new Map();
  for (const e of event.detail.encontros || []) {
    if (!["aberto", "lotado"].includes(e.estado) || !e.local || !e.local.id) continue;
    if (!next.has(e.local.id)) next.set(e.local.id, []);
    next.get(e.local.id).push(e);
  }
  for (const events of next.values()) events.sort((a, b) => a.inicio.localeCompare(b.inicio));
  const changed = new Set([...meetupsByPlace.keys(), ...next.keys()]
    .filter((id) => signature(meetupsByPlace.get(id)) !== signature(next.get(id))));
  meetupsByPlace.clear();
  for (const [id, events] of next) meetupsByPlace.set(id, events);
  if (!map) return;
  for (const id of changed) {
    const old = markerById.get(id);
    const r = placeByMarkerId.get(id);
    if (!old || !r) continue;
    const wasOpen = old.isPopupOpen();
    cluster.removeLayer(old);
    meetLayer.removeLayer(old);
    const m = makeMarker(r);
    if (meetupCount(r)) meetLayer.addLayer(m); else cluster.addLayer(m);
    if (wasOpen) m.openPopup();
  }
});


// ---------- Painel "Encontros de hoje e amanhã" ----------
const MEET_LEVELS = { iniciante: "Iniciante", intermediario: "Intermediário", avancado: "Avançado", todos: "Todos os níveis" };
const meetDayKey = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Sao_Paulo" }); // aaaa-mm-dd em Brasília
const meetDayName = new Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", day: "2-digit", month: "short" });
const meetHour = new Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", hour: "2-digit", minute: "2-digit" });
let allMeetups = [];

// Selo dos encontros exclusivos (os mistos não têm selo).
const AUDIENCE_LABEL = { mulheres: "Só para mulheres", homens: "Só para homens" };

function meetCard(e, today, tomorrow) {
  const start = new Date(e.inicio);
  const key = meetDayKey.format(start);
  const day = key === today ? "Hoje" : key === tomorrow ? "Amanhã" : meetDayName.format(start).replace(".", "");
  const few = e.estado === "aberto" && e.vagas <= Math.max(1, Math.floor(e.capacidade / 4));
  const [chip, tone] = e.estado === "lotado" ? ["Lotado", "full"] : few ? ["Poucas vagas", "few"] : ["Vagas abertas", "open"];
  const pct = Math.min(100, Math.round((100 * e.participantes) / e.capacidade));
  const action = e.meu ? '<span class="mm-mine">Você organiza</span>'
    : e.participando ? '<span class="mm-mine">Você vai</span>'
    : e.estado === "aberto" ? `<button type="button" class="btn btn-primary mm-join" data-event-action="participacao" data-event-id="${esc(e.id)}">Participar</button>`
    : "";
  const place = LOCAIS.find((r) => r.id === e.local.id);
  const focus = place && place.lat != null
    ? `<button type="button" class="mm-see" data-meet-focus="${esc(e.local.id)}">Ver no mapa</button>` : "";
  const organizer = e.organizador || "?";
  return `<li class="mm-card">
    <div class="mm-chips"><span class="mm-sport">${esc(e.esporte)}</span><span class="mm-state mm-${tone}">${chip}</span>${AUDIENCE_LABEL[e.publico] ? `<span class="mm-audience">${AUDIENCE_LABEL[e.publico]}</span>` : ""}</div>
    <h4>${esc(e.local.nome)}</h4>
    <p class="mm-where">${esc(e.local.regiao || "Distrito Federal")}</p>
    <div class="mm-row">
      <span><b>${day} • ${meetHour.format(start)}</b><br>${esc(MEET_LEVELS[e.nivel] || "")}</span>
      <span class="mm-count"><b>${e.participantes}/${e.capacidade} pessoas</b><br>${e.vagas} ${e.vagas === 1 ? "vaga" : "vagas"}</span>
    </div>
    <div class="mm-bar mm-bar-${tone}" aria-hidden="true"><i style="width:${pct}%"></i></div>
    <div class="mm-foot">
      <span class="mm-by"><span class="mm-avatar" aria-hidden="true">${esc(organizer[0].toUpperCase())}</span>por ${esc(organizer)}</span>
      <span class="mm-actions">${action}${focus}</span>
    </div>
  </li>`;
}

function renderMeetPanel() {
  const list = $("#map-meet-list");
  if (!list) return;
  const now = new Date();
  const today = meetDayKey.format(now);
  const tomorrow = meetDayKey.format(new Date(now.getTime() + 864e5));
  const soon = allMeetups.filter((e) => [today, tomorrow].includes(meetDayKey.format(new Date(e.inicio))));
  // Sem encontros hoje ou amanhã, mostra os próximos para o painel não ficar vazio.
  const shown = (soon.length ? soon : allMeetups).slice(0, 8);
  $("#map-meet-title").textContent = soon.length || !allMeetups.length ? "Encontros de hoje e amanhã" : "Próximos encontros";
  list.innerHTML = shown.length ? shown.map((e) => meetCard(e, today, tomorrow)).join("")
    : '<li class="map-meet-empty">Nenhum encontro marcado ainda.<br>Clique em um local do mapa e use <b>Marcar encontro</b>.</li>';
}

document.addEventListener("pa:encontros", (event) => {
  allMeetups = (event.detail.encontros || [])
    .filter((e) => ["aberto", "lotado"].includes(e.estado) && e.local && e.local.id)
    .sort((a, b) => a.inicio.localeCompare(b.inicio));
  renderMeetPanel();
});
document.addEventListener("pa:aviso-encontro", (event) => { $("#map-meet-status").textContent = event.detail.text; });
$("#map-meet-list").addEventListener("click", (e) => {
  const focus = e.target.closest("[data-meet-focus]");
  if (focus) window.PontoAtivoFocus(focus.dataset.meetFocus);
});

// Mensagem de confirmação ou erro de uma ação feita no balão (vem de encontros.js).
let meetupNotice = null;
document.addEventListener("pa:aviso-encontro", (event) => {
  meetupNotice = { ...event.detail, until: Date.now() + 10000 };
  for (const [placeId, events] of meetupsByPlace) {
    if (!events.some((e) => e.id === meetupNotice.eventId)) continue;
    const m = markerById.get(placeId);
    if (m && m.isPopupOpen()) m.getPopup().update();
  }
});

// ---------- Lista ----------
// A lista só aparece depois que a pessoa autoriza a localização, com os locais mais
// próximos dela; sem isso, mostra só o convite para usar a localização.
const FIRST_PAGE = 3;
const PAGE = 6;
const temLocalizacao = () => Boolean(userPos) && !askSetPos;
let current = [], shown = 0;

function sortList(list) {
  if (userPos) {
    return list.map((r) => ({ ...r, dist: r.lat != null ? km(userPos, [r.lat, r.lon]) : Infinity })).sort((a, b) => a.dist - b.dist);
  }
  const rank = (r) => (TYPES[r.t].featured ? 0 : 1);
  return list.slice().sort((a, b) => rank(a) - rank(b) || ORDER.indexOf(a.t) - ORDER.indexOf(b.t) || (a.ra || "").localeCompare(b.ra || "", "pt-BR"));
}

// Cartão da lista: nome, região, custo e endereço à vista; o resto fica em "Detalhes".
function cardHtml(r) {
  const t = TYPES[r.t] || { short: r.t, color: "#172649" };
  const orig = r.ownership || (r.t === "para" ? "social" : "public");
  const origInfo = OWNERSHIP_LABELS[orig] || { label: orig, cls: "ownership-public" };
  const meta = [r.dist != null && r.dist !== Infinity ? `${r.dist.toFixed(1).replace(".", ",")} km` : null, r.ra, r.custo].filter(Boolean).map(esc).join(" · ");
  const isRep = r.geo && r.geo.includes("representativo");
  const onde = r.end
    ? `${esc(r.end)}${isRep ? " <em>(ponto representativo da área)</em>" : r.aprox ? " <em>(posição aproximada)</em>" : ""}`
    : r.lat == null ? "<em>Localização exata pendente</em>" : "";
  const cond = [
    r.cons ? `Conservação: ${esc(r.cons)}` : null,
    r.luz === true ? "Iluminação pública" : r.luz === false ? "Sem iluminação pública" : null,
  ].filter(Boolean).join(" · ");
  const extra = [
    r.mods ? `<p><b>Modalidades:</b> ${esc(r.mods.join(", "))}${r.mods_inferidas ? " <em>(pelo tipo de equipamento)</em>" : ""}</p>` : "",
    cond ? `<p>${cond}</p>` : "",
    r.tel ? `<p><b>Telefone:</b> ${esc(r.tel)}</p>` : "",
    r.obs ? `<p>${esc(r.obs)}</p>` : "",
    `<div data-parada-local="${esc(r.id)}">${paradaHtml(r)}</div>`,
    renderAccessibilityMatrix(r),
    `<p class="src">Fonte: <a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.fonte)}</a>${r.data ? ` · dados de ${esc(r.data)}` : ""}${r.reviewed_at ? ` · revisado em ${esc(r.reviewed_at)}` : ""}</p>`,
  ].join("");
  return `<li class="place" id="place-${esc(r.id)}">
    <header><h3>${esc(r.n)}</h3><span class="type-badge" style="background:${t.color}">${t.short}</span></header>
    <p class="meta">${meta} <span class="ownership-badge ${origInfo.cls}">${origInfo.label}</span></p>
    ${onde ? `<p class="meta place-onde">${onde}</p>` : ""}
    <details class="place-more"><summary>Detalhes</summary><div class="place-more-body">${extra}</div></details>
    <div class="place-actions">${podeMarcarEncontro(r) ? `<button type="button" class="place-main" data-meeting-place="${esc(r.id)}">Marcar encontro</button>` : ""}
      ${r.lat != null ? `<button type="button" data-focus="${esc(r.id)}">Ver no mapa</button>
      <a href="${routeUrl(r)}" target="_blank" rel="noopener" aria-label="Abrir rota no Google Maps para ${esc(r.n)}">Google Maps</a>
      <a href="${wazeUrl(r)}" target="_blank" rel="noopener" aria-label="Abrir rota no Waze para ${esc(r.n)}">Waze</a>` : ""}
      <button type="button" class="place-contribute" data-contribute-id="${esc(r.id)}" data-contribute-name="${esc(r.n)}">Colaborar</button>
    </div>
  </li>`;
}

function renderList(reset) {
  const perto = temLocalizacao();
  $("#near-prompt").hidden = perto;
  $("#place-list").hidden = !perto;
  $("#near-title").hidden = !perto;
  if (!perto) { shown = 0; $("#place-list").innerHTML = ""; $("#btn-more").hidden = true; return; }
  if (reset) { shown = 0; $("#place-list").innerHTML = ""; }
  const next = current.slice(shown, shown + (shown === 0 ? FIRST_PAGE : PAGE));
  $("#place-list").insertAdjacentHTML("beforeend", next.map(cardHtml).join(""));
  shown += next.length;
  const more = $("#btn-more");
  more.hidden = shown >= current.length;
  more.textContent = "Mostrar mais locais próximos";
  if (!current.length) {
    $("#place-list").innerHTML = '<li class="place">Nenhum local atende a todos os filtros. Tente remover algum critério ou escolher outra região.</li>';
  }
}

function update() {
  const f = getFilters();
  syncFilterSummary();
  current = sortList(applyFilters(f));
  const semPino = current.filter((r) => r.lat == null).length;
  $("#results-count").textContent = `${fmt(current.length)} ${current.length === 1 ? "local encontrado" : "locais encontrados"}` +
    "";
  drawMarkers(current);
  renderList(true);
  if (map && f.ra) {
    const pts = current.filter((r) => r.lat != null).map((r) => [r.lat, r.lon]);
    if (pts.length) map.fitBounds(pts, { padding: [30, 30], maxZoom: 15 });
  }
  syncClearSearch();
}

// ---------- Limpar busca ----------
// Há busca ativa quando há pergunta respondida ou algum filtro tira locais do mapa.
function searchActive() {
  const f = getFilters();
  return Boolean(f.q || f.ra || f.evidencia || f.gratis || f.luz || f.bom || f.pcd) ||
    $$("#f-tipos input, #f-origem input").some((i) => !i.checked) ||
    !$("#ask-answer").hidden || Boolean($("#ask-q").value.trim()) || Boolean(refLayer);
}

function syncClearSearch() {
  const active = searchActive();
  $$("[data-clear-search]").forEach((b) => (b.hidden = !active));
}

function clearSearch() {
  clearTimeout(t);
  $("#map-pref-note").hidden = true;
  document.dispatchEvent(new CustomEvent("pa:limpar-consulta"));
  $("#filters").reset();
  // A localização pedida em "Usar minha localização" continua; a da pergunta, não.
  if (askSetPos) { userPos = null; askSetPos = false; }
  if (refLayer) { refLayer.remove(); refLayer = null; }
  update();
  if (map) {
    map.closePopup();
    map.setView(START_VIEW.center, START_VIEW.zoom);
  }
  $("#f-q").focus({ preventScroll: true });
}
document.addEventListener("click", (e) => {
  if (e.target.closest("[data-clear-search]")) clearSearch();
});

// ---------- Preferências da conta ----------
// Esportes das preferências (encontros.js) -> tipos de local do mapa.
const SPORT_TYPES = {
  "Futebol": ["campo", "quadra"], "Futsal": ["quadra"], "Vôlei": ["quadra", "areia"],
  "Vôlei de areia": ["areia"], "Basquete": ["quadra"], "Tênis": ["tenis", "clube"],
  "Beach tennis": ["areia"], "Futevôlei": ["areia"], "Caminhada": ["parque", "pec"],
  "Corrida": ["parque"], "Skate": ["skate"], "Exercícios no PEC": ["pec", "ginastica"],
  "Alongamento": ["pec", "parque"], "Natação": ["cop", "clube"],
  "Bocha paralímpica": ["cop", "para"], "Goalball": ["cop", "para"], "Atletismo": ["cop", "estadio"],
  "Tênis em cadeira de rodas": ["tenis", "para"], "Basquete em cadeira de rodas": ["quadra", "para"],
};
let mapPrefsApplied = false;

// Aplica as preferências só se o mapa ainda não tem busca ou filtro da pessoa.
document.addEventListener("pa:preferencias", (event) => {
  const prefs = event.detail || {};
  // Filtros que vieram das preferências podem ser trocados; os da pessoa, não.
  const fromPrefs = mapPrefsApplied && !$("#map-pref-note").hidden;
  if (searchActive() && !fromPrefs) return;
  if (fromPrefs) {
    $$("#f-tipos input").forEach((i) => (i.checked = true));
    $("#f-ra").value = "";
    $("#map-pref-note").hidden = true;
  }
  const tipos = new Set((prefs.esportes || []).flatMap((s) => SPORT_TYPES[s] || []));
  const ra = RAS.includes(prefs.regiao) ? prefs.regiao : "";
  if (!tipos.size && !ra) { update(); return; }
  if (tipos.size) $$("#f-tipos input").forEach((i) => (i.checked = tipos.has(i.value)));
  $("#f-ra").value = ra;
  const note = $("#map-pref-note");
  const label = document.createElement("span");
  label.textContent = "Mapa filtrado pelas suas preferências: " +
    [ra, (prefs.esportes || []).join(", ")].filter(Boolean).join(" · ") + ". ";
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "Ver todos os locais";
  button.addEventListener("click", clearSearch);
  note.replaceChildren(label, button);
  note.hidden = false;
  mapPrefsApplied = true;
  update();
});
document.addEventListener("pa:preferencias-limpas", () => {
  if (mapPrefsApplied && !$("#map-pref-note").hidden) clearSearch();
});

let t;
$("#filters").addEventListener("input", () => { clearTimeout(t); t = setTimeout(update, 180); });
$("#filters").addEventListener("submit", (e) => e.preventDefault());
$("#btn-more").addEventListener("click", () => renderList(false));
function focusPlace(id) {
  if (!id || !map) return;
  const m = markerById.get(id);
  if (!m) return;
  $("#map").scrollIntoView({ behavior: "smooth", block: "center" });
  const open = () => { m.openPopup(); };
  if (cluster.zoomToShowLayer) cluster.zoomToShowLayer(m, open); else { map.setView(m.getLatLng(), 16); open(); }
}
$("#place-list").addEventListener("click", (e) => focusPlace(e.target.dataset && e.target.dataset.focus));
$("#near-use").addEventListener("click", () => $("#btn-near").click());

// Localização só após ação do usuário (RNF09)
$("#btn-near").addEventListener("click", () => {
  const btn = $("#btn-near");
  if (!navigator.geolocation) { btn.textContent = "Localização indisponível – use a região"; return; }
  btn.textContent = "Obtendo localização…";
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      userPos = [pos.coords.latitude, pos.coords.longitude];
      askSetPos = false;
      btn.textContent = "Ordenado por proximidade";
      if (map) {
        userLayer.clearLayers();
        L.circleMarker(userPos, { radius: 9, color: "#fff", fillColor: "#2f78c8", fillOpacity: 1, weight: 3 }).bindPopup("Você está aqui").addTo(userLayer);
        map.setView(userPos, 14);
      }
      update();
    },
    () => {
      btn.textContent = "Permissão negada – use a região";
      $("#near-status").textContent = "A localização não foi autorizada. Você ainda pode usar o mapa e os filtros acima.";
    },
    { timeout: 10000 });
});

// ---------- Revelar ao rolar e botão topo ----------
const io = new IntersectionObserver((entries) => entries.forEach((en) => { if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); } }), { threshold: 0.12 });
$$(".step, .aud-card, .faq details, .trust-list li, .source").forEach((el) => { el.classList.add("reveal"); io.observe(el); });
const toTop = $(".to-top");
addEventListener("scroll", () => toTop.classList.toggle("show", scrollY > 600), { passive: true });

// ---------- Inicialização ----------
function iniciarMapa() {
  initMap();
  update();
}
if (document.readyState === "complete") iniciarMapa();
else window.addEventListener("load", iniciarMapa, {once: true});
// Abrir "Ver acessibilidade" dentro de um balão muda o tamanho dele: o balão se reajusta.
document.addEventListener("toggle", (e) => {
  if (!map || !e.target.closest || !e.target.closest(".leaflet-popup")) return;
  map.eachLayer((l) => { if (l.isPopupOpen && l.isPopupOpen()) l.getPopup().update(); });
}, true);
// O mapa pode nascer numa tela escondida: ao abrir a tela do mapa, ele recalcula o tamanho.
document.addEventListener("pa:tela", (e) => { if (e.detail === "mapa" && map) map.invalidateSize(); });

// Destaca o local da agenda mesmo quando a camada de agrupamentos está sendo atualizada.
let meetingFocusMarker = null;
window.PontoAtivoFocus = (id) => {
  const place = LOCAIS.find((r) => r.id === id);
  if (!map || !place || place.lat == null) return;
  if (window.PontoAtivoTelas.atual !== "mapa") window.PontoAtivoTelas.ir("mapa");
  clearTimeout(t);
  $("#filters").reset();
  update();
  if (meetingFocusMarker) { meetingFocusMarker.remove(); meetingFocusMarker = null; }
  map.stop();
  map.setView([place.lat, place.lon], 16, { animate: false });
  // Locais com encontros já têm pino fora dos agrupamentos: basta abrir o balão dele.
  const existing = markerById.get(id);
  if (existing && meetLayer.hasLayer(existing)) existing.openPopup();
  else {
    meetingFocusMarker = L.marker([place.lat, place.lon], { icon: icon(place), title: place.n })
      .addTo(map).bindPopup(popupHtml(place), popupOptions()).openPopup();
  }
  $("#map").scrollIntoView({ block: "center" });
};

// Celular: o botão de acessibilidade se recolhe enquanto a pessoa rola para baixo (para
// não cobrir o texto) e volta ao rolar para cima ou ao chegar ao topo. Só conta a
// rolagem da página ou de painéis altos, não de listas e carrosséis internos.
(function () {
  const celular = matchMedia("(max-width: 760px)");
  const ultimaPosicao = new WeakMap();
  document.addEventListener("scroll", (e) => {
    if (!celular.matches) return;
    const el = e.target === document ? document.scrollingElement : e.target;
    if (!el || el.clientHeight < innerHeight * 0.6) return;
    const y = el.scrollTop, antes = ultimaPosicao.get(el) ?? 0;
    if (Math.abs(y - antes) < 8) return;
    ultimaPosicao.set(el, y);
    const painel = document.getElementById("a11y-toggle");
    const aberto = painel && painel.getAttribute("aria-expanded") === "true";
    document.body.classList.toggle("rolando-para-baixo", !aberto && y > antes && y > 120);
  }, { capture: true, passive: true });
})();


// ---------- Mapa no celular: busca e filtros por cima, botões e cartão do local ----------
// Só vale abaixo de 760 px. No computador o mapa continua com os balões.
const celular = () => matchMedia("(max-width: 760px)").matches;
let localAberto = null;

function avisoMapa(texto) {
  const el = $("#m-map-aviso");
  if (!el) return;
  el.textContent = texto;
  el.hidden = false;
  clearTimeout(avisoMapa.t);
  avisoMapa.t = setTimeout(() => { el.hidden = true; }, 3500);
}

// Palavras simples da busca do celular que viram filtro de tipo, sem o assistente.
const BUSCA_TIPOS = [
  [/^parques?$/, ["parque"]], [/^(pecs?|ponto de encontro( comunitario)?)$/, ["pec"]],
  [/^(quadras?|quadras? poliesportivas?)$/, ["quadra", "areia", "tenis"]], [/^(campos?|campos? de futebol|futebol)$/, ["campo"]],
  [/^(pracas?)$/, ["praca"]], [/^(skate|pistas? de skate)$/, ["skate"]], [/^(piscinas?|natacao)$/, ["piscina"]],
  [/^(parquinhos?|playground|parque infantil)$/, ["parquinho"]], [/^(cops?|centros? olimpicos?)$/, ["cop"]],
  [/^(academias? ao ar livre|ginastica|aparelhos( de ginastica)?)$/, ["ginastica", "pec"]],
];
function tiposDaBusca(texto) {
  const q = texto.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim().replace(/\s+/g, " ");
  const achado = BUSCA_TIPOS.find(([re]) => re.test(q));
  return achado ? achado[1] : null;
}

const CHIP_TIPOS = { pec: ["pec", "ginastica"], quadra: ["quadra"], parque: ["parque"] };
function aplicarChips() {
  const ativos = $$("[data-m-chip][aria-pressed='true']").map((b) => b.dataset.mChip);
  const tipos = ativos.flatMap((c) => CHIP_TIPOS[c] || []);
  $$("#f-tipos input").forEach((i) => { i.checked = !tipos.length || tipos.includes(i.value); });
  $("#f-pcd").checked = ativos.includes("pcd");
  $("#filters").dispatchEvent(new Event("input", { bubbles: true }));
}

function etiquetasAcessibilidade(r) {
  const out = [];
  Object.entries(ACC_LABELS).forEach(([k, label]) => {
    const st = r.acc && r.acc[k];
    if (st === "ok" || st === "info") out.push(label + (st === "info" ? " (informado)" : ""));
  });
  if (r.luz === true) out.push("Iluminação noturna");
  if (/gratuit/i.test(r.custo || "")) out.push("Gratuito");
  return out;
}

function abrirFolha(r) {
  const folha = $("#m-sheet");
  if (!folha) return;
  localAberto = r;
  const tipo = TYPES[r.t] || { label: r.t };
  const dist = userPos && r.lat != null ? km(userPos, [r.lat, r.lon]) : null;
  const distTxt = dist == null ? "" : ` · ${dist < 1 ? Math.round(dist * 1000) + " m" : dist.toFixed(1).replace(".", ",") + " km"}`;
  const n = meetupCount(r);
  const tags = etiquetasAcessibilidade(r).map((t) => `<span>${esc(t)}</span>`).join("");
  folha.innerHTML = `
    <button type="button" class="m-sheet-alca" data-m-fechar aria-label="Fechar o cartão do local"></button>
    <button type="button" class="m-sheet-fechar" data-m-fechar aria-label="Fechar o cartão do local">×</button>
    <h3>${esc(r.n)}</h3>
    <p class="m-sheet-tipo">${esc(tipo.label)}</p>
    <p class="m-sheet-end"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.4"/></svg>${esc(r.end || r.ra || "")}${esc(distTxt)}</p>
    ${tags ? `<div class="m-sheet-tags">${tags}</div>` : ""}
    <p class="m-sheet-fonte">Fonte: <a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.fonte)}</a>${r.data ? ` · ${esc(r.data)}` : ""}</p>
    ${r.lat != null ? `<button type="button" class="m-sheet-rota" data-m-rota><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M21 3L3 10.5l7.5 3L14 21z"/></svg>Traçar rota · Iniciar</button>` : ""}
    <div class="m-sheet-linha">
      ${n ? `<a class="m-sheet-encontros" href="#encontros">Ver ${n} ${n === 1 ? "encontro agendado" : "encontros agendados"}</a>`
        : podeMarcarEncontro(r) ? `<button type="button" class="m-sheet-encontros" data-meeting-place="${esc(r.id)}">Marcar encontro</button>` : ""}
      <button type="button" class="m-sheet-icone" data-m-ouvir aria-label="Ouvir os detalhes deste local"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M4 9h4l5-4v14l-5-4H4z"/><path d="M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12"/></svg></button>
      <button type="button" class="m-sheet-icone" data-m-compartilhar aria-label="Compartilhar este local"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M12 3v12M7.5 7.5L12 3l4.5 4.5M5 13v6h14v-6"/></svg></button>
    </div>`;
  folha.hidden = false;
  $("#mapa").classList.add("m-folha-aberta");
}

function fecharFolha() {
  const folha = $("#m-sheet");
  if (folha) folha.hidden = true;
  localAberto = null;
  $("#mapa")?.classList.remove("m-folha-aberta");
}

function rotaDoLocal() {
  if (!localAberto) { avisoMapa("Toque num local do mapa para traçar a rota."); return; }
  if (rotasDisponiveis) traceRoute(localAberto.id, "a_pe");
  else window.open(routeUrl(localAberto), "_blank", "noopener");
}

function ouvirLocal() {
  if (!("speechSynthesis" in window)) { avisoMapa("Este aparelho não lê textos em voz alta."); return; }
  if (!localAberto) { avisoMapa("Toque num local do mapa para ouvir os detalhes."); return; }
  const r = localAberto;
  const partes = [r.n, (TYPES[r.t] || {}).label, r.end || r.ra];
  const acc = etiquetasAcessibilidade(r);
  if (acc.length) partes.push("Informações: " + acc.join(", "));
  speechSynthesis.cancel();
  const fala = new SpeechSynthesisUtterance(partes.filter(Boolean).join(". "));
  fala.lang = "pt-BR";
  speechSynthesis.speak(fala);
}

function iniciarMapaCelular() {
  if (!$("#m-busca") || !map) return;
  // O pino abre o cartão de baixo, e não o balão, no celular.
  map.on("popupopen", (e) => {
    const r = e.popup._source && e.popup._source._paPlace;
    if (!celular() || !r) return;
    map.closePopup(e.popup);
    abrirFolha(r);
  });
  map.on("click", () => { if (celular()) fecharFolha(); });
  $("#m-sheet").addEventListener("click", (e) => {
    if (e.target.closest("[data-m-fechar]")) fecharFolha();
    if (e.target.closest("[data-m-rota]")) rotaDoLocal();
    if (e.target.closest("[data-m-ouvir]")) ouvirLocal();
    if (e.target.closest("[data-m-compartilhar]") && localAberto) {
      const dados = { title: localAberto.n, text: `${localAberto.n} no PontoAtivo`, url: location.origin + "/#mapa" };
      if (navigator.share) navigator.share(dados).catch(() => {});
      else if (navigator.clipboard) navigator.clipboard.writeText(`${dados.text}: ${dados.url}`).then(() => avisoMapa("Link copiado."));
    }
  });
  // A busca do topo usa a "Pergunte sobre locais" (entende frases e aceita voz).
  $("#m-busca").addEventListener("submit", (e) => {
    e.preventDefault();
    const q = $("#m-busca-q").value.trim();
    if (!q) return;
    // Uma ou duas palavras com um tipo de espaço ("parques", "quadras", "PEC") filtram
    // o mapa na hora, sem esperar o assistente.
    const tipos = tiposDaBusca(q);
    if (tipos) {
      $$("[data-m-chip][aria-pressed='true']").forEach((b) => b.setAttribute("aria-pressed", "false"));
      $$("#f-tipos input").forEach((i) => { i.checked = tipos.includes(i.value); });
      $("#f-pcd").checked = false;
      $("#filters").dispatchEvent(new Event("input", { bubbles: true }));
      avisoMapa(`Mostrando: ${tipos.map((t) => (TYPES[t] || { label: t }).label).join(", ")}.`);
      return;
    }
    $("#ask-q").value = q;
    $("#ask-form").requestSubmit();
    avisoMapa("Buscando… os resultados também aparecem abaixo do mapa.");
  });
  $("#m-busca-mic").addEventListener("click", () => $("#ask-mic").click());
  // Apagar a busca (o "x" do campo ou deixar vazio) volta o mapa ao normal.
  $("#m-busca-q").addEventListener("input", () => {
    if (!$("#m-busca-q").value.trim()) $("#filters [data-clear-search]")?.click();
  });
  $("#ask-q").addEventListener("input", () => { $("#m-busca-q").value = $("#ask-q").value; });
  $$("[data-m-chip]").forEach((b) => b.addEventListener("click", () => {
    b.setAttribute("aria-pressed", String(b.getAttribute("aria-pressed") !== "true"));
    aplicarChips();
  }));
  $("#m-mais-filtros").addEventListener("click", (e) => {
    const aberto = $("#mapa").classList.toggle("m-filtros-abertos");
    e.currentTarget.setAttribute("aria-expanded", String(aberto));
    if (aberto) $("#filters").scrollIntoView({ block: "start", behavior: "smooth" });
  });
  $$("[data-m-ctrl]").forEach((b) => b.addEventListener("click", () => {
    const acao = b.dataset.mCtrl;
    if (acao === "camadas") {
      const caixa = $(".safety-layers-minimal");
      if (caixa) caixa.classList.toggle("leaflet-control-layers-expanded");
      else avisoMapa("As camadas de segurança ainda estão carregando.");
    }
    if (acao === "ouvir") ouvirLocal();
    if (acao === "rota") rotaDoLocal();
    if (acao === "local") $("#btn-near").click();
  }));
}

export { $, $$, TYPES, ORDER, esc, fmt, LOCAIS, RAS, routeLinks, podeMarcarEncontro,
  sortList, update, syncClearSearch, focusPlace, definirReferenciaDaConsulta, mostrarReferenciaDaConsulta, ACC_KEYS_EXT };

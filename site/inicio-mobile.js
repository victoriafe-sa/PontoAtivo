// Início no celular: saudação, cartão principal, números rápidos, locais próximos
// (só depois de a pessoa permitir a localização) e os próximos encontros.
// Tudo vem de dados reais: a base de locais e a agenda de encontros.
import { LOCAIS, TYPES, esc, fmt } from "./app.js";

const $ = (s) => document.querySelector(s);
const raiz = $(".m-inicio");

if (raiz) {
  // O título repete a palavra que gira no início do computador.
  const origem = $("#rotating-word");
  const destino = $("#m-rotating-word");
  if (origem && destino) {
    const copiar = () => { destino.textContent = origem.textContent; };
    copiar();
    new MutationObserver(copiar).observe(origem, { childList: true, characterData: true, subtree: true });
  }

  // "Olá, <apelido>!" para quem entrou na conta; só "Olá!" para os outros.
  document.addEventListener("pa:conta", (e) => {
    const apelido = e.detail && (e.detail.apelido || e.detail.nickname);
    $("#m-ola-nome").textContent = apelido ? `, ${apelido}` : "";
  });

  // O atalho "Acessíveis" abre o mapa já filtrado pelos programas para PcD.
  raiz.querySelector("[data-m-acessiveis]")?.addEventListener("click", () => {
    const caixa = $("#f-pcd");
    if (caixa && !caixa.checked) {
      caixa.checked = true;
      caixa.dispatchEvent(new Event("change", { bubbles: true }));
    }
  });

  iniciarProximos();
  carregarEncontros();
}

// ---------- Próximos de você ----------
function km(a, b) {
  const r = Math.PI / 180;
  const dLat = (b[0] - a[0]) * r, dLon = (b[1] - a[1]) * r;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a[0] * r) * Math.cos(b[0] * r) * Math.sin(dLon / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(h));
}

function etiquetas(r) {
  const out = [];
  if (/gratuit/i.test(r.custo || "")) out.push("Gratuito");
  if (r.luz === true) out.push("Iluminado");
  const acc = r.acc || {};
  const informados = Object.values(acc).filter((v) => v && v !== "unk").length;
  if (informados) out.push(`Acessibilidade: ${informados} item${informados > 1 ? "s" : ""} informado${informados > 1 ? "s" : ""}`);
  return out.slice(0, 3);
}

function cartaoLocal(r) {
  const tipo = TYPES[r.t] || { label: r.t };
  const dist = r.dist < 1 ? `${Math.round(r.dist * 1000)} m` : `${r.dist.toFixed(1).replace(".", ",")} km`;
  const tags = etiquetas(r).map((t) => `<span>${esc(t)}</span>`).join("");
  return `<button type="button" class="m-local" data-m-local="${esc(r.id)}">
    <b>${esc(r.n)}</b>
    <small>${esc(tipo.label)}${r.ra ? ` · ${esc(r.ra)}` : ""} · ${dist}</small>
    ${tags ? `<span class="m-local-tags">${tags}</span>` : ""}
  </button>`;
}

function mostrarProximos(pos) {
  const lista = LOCAIS.filter((r) => r.lat != null && r.t !== "parquinho")
    .map((r) => ({ ...r, dist: km(pos, [r.lat, r.lon]) }))
    .sort((a, b) => a.dist - b.dist)
    .slice(0, 6);
  const caixa = $("#m-proximos");
  caixa.innerHTML = lista.map(cartaoLocal).join("") || '<p class="m-vazio">Nenhum local encontrado perto de você.</p>';
}

function iniciarProximos() {
  const caixa = $("#m-proximos");
  caixa.addEventListener("click", (e) => {
    const local = e.target.closest("[data-m-local]");
    if (local && window.PontoAtivoFocus) window.PontoAtivoFocus(local.dataset.mLocal);
    const usar = e.target.closest("[data-m-usar-local]");
    if (!usar) return;
    if (!navigator.geolocation) { usar.textContent = "Localização indisponível neste aparelho"; return; }
    usar.textContent = "Obtendo localização…";
    navigator.geolocation.getCurrentPosition(
      (p) => mostrarProximos([p.coords.latitude, p.coords.longitude]),
      () => { usar.textContent = "Localização não autorizada. Use o mapa e os filtros."; },
      { timeout: 10000 });
  });
}

// ---------- Encontros: números de hoje e próximas atividades ----------
const diaBrasilia = new Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", day: "2-digit", month: "2-digit", year: "numeric" });
const horaBrasilia = new Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", hour: "2-digit", minute: "2-digit" });

function quando(data) {
  const hoje = diaBrasilia.format(new Date());
  const amanha = diaBrasilia.format(new Date(Date.now() + 86400000));
  const dia = diaBrasilia.format(data);
  const hora = horaBrasilia.format(data);
  if (dia === hoje) return `hoje às ${hora}`;
  if (dia === amanha) return `amanhã às ${hora}`;
  return `${dia.slice(0, 5)} às ${hora}`;
}

async function carregarEncontros() {
  let encontros = [];
  try {
    const r = await fetch("/api/encontros", { headers: { Accept: "application/json" }, credentials: "same-origin" });
    const dados = r.ok ? await r.json() : {};
    encontros = Array.isArray(dados) ? dados : dados.encontros || [];
  } catch { /* sem agenda, a seção mostra o convite */ }
  const futuros = encontros.filter((e) => ["aberto", "lotado"].includes(e.estado))
    .sort((a, b) => new Date(a.inicio) - new Date(b.inicio));
  const hoje = diaBrasilia.format(new Date());
  const deHoje = futuros.filter((e) => diaBrasilia.format(new Date(e.inicio)) === hoje).length;
  $("#m-hoje").textContent = deHoje ? `${fmt(deHoje)} ${deHoje === 1 ? "encontro hoje" : "encontros hoje"}` : "Encontros";

  const caixa = $("#m-atividades");
  if (!futuros.length) {
    caixa.innerHTML = '<a class="m-atividade" href="#encontros"><span class="m-ativ-txt"><b>Nenhum encontro marcado ainda</b><small>Seja a primeira pessoa a marcar um</small></span><span class="m-seta" aria-hidden="true">›</span></a>';
    return;
  }
  caixa.innerHTML = futuros.slice(0, 3).map((e) => {
    const local = (e.local && (e.local.nome || e.local.n)) || "";
    const inicial = (e.organizador || "?").trim().charAt(0).toUpperCase();
    const pessoas = `${e.participantes} ${e.participantes === 1 ? "confirmado" : "confirmados"}`;
    return `<a class="m-atividade" href="#encontros">
      <span class="m-avatar" aria-hidden="true">${esc(inicial)}</span>
      <span class="m-ativ-txt">
        <small>Encontro ${esc(quando(new Date(e.inicio)))}</small>
        <b>${esc(e.esporte)}${local ? ` no ${esc(local)}` : ""}</b>
        <small>${esc(pessoas)}${e.estado === "aberto" ? ' · <span class="m-participar">Participar</span>' : " · Lotado"}</small>
      </span>
      <span class="m-seta" aria-hidden="true">›</span>
    </a>`;
  }).join("");
}

// O botão de acessibilidade do cabeçalho abre o mesmo painel do botão flutuante.
{
  const flutuante = document.querySelector(".a11y-float");
  const toggle = document.getElementById("a11y-toggle");
  document.querySelector("[data-m-a11y]")?.addEventListener("click", () => {
    // Aberto pelo cabeçalho, o painel aparece logo abaixo dele.
    flutuante?.classList.add("a11y-pelo-topo");
    toggle?.click();
  });
  toggle?.addEventListener("click", (e) => { if (e.isTrusted) flutuante?.classList.remove("a11y-pelo-topo"); });
}

// Dúvidas no celular: os cartões por assunto mandam a pergunta ao assistente,
// e a primeira pergunta frequente já vem aberta, como na Central de Ajuda.
document.querySelectorAll("[data-m-pergunta]").forEach((botao) => botao.addEventListener("click", () => {
  const campo = document.getElementById("duv-q");
  const form = document.getElementById("duv-form");
  if (!campo || !form) return;
  campo.value = botao.dataset.mPergunta;
  form.requestSubmit();
  document.getElementById("pergunte-duvidas")?.scrollIntoView({ block: "start", behavior: "smooth" });
}));
if (matchMedia("(max-width: 760px)").matches) {
  const primeira = document.querySelector("#faq .faq details");
  if (primeira) primeira.open = true;
}

import {km, norm} from "./mapa-util.mjs";
import { $, $$, TYPES, ORDER, esc, fmt, LOCAIS, RAS, routeLinks, podeMarcarEncontro,
  sortList, update, syncClearSearch, focusPlace, definirReferenciaDaConsulta, mostrarReferenciaDaConsulta } from "./app.js";

/* Interface do assistente; carregada depois de app.js. */
// ---------- Pergunte ao PontoAtivo (texto ou voz) ----------
// Interpreta a pergunta com regras simples e transparentes (mostra o que entendeu),
// localiza o endereço citado e lista as opções mais próximas com rota no Google Maps ou Waze.
const ASK_TYPES = [
  { re: /\bpecs?\b|ponto de encontro|academia (ao ar livre|da terceira idade|publica|comunitaria)|\bati\b/, tipos: ["pec"], nome: "PEC" },
  { re: /aparelhos?|ginastica|malhar|musculacao|exercicios?/, tipos: ["pec", "ginastica"], nome: "PEC e aparelhos de ginástica" },
  { re: /areia|futevolei|beach|altinha/, tipos: ["areia"], nome: "quadra de areia" },
  { re: /volei/, tipos: ["quadra", "areia"], nome: "vôlei" },
  { re: /basquete|futsal|handebol|quadras?|poliesportiva/, tipos: ["quadra"], nome: "quadra" },
  { re: /\bcampos?\b|campinho|gramado|society|sintetico|varzea/, tipos: ["campo"], nome: "campo de futebol" },
  { re: /futebol|pelada|bola|\bfut\b/, tipos: ["campo", "quadra"], nome: "futebol" },
  { re: /skate|patins|patinete|bmx|roller/, tipos: ["skate"], nome: "pista de skate" },
  { re: /\btenis\b/, tipos: ["tenis"], nome: "tênis" },
  { re: /parquinhos?|parques? infant(il|is)|playgrounds?|brinquedos?|escorregador|balanco|gangorra/, tipos: ["parquinho"], nome: "parquinho" },
  { re: /parques?|caminhada|caminhar|correr|corrida|trilha|pedalar|bicicleta|ciclovia/, tipos: ["parque", "pec"], nome: "parque / caminhada" },
  { re: /\bpracas?\b/, tipos: ["praca"], nome: "praça" },
  { re: /natacao|piscina|nadar|hidroginastica/, tipos: ["piscina"], nome: "natação" },
  { re: /centros? olimpicos?|\bcops?\b/, tipos: ["cop"], nome: "Centro Olímpico" },
  { re: /estadio|ginasio|complexo/, tipos: ["estadio"], nome: "estádio / ginásio" },
  { re: /paradesporto|paralimpic|cadeira de rodas|deficien|\bpcd\b|adaptad|goalball|bocha/, tipos: ["cop", "para"], nome: "esporte adaptado", pcd: true },
];
const ASK_RA_EXTRA = { "asa sul": "Plano Piloto", "asa norte": "Plano Piloto", "plano piloto": "Plano Piloto", "noroeste": "Plano Piloto",
  "riacho fundo 2": "Riacho Fundo Ii", "sobradinho 2": "Sobradinho Ii", "estrutural": "SCIA/Estrutural", "por do sol": "Sol Nascente/Pôr do Sol",
  "vila planalto": "Plano Piloto", "lago paranoa": "Lago Sul", "octogonal": "Sudoeste/octogonal" };
const ADDR_RE = /\b((?:sqsw|sqnw|sqs|sqn|shis|shin|shcgn|cln|cls|crs|crn|eqnm|eqnn|eqno|eqnp|eqs|eqn|qnn|qnm|qno|qnp|qnr|qnq|qna|qnb|qnc|qnd|qne|qnf|qng|qnh|qnj|qnl|qsa|qsb|qsc|qsd|qse|qsf|qmsw|qms|qr|qs|qi|qe|ql|qd|qn|qc|aos|sgas|sgan|quadra)\s*\d+[a-z]?(?:\s*(?:conjunto|conj|cj|bloco|bl|lote|lt|casa)\s*[a-z0-9]+)*)/;

// Aliases de RA: nome normalizado, partes separadas por "/" e extras (mais longos primeiro)
const RA_ALIASES = (() => {
  const out = [];
  for (const ra of RAS) {
    const n = norm(ra);
    out.push([n, ra]);
    if (n.includes("/")) n.split("/").forEach((p) => out.push([p.trim(), ra]));
  }
  for (const [a, ra] of Object.entries(ASK_RA_EXTRA)) out.push([a, ra]);
  return out.sort((a, b) => b[0].length - a[0].length);
})();

function parseQuestion(raw) {
  const q = " " + norm(raw).replace(/[?!.,;:]/g, " ").replace(/\s+/g, " ") + " ";
  const res = { tipos: new Set(), nomes: [], pcd: false, ras: [], raNome: "", bairro: "", endereco: "", pertoDeMim: false, atividadeNaoCatalogada: "" };
  const addrM = q.match(ADDR_RE);
  for (const [alias, ra] of RA_ALIASES) {
    const m = q.match(new RegExp(`\\b${alias.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b(\\s+(norte|sul|leste|oeste|centro|expansao))?`));
    if (m) {
      res.raNome = ra;
      res.ras = RAS.filter((r) => norm(r).split("/")[0] === norm(ra).split("/")[0]);
      if (m[1] || ASK_RA_EXTRA[alias]) res.bairro = m[0].trim();
      break;
    }
  }
  res.pertoDeMim = /perto de mim|perto daqui|aqui perto|minha localizacao|onde estou|mais proximo de mim|proximo de mim/.test(q);
  if (addrM) res.endereco = addrM[1].trim();
  else {
    const p = q.match(/(?:perto d[aoe]s?|proximo (?:a|ao|a|da|do|de)|no endereco|endereco|na rua|na avenida)\s+(.+?)\s*$/);
    if (p && !res.pertoDeMim) {
      let e = p[1].replace(/\b(no|na|em)\s+(o\s+)?(df|distrito federal|brasilia)\b/g, "").trim();
      if (res.bairro) e = e.replace(res.bairro, "").trim();
      if (e.length > 2 && !RA_ALIASES.some(([al]) => al === e)) res.endereco = e;
    }
  }
  const qt = res.endereco ? q.replace(res.endereco, " ") : q; // "quadra 12" ou "parque da cidade" é endereço, não tipo
  for (const t of ASK_TYPES) if (t.re.test(qt)) { t.tipos.forEach((x) => res.tipos.add(x)); res.nomes.push(t.nome); if (t.pcd) res.pcd = true; }
  if (/areia/.test(qt) && !/poliesportiva|basquete|futsal/.test(qt)) res.tipos.delete("quadra");
  if (/\bcampos?\b|campinho|gramado|society|sintetico|varzea/.test(qt) && !/quadra|futsal/.test(qt)) res.tipos.delete("quadra");
  if (/\bpecs?\b|ponto de encontro/.test(qt) && !/aparelho|ginastica/.test(qt)) res.tipos.delete("ginastica");
  // "parque infantil" é parquinho, não parque de caminhada
  if (/parques? infant(il|is)/.test(qt) && !/caminhada|caminhar|correr|corrida|trilha|parques? (urbano|ecologico|da cidade)/.test(qt)) {
    res.tipos.delete("parque"); res.tipos.delete("pec");
    res.nomes = res.nomes.filter((n) => n !== "parque / caminhada");
  }
  const naoCatalogadas = [
    [/\bringue\b|boxe|boxing|porrada|luta|briga/, "ringue ou espaço para lutas"],
    [/artes marciais|jiu[\s-]?jitsu|jud[oô]|karate|karat[eê]|taekwondo|muay thai/, "artes marciais"],
    [/\bacademia\b(?!\s+(?:ao ar livre|da terceira idade|publica|comunitaria))/, "academia"],
    [/crossfit|yoga|pilates|danca|escalada|rugby|cricket|badminton|squash/, "essa modalidade"],
  ];
  for (const [re, nome] of naoCatalogadas) {
    if (re.test(qt)) { res.atividadeNaoCatalogada = nome; break; }
  }

  return res;
}

const geoCache = new Map();
async function geocode(text) {
  if (geoCache.has(text)) return geoCache.get(text);
  const url = "https://nominatim.openstreetmap.org/search?" + new URLSearchParams({
    q: text + ", Distrito Federal, Brasil", format: "json", limit: "1", countrycodes: "br",
    viewbox: "-48.29,-15.49,-47.30,-16.06", bounded: "1", "accept-language": "pt-BR" });
  try {
    const r = await fetch(url, { headers: { Accept: "application/json" } });
    const d = await r.json();
    const hit = d && d[0] ? { pos: [+d[0].lat, +d[0].lon], label: d[0].display_name.split(",").slice(0, 3).join(",") } : null;
    geoCache.set(text, hit);
    return hit;
  } catch { return null; }
}
// Plano B sem internet: usa os próprios endereços da base (ex.: "QNP 28")
function localAddress(addr, ras) {
  const a = norm(addr);
  const hits = LOCAIS.filter((r) => r.lat != null && norm(r.end).includes(a) && (!ras.length || ras.includes(r.ra)));
  if (!hits.length) return null;
  return { pos: [hits.reduce((s, r) => s + r.lat, 0) / hits.length, hits.reduce((s, r) => s + r.lon, 0) / hits.length], label: addr.toUpperCase() };
}
function getMyPosition() {
  return new Promise((ok) => {
    if (!navigator.geolocation) return ok(null);
    navigator.geolocation.getCurrentPosition((p) => ok([p.coords.latitude, p.coords.longitude]), () => ok(null), { timeout: 10000 });
  });
}

let lastAnswerText = "";
function plural(n, s, p) { return `${fmt(n)} ${n === 1 ? s : p}`; }

let askPending = false;
let askSeq = 0;

// As duas barras de perguntas usam as mesmas funções; "target" escolhe a caixa.
function showChatMessage(message, target = "#ask-answer") {
  const box = $(target);
  const paragraph = document.createElement("p");
  paragraph.textContent = message;
  box.replaceChildren(paragraph);
  box.hidden = false;
  if (target === "#ask-answer") lastAnswerText = message;
}

// O servidor cita os trechos como [F1]…[F5], na ordem em que foram buscados. Na tela
// viram números sobrescritos 1, 2, 3 na ordem da lista de fontes abaixo da resposta.
const CITATION = /\s*((?:\[F\d+\])+)/g;

function citationNumbers(fontes) {
  return new Map(fontes.map((source, i) => [source.referencia, i + 1]));
}

function renderCitedText(text, numbers) {
  const fragment = document.createDocumentFragment();
  let last = 0;
  for (const match of text.matchAll(CITATION)) {
    fragment.append(text.slice(last, match.index));
    const refs = [...new Set([...match[1].matchAll(/F\d+/g)].map((m) => m[0]))];
    const nums = refs.map((ref) => numbers.get(ref)).filter(Boolean);
    if (nums.length) {
      const sup = document.createElement("sup");
      sup.className = "cite";
      sup.textContent = nums.join(",");
      sup.title = "Fonte " + nums.join(" e ") + " na lista abaixo";
      fragment.append(sup);
    }
    last = match.index + match[0].length;
  }
  fragment.append(text.slice(last));
  return fragment;
}

function showDocumentAnswer(result, target = "#ask-answer") {
  const box = $(target);
  const numbers = citationNumbers(result.fontes);
  const paragraphs = result.resposta.split(/\n\s*\n/).filter(text => text.trim()).map(text => {
    const paragraph = document.createElement("p");
    paragraph.append(renderCitedText(text, numbers));
    return paragraph;
  });
  box.replaceChildren(...paragraphs);
  box.hidden = false;
  // Leitura em voz alta sem os marcadores.
  if (target === "#ask-answer") lastAnswerText = result.resposta.replace(CITATION, "");
  if (!result.fontes.length) return;
  const heading = document.createElement("p");
  heading.className = "cite-heading";
  heading.textContent = result.modo === "recuperacao_sem_geracao" ? "Fontes para consulta" : "Fontes";
  const list = document.createElement("ol");
  list.className = "cite-list";
  for (const source of result.fontes) {
    const item = document.createElement("li");
    const label = `${source.titulo}${source.paginas ? ` · p. ${source.paginas}` : ""}`;
    if (/^https?:\/\//i.test(source.url)) {
      const link = document.createElement("a");
      link.href = source.url;
      link.target = "_blank";
      link.rel = "noopener";
      link.textContent = label;
      item.append(link);
    } else {
      item.textContent = label;
    }
    if (source.trecho) {
      const excerpt = document.createElement("p");
      excerpt.textContent = source.trecho;
      item.append(excerpt);
    }
    list.append(item);
  }
  box.append(heading, list);
}

// A barra do mapa indica a pesquisa de dúvidas quando a pergunta é complexa.
function suggestDuvidas(question) {
  showChatMessage("Essa é uma dúvida mais complexa, sobre regras, matrícula ou programas. " +
    "A pesquisa de dúvidas responde com base nos documentos oficiais.");
  const button = document.createElement("button");
  button.type = "button";
  button.className = "btn btn-outline ask-go-duvidas";
  button.textContent = "Pesquisar nas dúvidas";
  button.addEventListener("click", () => {
    $("#duv-q").value = question;
    window.PontoAtivoTelas.ir("pergunte-duvidas");
    askDuvida(question);
  });
  $("#ask-answer").append(button);
}

let duvPending = false;
let duvController = null;

function syncDuvClear() {
  $("#duv-clear").hidden = !(duvPending || duvImage || !$("#duv-answer").hidden ||
    !$("#duv-extraction").hidden || $("#duv-q").value.trim());
}

function clearDuvida() {
  if (duvController) duvController.abort(); // para de esperar a resposta
  $("#duv-q").value = "";
  $("#duv-status").textContent = "";
  $("#duv-answer").replaceChildren();
  $("#duv-answer").hidden = true;
  resetCartazProgress();
  clearDuvImage();
  syncDuvClear();
  $("#duv-q").focus({ preventScroll: true });
}

// ---- Espera lúdica: três pessoas atravessam a faixa enquanto o assistente responde ----
// Um jovem, um senhor de bengala e uma pessoa em cadeira de rodas, no lugar de um
// contador de segundos. Os desenhos são decorativos (aria-hidden); o texto de status
// continua anunciando o que acontece, sem repetir a cada segundo. Com "menos
// movimento" (sistema ou painel de acessibilidade), eles ficam parados na faixa.
const CAMINHADA_SVG = `
  <svg class="pessoa jovem" viewBox="0 0 60 60" focusable="false">
    <circle cx="30" cy="10" r="6" fill="currentColor"/>
    <g stroke="currentColor" stroke-width="4" stroke-linecap="round" fill="none">
      <line x1="30" y1="16" x2="30" y2="36"/>
      <line class="braco-a" x1="30" y1="21" x2="30" y2="33"/>
      <line class="braco-b" x1="30" y1="21" x2="30" y2="33"/>
      <line class="perna-a" x1="30" y1="36" x2="30" y2="56"/>
      <line class="perna-b" x1="30" y1="36" x2="30" y2="56"/>
    </g>
  </svg>
  <svg class="pessoa idoso" viewBox="0 0 60 60" focusable="false">
    <circle cx="27" cy="12" r="6" fill="currentColor"/>
    <g stroke="currentColor" stroke-width="4" stroke-linecap="round" fill="none">
      <line x1="28" y1="18" x2="31" y2="38"/>
      <line x1="29" y1="24" x2="40" y2="31"/>
      <line class="bengala" x1="41" y1="30" x2="44" y2="56"/>
      <line class="perna-a" x1="31" y1="38" x2="31" y2="56"/>
      <line class="perna-b" x1="31" y1="38" x2="31" y2="56"/>
    </g>
  </svg>
  <svg class="pessoa cadeirante" viewBox="0 0 60 60" focusable="false">
    <circle cx="27" cy="9" r="6" fill="currentColor"/>
    <g stroke="currentColor" stroke-width="4" stroke-linecap="round" fill="none">
      <line x1="27" y1="15" x2="27" y2="33"/>
      <line x1="27" y1="33" x2="41" y2="33"/>
      <line x1="41" y1="33" x2="43" y2="45"/>
      <line x1="27" y1="20" x2="33" y2="31"/>
      <line x1="20" y1="22" x2="20" y2="36"/>
    </g>
    <g class="roda" stroke="currentColor" stroke-width="3" fill="none">
      <circle cx="26" cy="44" r="12"/>
      <line x1="26" y1="32" x2="26" y2="56"/>
      <line x1="14" y1="44" x2="38" y2="44"/>
    </g>
    <circle cx="46" cy="53" r="3.5" fill="currentColor"/>
  </svg>`;

function iniciarEspera(status, frases) {
  const faixa = document.createElement("div");
  faixa.className = "caminhada";
  faixa.setAttribute("aria-hidden", "true");
  faixa.innerHTML = CAMINHADA_SVG;
  status.after(faixa);
  let i = 0;
  status.textContent = frases[0];
  // Troca a frase a cada 7 s: o leitor de tela ouve o andamento sem ser inundado.
  const troca = frases.length > 1
    ? setInterval(() => { i = (i + 1) % frases.length; status.textContent = frases[i]; }, 7000)
    : null;
  return {
    texto(novo) { status.textContent = novo; },
    parar() { if (troca) clearInterval(troca); faixa.remove(); },
  };
}

const FRASES_DUVIDAS = [
  "Procurando nas fontes oficiais…",
  "Lendo os documentos com calma…",
  "Conferindo cada informação nas fontes…",
  "Quase lá: revisando a resposta…",
];

// ---- Cartaz: imagem enviada junto da pergunta (agente de imagem -> Análise -> Validação) ----
const IMAGE_TYPES = { "image/png": "PNG", "image/jpeg": "JPEG", "image/webp": "WebP" };
const IMAGE_MAX_BYTES = 5 * 1024 * 1024;
const DUV_PLACEHOLDER = $("#duv-q").placeholder;
let duvImage = null; // { file, url }

function fmtBytes(n) {
  return n >= 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1).replace(".", ",")} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;
}

function setDuvImage(file) {
  const status = $("#duv-status");
  if (duvPending) { status.textContent = "Espere a pesquisa atual terminar ou clique em Limpar."; return; }
  if (!file) return;
  if (window.PA_SEM_CARTAZ) { status.textContent = "A leitura de cartazes não está disponível nesta versão do site. Escreva sua dúvida em texto."; return; }
  if (!IMAGE_TYPES[file.type]) { status.textContent = "Use uma imagem PNG, JPEG ou WebP."; return; }
  if (!file.size) { status.textContent = "O arquivo está vazio. Escolha outra imagem."; return; }
  if (file.size > IMAGE_MAX_BYTES) {
    status.textContent = `A imagem tem ${fmtBytes(file.size)}. Envie uma de até 5 MB.`;
    return;
  }
  clearDuvImage();
  duvImage = { file, url: URL.createObjectURL(file) };
  const img = $("#duv-preview-img");
  img.src = duvImage.url;
  img.alt = `Prévia do cartaz anexado: ${file.name}`;
  img.onload = () => {
    $("#duv-preview-meta").textContent = `${IMAGE_TYPES[file.type]} · ${fmtBytes(file.size)} · ${img.naturalWidth}×${img.naturalHeight} px`;
  };
  img.onerror = () => {
    clearDuvImage();
    status.textContent = "Não consegui abrir essa imagem. Ela pode estar corrompida; escolha outra.";
  };
  $("#duv-preview-name").textContent = file.name || "Imagem colada";
  $("#duv-preview-meta").textContent = `${IMAGE_TYPES[file.type]} · ${fmtBytes(file.size)}`;
  $("#duv-preview").hidden = false;
  $("#duv-q").placeholder = "Ex.: quais atividades acontecem pela manhã e onde?";
  $("#duv-submit .duv-submit-txt").textContent = "Perguntar";
  $("#duv-submit").setAttribute("aria-label", "Perguntar");
  status.textContent = "Imagem anexada. Agora escreva sua pergunta sobre o cartaz.";
  syncDuvClear();
}

function clearDuvImage() {
  if (duvImage) URL.revokeObjectURL(duvImage.url);
  duvImage = null;
  $("#duv-img").value = "";
  $("#duv-preview").hidden = true;
  $("#duv-preview-img").removeAttribute("src");
  $("#duv-q").placeholder = DUV_PLACEHOLDER;
  $("#duv-submit .duv-submit-txt").textContent = "Pesquisar";
  $("#duv-submit").setAttribute("aria-label", "Pesquisar");
  syncDuvClear();
}

function readAsBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",", 2)[1] || "");
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

// Etapas: cada uma fica "atual", "feita" ou "falhou".
function setCartazStep(step, state) {
  const steps = $("#duv-steps");
  steps.hidden = false;
  const item = $(`[data-step="${step}"]`, steps);
  item.className = state;
  if (state === "atual") item.setAttribute("aria-current", "step");
  else item.removeAttribute("aria-current");
}

function resetCartazProgress() {
  const steps = $("#duv-steps");
  steps.hidden = true;
  $$("li", steps).forEach((li) => { li.className = ""; li.removeAttribute("aria-current"); });
  $("#duv-extraction").replaceChildren();
  $("#duv-extraction").hidden = true;
}

function showCartazError(message) {
  const box = $("#duv-answer");
  const paragraph = document.createElement("p");
  paragraph.className = "ask-error";
  paragraph.setAttribute("role", "alert");
  paragraph.textContent = message;
  box.replaceChildren(paragraph);
  box.hidden = false;
}

const LEGIBILIDADE = { legivel: "Leitura completa", parcial: "Leitura parcial", ilegivel: "Não foi possível ler" };
const CAMPO_NOME = { atividades: "Atividades", horarios: "Horários", local: "Local", datas: "Datas", contato: "Contato" };

function showExtraction(extracao) {
  const box = $("#duv-extraction");
  const head = document.createElement("div");
  head.className = "ask-head";
  const title = document.createElement("h4");
  title.textContent = "O que li no cartaz";
  const badge = document.createElement("span");
  badge.className = `leg-badge leg-${extracao.legibilidade}`;
  badge.textContent = LEGIBILIDADE[extracao.legibilidade] || extracao.legibilidade;
  head.append(title, badge);
  box.replaceChildren(head);
  const campos = Object.entries(extracao.campos || {}).filter(([, v]) => v.length);
  if (campos.length) {
    const dl = document.createElement("dl");
    dl.className = "cartaz-campos";
    for (const [key, values] of campos) {
      const dt = document.createElement("dt");
      dt.textContent = CAMPO_NOME[key] || key;
      const dd = document.createElement("dd");
      dd.textContent = values.join(" · ");
      dl.append(dt, dd);
    }
    box.append(dl);
  }
  if (extracao.texto) {
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = "Transcrição completa";
    const pre = document.createElement("p");
    pre.className = "cartaz-texto";
    pre.textContent = extracao.texto;
    details.append(summary, pre);
    box.append(details);
  }
  box.hidden = false;
}

const ESTADO = {
  sustentada: ["Confirmado no cartaz", "est-ok"],
  lacuna: ["O cartaz não informa", "est-lacuna"],
  divergencia: ["Informações divergentes", "est-div"],
  precisa_esclarecimento: ["Precisa de esclarecimento", "est-div"],
};

function showCartazAnswer(result) {
  const box = $("#duv-answer");
  box.replaceChildren();
  if (result.modo === "multimodal" && result.itens.length) {
    const list = document.createElement("ul");
    list.className = "cartaz-itens";
    for (const item of result.itens) {
      const li = document.createElement("li");
      const [label, cls] = ESTADO[item.estado] || ESTADO.lacuna;
      const badge = document.createElement("span");
      badge.className = `est-badge ${cls}`;
      badge.textContent = label;
      const text = document.createElement("p");
      text.textContent = item.conclusao.replace(/\s*\[I\d+\]/g, "");
      li.append(badge, text);
      for (const passagem of item.evidencias) {
        const quote = document.createElement("blockquote");
        quote.textContent = passagem;
        quote.title = "Trecho copiado do cartaz";
        li.append(quote);
      }
      list.append(li);
    }
    box.append(list);
  } else {
    const paragraph = document.createElement("p");
    if (result.modo === "falha_validacao") paragraph.className = "ask-error";
    paragraph.textContent = result.resposta;
    box.append(paragraph);
  }
  if (result.avisos?.length) {
    const notice = document.createElement("div");
    notice.className = "cartaz-avisos";
    const heading = document.createElement("p");
    heading.className = "cite-heading";
    heading.textContent = "Atenção";
    const list = document.createElement("ul");
    for (const aviso of result.avisos) {
      const li = document.createElement("li");
      li.textContent = aviso;
      list.append(li);
    }
    notice.append(heading, list);
    box.append(notice);
  }
  box.hidden = false;
}

async function askCartaz(question) {
  const status = $("#duv-status");
  duvPending = true;
  duvController = new AbortController();
  const { signal } = duvController;
  $("#duv-answer").hidden = true;
  $("#duv-answer").setAttribute("aria-busy", "true");
  resetCartazProgress();
  $("#duv-attach").disabled = true;
  $("#duv-img-remove").disabled = true;
  syncDuvClear();
  let stage = "envio";
  let label = "Enviando a imagem";
  const espera = iniciarEspera(status, [`${label}…`]);
  const tick = () => { espera.texto(`${label}… pode levar até 3 minutos.`); };
  setCartazStep("envio", "atual");
  tick();
  let finished = false;
  const handle = (event) => {
    if (event.etapa === "lendo") {
      setCartazStep("envio", "feita");
      setCartazStep(stage = "extracao", "atual");
      label = "Lendo o cartaz";
      tick();
    } else if (event.etapa === "extracao") {
      setCartazStep("extracao", "feita");
      showExtraction(event.extracao);
    } else if (event.etapa === "analisando") {
      setCartazStep(stage = "resposta", "atual");
      label = "Analisando e conferindo a resposta";
      tick();
    } else if (event.etapa === "resposta") {
      finished = true;
      setCartazStep("resposta", event.modo === "multimodal" ? "feita" : "falhou");
      showCartazAnswer(event);
    } else if (event.etapa === "erro") {
      finished = true;
      setCartazStep(stage, "falhou");
      showCartazError(event.erro);
    }
  };
  try {
    const imagem = await readAsBase64(duvImage.file);
    const response = await fetch("/api/perguntar-imagem", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pergunta: question, imagem }),
      signal,
    });
    const type = response.headers.get("content-type") || "";
    if (type.includes("application/json")) {
      // Erro antes da leitura: arquivo, pergunta ou tamanho inválidos.
      const result = await response.json();
      finished = true;
      setCartazStep("envio", "falhou");
      showCartazError(result.erro || "Não foi possível enviar a imagem.");
    } else if (!response.ok || !type.includes("application/x-ndjson") || !response.body) {
      throw new Error("Servidor de consulta indisponível");
    } else {
      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
      let buffer = "";
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += value;
        let nl;
        while ((nl = buffer.indexOf("\n")) >= 0) {
          const line = buffer.slice(0, nl).trim();
          buffer = buffer.slice(nl + 1);
          if (line) handle(JSON.parse(line));
        }
      }
      if (buffer.trim()) handle(JSON.parse(buffer));
      if (!finished) throw new Error("Resposta incompleta");
    }
  } catch {
    if (!signal.aborted) {
      setCartazStep(stage, "falhou");
      showCartazError("A leitura do cartaz foi interrompida ou está indisponível agora. Tente de novo em instantes.");
    }
  } finally {
    espera.parar();
    duvPending = false;
    duvController = null;
    $("#duv-answer").removeAttribute("aria-busy");
    $("#duv-attach").disabled = false;
    $("#duv-img-remove").disabled = false;
    if (!signal.aborted) status.textContent = "";
    syncDuvClear();
  }
}

async function askDuvida(raw) {
  if (duvPending) return;
  const status = $("#duv-status"), target = "#duv-answer";
  const question = raw.trim();
  if (!question) { status.textContent = duvImage ? "Escreva sua pergunta sobre o cartaz." : "Digite sua dúvida."; return; }
  if (duvImage) return askCartaz(question);
  resetCartazProgress();
  duvPending = true;
  duvController = new AbortController();
  const { signal } = duvController;
  $(target).hidden = true;
  syncDuvClear();
  const espera = iniciarEspera(status, FRASES_DUVIDAS);
  try {
    const response = await fetch("/api/perguntar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pergunta: question, foco: "duvidas" }),
      signal,
    });
    if (!response.headers.get("content-type")?.includes("application/json")) {
      throw new Error("Servidor de consulta indisponível");
    }
    const result = await response.json();
    if (!response.ok) {
      showChatMessage(result.erro, target);
    } else if (result.rota === "fora_escopo") {
      showChatMessage(result.termo
        ? `Sua dúvida tem um termo impróprio ("${result.termo}"), então não fiz a pesquisa. Reformule sem esse termo.`
        : "Essa dúvida está fora do escopo do PontoAtivo, que trata de esporte, lazer e acessibilidade no DF.", target);
    } else if (result.rota === "mapa") {
      window.PontoAtivoTelas.ir("pergunte");
      $("#ask-q").value = result.busca;
      await searchMap(result.busca);
    } else if (result.rota === "esclarecer") {
      showChatMessage("Qual atividade ou espaço você procura? Informe também a região.", target);
    } else {
      showDocumentAnswer(result, target);
    }
  } catch {
    if (!signal.aborted) showChatMessage("A pesquisa de dúvidas está indisponível agora. Tente de novo em instantes.", target);
  } finally {
    espera.parar();
    duvPending = false;
    duvController = null;
    if (!signal.aborted) status.textContent = "";
    syncDuvClear();
  }
}

async function ask(raw) {
  if (askPending) return;
  const status = $("#ask-status");
  const question = raw.trim();
  if (!question) { status.textContent = "Digite ou fale sua pergunta."; return; }
  askPending = true;
  const seq = ++askSeq;
  $("#ask-answer").hidden = true;
  const espera = iniciarEspera(status, ["Interpretando sua pergunta…", "Procurando nas fontes oficiais…",
    "Conferindo as informações…"]);
  const outsideScope = "Esse pedido está fora do escopo do PontoAtivo. Posso ajudar a encontrar espaços e atividades esportivas, de lazer ou de acessibilidade.";
  try {
    const response = await fetch("/api/perguntar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pergunta: question, foco: "locais" }),
    });
    if (!response.headers.get("content-type")?.includes("application/json")) {
      throw new Error("Servidor de consulta indisponível");
    }
    const result = await response.json();
    if (seq !== askSeq) return; // a busca foi limpa enquanto esperava
    if (!response.ok) {
      showChatMessage(result.erro);
    } else if (result.rota === "fora_escopo" && result.motivo === "termo_improprio") {
      showChatMessage(`Sua pergunta tem um termo impróprio ("${result.termo}"), então não fiz a busca. ` +
        "O PontoAtivo ajuda só com espaços e atividades de esporte, lazer e acessibilidade. Reformule sem esse termo.");
    } else if (result.rota === "fora_escopo") {
      showChatMessage(outsideScope);
    } else if (result.rota === "esclarecer") {
      showChatMessage("Qual atividade, espaço ou informação você procura? Se quiser encontrar um local, informe também a região.");
    } else if (result.rota === "duvidas") {
      suggestDuvidas(question);
    } else if (result.rota === "documentos") {
      showDocumentAnswer(result);
    } else if (result.rota === "mapa") {
      espera.texto("Buscando no mapa…");
      await searchMap(result.busca);
    }
  } catch {
    if (seq === askSeq) showChatMessage("A consulta está indisponível agora. Você pode procurar espaços usando os filtros do mapa.");
  } finally {
    espera.parar();
    if (seq === askSeq) {
      askPending = false;
      status.textContent = "";
    }
    syncClearSearch();
  }
}

const PISOS = [
  { re: /\b(sinteticos?|sinteticas?|society|grama sintetica)\b/, chave: "sintetico", nome: "sintético" },
  { re: /\b(terra batida|de terra|varzea)\b/, chave: "terra batida", nome: "terra batida" },
];

function pisoDaPergunta(query) {
  return PISOS.find((p) => p.re.test(query)) || null;
}

async function searchMap(raw) {
  const status = $("#ask-status"), box = $("#ask-answer");
  const p = parseQuestion(raw);
  if (p.atividadeNaoCatalogada && !p.tipos.size) {
    const regiao = p.raNome ? ` na região ${esc(p.raNome)}` : "";
    const dica = `Não encontrei ${esc(p.atividadeNaoCatalogada)} cadastrado${regiao} na base atual. A base do PontoAtivo não possui registros específicos dessa modalidade; por isso não vou substituir a resposta por parques ou quadras de outro tipo.`;
    box.innerHTML = `<div class="ask-understood">Entendi: atividade: <b>${esc(p.atividadeNaoCatalogada)}</b>${p.raNome ? ` · região: <b>${esc(p.raNome)}</b>` : ""}</div><p>${dica}</p>`;
    box.hidden = false;
    status.textContent = "";
    lastAnswerText = dica;
    return;
  }

  const query = norm(raw);
  const gratis = /\b(gratis|gratuit[oa]s?|sem custo)\b/.test(query);
  const luz = /\b(iluminad[oa]s?|com iluminacao)\b/.test(query);
  const bom = /\b(em bom estado|bem conservad[oa]s?)\b/.test(query);
  // Piso do campo: só o cadastro de mobiliário da IDE-DF informa ("Campo sintético",
  // "Campo de terra batida"); os demais campos não entram nesse filtro.
  const piso = pisoDaPergunta(query);

  // Ponto de referência: endereço > bairro > minha localização
  let ref = null, refFrom = "";
  if (p.endereco) {
    ref = await geocode([p.endereco, p.bairro || p.raNome].filter(Boolean).join(", "));
    if (!ref) ref = localAddress(p.endereco, p.ras);
    if (ref) refFrom = "endereco";
  }
  if (!ref && p.bairro) { ref = await geocode(p.bairro); if (ref) refFrom = "bairro"; }
  if (!ref && p.pertoDeMim) {
    status.textContent = "Pedindo sua localização ao navegador…";
    const me = await getMyPosition();
    if (me) { ref = { pos: me, label: "sua localização" }; refFrom = "me"; }
  }

  if (!ref) definirReferenciaDaConsulta(null); // não herda o endereço da pergunta anterior
  const tipos = p.tipos.size ? p.tipos : new Set(ORDER);
  let list = LOCAIS.filter((r) => r.lat != null && tipos.has(r.t) &&
    (!p.pcd || r.acc?.adaptado || r.evidence?.accessibility_attributes?.adapted_equipment?.value) &&
    (!gratis || r.gratis) && (!luz || r.luz === true) && (!bom || norm(r.cons) === "bom") &&
    (!piso || norm(r.n).includes(piso.chave)));
  let raio = null;
  let totalNoDf = 0;
  let locaisNoDf = [];
  if (ref) {
    list = list.map((r) => ({ ...r, dist: km(ref.pos, [r.lat, r.lon]) })).sort((a, b) => a.dist - b.dist);
    raio = list.length && list[0].dist > 5 ? null : 5;
    const perto = raio ? list.filter((r) => r.dist <= raio) : list;
    list = (perto.length >= 3 ? perto : list).slice(0, 8);
  } else if (p.ras.length) {
    list = sortList(list.filter((r) => p.ras.includes(r.ra))).slice(0, 8);
  } else if (list.length <= 15) {
    list = sortList(list); // poucos locais no DF todo (ex.: Centros Olímpicos, paradesporto): mostra todos
  } else if (p.tipos.size && !p.endereco && !p.pertoDeMim) {
    locaisNoDf = sortList(list);
    totalNoDf = locaisNoDf.length;
    list = locaisNoDf.slice(0, 8);
  } else {
    list = [];
  }

  // O que foi entendido (transparência)
  const entendi = [
    p.tipos.size ? `<span>Tipo: <b>${esc(ORDER.filter((t) => p.tipos.has(t)).map((t) => TYPES[t].short).join(", "))}</b></span>` : `<span>Tipo: <b>todos</b></span>`,
    piso ? `<span>Piso: <b>${esc(piso.nome)}</b></span>` : "",
    p.raNome ? `<span>Região: <b>${esc(p.raNome)}</b>${p.bairro && norm(p.bairro) !== norm(p.raNome) ? ` (${esc(p.bairro)})` : ""}</span>` : "",
    p.endereco ? `<span>Endereço: <b>${esc(p.endereco.toUpperCase())}</b>${refFrom === "endereco" ? "" : " <em>(não localizado)</em>"}</span>` : "",
    refFrom === "me" ? "<span>Referência: <b>sua localização</b></span>" : "",
  ].filter(Boolean).join("");

  if (!list.length) {
    const dica = !p.raNome && !ref
      ? "Diga a região ou o endereço (ex.: “PEC na Ceilândia, QNN 12”) ou peça “perto de mim”."
      : "Não achei esse tipo de local com esses critérios. Tente outro tipo ou uma região vizinha.";
    box.innerHTML = `<div class="ask-understood">Entendi: ${entendi}</div><p>${dica}</p>`;
    box.hidden = false; status.textContent = ""; lastAnswerText = dica;
    // Sem resultado, o filtro de piso da pergunta anterior não fica preso ao mapa.
    if (PISOS.some((x) => x.nome === $("#f-q").value)) { $("#f-q").value = ""; update(); }
    return;
  }

  const oque = p.tipos.size ? ORDER.filter((t) => p.tipos.has(t)).map((t) => TYPES[t].short).join(", ") : "locais";
  const onde = ref ? (refFrom === "me" ? "perto de você" : `perto de ${ref.label}`) : p.raNome ? `em ${p.raNome}` : "no DF";
  const titulo = `${plural(totalNoDf || list.length, "opção", "opções")} de ${oque} ${onde}` + (ref ? (raio ? `, até ${raio} km, da mais próxima para a mais distante` : ", da mais próxima para a mais distante") : "");
  const from = ref && refFrom !== "me" ? ref.pos : null; // "minha localização": o app de rota usa o GPS na hora
  box.innerHTML = `
    <div class="ask-understood">Entendi: ${entendi}</div>
    <div class="ask-head"><h4>${esc(titulo)}</h4><button type="button" class="ask-speak" id="ask-speak">Ouvir resposta</button></div>
    ${totalNoDf ? `<p>Mostrando ${list.length} opções. Veja as demais no mapa ou indique uma região para refinar.</p>` : ""}
    <ol class="ask-list">${list.map((r) => `
      <li>
        <div class="ask-item-top"><b>${esc(r.n)}</b><span class="type-badge" style="background:${TYPES[r.t].color}">${TYPES[r.t].short}</span></div>
        <p class="meta">${[r.dist != null ? `${r.dist.toFixed(1).replace(".", ",")} km` : null, r.ra, r.end].filter(Boolean).map(esc).join(" · ")}${r.aprox ? " <em>(posição aproximada)</em>" : ""}</p>
        <div class="place-actions">${podeMarcarEncontro(r) ? `<button type="button" data-meeting-place="${esc(r.id)}">Marcar encontro</button>` : ""}<button type="button" data-ask-focus="${esc(r.id)}">Ver no mapa</button>${routeLinks(r, from)}</div>
      </li>`).join("")}
    </ol>
    <p class="src">Distância em linha reta. Dados do levantamento oficial (IDE-DF/SEL-DF): confirme no local antes de ir.</p>`;
  box.hidden = false;
  status.textContent = "";
  lastAnswerText = `${titulo}. ` + list.slice(0, 5).map((r, i) => `${i + 1}: ${r.n.replace("PEC – Ponto de Encontro Comunitário –", "PEC")}${r.dist != null ? `, a ${r.dist.toFixed(1).replace(".", ",")} quilômetros` : ""}.`).join(" ");

  // Sincroniza mapa e filtros com a resposta
  $$("#f-tipos input").forEach((i) => (i.checked = tipos.has(i.value)));
  $("#f-ra").value = ref ? "" : (p.ras[0] || "");
  $("#f-q").value = piso ? piso.nome : ""; // o mapa mostra os mesmos campos da lista
  $("#f-pcd").checked = p.pcd;
  $("#f-gratis").checked = gratis;
  $("#f-luz").checked = luz;
  $("#f-bom").checked = bom;
  if (ref) definirReferenciaDaConsulta(ref.pos);
  update();
  mostrarReferenciaDaConsulta(ref, totalNoDf ? locaisNoDf : list);
}

$("#ask-form").addEventListener("submit", (e) => { e.preventDefault(); ask($("#ask-q").value); });
$("#duv-form").addEventListener("submit", (e) => { e.preventDefault(); askDuvida($("#duv-q").value); });
// Exemplos de dúvidas que as fontes respondem bem: um clique preenche e pesquisa.
// Com um cartaz anexado, só preenche (a pergunta seria enviada junto da imagem).
$$(".duv-ex").forEach((b) => b.addEventListener("click", () => {
  if (duvPending) return;
  $("#duv-q").value = b.textContent;
  if (duvImage) { $("#duv-q").focus(); return; }
  askDuvida(b.textContent);
}));
$("#duv-q").addEventListener("input", syncDuvClear);
$("#duv-clear").addEventListener("click", clearDuvida);
$("#duv-attach").addEventListener("click", () => $("#duv-img").click());
$("#duv-img").addEventListener("change", (e) => setDuvImage(e.target.files[0]));
$("#duv-img-remove").addEventListener("click", () => {
  clearDuvImage();
  $("#duv-status").textContent = "Imagem removida.";
  $("#duv-attach").focus();
});
// Arrastar o arquivo para a caixa ou colar (Ctrl+V) uma imagem copiada.
(function setupDropAndPaste() {
  const zone = $("#pergunte-duvidas");
  const hasFile = (e) => [...(e.dataTransfer?.types || [])].includes("Files");
  zone.addEventListener("dragover", (e) => { if (hasFile(e)) { e.preventDefault(); zone.classList.add("drop-on"); } });
  zone.addEventListener("dragleave", (e) => { if (!zone.contains(e.relatedTarget)) zone.classList.remove("drop-on"); });
  zone.addEventListener("drop", (e) => {
    if (!hasFile(e)) return;
    e.preventDefault();
    zone.classList.remove("drop-on");
    setDuvImage(e.dataTransfer.files[0]);
  });
  $("#duv-q").addEventListener("paste", (e) => {
    const item = [...(e.clipboardData?.items || [])].find((i) => i.kind === "file" && i.type.startsWith("image/"));
    if (!item) return;
    e.preventDefault();
    setDuvImage(item.getAsFile());
  });
})();
document.addEventListener("pa:limpar-consulta", () => {
  askSeq++; // Uma resposta em andamento não preenche mais a caixa.
  askPending = false;
  $("#ask-q").value = "";
  $("#ask-status").textContent = "";
  $("#ask-answer").replaceChildren();
  $("#ask-answer").hidden = true;
  lastAnswerText = "";
  if ("speechSynthesis" in window) speechSynthesis.cancel();
});
$("#ask-q").addEventListener("input", syncClearSearch);
$$(".ask-ex").forEach((b) => b.addEventListener("click", () => { $("#ask-q").value = b.textContent; ask(b.textContent); }));
$("#ask-answer").addEventListener("click", (e) => {
  const id = e.target.dataset && e.target.dataset.askFocus;
  if (id) return focusPlace(id);
  if (e.target.id === "ask-speak") {
    if (!("speechSynthesis" in window)) { e.target.textContent = "Leitura em voz indisponível"; return; }
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(lastAnswerText);
    u.lang = "pt-BR";
    speechSynthesis.speak(u);
  }
});

// Ditado por voz (Web Speech API). Sem suporte: orienta a digitar.
// Usado na busca do mapa e na barra de dúvidas; ao terminar de falar, envia a pergunta.
function setupMic(btn, input, status, ask, palavra = "pergunta") {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) {
    btn.addEventListener("click", () => { status.textContent = `Seu navegador não tem ditado por voz. Use Chrome, Edge ou Safari, ou digite a ${palavra}.`; });
    return;
  }
  const rec = new SR();
  rec.lang = "pt-BR"; rec.interimResults = true; rec.maxAlternatives = 1; rec.continuous = false;
  let listening = false, finalText = "";
  const setOn = (on) => { listening = on; btn.classList.toggle("on", on); btn.setAttribute("aria-pressed", on); btn.setAttribute("aria-label", on ? "Parar de gravar" : `Falar a ${palavra} (gravar áudio)`); };
  btn.addEventListener("click", () => {
    if (listening) { rec.stop(); return; }
    finalText = ""; input.value = "";
    try { rec.start(); } catch { /* já iniciado */ }
  });
  rec.onstart = () => { setOn(true); status.textContent = `Ouvindo… fale sua ${palavra}. Toque no microfone de novo para parar.`; };
  rec.onresult = (ev) => {
    let interim = "";
    for (let i = ev.resultIndex; i < ev.results.length; i++) {
      const tr = ev.results[i][0].transcript;
      if (ev.results[i].isFinal) finalText += tr; else interim += tr;
    }
    input.value = (finalText + interim).trim();
  };
  rec.onerror = (ev) => {
    setOn(false);
    status.textContent = ev.error === "not-allowed" || ev.error === "service-not-allowed"
      ? "Permissão do microfone negada. Libere o microfone no navegador ou digite a pergunta."
      : ev.error === "no-speech" ? "Não ouvi nada. Tente de novo, mais perto do microfone." : `Não consegui usar o ditado agora. Digite a ${palavra}.`;
  };
  rec.onend = () => {
    const was = listening; setOn(false);
    if (was && input.value.trim()) { status.textContent = `Você disse: “${input.value.trim()}”`; ask(input.value); }
    else if (was && !status.textContent.startsWith("Não")) status.textContent = "";
  };
}
setupMic($("#ask-mic"), $("#ask-q"), $("#ask-status"), (texto) => ask(texto));
setupMic($("#duv-mic"), $("#duv-q"), $("#duv-status"), () => $("#duv-form").requestSubmit(), "dúvida");


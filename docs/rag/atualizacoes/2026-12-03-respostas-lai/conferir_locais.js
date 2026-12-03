// Confere locais citados em documentos oficiais contra os dados do mapa (site/data/locais.js):
// endereço e RA do mapa x documento, e se o pino cai dentro da RA (site/data/seguranca-ras.js).
// Uso: node docs/rag/atualizacoes/2026-12-03-respostas-lai/conferir_locais.js . docs/rag/atualizacoes/2026-12-03-respostas-lai/locais_conferidos.json
const fs = require("fs");
const raiz = process.argv[2];
const window = {};
eval(fs.readFileSync(`${raiz}/site/data/locais.js`, "utf8"));
const locais = window.PA_LOCAIS;
eval(fs.readFileSync(`${raiz}/site/data/seguranca-ras.js`, "utf8"));
const ras = window.PA_SEGURANCA_RAS.features;
const semAcento = (s) => (s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

function dentro([x, y], anel) {
  let ok = false;
  for (let i = 0, j = anel.length - 1; i < anel.length; j = i++) {
    const [xi, yi] = anel[i], [xj, yj] = anel[j];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) ok = !ok;
  }
  return ok;
}
function raDoPonto(lon, lat) {
  for (const f of ras) {
    const g = f.geometry;
    const polis = g.type === "Polygon" ? [g.coordinates] : g.coordinates;
    if (polis.some((p) => dentro([lon, lat], p[0]))) return f.properties.nome;
  }
  return "(fora de todas as RAs)";
}

// [nome no despacho, regex para achar no mapa, RA do despacho, endereço do despacho]
const alvos = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const saida = [];
for (const [nome, padrao, raDespacho, endDespacho] of alvos) {
  const re = new RegExp(padrao, "i");
  const achados = locais.filter((l) => re.test(semAcento(l.n)));
  if (!achados.length) { saida.push({ nome, raDespacho, endDespacho, situacao: "NAO ESTA NO MAPA" }); continue; }
  for (const l of achados) {
    const raPino = raDoPonto(l.lon, l.lat);
    const ok = (a, b) => semAcento(a).includes(semAcento(b).split(/[ /]/)[0]) || semAcento(b).includes(semAcento(a).split(/[ /]/)[0]);
    saida.push({
      nome, noMapa: l.n, id: l.id, raMapa: l.ra, raDespacho, raDoPino: raPino,
      raConfere: ok(l.ra, raDespacho), pinoNaRa: ok(raPino, raDespacho),
      endMapa: l.end, endDespacho, aproximado: !!l.aprox, lat: l.lat, lon: l.lon, fonte: l.fonte,
    });
  }
}
console.log(JSON.stringify(saida, null, 1));

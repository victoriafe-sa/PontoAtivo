import fs from "node:fs";
import vm from "node:vm";
// O mapa publicado fica em site/; esta ferramenta mora em curadoria/ferramentas/.
const base = new URL("../../site/", import.meta.url);
const scope = {window: {}};
vm.runInNewContext(fs.readFileSync(new URL("data/locais.js", base), "utf8"), scope);
const unique = new Map();
// Encontros esportivos são para maiores de 18 anos: parquinhos ficam só no mapa.
for (const {id, n, ra, ownership} of scope.window.PA_LOCAIS.filter((p) => p.t !== "parquinho")) {
  const place = {id, nome: n, regiao: ra || "", ownership: ["public", "private", "social"].includes(ownership) ? ownership : "unknown"};
  if (unique.has(id) && JSON.stringify(unique.get(id)) !== JSON.stringify(place)) {
    throw new Error("ID associado a locais diferentes: " + id);
  }
  unique.set(id, place);
}
const places = [...unique.values()];
fs.writeFileSync(new URL("data/locais-encontros.json", base), JSON.stringify(places, null, 2) + "\n");
const semClassificacao = places.filter((place) => place.ownership === "unknown").length;
console.log(`${places.length} locais exportados. ${semClassificacao} sem classificação.`);

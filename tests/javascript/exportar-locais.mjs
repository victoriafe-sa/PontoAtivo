import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {mkdtempSync, mkdirSync, readFileSync, rmSync, copyFileSync, writeFileSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {test} from "node:test";

test("classificação desconhecida não se torna pública no catálogo da agenda", () => {
  const dir = mkdtempSync(join(tmpdir(), "pontoativo-exportacao-"));
  try {
    mkdirSync(join(dir, "curadoria", "ferramentas"), {recursive: true});
    mkdirSync(join(dir, "site", "data"), {recursive: true});
    copyFileSync(new URL("../../curadoria/ferramentas/exportar-locais-encontros.mjs", import.meta.url),
      join(dir, "curadoria", "ferramentas", "exportar.mjs"));
    writeFileSync(join(dir, "site", "data", "locais.js"), `window.PA_LOCAIS = ${JSON.stringify([
      {id: "sem", n: "Sem informação", ra: "DF", t: "quadra"},
      {id: "erro", n: "Inválido", ra: "DF", t: "quadra", ownership: "outro"},
      {id: "pub", n: "Público", ra: "DF", t: "quadra", ownership: "public"},
      {id: "play", n: "Parquinho", ra: "DF", t: "parquinho", ownership: "public"},
    ])};`);
    const output = execFileSync(process.execPath, [join(dir, "curadoria", "ferramentas", "exportar.mjs")], {encoding: "utf8"});
    const result = JSON.parse(readFileSync(join(dir, "site", "data", "locais-encontros.json"), "utf8"));
    assert.match(output, /3 locais exportados\. 2 sem classificação\./);
    assert.deepEqual(result.map((place) => [place.id, place.ownership]),
      [["sem", "unknown"], ["erro", "unknown"], ["pub", "public"]]);
  } finally {
    rmSync(dir, {recursive: true, force: true});
  }
});

import assert from "node:assert/strict";
import {test} from "node:test";
import {km, norm} from "../../site/mapa-util.mjs";

test("normaliza acentos para os filtros e o chat", () => {
  assert.equal(norm("CEILÂNDIA"), "ceilandia");
  assert.equal(norm(""), "");
});

test("ordena por distância real ao ponto de referência", () => {
  const brasilia = [-15.79, -47.88];
  assert.equal(km(brasilia, brasilia), 0);
  const perto = km(brasilia, [-15.80, -47.88]);
  const longe = km(brasilia, [-15.82, -47.88]);
  assert.ok(Math.abs(perto - 1.11) < 0.01);
  assert.ok(longe > perto);
});

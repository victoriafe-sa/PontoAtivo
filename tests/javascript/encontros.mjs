import assert from "node:assert/strict";
import {test} from "node:test";
import {montarPublicacao} from "../../site/encontros-util.mjs";

const horario = {data_inicio: "2030-12-08", hora_inicio: "10:30", local_id: "campo"};

test("envia horário de Brasília e confirmação booleana sem capacidade para dupla", () => {
  assert.deepEqual(montarPublicacao({...horario, formato: "dupla", confirma_local_publico: "on"}, true), {
    local_id: "campo", formato: "dupla", confirma_local_publico: true, inicio: "2030-12-08T10:30:00-03:00",
  });
});

test("converte a capacidade do grupo em número e preserva o formulário original", () => {
  const fields = {...horario, formato: "grupo", capacidade: "10"};
  assert.equal(montarPublicacao(fields, false).capacidade, 10);
  assert.equal(fields.capacidade, "10");
});

export function montarPublicacao({data_inicio, hora_inicio, ...campos}, confirmaLocalPublico) {
  campos.confirma_local_publico = confirmaLocalPublico;
  campos.inicio = `${data_inicio}T${hora_inicio}:00-03:00`;
  if (campos.capacidade) campos.capacidade = Number(campos.capacidade);
  return campos;
}

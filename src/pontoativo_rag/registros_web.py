"""Rastreia execuções dos agentes iniciadas pela aplicação web."""

from contextvars import ContextVar
from datetime import datetime, timezone
from functools import wraps
import json
import logging
from time import perf_counter
from uuid import uuid4


_execucao = ContextVar("registro_web", default=None)


def registrar(evento):
    atual = _execucao.get()
    if atual is None:
        return
    registro, inicio = atual
    etapa = {"etapa": evento["etapa"], "apos_segundos": round(perf_counter() - inicio, 3)}
    for chave in ("modelo", "modo", "rodada", "aprovado", "segundos", "motivo"):
        if chave in evento:
            etapa[chave] = evento[chave]
    if "erro" in evento:
        etapa["falha"] = True
    if "parecer" in evento:
        etapa["aprovado"] = evento["parecer"].get("aprovado")
        # Só os nomes dos critérios: o texto da resposta fica fora do registro.
        reprovados = sorted({p["criterio"] for p in evento["parecer"].get("problemas", [])})
        if reprovados:
            etapa["criterios_reprovados"] = reprovados
    if "resultado" in evento:
        resultado = evento["resultado"]
        etapa["segundos"] = resultado["segundos"]
        etapa["fontes"] = [
            {**trecho["fonte"], "chunk_id": trecho["chunk_id"]}
            for trecho in resultado["trechos"]
        ]
    registro["etapas"].append(etapa)


def registrar_web(fluxo):
    def decorar(metodo):
        @wraps(metodo)
        def executar(self, *args, **kwargs):
            pasta = self.settings.data_dir / "registros-agentes"
            id_execucao = uuid4().hex
            inicio = perf_counter()
            registro = {
                "id": id_execucao, "fluxo": fluxo, "data": datetime.now(timezone.utc).isoformat(),
                "etapas": [],
            }
            token = _execucao.set((registro, inicio))
            try:
                resposta = metodo(self, *args, **kwargs)
                registro["resultado"] = resposta["modo"]
                if fluxo == "documental":
                    registro["fontes"] = [
                        {chave: valor for chave, valor in fonte.items() if chave != "trecho"}
                        for fonte in resposta["fontes"]
                    ]
                else:
                    registro["fontes"] = ["I1"]
                return {**resposta, "execucao_id": id_execucao}
            except (Exception, SystemExit) as erro:
                registro["resultado"] = "erro"
                registro["erro"] = type(erro).__name__
                raise
            finally:
                _execucao.reset(token)
                registro["segundos"] = round(perf_counter() - inicio, 3)
                try:
                    pasta.mkdir(parents=True, exist_ok=True)
                    temporario = pasta / f"{id_execucao}.tmp"
                    temporario.write_text(json.dumps(registro, ensure_ascii=False), encoding="utf-8")
                    temporario.replace(pasta / f"{id_execucao}.json")
                except OSError:
                    logging.getLogger(__name__).exception("Falha ao gravar execução %s", id_execucao)

        return executar

    return decorar

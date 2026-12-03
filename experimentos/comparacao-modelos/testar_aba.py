"""Teste curto pela entrada da aba Dúvidas, com evidências fixas da issue 51.

Uso: python testar_aba.py {groq,qwen,gemini}
Cada linha de saída é o resultado de um usuário do mesmo chat.
"""

import argparse
import json
import os

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier, local
from time import perf_counter

from comparar import CASOS, PesquisaFixa, carregar_contextos
from pontoativo_rag.agentes.coordenador import FluxoDocumental
from pontoativo_rag.agentes.validacao import AgenteValidacao
from pontoativo_rag.chat import Chat
from pontoativo_rag.configuracao import Settings
from pontoativo_rag.clientes_llm import GeminiClient
from pontoativo_rag.recursos import controlar_cliente, criar_cliente


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modelo", choices=("groq", "qwen", "gemini"))
    parser.add_argument("--retry-503", action="store_true", help="Repetir uma vez após 503 no Gemini")
    args = parser.parse_args()
    config = replace(
        Settings.from_env(), llm_provider="ollama" if args.modelo == "qwen" else "groq",
        ollama_model="qwen3:8b", llm_api_model="openai/gpt-oss-120b",
        llm_api_url="https://api.groq.com/openai/v1",
    )
    contextos = carregar_contextos()
    estado = local()
    perguntas = {k: CASOS[k] for k in ("clara", "sem_informacao")}
    if args.modelo == "gemini":
        chave = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not chave:
            parser.error("Configure GEMINI_API_KEY no .env local.")
        perguntas["matricula"] = "Como faço matrícula nos Centros Olímpicos e Paralímpicos?"
        config = replace(config, llm_simultaneas=3, llm_api_model="gemini-3.5-flash-lite")
    largada = Barrier(len(perguntas))

    class PesquisaPorUsuario:
        def pesquisar(self, *args, **kwargs):
            return estado.busca.pesquisar(*args, **kwargs)

    chat = Chat(config)
    registrar_retry = (lambda registro: estado.retries.append(registro)) if args.retry_503 else None
    cliente = (controlar_cliente(GeminiClient(chave, config, retry_503=args.retry_503, registrar_retry=registrar_retry), config)
               if args.modelo == "gemini" else criar_cliente(config, num_predict=1600))
    chat.pipeline = FluxoDocumental(
        PesquisaPorUsuario(), cliente, validacao=AgenteValidacao(cliente),
        orcamento_segundos=config.ollama_timeout_seconds,
    )
    cliente.cliente.http.event_hooks["response"].append(
        lambda resposta: estado.http.append(resposta.status_code)
    )

    def perguntar(caso):
        pergunta = perguntas[caso]
        estado.busca = PesquisaFixa(contextos[pergunta])
        estado.http = []
        estado.retries = []
        largada.wait(timeout=15)
        inicio = perf_counter()
        resultado = chat.answer(pergunta, foco="duvidas")
        return {
            "caso": caso, "modelo": cliente.model, "simultaneas_config": config.llm_simultaneas,
            "tempo_s": round(perf_counter() - inicio, 2), "http": estado.http,
            "retries_503": estado.retries, "modo": resultado["modo"], "resposta": resultado["resposta"],
        }

    try:
        with ThreadPoolExecutor(len(perguntas)) as pool:
            for resultado in pool.map(perguntar, perguntas):
                print(json.dumps(resultado, ensure_ascii=False), flush=True)
    finally:
        chat.close()


if __name__ == "__main__":
    main()

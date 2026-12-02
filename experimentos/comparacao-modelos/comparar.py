"""Repete a comparação da issue #51 com os trechos da rodada anterior."""

import argparse
import json
from dataclasses import replace
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import httpx

from pontoativo_rag.agentes.coordenador import FluxoDocumental
from pontoativo_rag.agentes.validacao import AgenteValidacao
from pontoativo_rag.configuracao import Settings
from pontoativo_rag.recuperacao import RetrievedChunk
from pontoativo_rag.recursos import criar_cliente
from pontoativo_rag.rotas import run_model

HISTORICO = Path(__file__).with_name("2026-12-01.jsonl")
CASOS = {
    "clara": "Como começar no esporte paralímpico?",
    "sem_informacao": "Como começar a correr?",
    "ambigua": "É acessível?",
}


class PesquisaFixa:
    def __init__(self, trechos):
        self.trechos = trechos
        self.chunks = [
            RetrievedChunk(
                chunk_id=t["chunk_id"], source_id=t["fonte"]["id"],
                title=t["fonte"]["titulo"], institution=t["fonte"]["instituicao"],
                location=t["fonte"]["url"], text=t["texto"],
                distance=t["distancia"], matched_segments=1,
                section=t["fonte"]["secao"], administrative_region=t["fonte"]["regiao"],
                freshness_status=t["fonte"]["atualidade"], entity_key=t["entidade"],
                filter_metadata_missing=t["metadado_filtro_ausente"],
            )
            for t in trechos
        ]
        self.primeira_busca = True

    def pesquisar(self, acao, *, top_k=None, filtros=None):
        trechos, chunks = (self.trechos, self.chunks) if self.primeira_busca else ([], [])
        self.primeira_busca = False
        return {
            "agente": "pesquisa", "acao": acao, "trechos": trechos,
            "status": "encontrado" if trechos else "sem_evidencia",
        }, chunks


def carregar_contextos():
    contextos = {}
    for linha in HISTORICO.read_text(encoding="utf-8").splitlines():
        registro = json.loads(linha)
        resultado = next(e["resultado"] for e in registro["eventos"]
                         if e["etapa"] == "pesquisa_para_analise")
        trechos = resultado["trechos"]
        if contextos.setdefault(registro["pergunta"], trechos) != trechos:
            raise ValueError("A rodada anterior divergiu nos trechos iniciais.")
    return contextos


def medir(caso, pergunta, trechos, config):
    cliente = criar_cliente(config, num_predict=max(1600, config.ollama_num_predict))
    eventos, chamadas = [], []
    post = httpx.post

    def registrar_post(*args, **kwargs):
        inicio = perf_counter()
        try:
            resposta = post(*args, **kwargs)
        except httpx.HTTPError as erro:
            chamadas.append({"erro": type(erro).__name__, "segundos": perf_counter() - inicio})
            raise
        chamadas.append({"status": resposta.status_code, "segundos": perf_counter() - inicio})
        return resposta

    fluxo = FluxoDocumental(
        PesquisaFixa(trechos), cliente, orcamento_segundos=config.ollama_timeout_seconds,
        validacao=AgenteValidacao(cliente), registrar=eventos.append,
    )
    inicio = perf_counter()
    with patch.object(httpx, "post", registrar_post):
        resposta, _ = fluxo.responder(pergunta)
    pareceres = [e["parecer"] for e in eventos if "parecer" in e]
    return {
        "caso": caso, "pergunta": pergunta, "provedor": config.llm_provider,
        "modelo": cliente.model, "tempo_total_s": round(perf_counter() - inicio, 2),
        "orcamento_s": config.ollama_timeout_seconds,
        "modo": resposta.mode, "resposta": resposta.answer,
        "abstencao": resposta.model_abstained,
        "aprovada": any(p["aprovado"] for p in pareceres),
        "fontes_citadas": [c.source_id for c in resposta.cited],
        "pareceres": pareceres,
        "erros_de_validacao": [
            e["erro"] for e in eventos
            if e["etapa"] in {"validacao", "validacao_formato"} and "erro" in e
        ],
        "trechos": [t["chunk_id"] for t in trechos], "http": chamadas,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provedor", choices=("ollama", "groq", "ambos"), default="ambos")
    parser.add_argument("--caso", choices=CASOS, action="append")
    parser.add_argument("--modelo-gemma")
    parser.add_argument("--saida", type=Path, required=True)
    args = parser.parse_args()

    config = Settings.from_env()
    provedores = ("ollama", "groq") if args.provedor == "ambos" else (args.provedor,)
    if "groq" in provedores and not config.llm_api_key:
        parser.error("Configure PONTOATIVO_LLM_API_KEY no ambiente local para testar o Groq.")
    config_groq = replace(
        config, llm_provider="groq",
        llm_api_url="https://api.groq.com/openai/v1",
        llm_api_model="openai/gpt-oss-120b",
    )
    config_local = replace(
        config, llm_provider="ollama",
        ollama_model=args.modelo_gemma or config.ollama_model,
    )
    contextos = carregar_contextos()

    with args.saida.open("x", encoding="utf-8") as saida:
        def salvar(registro):
            linha = json.dumps(registro, ensure_ascii=False)
            print(linha, flush=True)
            saida.write(linha + "\n")
            saida.flush()

        if "ollama" in provedores:
            from pontoativo_rag.web import Chat

            mapa_config = replace(config_local, ollama_map_model=config_local.ollama_model)
            mapa = run_model(Chat(mapa_config), [
                {"id": "mapa", "pergunta": "quadra no Gama", "rota": "mapa"},
            ])
            salvar({"caso": "mapa", "modelo": mapa_config.map_model, **mapa})
        for caso in args.caso or CASOS:
            pergunta = CASOS[caso]
            trechos = contextos[pergunta]
            for provedor in provedores:
                cfg = config_local if provedor == "ollama" else config_groq
                salvar(medir(caso, pergunta, trechos, cfg))


if __name__ == "__main__":
    main()

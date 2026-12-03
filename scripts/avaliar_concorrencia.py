"""Mede usuários simultâneos pela API real, incluindo a fila compartilhada.

Uso: python scripts/avaliar_concorrencia.py --usuarios 3 --rodadas 3
Execute explicitamente com o servidor iniciado. Pode consumir cota do provedor.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from statistics import median
from threading import Barrier
from time import perf_counter

import httpx

PERGUNTAS = (
    'Como começar no esporte paralímpico?',
    'Como começar a correr?',
    'É acessível?',
)


def medir(url, pergunta, barreira):
    barreira.wait(timeout=10)
    inicio = perf_counter()
    try:
        with httpx.Client(timeout=240) as cliente:
            resposta = cliente.post(url + '/api/perguntar',
                                   json={'pergunta': pergunta, 'foco': 'duvidas'})
            dados = resposta.json()
        return {'segundos': perf_counter() - inicio, 'http': resposta.status_code,
                'modo': dados.get('modo'), 'erro': dados.get('erro'),
                'resposta': dados.get('resposta')}
    except (httpx.HTTPError, ValueError) as erro:
        return {'segundos': perf_counter() - inicio, 'erro': type(erro).__name__}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:8766')
    parser.add_argument('--usuarios', type=int, default=3)
    parser.add_argument('--rodadas', type=int, default=3)
    args = parser.parse_args()
    if not 1 <= args.usuarios <= 50 or not 1 <= args.rodadas <= 100:
        parser.error('Use 1–50 usuários e 1–100 rodadas.')
    resultados = []
    for rodada in range(args.rodadas):
        barreira = Barrier(args.usuarios)
        with ThreadPoolExecutor(args.usuarios) as pool:
            futuros = [pool.submit(medir, args.url.rstrip('/'), PERGUNTAS[i % len(PERGUNTAS)], barreira)
                       for i in range(args.usuarios)]
            for i, futuro in enumerate(futuros):
                resultado = {'rodada': rodada + 1, 'usuario': i + 1, **futuro.result()}
                resultados.append(resultado)
                print(json.dumps(resultado, ensure_ascii=False), flush=True)
    tempos = sorted(r['segundos'] for r in resultados)
    from math import ceil
    print(json.dumps({'resumo': {'consultas': len(resultados), 'p50_s': median(tempos),
                                'p95_s': tempos[ceil(.95 * len(tempos)) - 1],
                                'modos': {modo: sum(r.get('modo') == modo for r in resultados)
                                          for modo in ('rag', 'esclarecimento', 'abstencao',
                                                       'recuperacao_sem_geracao')},
                                'falhas_http_ou_transporte': sum(r.get('http') != 200 for r in resultados)}},
                     ensure_ascii=False))


if __name__ == '__main__':
    main()

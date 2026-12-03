from concurrent.futures import ThreadPoolExecutor
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from pontoativo_rag.execucao import Admissao, ClienteControlado, Orcamento, consulta
from pontoativo_rag.geracao import LLMUnavailable


def test_fila_cheia_e_vaga_liberada_apos_erro():
    admissao = Admissao(1, 0)
    with pytest.raises(RuntimeError):
        with admissao.entrar(Orcamento()):
            with pytest.raises(LLMUnavailable, match='cheia'):
                with admissao.entrar(Orcamento()):
                    pytest.fail('fila não limitada')
            raise RuntimeError('inferência falhou')
    with admissao.entrar(Orcamento()):
        pass


def test_timeout_na_fila_nao_vaza_capacidade():
    admissao = Admissao(1, 1)
    with admissao.entrar(Orcamento()):
        with pytest.raises(LLMUnavailable, match='fila'):
            with admissao.entrar(Orcamento(segundos=.01)):
                pytest.fail('não deve entrar')
    with admissao.entrar(Orcamento()):
        pass


def test_clientes_do_mesmo_endpoint_compartilham_limite():
    entrou, liberar = Event(), Event()
    def inferir(*args, **kwargs):
        entrou.set()
        assert liberar.wait(2)
        return 'ok'
    raw = SimpleNamespace(base_url='http://teste-compartilhado', model='m',
                          timeout_seconds=2, complete=inferir)
    a, b = ClienteControlado(raw, fila=0), ClienteControlado(raw, fila=0)
    with ThreadPoolExecutor(1) as pool:
        futuro = pool.submit(a.complete, 's', 'u')
        try:
            assert entrou.wait(2)
            with pytest.raises(LLMUnavailable, match='cheia'):
                b.complete('s', 'u')
        finally:
            liberar.set()
        assert futuro.result() == 'ok'


def test_limite_global_e_contexto_recusado_antes_de_enviar():
    raw = SimpleNamespace(base_url='http://teste-orcamento', model='m',
                          timeout_seconds=2, complete=Mock(return_value='ok'))
    cliente = ClienteControlado(raw)
    with consulta(max_chamadas=1):
        assert cliente.complete('s', 'u') == 'ok'
        with pytest.raises(LLMUnavailable, match='chamadas'):
            cliente.complete('s', 'u')
    with consulta(max_caracteres=2):
        with pytest.raises(LLMUnavailable, match='Contexto'):
            cliente.complete('s', 'texto')
    assert raw.complete.call_count == 1
    assert 0 < raw.complete.call_args.kwargs['timeout_seconds'] <= 180

"""Orçamento por consulta e admissão limitada por endpoint de inferência.

O prazo impede novas chamadas após expirar; não promete cancelar uma inferência
já recebida pelo servidor. Cada processo mantém sua própria fila.
"""
import logging
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from threading import BoundedSemaphore, Lock
from time import monotonic

from . import metricas
from .clientes_llm import LLMUnavailable


@dataclass
class Orcamento:
    segundos: float = 180
    max_chamadas: int = 8
    max_caracteres: int = 24000
    prazo: float = field(init=False)
    chamadas: int = 0
    espera_segundos: float = 0

    def __post_init__(self):
        if min(self.segundos, self.max_chamadas, self.max_caracteres) <= 0:
            raise ValueError('Limites de execução devem ser positivos.')
        self.prazo = monotonic() + self.segundos

    def restante(self):
        restante = self.prazo - monotonic()
        if restante <= 0:
            raise LLMUnavailable('Orçamento de execução esgotado')
        return restante

    def reservar(self, system, user):
        self.restante()
        if self.chamadas >= self.max_chamadas:
            raise LLMUnavailable('Limite de chamadas atingido')
        # Limite conservador em caracteres, não uma contagem de tokens.
        # Recusar é preferível a cortar evidências silenciosamente.
        if len(system) + len(user) > self.max_caracteres:
            raise LLMUnavailable('Contexto excede o orçamento configurado')
        self.chamadas += 1


_atual: ContextVar[Orcamento | None] = ContextVar('orcamento_consulta', default=None)


@contextmanager
def consulta(*, segundos=180, max_chamadas=8, max_caracteres=24000):
    existente = _atual.get()
    if existente is not None:
        yield existente
        return
    valor = Orcamento(segundos, max_chamadas, max_caracteres)
    token = _atual.set(valor)
    try:
        yield valor
    finally:
        logging.getLogger(__name__).info(
            "consulta chamadas=%d espera=%.3f duracao=%.3f",
            valor.chamadas, valor.espera_segundos,
            monotonic() - (valor.prazo - valor.segundos),
        )
        _atual.reset(token)


class Admissao:
    def __init__(self, simultaneas=1, fila=4):
        self.vagas = BoundedSemaphore(simultaneas)
        self.capacidade = BoundedSemaphore(simultaneas + fila)

    @contextmanager
    def entrar(self, orcamento):
        if not self.capacidade.acquire(blocking=False):
            raise LLMUnavailable('Fila de inferência cheia')
        adquirido = False
        inicio = monotonic()
        try:
            adquirido = self.vagas.acquire(timeout=orcamento.restante())
            orcamento.espera_segundos += monotonic() - inicio
            if not adquirido:
                raise LLMUnavailable('Prazo esgotado na fila de inferência')
            orcamento.restante()
            yield
        finally:
            if adquirido:
                self.vagas.release()
            self.capacidade.release()


_admissoes: dict[tuple[str, int, int], Admissao] = {}
_lock = Lock()


def admissao(endpoint, simultaneas=1, fila=4):
    with _lock:
        chave = (endpoint.rstrip('/'), simultaneas, fila)
        return _admissoes.setdefault(chave, Admissao(simultaneas, fila))


class ClienteControlado:
    def __init__(self, cliente, *, simultaneas=1, fila=4, max_caracteres=24000):
        self.cliente = cliente
        self.model = cliente.model
        self.limite = admissao(cliente.base_url, simultaneas, fila)
        self.max_caracteres = max_caracteres
        self.provedor = metricas.provedor_de(cliente)
        for resultado in ("ok", "erro"):
            metricas.IA_CHAMADAS.iniciar(self.provedor, resultado)
        metricas.IA_TEMPO.iniciar(self.provedor)
        metricas.FILA_TEMPO.iniciar(self.provedor)

    def close(self):
        self.cliente.close()

    def complete(self, system, user, **kwargs):
        resultado = "erro"
        try:
            resposta = self._completar(system, user, **kwargs)
            resultado = "ok"
            return resposta
        finally:
            metricas.IA_CHAMADAS.contar(self.provedor, resultado)

    def _completar(self, system, user, **kwargs):
        with consulta(segundos=self.cliente.timeout_seconds,
                      max_caracteres=self.max_caracteres) as orcamento:
            orcamento.reservar(system, user)
            espera_anterior = orcamento.espera_segundos
            with self.limite.entrar(orcamento):
                metricas.FILA_TEMPO.observar(orcamento.espera_segundos - espera_anterior, self.provedor)
                kwargs['timeout_seconds'] = min(
                    kwargs.get('timeout_seconds') or orcamento.restante(),
                    orcamento.restante(),
                )
                with metricas.IA_TEMPO.medir(self.provedor):
                    resposta = self.cliente.complete(system, user, **kwargs)
                orcamento.restante()
                return resposta


def limitar_consulta(funcao):
    """Compartilha orçamento entre etapas, inclusive em chamadas aninhadas."""
    from functools import wraps

    @wraps(funcao)
    def executar(self, *args, **kwargs):
        settings = getattr(self, 'settings', None)
        with consulta(
            segundos=getattr(settings, 'ollama_timeout_seconds',
                             getattr(self, 'orcamento_segundos', 180)),
            max_chamadas=getattr(settings, 'llm_max_chamadas', getattr(self, 'max_chamadas', 8)),
            max_caracteres=getattr(settings, 'llm_max_caracteres', getattr(self, 'max_caracteres', 24000)),
        ):
            return funcao(self, *args, **kwargs)
    return executar


class ClienteOrcamento:
    """Aplica o orçamento também a clientes injetados fora da fábrica."""
    def __init__(self, cliente, orcamento):
        self.cliente = cliente
        self.model = cliente.model
        self.orcamento = orcamento

    def complete(self, system, user, **kwargs):
        if not isinstance(self.cliente, ClienteControlado):
            self.orcamento.reservar(system, user)
        kwargs['timeout_seconds'] = min(
            kwargs.get('timeout_seconds') or self.orcamento.restante(),
            self.orcamento.restante(),
        )
        resposta = self.cliente.complete(system, user, **kwargs)
        self.orcamento.restante()
        return resposta

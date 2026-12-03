"""Limite de pedidos por IP nas rotas que custam caro (modelos e serviços com cota).

Fica na memória do processo: basta para um único servidor (como um App Service
B1 da Azure). Com várias instâncias, cada uma conta os seus pedidos.
"""
import math
import time
from threading import Lock

from .persistencia import ApiError


class Limite:
    """No máximo `maximo` pedidos por IP a cada `janela` segundos e `global_max` no total
    a cada `global_janela` segundos."""

    def __init__(self, maximo, janela, mensagem, global_max=None, global_janela=None, relogio=time.monotonic):
        self.maximo = maximo
        self.janela = janela
        self.mensagem = mensagem
        self.global_max = global_max
        self.global_janela = global_janela or janela
        self.relogio = relogio
        self.pedidos: dict[str, list[float]] = {}
        self.todos: list[float] = []
        self.lock = Lock()

    def conferir(self, ip):
        agora = self.relogio()
        corte = agora - self.janela
        with self.lock:
            # Limpa IPs antigos de vez em quando, para a memória não crescer sem fim.
            if len(self.pedidos) > 5000:
                self.pedidos = {k: v for k, v in self.pedidos.items() if v and v[-1] > corte}
            lista = [t for t in self.pedidos.get(ip, []) if t > corte]
            corte_global = agora - self.global_janela
            self.todos = [t for t in self.todos if t > corte_global]
            if len(lista) >= self.maximo:
                espera = lista[0] - corte
            elif self.global_max is not None and len(self.todos) >= self.global_max:
                espera = self.todos[0] - corte_global
            else:
                lista.append(agora)
                self.todos.append(agora)
                self.pedidos[ip] = lista
                return
            self.pedidos[ip] = lista
        erro = ApiError(429, self.mensagem)
        erro.retry_after = max(1, math.ceil(espera))
        raise erro


def limites_padrao():
    """Valores do piloto: folgados para uma sala de aula inteira atrás do mesmo Wi-Fi
    (mesmo IP), apertados para um script que repete pedidos sem parar."""
    return {
        "perguntar": Limite(40, 60, "Muitas perguntas seguidas desta rede. Aguarde um minuto e tente de novo."),
        "imagem": Limite(20, 600, "Muitos cartazes enviados desta rede. Aguarde alguns minutos e tente de novo."),
        # A chave gratuita do openrouteservice tem cota de 2.000 rotas por dia: o total do
        # servidor para em 1.800 em 24 horas, com folga.
        "rota": Limite(60, 600, "Muitas rotas pedidas desta rede. Aguarde alguns minutos e tente de novo.",
                       global_max=1800, global_janela=24 * 3600),
        "clima": Limite(120, 60, "Muitas consultas de clima desta rede. Aguarde um minuto e tente de novo."),
        "conta": Limite(20, 3600, "Muitas contas criadas a partir desta rede. Tente de novo mais tarde."),
    }

"""Métricas do PontoAtivo no formato do Prometheus, sem dependências.

Só números e rótulos de listas fixas: nunca o texto das perguntas, IPs, contas ou
localização. Ficam em uma porta própria, só local (PONTOATIVO_METRICAS_PORTA), para
não aparecerem no endereço público do site.
"""
from bisect import bisect_left
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import product
from threading import Lock, Thread
from time import perf_counter

FAIXAS = (0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 20, 30, 60, 120, 180)
_lock = Lock()
_todas: list = []


def _texto_rotulos(nomes, valores):
    pares = []
    for nome, valor in zip(nomes, valores):
        valor = str(valor).replace("\\", r"\\").replace('"', r'\"').replace("\n", r"\n")
        pares.append(f'{nome}="{valor}"')
    return "{" + ",".join(pares) + "}" if pares else ""


class _Metrica:
    def __init__(self, nome, ajuda, rotulos=(), iniciais=()):
        self.nome, self.ajuda, self.rotulos = nome, ajuda, tuple(rotulos)
        self.series: dict = {}
        _todas.append(self)
        # Séries conhecidas nascem em zero: sem isso, o Prometheus não enxerga
        # a primeira ocorrência de cada uma.
        for valores in (product(*iniciais) if iniciais or not rotulos else ()):
            self.iniciar(*valores)

    def iniciar(self, *valores):
        with _lock:
            self._serie(valores)

    def _serie(self, valores):
        if len(valores) != len(self.rotulos):
            raise ValueError(f"{self.nome} espera os rótulos {self.rotulos}")
        return self.series.setdefault(valores, self._zero())


class Contador(_Metrica):
    tipo = "counter"

    def _zero(self):
        return [0]

    def contar(self, *valores):
        with _lock:
            self._serie(valores)[0] += 1

    def linhas(self):
        for valores, (total,) in self.series.items():
            yield f"{self.nome}{_texto_rotulos(self.rotulos, valores)} {total}"


class Tempo(_Metrica):
    tipo = "histogram"

    def _zero(self):
        return [[0] * (len(FAIXAS) + 1), 0.0]

    def observar(self, segundos, *valores):
        with _lock:
            serie = self._serie(valores)
            serie[0][bisect_left(FAIXAS, segundos)] += 1
            serie[1] += segundos

    @contextmanager
    def medir(self, *valores):
        inicio = perf_counter()
        try:
            yield
        finally:
            self.observar(perf_counter() - inicio, *valores)

    def linhas(self):
        for valores, (faixas, soma) in self.series.items():
            acumulado = 0
            for limite, quantidade in zip((*FAIXAS, "+Inf"), faixas):
                acumulado += quantidade
                rotulos = _texto_rotulos((*self.rotulos, "le"), (*valores, limite))
                yield f"{self.nome}_bucket{rotulos} {acumulado}"
            rotulos = _texto_rotulos(self.rotulos, valores)
            yield f"{self.nome}_sum{rotulos} {soma:.6f}"
            yield f"{self.nome}_count{rotulos} {acumulado}"


def exportar():
    linhas = []
    with _lock:
        for metrica in _todas:
            linhas += [f"# HELP {metrica.nome} {metrica.ajuda}", f"# TYPE {metrica.nome} {metrica.tipo}"]
            linhas += metrica.linhas()
    return "\n".join(linhas) + "\n"


# Áreas do site: o endereço vira um nome desta lista, então endereços inventados
# não criam séries novas nem guardam dados de quem acessa.
AREAS = {
    "/api/perguntar": "perguntas", "/api/perguntar-imagem": "cartazes", "/api/clima": "clima",
    "/api/rota": "rotas", "/api/encontros": "encontros", "/api/amigos": "amigos",
    "/api/conta": "contas", "/api/sessao": "contas", "/api/me": "contas",
}
SITUACOES = ("ok", "recusado", "bloqueado", "erro")


def area_do_site(caminho):
    caminho = caminho.split("?", 1)[0]
    if not caminho.startswith("/api/"):
        return "site"
    return AREAS.get("/".join(caminho.split("/")[:3]), "outras")


def situacao_http(status):
    if status == 429:
        return "bloqueado"
    return "erro" if status >= 500 else "recusado" if status >= 400 else "ok"


ACESSOS = Contador("pontoativo_acessos_total", "Pedidos HTTP respondidos.", ("area", "situacao"),
                   (("site", "outras", *dict.fromkeys(AREAS.values())), SITUACOES))
PERGUNTAS = Contador("pontoativo_perguntas_total", "Perguntas ao assistente.", ("foco", "resultado"),
                     (("locais", "duvidas"), ("ok", "indisponivel", "erro")))
PERGUNTA_TEMPO = Tempo("pontoativo_pergunta_segundos", "Tempo total de uma pergunta.", ("foco",),
                       (("locais", "duvidas"),))
RESPOSTAS = Contador("pontoativo_respostas_documentos_total", "Desfecho das consultas aos documentos.",
                     ("resultado",), (("respondida", "sem_resposta", "falha_ia", "esclarecimento"),))
BUSCA_TEMPO = Tempo("pontoativo_busca_segundos", "Tempo da busca nos documentos.")
FILA_TEMPO = Tempo("pontoativo_ia_fila_segundos", "Espera por uma vaga no modelo.", ("provedor",))
IA_TEMPO = Tempo("pontoativo_ia_segundos", "Tempo de resposta do modelo, sem a fila.", ("provedor",))
IA_CHAMADAS = Contador("pontoativo_ia_chamadas_total", "Chamadas aos modelos.", ("provedor", "resultado"))
CARTAZES = Contador("pontoativo_cartazes_total", "Leituras de cartaz.", ("resultado",),
                    (("respondido", "sem_resposta", "nao_lido", "indisponivel", "erro", "desistencia"),))
CARTAZ_TEMPO = Tempo("pontoativo_cartaz_segundos", "Tempo total de um cartaz.")


def provedor_de(cliente):
    return getattr(cliente, "provider", None) or type(cliente).__name__.removesuffix("Client").lower()


class _Servidor(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            return self.send_error(404)
        corpo = exportar().encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *args):
        pass


def iniciar_servidor(porta):
    """Publica /metrics só neste computador (127.0.0.1)."""
    servidor = ThreadingHTTPServer(("127.0.0.1", porta), _Servidor)
    Thread(target=servidor.serve_forever, daemon=True).start()
    return servidor

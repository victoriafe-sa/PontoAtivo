"""Métricas do painel: contagem correta, sem dados pessoais e fora do endereço público."""
import json
import re
from functools import partial
from http.server import ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from threading import Thread

import httpx
import pytest

from pontoativo_rag import metricas
from pontoativo_rag.clientes_llm import LLMUnavailable
from pontoativo_rag.execucao import ClienteControlado
from pontoativo_rag.web import Handler

RAIZ = Path(__file__).resolve().parents[2]


def valor(serie):
    achado = re.search(rf"^{re.escape(serie)} (\S+)$", metricas.exportar(), re.MULTILINE)
    return float(achado[1]) if achado else None


@pytest.fixture
def site(tmp_path):
    (tmp_path / "index.html").write_text("<title>PontoAtivo</title>")

    class Chat:
        def answer(self, question, foco="locais"):
            if "indisponível" in question:
                raise LLMUnavailable("fora")
            if "quebra" in question:
                raise RuntimeError("falha")
            return {"rota": "mapa", "busca": question}

    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, chat=Chat(), directory=str(tmp_path)))
    Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    with httpx.Client(base_url=url, headers={"Origin": url}, trust_env=False) as client:
        yield client
    server.shutdown()
    server.server_close()


@pytest.mark.parametrize("pergunta,resultado", [
    ("quadra no Gama", "ok"), ("indisponível", "indisponivel"), ("quebra", "erro")])
def test_pergunta_conta_resultado_e_tempo_sem_guardar_o_texto(site, pergunta, resultado):
    serie = f'pontoativo_perguntas_total{{foco="locais",resultado="{resultado}"}}'
    tempo = 'pontoativo_pergunta_segundos_count{foco="locais"}'
    antes, tempo_antes = valor(serie), valor(tempo)
    site.post("/api/perguntar", json={"pergunta": pergunta + " segredo-xyz"})
    # A contagem termina depois do envio: a próxima resposta garante que já passou.
    for _ in range(50):
        if valor(serie) == antes + 1:
            break
        site.get("/")
    assert valor(serie) == antes + 1
    assert valor(tempo) == tempo_antes + 1
    assert "segredo-xyz" not in metricas.exportar()


def test_enderecos_inventados_nao_criam_series(site):
    quantidade = len(metricas.ACESSOS.series)
    outras = 'pontoativo_acessos_total{area="outras",situacao="recusado"}'
    antes = valor(outras)
    for n in range(5):
        assert site.get(f"/api/inventada-{n}").status_code == 404
        site.get(f"/pagina-{n}")
    assert len(metricas.ACESSOS.series) == quantidade
    assert valor(outras) == antes + 5


def test_metricas_nao_aparecem_no_site_publico(site):
    assert site.get("/metrics").status_code == 404
    servidor = metricas.iniciar_servidor(0)
    try:
        assert servidor.server_address[0] == "127.0.0.1"
        resposta = httpx.get(f"http://127.0.0.1:{servidor.server_port}/metrics", trust_env=False)
        assert resposta.status_code == 200
        assert "# TYPE pontoativo_perguntas_total counter" in resposta.text
    finally:
        servidor.shutdown()
        servidor.server_close()


@pytest.mark.parametrize("status,situacao", [(200, "ok"), (304, "ok"), (404, "recusado"),
                                            (429, "bloqueado"), (503, "erro")])
def test_situacao_http(status, situacao):
    assert metricas.situacao_http(status) == situacao


def test_chamada_ao_modelo_conta_sucesso_e_erro():
    class Cliente:
        base_url, model, timeout_seconds, provider = "http://metricas-teste", "m", 5, "teste"
        falhar = False

        def complete(self, *args, **kwargs):
            if self.falhar:
                raise LLMUnavailable("fora")
            return "ok"

    cliente = Cliente()
    controlado = ClienteControlado(cliente)
    assert controlado.complete("s", "u") == "ok"
    cliente.falhar = True
    with pytest.raises(LLMUnavailable):
        controlado.complete("s", "u")
    for resultado in ("ok", "erro"):
        assert valor(f'pontoativo_ia_chamadas_total{{provedor="teste",resultado="{resultado}"}}') == 1
    assert valor('pontoativo_ia_segundos_count{provedor="teste"}') == 2


def test_histograma_acumula_as_faixas():
    tempo = metricas.Tempo("teste_segundos", "x")
    try:
        for segundos in (0.05, 3, 999):
            tempo.observar(segundos)
        linhas = list(tempo.linhas())
    finally:
        metricas._todas.remove(tempo)
    assert 'teste_segundos_bucket{le="0.05"} 1' in linhas
    assert 'teste_segundos_bucket{le="5"} 2' in linhas
    assert 'teste_segundos_bucket{le="+Inf"} 3' in linhas
    assert linhas[-1] == "teste_segundos_count 3"


def test_painel_so_usa_metricas_que_existem():
    painel = json.loads((RAIZ / "monitoramento/grafana/paineis/pontoativo.json").read_text(encoding="utf-8"))
    consultas = " ".join(alvo["expr"] for p in painel["panels"] for alvo in p["targets"])
    nomes = {m.nome for m in metricas._todas}
    usadas = {re.sub(r"_(sum|count|bucket)$", "", n) for n in re.findall(r"pontoativo_\w+", consultas)}
    assert usadas and usadas <= nomes


@pytest.mark.parametrize("modo,legibilidade,resultado", [
    ("multimodal", "legivel", "respondido"), ("abstencao", "legivel", "sem_resposta"),
    ("abstencao", "ilegivel", "nao_lido"), ("falha_validacao", "legivel", "erro")])
def test_cartaz_conta_o_desfecho(modo, legibilidade, resultado):
    handler = Handler.__new__(Handler)
    handler.read_poster = lambda: ("Qual horário?", b"")
    handler.send_response = lambda *a: None
    handler.send_header = lambda *a: None
    handler.end_headers = lambda: None
    handler.wfile = BytesIO()

    class Chat:
        def poster(self, *args, **kwargs):
            return {"modo": modo, "extracao": {"legibilidade": legibilidade}}

    handler.chat = Chat()
    serie = f'pontoativo_cartazes_total{{resultado="{resultado}"}}'
    antes = valor(serie)
    handler.ask_image()
    assert valor(serie) == antes + 1

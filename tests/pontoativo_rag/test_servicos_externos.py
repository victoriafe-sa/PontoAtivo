from datetime import datetime
from functools import partial
from http.server import ThreadingHTTPServer
from threading import Thread
from urllib.error import URLError

import httpx
import pytest

from pontoativo_rag.persistencia import ApiError
from pontoativo_rag.servicos_externos import ServicoIndisponivel, ServicosExternos, ler_data_hora, nivel_ar, nivel_uv
from pontoativo_rag.web import Handler

PARQUE_DA_CIDADE = (-15.80, -47.90)


def tempo_fake():
    horas = ["2026-11-22T17:00", "2026-11-22T18:00"]
    return {"hourly": {"time": horas, "temperature_2m": [29.0, 27.4], "precipitation_probability": [10, 40],
                       "uv_index": [6.1, 2.0], "weather_code": [2, 80]}}


def ar_fake():
    return {"hourly": {"time": ["2026-11-22T18:00"], "us_aqi": [42], "pm2_5": [8.0]}}


class FakeFetch:
    def __init__(self, respostas):
        self.respostas = respostas
        self.chamadas = []

    def __call__(self, url, **kwargs):
        self.chamadas.append((url, kwargs))
        for trecho, resposta in self.respostas.items():
            if trecho in url:
                if isinstance(resposta, Exception):
                    raise resposta
                return resposta
        raise AssertionError(f"URL inesperada: {url}")


def test_clima_pega_a_hora_do_encontro_e_usa_cache():
    fetch = FakeFetch({"air-quality": ar_fake(), "forecast": tempo_fake()})
    servicos = ServicosExternos(fetch=fetch)
    clima = servicos.clima(*PARQUE_DA_CIDADE, datetime(2026, 11, 22, 18, 30))
    assert clima == {
        "disponivel": True, "hora": "2026-11-22T18:00", "temperatura": 27.4, "chance_chuva": 40,
        "uv": 2.0, "uv_nivel": "baixo", "condicao": "pancadas de chuva fracas",
        "qualidade_ar": {"indice": 42, "nivel": "bom"}, "fonte": "Open-Meteo",
        "nascer_sol": None, "por_sol": None,
    }
    servicos.clima(*PARQUE_DA_CIDADE, datetime(2026, 11, 22, 17, 0))
    assert len(fetch.chamadas) == 2  # tempo e ar só uma vez cada, depois cache


def test_clima_fora_do_alcance_da_previsao():
    servicos = ServicosExternos(fetch=FakeFetch({"air-quality": ar_fake(), "forecast": tempo_fake()}))
    assert servicos.clima(*PARQUE_DA_CIDADE, datetime(2026, 12, 25, 9))["disponivel"] is False


def test_clima_continua_sem_o_dado_do_ar():
    fetch = FakeFetch({"air-quality": URLError("fora"), "forecast": tempo_fake()})
    clima = ServicosExternos(fetch=fetch).clima(*PARQUE_DA_CIDADE, datetime(2026, 11, 22, 18))
    assert clima["temperatura"] == 27.4 and clima["qualidade_ar"] is None


def test_clima_recusa_ponto_fora_do_df():
    with pytest.raises(ApiError):
        ServicosExternos(fetch=FakeFetch({})).clima(-23.55, -46.63, datetime(2026, 11, 22, 18))


def test_feriados_somam_os_distritais_do_df_e_usam_cache():
    fetch = FakeFetch({"brasilapi": [{"date": "2026-11-15", "name": "Proclamação da República", "type": "national"}]})
    servicos = ServicosExternos(fetch=fetch)
    feriados = servicos.feriados(2026)
    assert feriados == [
        {"data": "2026-11-15", "nome": "Proclamação da República", "tipo": "nacional"},
        {"data": "2026-11-30", "nome": "Dia do Evangélico (feriado distrital)", "tipo": "distrital"},
    ]
    servicos.feriados(2026)
    assert len(fetch.chamadas) == 1


def test_feriados_recusam_ano_fora_do_intervalo():
    with pytest.raises(ApiError):
        ServicosExternos(fetch=FakeFetch({})).feriados(1500)


def test_falha_do_servico_vira_mensagem_amigavel():
    servicos = ServicosExternos(fetch=FakeFetch({"brasilapi": URLError("fora")}))
    with pytest.raises(ServicoIndisponivel) as erro:
        servicos.feriados(2026)
    assert erro.value.status == 503


def test_rota_sem_chave_avisa_que_nao_esta_configurada():
    with pytest.raises(ServicoIndisponivel):
        ServicosExternos(ors_key="").rota(PARQUE_DA_CIDADE, (-15.79, -47.88), "cadeira_de_rodas")


def test_rota_para_cadeira_de_rodas_usa_o_perfil_certo_e_a_chave():
    geo = {"features": [{"geometry": {"coordinates": [[-47.90, -15.80], [-47.88, -15.79]]},
                         "properties": {"summary": {"distance": 2310.4, "duration": 1830.2},
                                        "segments": [{"steps": [{"instruction": "Siga em frente", "distance": 120.3}]}]}}]}
    fetch = FakeFetch({"openrouteservice": geo})
    rota = ServicosExternos(ors_key="chave-teste", fetch=fetch).rota(PARQUE_DA_CIDADE, (-15.79, -47.88), "cadeira_de_rodas")
    url, kwargs = fetch.chamadas[0]
    assert url.endswith("/wheelchair/geojson")
    assert kwargs["headers"] == {"Authorization": "chave-teste", "Accept": "application/geo+json"}
    assert kwargs["body"]["coordinates"] == [[-47.90, -15.80], [-47.88, -15.79]]
    assert rota["distancia_m"] == 2310 and rota["duracao_s"] == 1830
    assert rota["linha"] == [[-15.80, -47.90], [-15.79, -47.88]]
    assert rota["passos"] == [{"instrucao": "Siga em frente", "distancia_m": 120}]


def test_rota_recusa_perfil_desconhecido_e_ponto_fora_do_df():
    servicos = ServicosExternos(ors_key="chave", fetch=FakeFetch({}))
    with pytest.raises(ApiError):
        servicos.rota(PARQUE_DA_CIDADE, (-15.79, -47.88), "carro")
    with pytest.raises(ApiError):
        servicos.rota(PARQUE_DA_CIDADE, (-23.55, -46.63), "a_pe")


def test_niveis_em_portugues():
    assert nivel_uv(9) == "muito alto" and nivel_ar(160) == "ruim"


def test_data_com_fuso_vira_horario_de_brasilia():
    assert ler_data_hora("2026-11-22T21:00:00Z") == datetime(2026, 11, 22, 18, 0)


@pytest.fixture
def api(tmp_path):
    geo = {"features": [{"geometry": {"coordinates": [[-47.90, -15.80]]},
                         "properties": {"summary": {"distance": 10, "duration": 9}, "segments": []}}]}
    servicos = ServicosExternos(ors_key="chave", fetch=FakeFetch({
        "air-quality": ar_fake(), "forecast": tempo_fake(),
        "brasilapi": [{"date": "2026-11-15", "name": "Proclamação da República"}],
        "openrouteservice": geo,
    }))

    class Chat:
        def answer(self, question, foco="locais"):
            return {}

    factory = partial(Handler, chat=Chat(), services=servicos, directory=str(tmp_path))
    server = ThreadingHTTPServer(("127.0.0.1", 0), factory)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}"
    with httpx.Client(base_url=url, headers={"Origin": url}, trust_env=False) as client:
        client.servicos_teste = servicos
        yield client
    server.shutdown()
    server.server_close()
    thread.join()


def test_rotas_http_de_clima_feriados_e_rota(api):
    assert api.get("/api/servicos").json() == {"rotas": True, "duvidas_provedor": "ollama", "leitura_cartaz": True}
    clima = api.get("/api/clima", params={"lat": -15.80, "lon": -47.90, "inicio": "2026-11-22T18:00"})
    assert clima.status_code == 200 and clima.json()["temperatura"] == 27.4
    assert api.get("/api/clima", params={"lat": 0, "lon": 0, "inicio": "2026-11-22T18:00"}).status_code == 400
    feriados = api.get("/api/feriados", params={"ano": 2026}).json()
    assert feriados["fonte"] == "BrasilAPI" and len(feriados["feriados"]) == 2
    assert api.get("/api/feriados", params={"ano": "x"}).status_code == 400
    rota = api.post("/api/rota", json={"de": [-15.80, -47.90], "para": [-15.79, -47.88], "perfil": "a_pe"})
    assert rota.status_code == 200 and rota.json()["distancia_m"] == 10
    assert api.post("/api/rota", json={"de": "x", "para": [], "perfil": "a_pe"}).status_code == 400


@pytest.mark.parametrize('code', [401, 403, 429, 500, 503])
def test_rota_trata_erros_http_sem_expor_chave(code):
    from urllib.error import HTTPError
    fetch = FakeFetch({'openrouteservice': HTTPError('https://api.openrouteservice.org', code, 'falha', {}, None)})
    servicos = ServicosExternos(ors_key='segredo-teste', fetch=fetch)
    with pytest.raises(ServicoIndisponivel) as erro:
        servicos.rota(PARQUE_DA_CIDADE, (-15.79, -47.88), 'a_pe')
    assert erro.value.status == 503
    assert 'segredo-teste' not in str(erro.value)
    assert 'Tente novamente' in str(erro.value)


@pytest.mark.parametrize('ponto', [(float('nan'), -47.9), (float('inf'), -47.9), (-15.8, float('-inf'))])
def test_clima_recusa_coordenadas_nao_finitas(ponto):
    with pytest.raises(ApiError) as erro:
        ServicosExternos(fetch=FakeFetch({})).clima(*ponto, datetime(2026, 11, 27))
    assert erro.value.status == 400


def test_cache_expira_e_falha_nao_impede_nova_tentativa():
    instante = [0]
    fetch = FakeFetch({'brasilapi': URLError('offline')})
    servicos = ServicosExternos(fetch=fetch, clock=lambda: instante[0])
    with pytest.raises(ServicoIndisponivel):
        servicos.feriados(2026)
    fetch.respostas['brasilapi'] = []
    servicos.feriados(2026)
    instante[0] = 86399
    servicos.feriados(2026)
    assert len(fetch.chamadas) == 2
    instante[0] = 86400
    servicos.feriados(2026)
    assert len(fetch.chamadas) == 3


def test_http_indisponibilidade_nao_derruba_servidor(api, monkeypatch):
    def indisponivel(*args, **kwargs):
        raise ServicoIndisponivel('Serviço temporariamente indisponível.')
    monkeypatch.setattr(ServicosExternos, 'feriados', indisponivel)
    assert api.get('/api/feriados?ano=2026').status_code == 503
    assert api.get('/api/servicos').status_code == 200
    assert api.get('/api/clima?lat=-15.8&lon=-47.9&inicio=2026-11-22T18:00').status_code == 200


def test_http_sem_chave_desabilita_rotas(api):
    api.servicos_teste.ors_key = ''
    assert api.get('/api/servicos').json() == {'rotas': False, 'duvidas_provedor': 'ollama', 'leitura_cartaz': True}
    resposta = api.post('/api/rota', json={'de': [-15.8, -47.9], 'para': [-15.79, -47.88], 'perfil': 'a_pe'})
    assert resposta.status_code == 503
    assert 'não estão configuradas' in resposta.json()['erro']


@pytest.mark.parametrize('geo', [{}, {'features': []}, {'features': [{}]}])
def test_rota_resposta_incompleta(geo):
    servicos = ServicosExternos(ors_key='teste', fetch=FakeFetch({'openrouteservice': geo}))
    with pytest.raises(ServicoIndisponivel):
        servicos.rota(PARQUE_DA_CIDADE, (-15.79, -47.88), 'a_pe')


@pytest.mark.parametrize('perfil,esperado', [('a_pe', 'foot-walking'), ('cadeira_de_rodas', 'wheelchair')])
def test_rota_cache_expira_por_perfil(api, perfil, esperado):
    servicos = api.servicos_teste
    instante = [0]
    servicos.clock = lambda: instante[0]
    servicos.rota(PARQUE_DA_CIDADE, (-15.79, -47.88), perfil)
    servicos.rota(PARQUE_DA_CIDADE, (-15.79, -47.88), perfil)
    assert len(servicos.fetch.chamadas) == 1
    assert f'/{esperado}/geojson' in servicos.fetch.chamadas[0][0]
    instante[0] = 86400
    servicos.rota(PARQUE_DA_CIDADE, (-15.79, -47.88), perfil)
    assert len(servicos.fetch.chamadas) == 2


@pytest.mark.parametrize('erro', [TimeoutError(), URLError('offline'), ValueError('JSON inválido')])
def test_clima_falha_controlada(erro):
    servicos = ServicosExternos(fetch=FakeFetch({'forecast': erro}))
    with pytest.raises(ServicoIndisponivel):
        servicos.clima(*PARQUE_DA_CIDADE, datetime(2026, 11, 27))


def test_nascer_e_por_do_sol_do_dia_correto():
    tempo = tempo_fake()
    tempo['daily'] = {'time': ['2026-11-21', '2026-11-22'],
                      'sunrise': ['2026-11-21T05:30', '2026-11-22T05:31'],
                      'sunset': ['2026-11-21T18:20', '2026-11-22T18:21']}
    fetch = FakeFetch({'air-quality': {}, 'forecast': tempo})
    data = ServicosExternos(fetch=fetch).clima(*PARQUE_DA_CIDADE, datetime(2026, 11, 22, 18))
    assert data['por_sol'] == '2026-11-22T18:21'
    assert data['nascer_sol'] == '2026-11-22T05:31'
    assert 'daily=sunrise%2Csunset' in fetch.chamadas[0][0]

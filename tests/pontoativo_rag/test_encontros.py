import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest

from pontoativo_rag.persistencia import Database, ApiError
from pontoativo_rag.contas import Accounts
from pontoativo_rag.encontros import Meetings


@pytest.fixture
def app(tmp_path):
    db = Database(tmp_path / "encontros.sqlite3")
    accounts = Accounts(db)
    users = [
        accounts.register({"login": f"pessoa{i}", "senha": "senha-12345", "apelido": f"Pessoa {i}", "idade": age, "genero": "nao_informar"})
        for i, age in enumerate(["25-34", "25-34", "25-34", "60+"])
    ]
    meetings = Meetings(db, [{"ownership": "public", "id": "campo-1", "nome": "Campo 1", "regiao": "Ceilândia"}])
    return db, accounts, meetings, users


def event(**extra):
    return {
        "confirma_local_publico": True, "local_id": "campo-1", "esporte": "Futebol",
        "inicio": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
        "nivel": "iniciante", "idade": "todos", "formato": "dupla", **extra,
    }


def test_dupla_concorrente_saida_reentrada_e_persistencia(app):
    db, _, meetings, users = app
    created = meetings.criar_encontro(users[0]["id"], event())
    def join(user):
        try:
            meetings.entrar(created["id"], user["id"])
            return "entrou"
        except ApiError as error:
            return error.status
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(join, users[1:3]), key=str) == [409, "entrou"]
    current = meetings.listar_encontros({}, users[0]["id"])[0]
    assert current["vagas"] == 0
    winner = next(u for u in users[1:3] if meetings.listar_encontros({"meus": True}, u["id"]))
    assert meetings.entrar(created["id"], winner["id"])["vagas"] == 0
    meetings.sair(created["id"], winner["id"])
    assert meetings.listar_encontros({})[0]["vagas"] == 1
    meetings.entrar(created["id"], winner["id"])
    reopened = Meetings(Database(db.path), list(meetings.places.values()))
    assert reopened.listar_encontros({})[0]["vagas"] == 0
    with pytest.raises(ApiError, match="organizou"):
        meetings.cancelar(created["id"], winner["id"])
    meetings.cancelar(created["id"], users[0]["id"])
    assert meetings.listar_encontros({}) == []
    assert meetings.listar_encontros({"meus": True}, winner["id"])[0]["estado"] == "cancelado"
    with pytest.raises(ApiError):
        meetings.entrar(created["id"], users[2]["id"])


@pytest.mark.parametrize("patch", [
    {"local_id": "inexistente"}, {"esporte": ""},
    {"inicio": "2020-01-01T10:00:00-03:00"}, {"inicio": "2030-01-01T10:00"},
    {"formato": "grupo", "capacidade": 3}, {"formato": "grupo", "capacidade": 21},
    {"nivel": "outro"}, {"idade": "menor"},
])
def test_validacao(app, patch):
    _, _, meetings, users = app
    with pytest.raises(ApiError):
        meetings.criar_encontro(users[0]["id"], event(**patch))


def test_faixa_etaria_e_filtros(app):
    _, _, meetings, users = app
    created = meetings.criar_encontro(users[0]["id"], event(idade="25-34"))
    with pytest.raises(ApiError, match="etária"):
        meetings.entrar(created["id"], users[3]["id"])
    assert len(meetings.listar_encontros({"regiao": "Ceilândia", "esporte": "Futebol", "idade": "25-34"})) == 1
    assert meetings.listar_encontros({"regiao": "Guará"}) == []
    assert meetings.listar_encontros({"nivel": "avancado"}) == []
    assert meetings.listar_encontros({"data": "2020-01-01"}) == []
    with pytest.raises(ApiError):
        meetings.sair(created["id"], users[0]["id"])


def test_contas_sessoes_privacidade_e_limite(app):
    db, accounts, meetings, users = app
    token, user = accounts.login("pessoa0", "senha-12345", "ip")
    assert accounts.current(token) == user
    assert "senha" not in str(user) and "login" not in user
    accounts.logout(token)
    assert accounts.current(token) is None
    with db.transaction() as connection:
        row = connection.execute("SELECT password FROM users LIMIT 1").fetchone()
        assert "senha-12345" not in row["password"]
    with pytest.raises(ApiError):
        accounts.register({"login": "pessoa0", "senha": "senha-12345", "apelido": "Outro", "idade": "25-34", "genero": "nao_informar"})
    with pytest.raises(ApiError):
        accounts.register({"login": "menor", "senha": "senha-12345", "apelido": "Menor", "idade": "17"})
    for _ in range(5):
        with pytest.raises(ApiError) as error:
            accounts.login("pessoa0", "errada", "outro-ip")
        assert error.value.status == 401
    with pytest.raises(ApiError) as error:
        accounts.login("pessoa0", "senha-12345", "outro-ip")
    assert error.value.status == 429
    token, _ = accounts.login("pessoa1", "senha-12345", "ip")
    with db.transaction() as connection:
        connection.execute("UPDATE sessions SET expires=0")
    assert accounts.current(token) is None


def test_repetir_publicacao_nao_duplica_encontro(app):
    _, _, meetings, users = app
    payload = event(request_id="pedido-teste-123")
    first = meetings.criar_encontro(users[0]["id"], payload)
    repeated = meetings.criar_encontro(users[0]["id"], payload)
    assert first["id"] == repeated["id"]
    assert len(meetings.listar_encontros({})) == 1
    with pytest.raises(ApiError):
        meetings.criar_encontro(users[0]["id"], {**payload, "esporte": "Basquete"})


@pytest.mark.parametrize(("formato", "capacidade", "expected"), [
    ("dupla", 20, 2), ("trio", 20, 3), ("grupo", 4, 4), ("grupo", 20, 20),
])
def test_capacidade_inclui_organizador(app, formato, capacidade, expected):
    _, _, meetings, users = app
    created = meetings.criar_encontro(users[0]["id"], event(formato=formato, capacidade=capacidade))
    assert created["capacidade"] == expected
    assert created["participantes"] == 1
    assert created["vagas"] == expected - 1


def test_filtro_de_data_usa_brasilia(app):
    _, _, meetings, users = app
    meetings.criar_encontro(users[0]["id"], event(inicio="2099-01-02T02:30:00+00:00"))
    assert len(meetings.listar_encontros({"data": "2099-01-01"})) == 1
    assert meetings.listar_encontros({"data": "2099-01-02"}) == []


def test_filtro_de_faixa_inclui_encontros_para_todos_os_adultos(app):
    _, _, meetings, users = app
    aberto = meetings.criar_encontro(users[0]["id"], event(idade="todos"))
    faixa = meetings.criar_encontro(users[1]["id"], event(idade="25-34"))
    meetings.criar_encontro(users[3]["id"], event(idade="60+"))

    def ids(filtro):
        return {item["id"] for item in meetings.listar_encontros({"idade": filtro})}

    assert ids("25-34") == {aberto["id"], faixa["id"]}
    assert ids("todos") == {aberto["id"]}


@pytest.mark.parametrize(
    ("dados", "mensagem"),
    [
        ({"apelido": "Rei do Sexo"}, 'apelido tem um termo impróprio ("Sexo")'),
        ({"apelido": "pu7aria total"}, 'apelido tem um termo impróprio ("pu7aria")'),
        ({"login": "viado.fc"}, 'usuário tem um termo impróprio ("viado")'),
    ],
)
def test_cadastro_recusa_apelido_ou_usuario_improprio(app, dados, mensagem):
    db, accounts, _, _ = app
    base = {"login": "novo.usuario", "senha": "senha-12345", "apelido": "Novo", "idade": "25-34", "genero": "nao_informar"}

    with pytest.raises(ApiError, match=re.escape(mensagem)) as erro:
        accounts.register({**base, **dados})

    assert erro.value.status == 400
    with db.transaction() as conn:
        assert conn.execute("SELECT count(*) FROM users WHERE login=?", (base.get("login"),)).fetchone()[0] == 0


@pytest.mark.parametrize("apelido", ["Sexta do Vôlei", "Ana Disputa", "Pedro Transporte", "Maria (teste)"])
def test_cadastro_aceita_apelidos_comuns(app, apelido):
    _, accounts, _, _ = app
    criado = accounts.register({"login": "comum." + str(abs(hash(apelido)) % 10000), "senha": "senha-12345",
                                "apelido": apelido, "idade": "25-34", "genero": "nao_informar"})
    assert criado["apelido"] == apelido


def _conta(accounts, login, **prefs):
    return accounts.register({"login": login, "senha": "senha-12345", "apelido": login, "idade": "25-34", "genero": "nao_informar", **prefs})


def test_cadastro_guarda_preferencias_opcionais(tmp_path):
    accounts = Accounts(Database(tmp_path / "p.sqlite3"), regions={"Guará", "Gama"})

    sem = _conta(accounts, "semprefs")
    com = _conta(accounts, "comprefs", esportes=["Vôlei", "Corrida", "Vôlei"], regiao="Guará")
    token, logado = accounts.login("comprefs", "senha-12345", "1.1.1.1")

    assert sem["preferencias"] == {"esportes": [], "regiao": ""}
    assert com["preferencias"] == {"esportes": ["Vôlei", "Corrida"], "regiao": "Guará"}
    assert logado["preferencias"] == com["preferencias"]
    assert accounts.current(token)["preferencias"] == com["preferencias"]


@pytest.mark.parametrize("prefs", [
    {"esportes": ["Xadrez"]},
    {"esportes": "Futebol,Vôlei"},
    {"esportes": ["Futebol", "Futsal", "Vôlei", "Basquete", "Tênis", "Corrida"]},
    {"esportes": [1]},
    {"regiao": "Atlântida"},
    {"regiao": 3},
])
def test_preferencias_invalidas_sao_recusadas(tmp_path, prefs):
    accounts = Accounts(Database(tmp_path / "p.sqlite3"), regions={"Guará"})

    with pytest.raises(ApiError) as error:
        _conta(accounts, "pessoa", **prefs)

    assert error.value.status == 400


def test_preferencias_podem_ser_editadas_e_apagadas(tmp_path):
    accounts = Accounts(Database(tmp_path / "p.sqlite3"), regions={"Gama"})
    user = _conta(accounts, "pessoa", esportes=["Skate"])

    accounts.update_preferences(user["id"], {"esportes": ["Natação"], "regiao": "Gama"})
    token, _ = accounts.login("pessoa", "senha-12345", "1.1.1.1")
    assert accounts.current(token)["preferencias"] == {"esportes": ["Natação"], "regiao": "Gama"}

    accounts.update_preferences(user["id"], {"esportes": [], "regiao": ""})
    assert accounts.current(token)["preferencias"] == {"esportes": [], "regiao": ""}


def test_alerta_climatico_persiste_so_para_quem_ja_participava(app):
    from pontoativo_rag.alertas_clima import atualizar_alertas

    db, _, meetings, users = app
    event_id = meetings.criar_encontro(users[0]['id'], event(formato='grupo', capacidade=5))['id']
    meetings.entrar(event_id, users[1]['id'])

    class Clima:
        chuva = 30

        def clima(self, lat, lon, quando, *, incluir_ar):
            assert not incluir_ar
            return dict(disponivel=True, chance_chuva=self.chuva, uv=3, temperatura=24)

    clima = Clima()
    locais = {'campo-1': {'lat': -15.8, 'lon': -47.9}}
    t0 = datetime.now(timezone.utc)
    atualizar_alertas(db, locais, clima, t0)
    assert meetings.listar_encontros({}, users[1]['id'])[0]['previsao_alterada_em'] is None
    clima.chuva = 65
    t1 = t0 + timedelta(minutes=30)
    atualizar_alertas(db, locais, clima, t1)
    atualizar_alertas(db, locais, clima, t1 + timedelta(minutes=30))
    meetings.entrar(event_id, users[2]['id'])
    reopened = Meetings(Database(db.path), list(meetings.places.values()))
    for user in users[:2]:
        assert reopened.listar_encontros({}, user['id'])[0]['previsao_alterada_em'] == t1.isoformat()
    assert reopened.listar_encontros({}, users[2]['id'])[0]['previsao_alterada_em'] is None
    assert reopened.listar_encontros({})[0]['previsao_alterada_em'] is None
    meetings.sair(event_id, users[1]['id'])
    assert meetings.entrar(event_id, users[1]['id'])['previsao_alterada_em'] is None


def test_horario_regular_compara_hora_de_brasilia_e_limite_de_fechamento(app):
    db, _, meetings, users = app
    horarios = {'fonte': 'https://www.ibram.df.gov.br/', 'locais': {'campo-1': {'abre': '06:00', 'fecha': '19:00'}}}
    meetings = Meetings(db, list(meetings.places.values()), horarios=horarios)
    base = (datetime.now(timezone.utc) + timedelta(days=2)).replace(hour=22, minute=0)
    dentro = meetings.criar_encontro(users[0]['id'], event(inicio=(base - timedelta(minutes=1)).isoformat()))
    fora = meetings.criar_encontro(users[1]['id'], event(inicio=base.isoformat()))
    assert dentro['funcionamento']['fora_do_horario'] is False
    assert fora['funcionamento']['fora_do_horario'] is True


def test_push_envia_apenas_a_participante_inscrito_e_sem_payload(app, tmp_path, monkeypatch):
    import base64
    pywebpush = pytest.importorskip('pywebpush')
    from py_vapid import Vapid
    from pontoativo_rag.push_clima import PushClima

    db, _, meetings, users = app
    evento = meetings.criar_encontro(users[0]['id'], event())
    key = tmp_path / 'vapid.pem'
    vapid = Vapid()
    vapid.generate_keys()
    vapid.save_key(str(key))
    push = PushClima(db, key, 'https://example.com/pontoativo')
    assert len(push.chave_publica) == 87
    assert 'Authorization' in push.vapid.sign({'sub': push.contato, 'aud': 'https://fcm.googleapis.com'})

    def b64(size):
        return base64.urlsafe_b64encode(bytes(size)).decode().rstrip('=')

    def dados(endpoint):
        return {'endpoint': endpoint, 'keys': {'p256dh': b64(65), 'auth': b64(16)}}

    endpoint = 'https://fcm.googleapis.com/fcm/send/token-test'
    with pytest.raises(ApiError):
        push.inscrever(users[0]['id'], dados('https://fcm.googleapis.com@127.0.0.1/fcm/send/token'))
    with pytest.raises(ApiError):
        push.inscrever(users[0]['id'], dados('https://fcm.googleapis.com/fcm/send/../token'))
    push.inscrever(users[0]['id'], dados(endpoint))
    push.inscrever(users[1]['id'], dados(endpoint + '-visitante'))
    aviso = datetime.now(timezone.utc).isoformat()
    with db.transaction() as con:
        con.execute('INSERT INTO avisos_clima VALUES(?,?,?)', (evento['id'], users[0]['id'], aviso))
    mensagens = []
    monkeypatch.setattr(pywebpush, 'webpush', lambda insc, **kwargs: mensagens.append((insc, kwargs)))
    push.avisar(evento['id'], aviso)
    assert [m[0]['endpoint'] for m in mensagens] == [endpoint]
    assert 'data' not in mensagens[0][1]
    push.cancelar(users[0]['id'], endpoint)
    mensagens.clear()
    push.avisar(evento['id'], aviso)
    assert not mensagens


def test_repeticao_em_local_removido_e_publicacoes_novas_rejeitadas(app):
    db, _, meetings, users = app
    payload = event(request_id="local-removido-123")
    event_id = meetings.criar_encontro(users[0]["id"], payload)["id"]
    sem_local = Meetings(db, [])
    assert sem_local.criar_encontro(users[0]["id"], payload)["id"] == event_id
    with pytest.raises(ApiError) as conflict:
        sem_local.criar_encontro(users[0]["id"], {**payload, "esporte": "Basquete"})
    assert conflict.value.status == 409
    with pytest.raises(ApiError) as missing:
        sem_local.criar_encontro(users[0]["id"], {**payload, "request_id": "novo-removido-123"})
    assert missing.value.status == 400
    privado = Meetings(db, [{"id": "campo-1", "nome": "Campo 1", "ownership": "private"}])
    with pytest.raises(ApiError) as forbidden:
        privado.criar_encontro(users[0]["id"], {**payload, "request_id": "novo-privado-123"})
    assert forbidden.value.status == 400

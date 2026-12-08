import base64
import io
from functools import partial
from http.server import ThreadingHTTPServer
from threading import Thread
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from PIL import Image

from pontoativo_rag.persistencia import Database
from pontoativo_rag.contas import Accounts
from pontoativo_rag.amigos import Amigos
from pontoativo_rag.contribuicoes import RESPOSTAS_MAPA
from pontoativo_rag.encontros import Meetings
from pontoativo_rag.web import Handler


@pytest.fixture
def api(tmp_path):
    db = Database(tmp_path / "private" / "db.sqlite3")
    accounts = Accounts(db)
    meetings = Meetings(db, [{"ownership": "public", "id": "campo-1", "nome": "Campo 1", "regiao": "Ceilândia"}])
    class Chat:
        def answer(self, question, foco="locais"):
            return {"rota": "mapa", "busca": question}
    factory = partial(Handler, chat=Chat(), accounts=accounts, meetings=meetings,
                      friends=Amigos(db), directory=str(tmp_path / "public"))
    server = ThreadingHTTPServer(("127.0.0.1", 0), factory)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}"
    with httpx.Client(base_url=url, headers={"Origin": url}, trust_env=False) as a, httpx.Client(base_url=url, headers={"Origin": url}, trust_env=False) as b:
        yield a, b, db
    server.shutdown()
    server.server_close()
    thread.join()


def signup(client, login):
    result = client.post("/api/conta", json={"login": login, "senha": "senha-12345", "apelido": login, "idade": "25-34", "genero": "nao_informar"})
    assert result.status_code == 201
    assert "HttpOnly" in result.headers["set-cookie"]
    assert "SameSite=Strict" in result.headers["set-cookie"]
    return result.json()


def test_contribuicao_mapa_persistida_e_visivel_somente_ao_admin(api):
    visitor, admin, db = api
    path = "/api/admin/contribuicoes"
    photo = io.BytesIO()
    Image.new("RGB", (2, 2), "green").save(photo, "PNG")
    submission = {
        "place_id": "campo-1", "place_name": "Campo 1", "kind": "change",
        "notes": "Iluminação restaurada", "consent": True,
        "answers": dict.fromkeys(RESPOSTAS_MAPA, "unknown"),
        "image": base64.b64encode(photo.getvalue()).decode(),
    }
    assert visitor.post("/api/contribuicoes/mapa", json={**submission, "consent": False}).status_code == 400
    assert visitor.post("/api/contribuicoes/mapa", json=submission).status_code == 201
    assert visitor.get(path).status_code == 401
    signup(visitor, "pessoa-curiosa")
    assert visitor.get(path).status_code == 403
    Accounts(db).ensure_admin("senha123")
    result = admin.post("/api/sessao", json={"login": "admin", "senha": "senha123"})
    assert result.json()["usuario"]["admin"] is True
    assert admin.post("/api/contribuicoes/mapa", json=submission).status_code == 403
    response = admin.get(path)
    assert response.status_code == 200
    item, = response.json()["contribuicoes"]
    assert item["notes"] == submission["notes"]
    assert item["answers"] == submission["answers"]
    assert item["has_image"] is True
    photo_path = f"{path}?foto={item['id']}"
    assert visitor.get(photo_path).status_code == 403
    photo_bytes = base64.b64decode(admin.get(photo_path).json()["image"])
    with Image.open(io.BytesIO(photo_bytes)) as image:
        assert image.size == (2, 2)


def test_admin_consulta_perfis_e_encontros_sem_acoes_sociais(api):
    visitor, admin, db = api
    path = "/api/admin/usuarios"
    assert visitor.get(path).status_code == 401
    user = signup(visitor, "pessoa-curiosa")["usuario"]
    profile_path = f"{path}/{user['id']}"
    assert visitor.get(path).status_code == 403
    assert visitor.get(profile_path).status_code == 403
    assert visitor.put("/api/conta/preferencias", json={
        "esportes": ["Futebol"], "genero": "mulher", "genero_visivel": False,
    }).status_code == 200
    event = visitor.post("/api/encontros", json={
        "confirma_local_publico": True, "local_id": "campo-1", "esporte": "Futebol",
        "inicio": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
        "nivel": "todos", "idade": "todos", "formato": "dupla",
    })
    assert event.status_code == 201
    event_id = event.json()["id"]
    assert visitor.post(f"/api/encontros/{event_id}/cancelamento", json={}).status_code == 200

    Accounts(db).ensure_admin("senha123")
    session = admin.post("/api/sessao", json={"login": "admin", "senha": "senha123"}).json()["usuario"]
    assert session["admin"]
    assert "preferencias" not in admin.get("/api/me").json()["usuario"]
    assert admin.get(path).json()["usuarios"] == [{"id": user["id"], "apelido": user["apelido"]}]
    assert admin.get(f"{path}/{session['id']}").status_code == 404
    profile = admin.get(profile_path).json()
    assert profile["usuario"]["preferencias"]["esportes"] == ["Futebol"]
    assert "genero" not in profile["usuario"]
    assert "password" not in profile["usuario"]
    assert [(item["id"], item["estado"], item["organizado_pelo_usuario"])
            for item in profile["encontros"]] == [(event_id, "cancelado", True)]
    for route in ("/api/amigos", f"/api/amigos/{user['id']}/perfil", "/api/encontros/meus"):
        assert admin.get(route).status_code == 403
    for method, route in (
        ("PUT", "/api/conta/preferencias"), ("POST", "/api/encontros"),
        ("PUT", f"/api/encontros/{event_id}/participacao"),
        ("POST", f"/api/encontros/{event_id}/cancelamento"),
        ("POST", f"/api/amigos/{user['id']}/pedido"),
    ):
        assert admin.request(method, route, json={}).status_code == 403


def test_fluxo_compartilhado_api_e_privacidade(api):
    a, b, _ = api
    assert a.get("/api/me").json()["usuario"] is None
    assert a.post("/api/encontros", json={}).status_code == 401
    signup(a, "pessoa-a")
    signup(b, "pessoa-b")
    created = a.post("/api/encontros", json={
        "confirma_local_publico": True, "local_id": "campo-1", "esporte": "Futebol",
        "inicio": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
        "nivel": "todos", "idade": "todos", "formato": "dupla",
    })
    assert created.status_code == 201
    event_id = created.json()["id"]
    joined = b.put(f"/api/encontros/{event_id}/participacao", json={})
    assert joined.json()["vagas"] == 0
    assert a.get("/api/encontros").json()["encontros"][0]["estado"] == "lotado"
    assert "password" not in a.get("/api/encontros").text
    assert "login" not in a.get("/api/encontros").text
    assert b.post(f"/api/encontros/{event_id}/cancelamento", json={}).status_code == 403
    assert b.delete(f"/api/encontros/{event_id}/participacao").json()["vagas"] == 1
    assert b.put(f"/api/encontros/{event_id}/participacao", json={}).status_code == 200
    assert a.post(f"/api/encontros/{event_id}/cancelamento", json={}).status_code == 200
    assert b.get("/api/encontros/meus").json()["encontros"][0]["estado"] == "cancelado"
    assert a.get("/api/encontros").json()["encontros"] == []
    assert b.delete("/api/sessao").status_code == 200
    assert b.get("/api/me").json()["usuario"] is None
    assert b.post("/api/sessao", json={"login": "pessoa-b", "senha": "senha-12345"}).status_code == 200
    assert a.post("/api/perguntar", json={"pergunta": "jogar bola"}).json()["rota"] == "mapa"


def test_api_rejeita_origem_corpo_e_sessao(api):
    a, _, _ = api
    assert a.post("/api/conta", json={}, headers={"Origin": "https://outro-site.example"}).status_code == 403
    assert a.post("/api/conta", content='{}', headers={"Content-Type": "text/plain"}).status_code == 400
    assert a.post("/api/conta", content='[]', headers={"Content-Type": "application/json"}).status_code == 400
    assert a.get("/api/encontros/meus").status_code == 401
    assert a.get("/../private/db.sqlite3").status_code == 404


def test_rota_inexistente_responde_404_sem_exigir_login(api):
    a, _, _ = api

    assert a.post("/api/qualquer", json={}).status_code == 404
    assert a.put("/api/encontros/abc/participacao", json={}).status_code == 404
    assert a.post("/api/encontros", json={}).status_code == 401


def test_falha_inesperada_na_listagem_devolve_500_legivel(api, monkeypatch, capfd):
    a, _, _ = api
    from pontoativo_rag.encontros import Meetings

    def quebra(*args, **kwargs):
        raise RuntimeError("banco ocupado")

    monkeypatch.setattr(Meetings, "listar_encontros", quebra)
    response = a.get("/api/encontros")

    assert response.status_code == 500
    assert set(response.json()) == {"erro"}
    assert "banco" not in response.json()["erro"]
    stderr = capfd.readouterr().err
    assert "operacao=consulta_api tipo=RuntimeError" in stderr
    assert "test_web_encontros.py:" in stderr and ":quebra" in stderr
    assert "banco ocupado" not in stderr


@pytest.mark.parametrize(
    ("path", "public"),
    [
        ("/", True),
        ("/index.html", True),
        ("/app.js?v=4", True),
        ("/telas.js?v=telas-1", True),
        ("/data/locais.js", True),
        ("/assets/logo.svg", True),
        ("/ferramentas/build.py", False),
        ("/docs/relatorio.md", False),
        ("/.claude/launch.json", False),
        ("/data/", False),
        ("/data/../ferramentas/build.py", False),
        ("/data/%2e%2e/ferramentas/build.py", False),
        ("/data/%2E%2E/%2E%2E/pyproject.toml", False),
        ("/assets/..%5c..%5cferramentas", False),
    ],
)
def test_servidor_publica_somente_os_arquivos_do_site(path, public):
    from urllib.parse import urlsplit
    from pontoativo_rag.web import is_public

    assert is_public(urlsplit(path).path) is public


def test_arquivos_internos_e_listagem_de_pasta_ficam_ocultos(tmp_path):
    from pontoativo_rag.web import Handler

    public = tmp_path / "site"
    (public / "data").mkdir(parents=True)
    (public / "ferramentas").mkdir()
    (public / "index.html").write_text("<h1>ok</h1>", encoding="utf-8")
    (public / "data" / "locais.js").write_text("window.PA_LOCAIS=[]", encoding="utf-8")
    (public / "ferramentas" / "build.py").write_text("segredo = 1", encoding="utf-8")
    factory = partial(Handler, chat=None, directory=str(public))
    server = ThreadingHTTPServer(("127.0.0.1", 0), factory)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{server.server_port}", trust_env=False) as client:
            assert client.get("/").status_code == 200
            assert client.get("/data/locais.js").status_code == 200
            assert client.get("/ferramentas/build.py").status_code == 404
            assert client.get("/data/%2e%2e/ferramentas/build.py").status_code == 404
            assert client.get("/data/").status_code == 404
            assert client.head("/ferramentas/build.py").status_code == 404
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_limite_de_login_usa_ip_do_proxy_somente_quando_confiavel(tmp_path):
    from pontoativo_rag.web import Handler

    db = Database(tmp_path / "db.sqlite3")
    accounts = Accounts(db)
    accounts.register({"login": "vitima", "senha": "senha-12345", "apelido": "Vítima", "idade": "25-34", "genero": "nao_informar"})

    def serve(trust_proxy):
        factory = partial(Handler, chat=None, accounts=accounts, meetings=None,
                          trust_proxy=trust_proxy, directory=str(tmp_path))
        server = ThreadingHTTPServer(("127.0.0.1", 0), factory)
        Thread(target=server.serve_forever, daemon=True).start()
        return server

    server = serve(trust_proxy=True)
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{server.server_port}", trust_env=False) as client:
            for _ in range(5):
                wrong = client.post("/api/sessao", json={"login": "vitima", "senha": "errada-errada"},
                                    headers={"X-Forwarded-For": "203.0.113.9"})
                assert wrong.status_code == 401
            blocked = client.post("/api/sessao", json={"login": "vitima", "senha": "senha-12345"},
                                  headers={"X-Forwarded-For": "203.0.113.9"})
            assert blocked.status_code == 429
            # A pessoa dona da conta, vinda de outro IP, continua entrando.
            owner = client.post("/api/sessao", json={"login": "vitima", "senha": "senha-12345"},
                                headers={"X-Forwarded-For": "198.51.100.7"})
            assert owner.status_code == 200
    finally:
        server.shutdown()
        server.server_close()

    server = serve(trust_proxy=False)
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{server.server_port}", trust_env=False) as client:
            # Sem proxy confiável, o cabeçalho é ignorado: não dá para fugir do limite trocando-o.
            for index in range(5):
                client.post("/api/sessao", json={"login": "vitima", "senha": "errada-errada"},
                            headers={"X-Forwarded-For": f"10.0.0.{index}"})
            assert client.post("/api/sessao", json={"login": "vitima", "senha": "senha-12345"},
                               headers={"X-Forwarded-For": "10.0.0.99"}).status_code == 429
    finally:
        server.shutdown()
        server.server_close()


def test_rota_de_preferencias_exige_login_e_salva(api):
    a, _, _ = api

    assert a.put("/api/conta/preferencias", json={"esportes": ["Futebol"]}).status_code == 401
    signup(a, "pessoa")
    saved = a.put("/api/conta/preferencias", json={"esportes": ["Futebol"], "regiao": ""})
    invalid = a.put("/api/conta/preferencias", json={"esportes": ["Xadrez"]})

    assert saved.status_code == 200
    assert saved.json() == {"preferencias": {"esportes": ["Futebol"], "regiao": ""}}
    assert a.get("/api/me").json()["usuario"]["preferencias"]["esportes"] == ["Futebol"]
    assert invalid.status_code == 400


def test_atalho_admin_nao_cria_conta_nem_sessao(api):
    client, _, _ = api
    response = client.post("/api/sessao/admin", json={})
    assert response.status_code == 404
    assert "set-cookie" not in response.headers
    assert client.get("/api/me").json()["usuario"] is None


def test_fluxo_privado_de_relato_cancelamento_e_aviso(api):
    organizer, other, db = api
    route = "/api/admin/denuncias"
    assert organizer.get(route).status_code == 401
    organizer_id = signup(organizer, "organizador")["usuario"]["id"]
    signup(other, "participante")
    created = organizer.post("/api/encontros", json={
        "confirma_local_publico": True, "local_id": "campo-1", "esporte": "Futebol",
        "inicio": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
        "nivel": "todos", "idade": "todos", "formato": "dupla",
    })
    event_id = created.json()["id"]
    event = f"/api/encontros/{event_id}"
    report = f"{event}/denuncias"
    decision = f"{route}/{event_id}/resolucao"
    assert other.put(f"{event}/participacao", json={}).status_code == 200
    assert other.delete(f"{event}/participacao").status_code == 200
    assert other.get(route).status_code == 403
    assert other.get(report + "/pessoas").json()["pessoas"] == [{"id": organizer_id, "apelido": "organizador"}]
    assert other.post(report, json={"motivo": "conduta"}, headers={"Origin": "https://outro-site.example"}).status_code == 403
    assert other.post(report, json={"motivo": "conduta", "pessoa_id": organizer_id, "detalhes": "Privado"}).status_code == 201
    assert other.post(report, json={"motivo": "conduta"}).status_code == 409
    cancel = {"decisao": "cancelar", "motivo": "Motivo reservado"}
    assert other.post(decision, json=cancel).status_code == 403

    Accounts(db).ensure_admin("senha123")
    with httpx.Client(base_url=other.base_url, trust_env=False) as admin:
        admin_id = admin.post("/api/sessao", json={"login": "admin", "senha": "senha123"}).json()["usuario"]["id"]
        assert admin.get(route).json()["encontros"][0]["total"] == 1
        assert admin.get(f"{route}/{event_id}").json()["relatos"][0]["target_id"] == organizer_id
        assert admin.post(decision, json=cancel).status_code == 200
        assert admin.post(decision, json=cancel).status_code == 200
        assert admin.post(decision, json={"decisao": "arquivar", "motivo": "Alteração"}).status_code == 409
        audit = admin.get(f"{route}/{event_id}").json()["resolucao"]
        assert (audit["reviewer_id"], audit["reason"]) == (admin_id, "Motivo reservado")
        assert admin.get(route).json()["encontros"] == []
        assert admin.get(route + "?estado=decididos").json()["encontros"][0]["decisao"] == "cancelar"
    notice = organizer.get("/api/encontros/avisos").json()["cancelamentos"]
    assert [(item["id"], item["sport"]) for item in notice] == [(event_id, "Futebol")]
    assert set(notice[0]) == {"id", "sport", "start"}
    assert other.get("/api/encontros/avisos").json()["cancelamentos"] == []
    assert organizer.get("/api/encontros").json()["encontros"] == []


def test_denuncia_sessao_validacao_e_dados_da_visao(api):
    organizer, member, db = api
    event_route = "/api/encontros/" + "a" * 32 + "/denuncias"
    assert member.post(event_route, json={"motivo": "outro"}).status_code == 401
    signup(organizer, "organizador-validacao")
    signup(member, "membro-validacao")
    created = organizer.post("/api/encontros", json={
        "confirma_local_publico": True, "local_id": "campo-1", "esporte": "Futebol",
        "inicio": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
        "nivel": "todos", "idade": "todos", "formato": "dupla",
    }).json()
    event_id = created["id"]
    route = f"/api/encontros/{event_id}/denuncias"
    assert member.post(route, json={"motivo": "outro"}).status_code == 404
    assert member.post(event_route, json={"motivo": "outro"}).status_code == 404
    assert member.put(f"/api/encontros/{event_id}/participacao", json={}).status_code == 200
    for body in (
        {"motivo": "inválido"}, {"motivo": "outro", "detalhes": "x" * 501},
        {"motivo": "outro", "detalhes": "x\x00"}, {"motivo": "outro", "extra": 1},
        {"motivo": "outro", "pessoa_id": "invalido"},
    ):
        assert member.post(route, json=body).status_code == 400
    assert member.post(route, json={"motivo": "outro", "detalhes": "x" * 8192}).status_code == 400
    assert member.post(route, json={"motivo": "outro"}).json() == {"recebida": True}
    own = member.get("/api/encontros/meus").json()["encontros"][0]
    assert own["ja_denunciei"] is True and own["posso_denunciar"] is False
    assert not {"reporter_id", "target_id", "total", "relatos"} & own.keys()
    other = organizer.get("/api/encontros/meus").json()["encontros"][0]
    assert other["ja_denunciei"] is False and other["posso_denunciar"] is True
    with db.transaction() as conn:
        assert conn.execute("SELECT count(*) FROM event_reports").fetchone()[0] == 1
    assert member.post(route, json={"motivo": "spam"}).status_code == 409
    assert organizer.get("/api/encontros").json()["encontros"][0]["estado"] == "lotado"


def test_denuncia_membro_de_encontro_cancelado_apos_prazo(api):
    organizer, member, db = api
    signup(organizer, "organizador-prazo")
    signup(member, "membro-prazo")
    event = organizer.post("/api/encontros", json={
        "confirma_local_publico": True, "local_id": "campo-1", "esporte": "Futebol",
        "inicio": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
        "nivel": "todos", "idade": "todos", "formato": "dupla",
    }).json()
    event_id = event["id"]
    assert member.put(f"/api/encontros/{event_id}/participacao", json={}).status_code == 200
    assert organizer.post(f"/api/encontros/{event_id}/cancelamento", json={}).status_code == 200
    assert member.post(f"/api/encontros/{event_id}/denuncias", json={"motivo": "local"}).status_code == 201
    with db.transaction() as conn:
        conn.execute("UPDATE events SET start=? WHERE id=?",
                     ((datetime.now(timezone.utc) - timedelta(days=31)).isoformat(), event_id))
    assert organizer.post(f"/api/encontros/{event_id}/denuncias", json={"motivo": "local"}).status_code == 409


def test_resolucao_repetida_preserva_registro_e_privacidade(api):
    organizer, reporter, db = api
    signup(organizer, "organizador-repeticao")
    reporter_id = signup(reporter, "relator-repeticao")["usuario"]["id"]
    event = organizer.post("/api/encontros", json={
        "confirma_local_publico": True, "local_id": "campo-1", "esporte": "Futebol",
        "inicio": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
        "nivel": "todos", "idade": "todos", "formato": "dupla",
    }).json()["id"]
    assert reporter.put(f"/api/encontros/{event}/participacao", json={}).status_code == 200
    secret = "conteudo-sigiloso-relato"
    assert reporter.post(f"/api/encontros/{event}/denuncias",
                         json={"motivo": "outro", "detalhes": secret}).status_code == 201
    Accounts(db).ensure_admin("senha123")
    path = f"/api/admin/denuncias/{event}/resolucao"
    decision = {"decisao": "cancelar", "motivo": "Decisão original"}
    with httpx.Client(base_url=organizer.base_url, trust_env=False) as admin:
        admin.post("/api/sessao", json={"login": "admin", "senha": "senha123"}).raise_for_status()
        assert admin.post(path, json=decision, headers={"Origin": "https://externo.example"}).status_code == 403
        assert admin.post(path, json=decision).status_code == 200
        with db.transaction() as conn:
            original = dict(conn.execute("SELECT * FROM event_report_reviews WHERE event_id=?", (event,)).fetchone())
            event_before = dict(conn.execute("SELECT * FROM events WHERE id=?", (event,)).fetchone())
            report_before = [dict(row) for row in conn.execute("SELECT * FROM event_reports WHERE event_id=?", (event,))]
        notices = reporter.get("/api/encontros/avisos").json()
        assert admin.post(path, json=decision).status_code == 200
        for changed in ({"decisao": "cancelar", "motivo": "Motivo diferente"},
                        {"decisao": "arquivar", "motivo": "Decisão original"}):
            response = admin.post(path, json=changed)
            assert response.status_code == 409
            assert secret not in response.text and reporter_id not in response.text
            assert "decisão registrada" in response.json()["erro"]
        with db.transaction() as conn:
            assert dict(conn.execute("SELECT * FROM event_report_reviews WHERE event_id=?", (event,)).fetchone()) == original
            assert conn.execute("SELECT count(*) FROM event_report_reviews WHERE event_id=?", (event,)).fetchone()[0] == 1
            assert dict(conn.execute("SELECT * FROM events WHERE id=?", (event,)).fetchone()) == event_before
            assert [dict(row) for row in conn.execute("SELECT * FROM event_reports WHERE event_id=?", (event,))] == report_before
        assert reporter.get("/api/encontros/avisos").json() == notices


def test_politica_privacidade_publica_e_exclusao_de_conta(api):
    from pathlib import Path

    a, b, db = api
    root = Path(__file__).resolve().parents[2]
    public = db.path.parent.parent / "public"
    public.mkdir(exist_ok=True)
    (public / "privacidade.html").write_text((root / "site/privacidade.html").read_text())
    response = a.get("/privacidade.html")
    assert response.status_code == 200
    assert "revisão jurídica" in response.text and "prazo de retenção" in response.text
    assert "pendente de confirmação" in response.text
    signup(a, "pessoa-exclusao")
    signup(b, "pessoa-preservada")
    assert a.get("/privacidade.html").status_code == 200
    event_body = {"confirma_local_publico": True, "local_id": "campo-1", "esporte": "Futebol",
                  "inicio": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
                  "nivel": "todos", "idade": "todos", "formato": "dupla"}
    own = a.post("/api/encontros", json=event_body).json()["id"]
    other = b.post("/api/encontros", json=event_body).json()["id"]
    assert a.put(f"/api/encontros/{other}/participacao", json={}).status_code == 200
    assert a.request("DELETE", "/api/conta", json={"senha": "senha-incorreta"}).status_code == 403
    assert a.get("/api/me").json()["usuario"] is not None
    assert a.request("DELETE", "/api/conta", json={"senha": "senha-12345"}).status_code == 200
    assert a.get("/api/me").json()["usuario"] is None
    with db.transaction() as conn:
        assert conn.execute("SELECT 1 FROM events WHERE id=?", (own,)).fetchone() is None
        assert conn.execute("SELECT 1 FROM events WHERE id=?", (other,)).fetchone() is not None
    assert a.get("/../private/db.sqlite3").status_code == 404
    html = (root / "site/index.html").read_text()
    assert html.count('href="/privacidade.html"') >= 4


def test_api_recusa_local_de_classificacao_desconhecida(api, monkeypatch):
    a, _, _ = api
    from pontoativo_rag.encontros import Meetings

    signup(a, "pessoa-local-unknown")
    original = Meetings.criar_encontro

    def criar_com_local_desconhecido(self, usuario, dados):
        monkeypatch.setitem(self.places, "campo-1", {"id": "campo-1", "nome": "Campo", "ownership": "unknown"})
        return original(self, usuario, dados)

    monkeypatch.setattr(Meetings, "criar_encontro", criar_com_local_desconhecido)
    response = a.post("/api/encontros", json={
        "confirma_local_publico": True, "local_id": "campo-1", "esporte": "Futebol",
        "inicio": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
        "nivel": "todos", "idade": "todos", "formato": "dupla",
    })
    assert response.status_code == 400
    assert "classificados como públicos" in response.json()["erro"]


def test_publicacao_http_repetida_preserva_identificacao(api):
    a, _, _ = api
    signup(a, "pessoa-idempotencia")
    body = {"confirma_local_publico": True, "local_id": "campo-1", "esporte": "Futebol",
            "inicio": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
            "nivel": "todos", "idade": "todos", "formato": "dupla",
            "request_id": "pedido-http-repetido-123"}
    first = a.post("/api/encontros", json=body)
    second = a.post("/api/encontros", json=body)
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    assert len(a.get("/api/encontros").json()["encontros"]) == 1


def test_servidor_entrega_modulo_es_com_mime_javascript(api):
    from pathlib import Path

    client, _, db = api
    public = db.path.parent.parent / "public"
    public.mkdir(exist_ok=True)
    source = Path(__file__).resolve().parents[2] / "site" / "encontros-util.mjs"
    (public / source.name).write_bytes(source.read_bytes())
    response = client.get("/encontros-util.mjs")
    assert response.status_code == 200
    assert response.headers["content-type"].split(";")[0] in ("text/javascript", "application/javascript")
    assert "montarPublicacao" in response.text

"""Esqueci a senha: e-mail na conta, link de uso único por 1 hora."""
import time
from functools import partial
from http.server import ThreadingHTTPServer
from threading import Event, Thread

import httpx
import pytest

from pontoativo_rag.contas import Accounts
from pontoativo_rag.limites import Limite
from pontoativo_rag.persistencia import Database
from pontoativo_rag.web import Handler


class Correio:
    """Guarda os e-mails em vez de mandar."""

    def __init__(self):
        self.enviados = []
        self.chegou = Event()

    def __call__(self, email, apelido, link):
        self.enviados.append((email, apelido, link))
        self.chegou.set()

    def esperar(self, quantos=1):
        prazo = time.time() + 5
        while len(self.enviados) < quantos and time.time() < prazo:
            time.sleep(0.02)
        return self.enviados


@pytest.fixture
def servidor(tmp_path):
    public = tmp_path / "public"
    public.mkdir()
    (public / "index.html").write_text("<!doctype html><title>PontoAtivo</title>")
    db = Database(tmp_path / "db.sqlite3")
    correio = Correio()

    class Chat:
        def answer(self, question, foco="locais"):
            return {}

    limits = {"senha": Limite(50, 900, "Muitos pedidos.")}
    factory = partial(Handler, chat=Chat(), accounts=Accounts(db), limits=limits,
                      mailer=correio, directory=str(public))
    server = ThreadingHTTPServer(("127.0.0.1", 0), factory)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}"
    with httpx.Client(base_url=url, headers={"Origin": url}, trust_env=False) as a, \
            httpx.Client(base_url=url, headers={"Origin": url}, trust_env=False) as b:
        yield a, b, correio, db, url
    server.shutdown()
    server.server_close()
    thread.join()


def cadastrar(client, login, email=None, senha="senha-12345"):
    corpo = {"login": login, "senha": senha, "apelido": login.title(), "idade": "25-34", "genero": "nao_informar"}
    if email is not None:
        corpo["email"] = email
    resposta = client.post("/api/conta", json=corpo)
    assert resposta.status_code == 201, resposta.text
    return resposta.json()["usuario"]


def token_do_link(link):
    return link.split("#redefinir-senha=", 1)[1]


def test_link_do_email_troca_a_senha_uma_vez_e_encerra_sessoes(servidor):
    a, b, correio, _, url = servidor
    usuario = cadastrar(a, "ana", "Ana@Exemplo.com")
    assert usuario["email"] == "ana@exemplo.com"
    pedido = b.post("/api/conta/esqueci-senha", json={"identificacao": "ana"})
    assert pedido.status_code == 200
    [(email, apelido, link)] = correio.esperar()
    assert (email, apelido) == ("ana@exemplo.com", "Ana")
    assert link.startswith(url + "/#redefinir-senha=")
    token = token_do_link(link)

    assert b.post("/api/conta/redefinir-senha", json={"token": token, "senha_nova": "curta"}).status_code == 400
    trocada = b.post("/api/conta/redefinir-senha", json={"token": token, "senha_nova": "senha-nova-2026"})
    assert trocada.status_code == 200 and trocada.json()["usuario"]["apelido"] == "Ana"
    assert b.get("/api/me").json()["usuario"]["id"] == usuario["id"]  # já entra na conta
    assert a.get("/api/me").json()["usuario"] is None  # a sessão antiga caiu
    # O link vale uma vez só; a senha antiga não entra mais e a nova entra.
    assert b.post("/api/conta/redefinir-senha", json={"token": token, "senha_nova": "outra-senha-9"}).status_code == 400
    assert a.post("/api/sessao", json={"login": "ana", "senha": "senha-12345"}).status_code == 401
    assert a.post("/api/sessao", json={"login": "ana", "senha": "senha-nova-2026"}).status_code == 200


def test_pedido_pelo_email_e_resposta_igual_para_conta_que_nao_existe(servidor):
    a, b, correio, _, _ = servidor
    cadastrar(a, "bia", "bia@exemplo.com")
    cadastrar(a, "sememail")
    respostas = [b.post("/api/conta/esqueci-senha", json={"identificacao": valor})
                 for valor in ("BIA@exemplo.com", "ninguem", "sememail", "x@y.com")]
    assert {r.status_code for r in respostas} == {200}
    assert len({r.json()["mensagem"] for r in respostas}) == 1  # não revela quem existe
    time.sleep(0.2)
    assert [e for e, _, _ in correio.esperar()] == ["bia@exemplo.com"]
    assert b.post("/api/conta/esqueci-senha", json={"identificacao": " "}).status_code == 400


def test_pedido_novo_invalida_o_link_anterior_e_link_expira(servidor):
    a, b, correio, db, _ = servidor
    cadastrar(a, "caio", "caio@exemplo.com")
    b.post("/api/conta/esqueci-senha", json={"identificacao": "caio"})
    b.post("/api/conta/esqueci-senha", json={"identificacao": "caio"})
    primeiro, segundo = [token_do_link(link) for _, _, link in correio.esperar(2)]
    assert b.post("/api/conta/redefinir-senha", json={"token": primeiro, "senha_nova": "senha-nova-1"}).status_code == 400
    with db.transaction() as conn:
        conn.execute("UPDATE password_resets SET expires=?", (time.time() - 1,))
    assert b.post("/api/conta/redefinir-senha", json={"token": segundo, "senha_nova": "senha-nova-1"}).status_code == 400


def test_trocar_email_pede_a_senha_e_nao_aparece_no_perfil(servidor):
    a, b, _, _, _ = servidor
    usuario = cadastrar(a, "davi")
    assert usuario["email"] == ""
    assert a.put("/api/conta/email", json={"email": "davi@exemplo.com", "senha": "errada"}).status_code == 403
    assert a.put("/api/conta/email", json={"email": "não é e-mail", "senha": "senha-12345"}).status_code == 400
    ok = a.put("/api/conta/email", json={"email": "Davi@Exemplo.com", "senha": "senha-12345"})
    assert ok.status_code == 200 and ok.json()["email"] == "davi@exemplo.com"
    assert a.get("/api/me").json()["usuario"]["email"] == "davi@exemplo.com"
    assert "email" not in Accounts.read_profile(a_conta(servidor), usuario["id"])
    assert b.put("/api/conta/email", json={"email": "x@y.com", "senha": "senha-12345"}).status_code == 401


def a_conta(servidor):
    *_, db, _ = servidor
    return Accounts(db)


def test_sem_gmail_configurado_avisa(tmp_path, monkeypatch):
    monkeypatch.delenv("PONTOATIVO_GMAIL_APP_PASSWORD", raising=False)
    public = tmp_path / "public"
    public.mkdir()
    (public / "index.html").write_text("<!doctype html>")

    class Chat:
        def answer(self, question, foco="locais"):
            return {}

    factory = partial(Handler, chat=Chat(), accounts=Accounts(Database(tmp_path / "db.sqlite3")),
                      directory=str(public))
    server = ThreadingHTTPServer(("127.0.0.1", 0), factory)
    Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    try:
        with httpx.Client(base_url=url, headers={"Origin": url}, trust_env=False) as c:
            resposta = c.post("/api/conta/esqueci-senha", json={"identificacao": "ana"})
        assert resposta.status_code == 503
    finally:
        server.shutdown()
        server.server_close()

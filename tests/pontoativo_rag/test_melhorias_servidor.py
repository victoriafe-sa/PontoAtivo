"""Compressão, cabeçalhos de segurança, limites por IP e senha/exclusão da conta."""
import gzip
from datetime import datetime, timedelta, timezone
from functools import partial
from http.server import ThreadingHTTPServer
from threading import Thread

import httpx
import pytest

from pontoativo_rag.amigos import Amigos
from pontoativo_rag.contas import Accounts
from pontoativo_rag.encontros import Meetings
from pontoativo_rag.limites import Limite
from pontoativo_rag.persistencia import ApiError, Database
from pontoativo_rag.web import Handler, ip_sem_porta


@pytest.fixture
def servidor(tmp_path):
    public = tmp_path / "public"
    (public / "data").mkdir(parents=True)
    (public / "index.html").write_text("<!doctype html><title>PontoAtivo</title>" + "x" * 3000)
    (public / "data" / "locais.js").write_text("window.PA_LOCAIS = [" + '{"n": "PEC"},' * 2000 + "];")
    (public / "styles.css").write_text("body{}")  # pequeno: vai sem compressão
    db = Database(tmp_path / "private" / "db.sqlite3")

    class Chat:
        def answer(self, question, foco="locais"):
            return {"rota": "mapa", "busca": question}

    limits = {"perguntar": Limite(2, 60, "Muitas perguntas."), "conta": Limite(5, 3600, "Muitas contas.")}
    factory = partial(Handler, chat=Chat(), accounts=Accounts(db),
                      meetings=Meetings(db, [{"ownership": "public", "id": "campo-1", "nome": "Campo 1", "regiao": "Ceilândia"}]),
                      friends=Amigos(db), limits=limits, directory=str(public))
    server = ThreadingHTTPServer(("127.0.0.1", 0), factory)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}"
    with httpx.Client(base_url=url, headers={"Origin": url}, trust_env=False) as a, \
            httpx.Client(base_url=url, headers={"Origin": url}, trust_env=False) as b:
        yield a, b, public, db
    server.shutdown()
    server.server_close()
    thread.join()


def cadastrar(client, login, senha="senha-12345"):
    result = client.post("/api/conta", json={"login": login, "senha": senha, "apelido": login,
                                             "idade": "25-34", "genero": "nao_informar"})
    assert result.status_code == 201, result.text
    return result.json()["usuario"]


def test_arquivos_grandes_vao_comprimidos_e_com_cache(servidor):
    a, _, public, _ = servidor
    original = (public / "data" / "locais.js").read_bytes()
    resposta = a.get("/data/locais.js?v=1", headers={"Accept-Encoding": "gzip"})
    assert resposta.status_code == 200
    assert resposta.headers["content-encoding"] == "gzip"
    assert resposta.headers["vary"] == "Accept-Encoding"
    assert resposta.content == original  # o httpx descomprime
    assert int(resposta.headers["content-length"]) < len(original) / 5
    assert "javascript" in resposta.headers["content-type"]
    # Na segunda visita, o navegador só confere se mudou.
    etag = resposta.headers["etag"]
    assert a.get("/data/locais.js", headers={"Accept-Encoding": "gzip", "If-None-Match": etag}).status_code == 304
    # Sem gzip no pedido ou arquivo pequeno: segue o caminho normal, sem compressão.
    assert "content-encoding" not in a.get("/data/locais.js", headers={"Accept-Encoding": "identity"}).headers
    assert "content-encoding" not in a.get("/styles.css", headers={"Accept-Encoding": "gzip"}).headers
    # Arquivos fora da lista pública continuam escondidos.
    assert a.get("/../private/db.sqlite3", headers={"Accept-Encoding": "gzip"}).status_code == 404
    assert gzip.decompress(gzip.compress(original)) == original


def test_cabecalhos_de_seguranca(servidor):
    a, _, _, _ = servidor
    pagina = a.get("/", headers={"Accept-Encoding": "gzip"})
    assert pagina.status_code == 200
    assert pagina.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in pagina.headers["content-security-policy"]
    assert "object-src 'none'" in pagina.headers["content-security-policy"]
    assert pagina.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert pagina.headers["x-content-type-options"] == "nosniff"
    api = a.get("/api/me")
    assert api.headers["x-frame-options"] == "DENY"
    assert "strict-transport-security" not in api.headers  # só com origem HTTPS


def test_limite_por_ip_devolve_429_com_espera(servidor):
    a, _, _, _ = servidor
    for _ in range(2):
        assert a.post("/api/perguntar", json={"pergunta": "quadra em Taguatinga"}).status_code == 200
    bloqueado = a.post("/api/perguntar", json={"pergunta": "quadra em Taguatinga"})
    assert bloqueado.status_code == 429
    assert bloqueado.json()["erro"] == "Muitas perguntas."
    assert 1 <= int(bloqueado.headers["retry-after"]) <= 60


def test_limite_libera_depois_da_janela_e_respeita_o_total():
    agora = [0.0]
    limite = Limite(2, 60, "x", global_max=3, global_janela=3600, relogio=lambda: agora[0])
    limite.conferir("1.1.1.1")
    limite.conferir("1.1.1.1")
    with pytest.raises(ApiError) as erro:
        limite.conferir("1.1.1.1")
    assert erro.value.status == 429 and erro.value.retry_after == 60
    limite.conferir("2.2.2.2")  # outro IP tem a sua cota...
    with pytest.raises(ApiError):
        limite.conferir("3.3.3.3")  # ...mas o total do servidor acabou
    agora[0] = 61
    with pytest.raises(ApiError) as erro:
        limite.conferir("1.1.1.1")  # a janela por IP passou, o total de 1 hora não
    assert erro.value.retry_after == 3600 - 61
    agora[0] = 3601
    limite.conferir("1.1.1.1")


def test_ip_do_proxy_da_azure_sem_porta():
    assert ip_sem_porta("203.0.113.7:51234") == "203.0.113.7"
    assert ip_sem_porta("[2001:db8::1]:443") == "2001:db8::1"
    assert ip_sem_porta("2001:db8::1") == "2001:db8::1"
    assert ip_sem_porta("203.0.113.7") == "203.0.113.7"


def test_senha_longa_e_troca_de_senha_encerra_outras_sessoes(servidor):
    a, b, _, _ = servidor
    frase = "minha frase-senha bem comprida 2026"
    cadastrar(a, "pessoa-frase", frase)
    assert b.post("/api/sessao", json={"login": "pessoa-frase", "senha": frase}).status_code == 200
    assert a.put("/api/conta/senha", json={"senha_atual": "errada", "senha_nova": "outra-senha-1"}).status_code == 403
    assert a.put("/api/conta/senha", json={"senha_atual": frase, "senha_nova": "curta"}).status_code == 400
    assert a.put("/api/conta/senha", json={"senha_atual": frase, "senha_nova": "x" * 65}).status_code == 400
    trocada = a.put("/api/conta/senha", json={"senha_atual": frase, "senha_nova": "outra-senha-1"})
    assert trocada.status_code == 200
    assert a.get("/api/me").json()["usuario"]["apelido"] == "pessoa-frase"  # sessão nova
    assert b.get("/api/me").json()["usuario"] is None  # a outra sessão caiu
    assert b.post("/api/sessao", json={"login": "pessoa-frase", "senha": frase}).status_code == 401
    assert b.post("/api/sessao", json={"login": "pessoa-frase", "senha": "outra-senha-1"}).status_code == 200


def test_troca_de_senha_trava_depois_de_cinco_erros(servidor):
    a, _, _, _ = servidor
    cadastrar(a, "pessoa-trava")
    for _ in range(5):
        assert a.put("/api/conta/senha", json={"senha_atual": "errada", "senha_nova": "outra-senha-1"}).status_code == 403
    assert a.put("/api/conta/senha", json={"senha_atual": "senha-12345", "senha_nova": "outra-senha-1"}).status_code == 429


def test_excluir_conta_apaga_tudo_da_pessoa(servidor):
    a, b, _, db = servidor
    pessoa = cadastrar(a, "pessoa-sai")
    amiga = cadastrar(b, "pessoa-fica")
    evento = a.post("/api/encontros", json={
        "confirma_local_publico": True, "local_id": "campo-1", "esporte": "Futebol",
        "inicio": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
        "nivel": "todos", "idade": "todos", "formato": "dupla",
    })
    assert evento.status_code == 201
    assert b.put(f"/api/encontros/{evento.json()['id']}/participacao", json={}).status_code == 200
    # Amizade e nota exigem um encontro já realizado: entram direto no banco.
    with db.transaction() as con:
        par = sorted((pessoa["id"], amiga["id"]))
        con.execute("INSERT INTO friendships VALUES(?,?,?,?,?)", (*par, amiga["id"], "aceito", "2026-11-01"))
        con.execute("INSERT INTO notas VALUES(?,?,?,?)", (amiga["id"], pessoa["id"], 5, "2026-11-01"))
        con.execute("INSERT INTO notas VALUES(?,?,?,?)", (pessoa["id"], amiga["id"], 4, "2026-11-01"))
    assert a.put("/api/conta/preferencias", json={"esportes": ["Futebol"], "regiao": ""}).status_code == 200

    assert a.request("DELETE", "/api/conta", json={"senha": "errada"}).status_code == 403
    excluida = a.request("DELETE", "/api/conta", json={"senha": "senha-12345"})
    assert excluida.status_code == 200
    assert "Max-Age=0" in excluida.headers["set-cookie"]
    assert a.get("/api/me").json()["usuario"] is None
    assert a.post("/api/sessao", json={"login": "pessoa-sai", "senha": "senha-12345"}).status_code == 401

    with db.transaction() as con:
        for tabela, coluna in (("users", "id"), ("sessions", "user_id"), ("preferences", "user_id"),
                               ("members", "user_id"), ("events", "organizer"), ("friendships", "user_a"),
                               ("friendships", "user_b"), ("notas", "rated"), ("notas", "rater")):
            total = con.execute(f"SELECT count(*) FROM {tabela} WHERE {coluna}=?", (pessoa["id"],)).fetchone()[0]
            assert total == 0, tabela
        assert con.execute("SELECT count(*) FROM members").fetchone()[0] == 0
    # A outra pessoa continua com a conta e sem o encontro que sumiu.
    assert b.get("/api/me").json()["usuario"]["apelido"] == "pessoa-fica"
    assert b.get("/api/encontros/meus").json()["encontros"] == []
    assert b.get("/api/amigos").status_code == 200


def test_admin_nao_troca_senha_nem_exclui_pela_api(servidor):
    a, _, _, db = servidor
    Accounts(db).ensure_admin("senha-admin-longa-123")
    assert a.post("/api/sessao", json={"login": "admin", "senha": "senha-admin-longa-123"}).status_code == 200
    assert a.request("DELETE", "/api/conta", json={"senha": "senha-admin-longa-123"}).status_code == 403
    assert a.put("/api/conta/senha", json={"senha_atual": "senha-admin-longa-123",
                                           "senha_nova": "nova-senha-123"}).status_code == 403


def test_barra_do_mapa_usa_a_api_quando_nao_ha_ollama(tmp_path, monkeypatch):
    """Na Azure não há Ollama: com provedor Groq, a classificação também vai para a API."""
    import json

    from pontoativo_rag import chat as chat_mod
    from pontoativo_rag.configuracao import Settings

    monkeypatch.setenv("PONTOATIVO_LLM_PROVIDER", "groq")
    monkeypatch.setenv("PONTOATIVO_LLM_API_KEY", "chave-de-teste")
    chat = chat_mod.Chat(Settings.from_env(root=tmp_path))
    classificador = chat.model
    assert isinstance(classificador, chat_mod.ClassificadorAPI)
    assert classificador.model  # modelo padrão do provedor
    pedidos = []

    class Falso:
        def complete(self, system, user, **kwargs):
            pedidos.append(kwargs)
            return json.dumps({"rota": "mapa", "busca": "quadra de vôlei no Gama"})

    classificador.cliente = Falso()
    assert chat.classify("tem vôlei perto do Gama?") == {"rota": "mapa", "busca": "quadra de vôlei no Gama"}
    assert "options" not in pedidos[0] and "schema" in pedidos[0]
    chat.close()


def test_barra_do_mapa_usa_o_gemini_quando_ele_e_o_provedor(tmp_path, monkeypatch):
    from pontoativo_rag import chat as chat_mod
    from pontoativo_rag.clientes_llm import GeminiClient
    from pontoativo_rag.configuracao import Settings

    monkeypatch.setenv("PONTOATIVO_LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "chave-de-teste")
    monkeypatch.delenv("PONTOATIVO_LLM_API_MODEL", raising=False)
    chat = chat_mod.Chat(Settings.from_env(root=tmp_path))
    assert isinstance(chat.model, chat_mod.ClassificadorAPI)
    assert isinstance(chat.model.cliente.cliente, GeminiClient)
    assert chat.model.model == "gemini-3.5-flash-lite"
    chat.close()


@pytest.mark.parametrize("modelos, esperado", [
    (["gemma4:12b", "llama3.2:3b"], True),   # Ollama com o modelo de visão
    (["llama3.2:3b"], False),                 # Ollama sem o modelo
    (None, False),                            # sem Ollama (ex.: Azure)
])
def test_leitura_de_cartaz_so_com_ollama_e_modelo_de_visao(tmp_path, monkeypatch, modelos, esperado):
    import httpx

    from pontoativo_rag import chat as chat_mod
    from pontoativo_rag.configuracao import Settings

    monkeypatch.setenv("PONTOATIVO_OLLAMA_MODEL_IMAGEM", "gemma4:12b")
    consultas = []

    def get(url, **kwargs):
        consultas.append(url)
        if modelos is None:
            raise httpx.ConnectError("sem Ollama")
        return httpx.Response(200, json={"models": [{"name": nome} for nome in modelos]})

    monkeypatch.setattr(httpx, "get", get)
    chat = chat_mod.Chat(Settings.from_env(root=tmp_path))
    assert chat.leitura_cartaz() is esperado
    assert chat.leitura_cartaz() is esperado
    assert len(consultas) == 1  # o resultado fica guardado; não consulta a cada visita
    assert consultas[0].endswith("/api/tags")
    chat.close()


def test_teto_do_servidor_tem_mensagem_propria():
    """Com o modelo pago, o teto diário do servidor não deve culpar a rede da pessoa."""
    limite = Limite(5, 60, "Muitas desta rede.", global_max=1, global_janela=86400,
                    mensagem_global="Limite diário do servidor atingido.", relogio=lambda: 0.0)
    limite.conferir("1.1.1.1")
    with pytest.raises(ApiError) as erro:
        limite.conferir("2.2.2.2")
    assert str(erro.value) == "Limite diário do servidor atingido."


def test_perguntas_e_cartazes_tem_teto_diario_configuravel(monkeypatch):
    from pontoativo_rag.limites import limites_padrao

    limites = limites_padrao()
    assert (limites["perguntar"].global_max, limites["perguntar"].global_janela) == (600, 86400)
    assert (limites["imagem"].global_max, limites["imagem"].global_janela) == (100, 86400)
    monkeypatch.setenv("PONTOATIVO_LIMITE_DIARIO_PERGUNTAS", "50")
    monkeypatch.setenv("PONTOATIVO_LIMITE_DIARIO_CARTAZES", "5")
    limites = limites_padrao()
    assert limites["perguntar"].global_max == 50 and limites["imagem"].global_max == 5
    monkeypatch.setenv("PONTOATIVO_LIMITE_DIARIO_PERGUNTAS", "0")  # 0 desliga o teto
    assert limites_padrao()["perguntar"].global_max is None

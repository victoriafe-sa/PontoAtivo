import json
import threading
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from types import SimpleNamespace

from pontoativo_rag import web
from pontoativo_rag.agentes import coordenador
from pontoativo_rag.configuracao import Settings
from pontoativo_rag.geracao import GroundedAnswer, LLMUnavailable
from pontoativo_rag.recuperacao import RetrievedChunk


class FakeModel:
    def __init__(self, reply="", error=None):
        self.reply = reply
        self.error = error
        self.calls = []

    def complete(self, system, user, *, schema=None, options=None):
        self.calls.append((system, user, schema))
        self.options = options
        if self.error is not None:
            raise self.error
        return self.reply if isinstance(self.reply, str) else json.dumps(self.reply)


def _chunk(index: int, text: str = "Trecho do documento.") -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=f"c{index}",
        source_id=f"00{index}",
        title=f"Fonte {index}",
        institution="SEL-DF",
        location=f"dados/rag/fontes/00{index}.pdf",
        text=text,
        distance=0.2,
        matched_segments=1,
        page_number=index,
    )


@pytest.fixture
def chat(tmp_path: Path) -> web.Chat:
    return web.Chat(Settings.from_env(root=tmp_path))


def test_duvidas_atende_usuarios_simultaneos(chat, monkeypatch):
    encontro = threading.Barrier(3)
    criacoes = []

    def responder(pergunta):
        encontro.wait(timeout=5)
        return SimpleNamespace(mode="rag", answer=pergunta, cited=[], provenance={}), 0

    def criar(settings):
        criacoes.append(settings)
        return SimpleNamespace(responder=responder)

    monkeypatch.setattr(coordenador, "criar_fluxo_documental", criar)
    perguntas = ["O Parque da Cidade é acessível?", "Como começo a correr?", "Quem pode participar?"]
    with ThreadPoolExecutor(3) as pool:
        respostas = list(pool.map(lambda p: chat.answer(p, foco="duvidas"), perguntas))
    assert [r["resposta"] for r in respostas] == perguntas
    assert len(criacoes) == 1
    assert criacoes[0].llm_provider == "gemini"
    assert criacoes[0].llm_api_model == "gemini-3.5-flash-lite"


def _use_rag(monkeypatch, answer: GroundedAnswer) -> list:
    calls = []
    def fake_answer(question):
        calls.append(question)
        return answer, {}

    monkeypatch.setattr(
        coordenador, "criar_fluxo_documental",
        lambda settings: SimpleNamespace(responder=fake_answer),
    )
    return calls


@pytest.mark.parametrize(
    "question",
    ["Jogar bola em Brasília", "onde posso jogar futebol no DF?", "Jogar futebol no Distrito Federal!"],
)
def test_busca_direta_de_futebol_no_df_nao_chama_o_modelo(chat, question):
    chat.model = FakeModel(error=AssertionError("não deveria chamar o modelo"))

    assert chat.answer(question) == {"rota": "mapa", "busca": "futebol em Brasília"}


def test_rota_mapa_devolve_busca_reescrita(chat):
    chat.model = FakeModel({"rota": "mapa", "busca": "  campo de futebol em Taguatinga  "})

    assert chat.answer("tem campo pra bater uma pelada em Taguatinga?") == {
        "rota": "mapa",
        "busca": "campo de futebol em Taguatinga",
    }
    _, user, schema = chat.model.calls[0]
    assert user == "tem campo pra bater uma pelada em Taguatinga?"
    assert schema == web.SCHEMA
    assert chat.model.options == web.CLASSIFICATION_OPTIONS


@pytest.mark.parametrize("route", ["fora_escopo", "esclarecer"])
def test_rotas_sem_busca_descartam_campo_busca(chat, route):
    chat.model = FakeModel({"rota": route, "busca": "ignorado"})

    assert chat.answer("pergunta qualquer") == {"rota": route}


@pytest.mark.parametrize(
    "reply",
    [
        {"rota": "outra", "busca": ""},
        {"rota": "mapa", "busca": "x" * 1001},
        {"rota": "mapa"},
        ["mapa"],
    ],
)
def test_classificacao_invalida_gera_value_error(chat, reply):
    chat.model = FakeModel(reply)

    with pytest.raises(ValueError):
        chat.answer("pergunta")


@pytest.mark.parametrize(
    "question",
    ["pec no gama?", "PEC no Gama", "onde tem pec no gama?", "Quadra de areia no Guará!",
     "campo de futebol em Taguatinga", "tem pista de skate em Ceilândia?",
     "campo sintético no Gama", "campo society em Samambaia", "campo de terra batida no Gama",
     "parquinho no Gama", "onde tem parque infantil em Taguatinga?", "playground na Asa Norte"],
)
def test_tipo_e_regiao_vao_direto_ao_mapa(chat, question):
    chat.model = FakeModel(error=AssertionError("não deveria chamar o modelo"))

    assert chat.answer(question) == {"rota": "mapa", "busca": question}


@pytest.mark.parametrize(
    "question",
    ["campo de futebol e cassino em Brasília", "matrícula no Centro Olímpico do Gama",
     "horário do pec no gama", "pec"],
)
def test_pergunta_com_outras_palavras_passa_pelo_modelo(chat, question):
    chat.model = FakeModel({"rota": "esclarecer", "busca": ""})

    assert chat.answer(question) == {"rota": "esclarecer"}


@pytest.mark.parametrize("busca", ["", "   "])
def test_mapa_com_busca_vazia_usa_a_pergunta(chat, busca):
    chat.model = FakeModel({"rota": "mapa", "busca": busca})

    assert chat.answer("onde tem pec no gama?") == {"rota": "mapa", "busca": "onde tem pec no gama?"}


def test_foco_duvidas_vai_direto_aos_documentos_sem_classificar(chat, monkeypatch):
    retrieved = [_chunk(1)]
    answer = GroundedAnswer(
        question="q", mode="rag", answer="Inscrição pelo SISCOP [F1].",
        retrieved=retrieved, cited=retrieved,
    )
    calls = _use_rag(monkeypatch, answer)
    chat.model = FakeModel(error=AssertionError("não deveria classificar"))

    result = chat.answer("pec no gama?", "duvidas")

    assert calls == ["pec no gama?"]
    assert result["rota"] == "duvidas"
    assert result["resposta"] == "Inscrição pelo SISCOP [F1]."


@pytest.mark.parametrize(("pergunta", "busca"), [
    ("onde jogar bola no gama", "futebol no Gama"),
    ("onde fica o campo de futebol na asa norte", "campo de futebol na Asa Norte"),
])
def test_foco_duvidas_encaminha_localizacao_para_mapa(chat, monkeypatch, pergunta, busca):
    calls = _use_rag(monkeypatch, None)
    chat.model = FakeModel({"rota": "mapa", "busca": busca})
    assert chat.answer(pergunta, "duvidas") == {"rota": "mapa", "busca": busca}
    assert calls == []


def test_foco_duvidas_mantem_pergunta_de_programa_nos_documentos(chat, monkeypatch):
    answer = GroundedAnswer(question="q", mode="rag", answer="Inscrição pelo SISCOP.",
                            retrieved=[], cited=[])
    calls = _use_rag(monkeypatch, answer)
    chat.model = FakeModel({"rota": "duvidas", "busca": ""})
    pergunta = "Onde faço matrícula no Centro Olímpico?"
    assert chat.answer(pergunta, "duvidas")["rota"] == "duvidas"
    assert calls == [pergunta]


def test_foco_duvidas_ainda_barra_termo_improprio(chat, monkeypatch):
    calls = _use_rag(monkeypatch, None)

    result = chat.answer("matrícula no COP e sexo", "duvidas")

    assert result["rota"] == "fora_escopo" and calls == []


def test_pergunta_complexa_na_barra_de_locais_indica_a_aba_duvidas(chat, monkeypatch):
    calls = _use_rag(monkeypatch, None)
    chat.model = FakeModel({"rota": "duvidas", "busca": ""})

    assert chat.answer("como faço matrícula no COP?") == {"rota": "duvidas"}
    assert calls == []


def test_json_malformado_gera_value_error(chat):
    chat.model = FakeModel("isto não é json")

    with pytest.raises(ValueError):
        chat.answer("pergunta")


def test_rota_documentos_com_rag_mostra_apenas_fontes_citadas(chat, monkeypatch):
    retrieved = [_chunk(1), _chunk(2), _chunk(3)]
    answer = GroundedAnswer(
        question="matrícula no COP",
        mode="rag",
        answer="A matrícula é presencial [F2].",
        retrieved=retrieved,
        cited=[retrieved[1]],
    )
    calls = _use_rag(monkeypatch, answer)
    chat.model = FakeModel({"rota": "documentos", "busca": ""})

    result = chat.answer("como faço matrícula no COP?")

    assert calls == ["como faço matrícula no COP?"]
    registro_path = chat.settings.data_dir / "registros-agentes" / f"{result.pop('execucao_id')}.json"
    registro = json.loads(registro_path.read_text(encoding="utf-8"))
    assert registro["fluxo"] == "documental"
    assert registro["resultado"] == "rag"
    assert registro["fontes"][0]["referencia"] == "F2"
    assert result == {
        "rota": "documentos",
        "modo": "rag",
        "resposta": "A matrícula é presencial [F2].",
        "provenance": {},
        "fontes": [
            {
                "referencia": "F2",
                "titulo": "Fonte 2",
                "url": "dados/rag/fontes/002.pdf",
                "paginas": "2",
                "trecho": "",
            }
        ],
    }


@pytest.mark.parametrize("foco", ["locais", "duvidas"])
def test_falha_de_geracao_nao_expoe_diagnostico_ou_trechos(chat, monkeypatch, foco):
    retrieved = [_chunk(1, "a" * 700), _chunk(2)]
    answer = GroundedAnswer(
        question="q",
        mode="recuperacao_sem_geracao",
        answer="Trechos recuperados.",
        retrieved=retrieved,
    )
    _use_rag(monkeypatch, answer)
    chat.model = FakeModel({"rota": "documentos", "busca": ""})

    result = chat.answer("q", foco=foco)

    if foco == "duvidas":
        assert [f["trecho"] for f in result["fontes"]] == [c.text[:600] for c in retrieved]
        # Diz por que não há resposta e aponta para os trechos, sem parecer erro do site.
        assert result["resposta"] == ("Não encontrei uma resposta segura para essa pergunta. "
                                      "Veja abaixo os trechos das fontes oficiais que mais se aproximam.")
    else:
        assert result["fontes"] == []
        assert result["resposta"] == "Não consegui responder agora. Tente novamente em instantes."
    assert result["modo"] == "recuperacao_sem_geracao"


def test_sem_evidencias_nao_apresenta_resultados_como_fontes(chat, monkeypatch):
    _use_rag(monkeypatch, GroundedAnswer(
        "q", "abstencao", "diagnóstico interno", [_chunk(1)],
    ))
    result = chat.answer("q", foco="duvidas")
    assert result["fontes"] == []
    assert result["resposta"] == (
        "Não encontrei informações suficientes nas fontes disponíveis para responder à sua pergunta."
    )


def test_pipeline_e_montado_uma_unica_vez(chat, monkeypatch):
    builds = []
    def criar_fluxo(settings):
        builds.append(1)
        return SimpleNamespace(
            responder=lambda question: (
                GroundedAnswer(question, "abstencao", "", []), 0.0,
            )
        )

    monkeypatch.setattr(coordenador, "criar_fluxo_documental", criar_fluxo)
    chat.model = FakeModel({"rota": "documentos", "busca": ""})

    chat.answer("primeira")
    chat.answer("segunda")

    assert builds == [1]


class FakeChat:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.questions = []
        self.focos = []

    def answer(self, question, foco="locais"):
        self.questions.append(question)
        self.focos.append(foco)
        if self.error is not None:
            raise self.error
        return self.result


@pytest.fixture
def server(tmp_path: Path):
    (tmp_path / "index.html").write_text("<h1>PontoAtivo</h1>", encoding="utf-8")
    fake = FakeChat(result={"rota": "esclarecer"})
    handler = partial(web.Handler, chat=fake, directory=str(tmp_path))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}", fake
    finally:
        httpd.shutdown()
        httpd.server_close()


def _post(base: str, path: str, body: bytes) -> tuple[int, dict, dict]:
    request = urllib.request.Request(
        base + path, data=body, method="POST", headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, dict(response.headers), json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), json.loads(error.read())


def _json(payload) -> bytes:
    return json.dumps(payload).encode("utf-8")


def test_servidor_entrega_arquivos_estaticos(server):
    base, _ = server

    with urllib.request.urlopen(base + "/", timeout=5) as response:
        assert response.status == 200
        assert "PontoAtivo" in response.read().decode("utf-8")


def test_arquivos_do_site_sao_conferidos_a_cada_visita(server):
    base, _ = server

    with urllib.request.urlopen(base + "/", timeout=5) as response:
        assert response.headers["Cache-Control"] == "no-cache"
    # A API continua sem cache nenhum.
    status, headers, _ = _post(base, "/api/perguntar", _json({"pergunta": "Onde jogar?"}))
    assert headers["Cache-Control"] == "no-store"


def test_perguntar_responde_json_e_remove_espacos(server):
    base, fake = server

    status, headers, payload = _post(base, "/api/perguntar", _json({"pergunta": "  Onde jogar?  "}))

    assert status == 200
    assert payload == {"rota": "esclarecer"}
    assert fake.questions == ["Onde jogar?"]
    assert headers["Content-Type"] == "application/json; charset=utf-8"
    assert headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize(("body", "foco"), [({}, "locais"), ({"foco": "duvidas"}, "duvidas")])
def test_perguntar_repassa_o_foco_da_barra(server, body, foco):
    base, fake = server

    status, _, _ = _post(base, "/api/perguntar", _json({"pergunta": "oi", **body}))

    assert status == 200
    assert fake.focos == [foco]


def test_foco_desconhecido_devolve_400(server):
    base, fake = server

    status, _, _ = _post(base, "/api/perguntar", _json({"pergunta": "oi", "foco": "outro"}))

    assert status == 400
    assert fake.questions == []


def test_post_em_rota_inexistente_devolve_404(server):
    base, fake = server

    status, _, payload = _post(base, "/api/outra", _json({"pergunta": "oi"}))

    assert status == 404
    assert "erro" in payload
    assert fake.questions == []


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"{nao e json",
        _json(["pergunta"]),
        _json({"pergunta": 123}),
        _json({"pergunta": "   "}),
        _json({"pergunta": "x" * 1001}),
        _json({"pergunta": "x" * 9000}),
        b"\xff\xfe",
    ],
)
def test_pedidos_invalidos_devolvem_400(server, body):
    base, fake = server

    status, _, payload = _post(base, "/api/perguntar", body)

    assert status == 400
    assert payload == {"erro": "Digite uma pergunta de até 1.000 caracteres."}
    assert fake.questions == []


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (SystemExit(1), 503),
        (LLMUnavailable("offline"), 503),
        (ValueError("classificação inválida"), 503),
        (RuntimeError("falha interna"), 500),
    ],
)
def test_erros_do_chat_viram_respostas_legiveis(server, error, status):
    base, fake = server
    fake.error = error

    code, _, payload = _post(base, "/api/perguntar", _json({"pergunta": "oi"}))

    assert code == status
    assert set(payload) == {"erro"}
    assert "falha interna" not in payload["erro"]


@pytest.mark.parametrize(
    ("question", "termo"),
    [
        ("campo de futebol e sexo em brasilia", "sexo"),
        ("Jogar bola e putaria em Brasília", "putaria"),
    ],
)
def test_termo_improprio_e_barrado_antes_do_modelo(chat, question, termo):
    chat.model = FakeModel(error=AssertionError("não deveria chamar o modelo"))

    assert chat.answer(question) == {"rota": "fora_escopo", "motivo": "termo_improprio", "termo": termo}


def test_prompt_pede_para_ler_a_frase_inteira():
    assert "nunca descarte uma parte" in web.PROMPT
    assert "'campo de futebol e cassino em Brasília' -> fora_escopo" in web.PROMPT


def test_barra_do_mapa_classifica_com_o_modelo_do_mapa(tmp_path, monkeypatch):
    monkeypatch.setenv("PONTOATIVO_OLLAMA_MODEL", "gemma4:12b")
    monkeypatch.setenv("PONTOATIVO_OLLAMA_MODEL_MAPA", "qwen3:4b")
    chat = web.Chat(Settings.from_env(root=tmp_path))
    assert chat.model.model == "qwen3:4b"
    assert chat.settings.ollama_model == "gemma4:12b"


def test_classificar_nao_busca_nos_documentos(chat, monkeypatch):
    calls = _use_rag(monkeypatch, None)
    chat.model = FakeModel({"rota": "documentos", "busca": ""})
    assert chat.classify("qual o horário do COP do Gama?") == {"rota": "documentos"}
    assert calls == []


@pytest.mark.parametrize("foco", ["locais", "duvidas"])
def test_esclarecimento_antes_de_inicializar_indice(chat, foco, monkeypatch):
    from unittest.mock import Mock
    criar = Mock(side_effect=AssertionError("não deve inicializar índice"))
    monkeypatch.setattr(coordenador, "criar_fluxo_documental", criar)
    chat.model = FakeModel(error=AssertionError("não deve chamar LLM"))
    resposta = chat.answer("É acessível?", foco=foco)
    assert resposta["modo"] == "esclarecimento"
    assert resposta["fontes"] == []
    assert chat.pipeline is None
    criar.assert_not_called()


def test_resposta_repetida_vem_do_cache_sem_nova_chamada(chat, monkeypatch):
    """Na apresentação as perguntas se repetem: a segunda volta na hora e sem custo."""
    calls = _use_rag(monkeypatch, GroundedAnswer(
        question="q", mode="rag", answer="Inscrição pelo SISCOP [F1].",
        retrieved=[_chunk(1)], cited=[_chunk(1)],
    ))
    primeira = chat.answer("Como faço matrícula no Centro Olímpico?", foco="duvidas")
    segunda = chat.answer("  como faço MATRICULA no centro olimpico  ", foco="duvidas")
    assert segunda == primeira
    assert len(calls) == 1


def test_resposta_so_com_trechos_nao_fica_no_cache(chat, monkeypatch):
    calls = _use_rag(monkeypatch, GroundedAnswer(
        question="q", mode="recuperacao_sem_geracao", answer="Trechos.", retrieved=[_chunk(1)],
    ))
    chat.answer("quais faltas são graves?", foco="duvidas")
    chat.answer("quais faltas são graves?", foco="duvidas")
    assert len(calls) == 2  # a próxima tentativa ainda pode conseguir uma resposta


def test_cache_de_respostas_expira_e_tem_tamanho_maximo():
    from pontoativo_rag.chat import CacheRespostas

    agora = [0.0]
    cache = CacheRespostas(validade_s=60, maximo=2, relogio=lambda: agora[0])
    cache.guardar("a", {"x": 1})
    resultado = cache.obter("a")
    resultado["x"] = 99  # quem recebe uma cópia não altera o que está guardado
    assert cache.obter("a") == {"x": 1}
    cache.guardar("b", {"x": 2})
    cache.guardar("c", {"x": 3})
    assert cache.obter("a") is None  # o mais antigo saiu
    agora[0] = 61
    assert cache.obter("c") is None  # passou da validade
    assert CacheRespostas(validade_s=0).obter("a") is None


def test_exemplos_da_aba_duvidas_sao_lidos_da_pagina():
    from pontoativo_rag.web import exemplos_da_pagina

    html = ('<button type="button" class="duv-ex">O Centro Olímpico é gratuito?</button>'
            '<button class="ask-ex">mapa</button><button type="button" class="duv-ex">O que é um PEC?</button>')
    assert exemplos_da_pagina(html) == ["O Centro Olímpico é gratuito?", "O que é um PEC?"]


def test_preaquecer_guarda_os_exemplos_e_repete_quem_falhou(chat, monkeypatch):
    from pontoativo_rag.web import preaquecer_exemplos

    modos = iter(["recuperacao_sem_geracao", "rag", "rag"])
    chamadas = []

    def documentos(pergunta, rota):
        chamadas.append(pergunta)
        return {"rota": rota, "modo": next(modos), "resposta": "r", "fontes": []}

    monkeypatch.setattr(chat, "_documents", documentos)
    preaquecer_exemplos(chat, ["Como faço matrícula?", "É gratuito?"], tentativas=2)
    assert chamadas == ["Como faço matrícula?", "Como faço matrícula?", "É gratuito?"]
    # Os dois ficaram no cache: novos cliques não chamam o modelo.
    chat.answer("como faço matrícula", foco="duvidas")
    chat.answer("é gratuito", foco="duvidas")
    assert len(chamadas) == 3


def test_preaquecer_nao_derruba_o_servidor_se_o_modelo_falhar(chat, monkeypatch):
    from pontoativo_rag.web import preaquecer_exemplos

    def falha(pergunta, rota):
        raise RuntimeError("sem chave")

    monkeypatch.setattr(chat, "_documents", falha)
    preaquecer_exemplos(chat, ["É gratuito?"], tentativas=2)  # não levanta


def test_duvidas_usa_azure_quando_selecionado(chat, monkeypatch):
    from dataclasses import replace
    chat.settings = replace(chat.settings, llm_provider="azure_deepseek", llm_api_model="deployment")
    criacoes = []
    def criar(settings):
        criacoes.append(settings)
        return SimpleNamespace(responder=lambda pergunta: (GroundedAnswer(pergunta, "abstencao", "", []), 0.0))
    monkeypatch.setattr(coordenador, "criar_fluxo_documental", criar)
    chat.documents("Como participar?", "duvidas")
    chat.documents("Como se inscrever?", "duvidas")
    assert len(criacoes) == 1
    assert criacoes[0].llm_provider == "azure_deepseek"
    assert criacoes[0].llm_api_model == "deployment"

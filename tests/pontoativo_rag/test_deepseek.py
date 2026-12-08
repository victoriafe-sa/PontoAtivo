"""DeepSeek como provedor único: mapa, documentos, Dúvidas e cartazes."""
import json
from types import SimpleNamespace

import httpx
import pytest

from pontoativo_rag.agentes import coordenador
from pontoativo_rag.chat import Chat
from pontoativo_rag.configuracao import Settings
from pontoativo_rag.geracao import LLMUnavailable
from pontoativo_rag.recursos import criar_cliente


@pytest.fixture
def config(monkeypatch, tmp_path):
    monkeypatch.setenv("PONTOATIVO_LLM_PROVIDER", "deepseek")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "chave-deepseek")
    monkeypatch.delenv("DEEPSEEK_MODEL", raising=False)
    # Sobras de outro provedor no .env não podem interferir.
    monkeypatch.setenv("PONTOATIVO_LLM_API_URL", "https://api.groq.com/openai/v1")
    monkeypatch.setenv("PONTOATIVO_LLM_API_KEY", "chave-groq")
    monkeypatch.setenv("PONTOATIVO_LLM_API_MODEL", "modelo-groq")
    return Settings.from_env(tmp_path)


@pytest.fixture
def api(monkeypatch):
    estado = SimpleNamespace(pedidos=[], conteudo='{"ok": true}')

    def post(url, **kwargs):
        estado.pedidos.append((url, kwargs))
        return httpx.Response(200, request=httpx.Request("POST", url), json={
            "choices": [{"finish_reason": "stop", "message": {"content": estado.conteudo}}]})

    monkeypatch.setattr(httpx.Client, "post", staticmethod(post))
    return estado


def test_usa_somente_a_chave_e_o_endereco_do_deepseek(config, api):
    criar_cliente(config).complete("regras", "pergunta")
    url, pedido = api.pedidos[0]
    assert url == "https://api.deepseek.com/chat/completions"
    assert pedido["headers"]["Authorization"] == "Bearer chave-deepseek"
    assert "chave-groq" not in json.dumps(pedido["json"])
    assert pedido["json"]["model"] == "deepseek-flash"
    assert "chave-deepseek" not in repr(config)


def test_busca_complementar_cabe_no_limite_de_texto(config, api):
    criar_cliente(config).complete("r", "x" * 30000)
    assert len(api.pedidos) == 1


def test_pedido_no_formato_aceito_pelo_deepseek(config, api):
    esquema = {"type": "object", "properties": {"ok": {"type": "boolean"}}}
    assert json.loads(criar_cliente(config).complete("regras", "pergunta", schema=esquema)) == {"ok": True}
    corpo = api.pedidos[0][1]["json"]
    assert corpo["thinking"] == {"type": "disabled"}
    assert corpo["response_format"] == {"type": "json_object"}
    assert json.dumps(esquema) in corpo["messages"][0]["content"]
    assert corpo["max_tokens"] > 0
    assert not {"store", "reasoning_effort", "max_completion_tokens"} & set(corpo)


def test_lista_dos_agentes_volta_como_lista(config, api):
    api.conteudo = '{"itens": [1, 2]}'
    assert criar_cliente(config).complete("r", "p", schema={"type": "array", "items": {}}) == "[1, 2]"


def test_json_em_branco_vira_indisponibilidade(config, api):
    api.conteudo = "   "
    with pytest.raises(LLMUnavailable):
        criar_cliente(config).complete("r", "p", schema={"type": "object"})


def test_sem_chave_nao_envia_nada(config, api, monkeypatch, tmp_path):
    monkeypatch.delenv("DEEPSEEK_API_KEY")
    sem_chave = Settings.from_env(tmp_path)
    with pytest.raises(LLMUnavailable):
        criar_cliente(sem_chave).complete("r", "p")
    assert api.pedidos == []
    assert Chat(sem_chave).leitura_cartaz() is False


def test_cartaz_vai_como_imagem_para_o_deepseek(config, api, monkeypatch):
    chat = Chat(config)
    assert chat.leitura_cartaz() is True
    monkeypatch.setattr("pontoativo_rag.agentes.multimodal.responder_imagem",
                        lambda *a, agente, **k: agente.cliente.complete("r", "leia", images=["QUJD"]) and {
                            "modo": "abstencao", "resposta": "", "avisos": [], "itens": [],
                            "extracao": {"legibilidade": "legivel", "texto": "", "campos": {}, "alertas": []}})
    chat.poster("Qual horário?", b"")
    partes = api.pedidos[0][1]["json"]["messages"][1]["content"]
    assert partes == [{"type": "text", "text": "leia"},
                      {"type": "image_url", "image_url": {"url": "data:image/png;base64,QUJD"}}]


def test_aba_duvidas_tambem_usa_o_deepseek(config, monkeypatch):
    criados = []

    def criar(settings):
        criados.append(settings)
        return SimpleNamespace(responder=lambda p: (
            SimpleNamespace(mode="rag", answer=p, cited=[], provenance={}), 0))

    monkeypatch.setattr(coordenador, "criar_fluxo_documental", criar)
    Chat(config).answer("Como faço matrícula?", foco="duvidas")
    assert criados[0].llm_provider == "deepseek"
    assert criados[0].llm_api_model == "deepseek-flash"
    assert criados[0].llm_simultaneas == config.duvidas_simultaneas


def test_campo_extra_e_descartado_sem_mexer_nos_pedidos(config, api):
    esquema = {"type": "object", "additionalProperties": False, "properties": {
        "itens": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                             "properties": {"a": {"type": "string"}}}}}}
    api.conteudo = '{"type": "json_object", "itens": [{"a": "x", "b": 1}]}'
    assert json.loads(criar_cliente(config).complete("r", "p", schema=esquema)) == {"itens": [{"a": "x"}]}


def test_revisor_recebe_a_data_de_hoje():
    from datetime import date
    from unittest.mock import Mock

    from pontoativo_rag.agentes.validacao import CRITERIOS, AgenteValidacao

    cliente = Mock()
    cliente.complete.return_value = json.dumps({
        "aprovado": True, "criterios": dict.fromkeys(CRITERIOS, True), "problemas": [],
        "consulta_complementar": ""})
    itens = [{"duvida": "d", "estado": "lacuna", "conclusao": "Falta.", "trechos": [], "evidencias": []}]
    AgenteValidacao(cliente).revisar("p", itens, [])
    assert json.loads(cliente.complete.call_args.args[1])["data_atual"] == date.today().isoformat()


def test_palavras_de_ligacao_nao_reprovam_mas_fatos_sem_fonte_sim():
    from pontoativo_rag.agentes.validacao import conferir_apoio

    trechos = [{"id": "T1", "texto": "Uma foto no edital. Duas fotos na carta.", "metadados": {}}]

    def problemas(conclusao):
        return conferir_apoio([{"duvida": "d", "estado": "sustentada", "conclusao": conclusao,
                                "trechos": ["T1"], "evidencias": []}], trechos)

    assert problemas("Duas fotos na carta, enquanto uma foto no edital") == []
    assert problemas("Duas fotos e atestado na carta")


@pytest.mark.parametrize("conclusao,aprovada", [
    ("As fontes divergem quanto ao número de fotos: o edital antigo pede uma foto e a carta pede duas fotos", True),
    ("Segundo o edital, documento antigo, uma foto. Confira o edital mais recente", True),
    # A ressalva não serve de passe livre para um fato que a fonte não traz.
    ("As fontes divergem: o edital antigo pede uma foto e a carta pede quatro fotos", False),
    ("O edital antigo pede 3 fotos", False),
    ("O edital mais recente pede atestado", False),
    ("O edital lista rampas acessíveis", False),
    ("O edital vigente pede uma foto", False),
])
def test_ressalvas_passam_e_fatos_sem_fonte_continuam_reprovados(conclusao, aprovada):
    from pontoativo_rag.agentes.validacao import conferir_apoio

    trechos = [{"id": "T1", "texto": "Uma foto no edital. Duas fotos na carta.", "metadados": {}}]
    problemas = conferir_apoio([{"duvida": "d", "estado": "sustentada", "conclusao": conclusao,
                                 "trechos": ["T1"], "evidencias": []}], trechos)
    assert (problemas == []) is aprovada


@pytest.mark.parametrize("valor", [None, ""])
def test_deepseek_e_o_modelo_padrao_do_sistema(monkeypatch, tmp_path, valor):
    if valor is None:
        monkeypatch.delenv("PONTOATIVO_LLM_PROVIDER", raising=False)
    else:
        monkeypatch.setenv("PONTOATIVO_LLM_PROVIDER", valor)
    config = Settings.from_env(tmp_path)
    assert config.llm_provider == "deepseek"
    assert config.llm_api_url == "https://api.deepseek.com"
    assert config.text_model == "deepseek-flash"


def test_diagnostico_pede_a_chave_do_deepseek(monkeypatch, tmp_path):
    from pontoativo_rag.diagnostico import run_diagnostics

    monkeypatch.setenv("PONTOATIVO_LLM_PROVIDER", "deepseek")
    for chave, pronto in (("", False), ("segredo-teste", True)):
        monkeypatch.setenv("DEEPSEEK_API_KEY", chave)
        relatorio = run_diagnostics(Settings.from_env(tmp_path), dependency_names=())
        checagem = relatorio.checks[-1]
        assert (checagem.name, checagem.ok) == ("deepseek", pronto)
        assert "segredo-teste" not in relatorio.to_text()

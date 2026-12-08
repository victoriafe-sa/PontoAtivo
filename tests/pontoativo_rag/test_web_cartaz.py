"""Envio de cartaz pela aba Dúvidas: imagem -> extração -> Análise -> Validação."""

import base64
import http.client
import io
import json
import threading
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import Mock

import pytest
from PIL import Image

from pontoativo_rag import web
from pontoativo_rag.agentes.imagem import CAMPOS, AgenteImagem, ExtracaoInvalida
from pontoativo_rag.configuracao import Settings
from pontoativo_rag.geracao import LLMUnavailable


def png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (60, 40), "white").save(buffer, format="PNG")
    return buffer.getvalue()


def extracao(texto="Futsal às 9h na Quadra Exemplo", legibilidade="legivel"):
    campos = {k: [] for k in CAMPOS}
    if texto:
        campos["atividades"] = ["Futsal"]
    return {"legibilidade": legibilidade, "texto": texto, "campos": campos, "alertas": []}


PARECER = {"aprovado": True, "criterios": {k: True for k in (
    "sustentacao", "condicoes", "completude", "temporalidade", "lacunas_conflitos")},
    "problemas": [], "consulta_complementar": ""}
ITENS = [{"duvida": "Qual horário?", "estado": "sustentada", "conclusao": "Futsal às 9h. [I1]",
          "trechos": ["I1"], "evidencias": [{"id": "I1", "passagem": "Futsal às 9h"}]}]


@pytest.fixture
def chat(tmp_path: Path) -> web.Chat:
    chat = web.Chat(Settings.from_env(root=tmp_path))
    visual = Mock(model="visao-teste")
    visual.complete.return_value = json.dumps(extracao())
    texto = Mock(model="texto-teste")
    texto.complete.side_effect = [json.dumps(ITENS), json.dumps(PARECER)]
    chat.poster_agents = (AgenteImagem(visual), texto)
    return chat


def test_cartaz_passa_extracao_e_resposta_validada(chat):
    etapas = []

    resultado = chat.poster("Qual horário?", png(), on_extract=etapas.append)

    assert resultado["modo"] == "multimodal"
    registro_path = chat.settings.data_dir / "registros-agentes" / f"{resultado['execucao_id']}.json"
    registro = json.loads(registro_path.read_text(encoding="utf-8"))
    assert registro["fontes"] == ["I1"]
    assert registro["resultado"] == "multimodal"
    assert {etapa["modelo"] for etapa in registro["etapas"] if "modelo" in etapa} == {
        "visao-teste", "texto-teste",
    }
    assert any(etapa["etapa"] == "validacao" and etapa["aprovado"] for etapa in registro["etapas"])
    assert resultado["itens"] == [{"duvida": "Qual horário?", "estado": "sustentada",
                                   "conclusao": "Futsal às 9h. [I1]", "evidencias": ["Futsal às 9h"]}]
    assert resultado["avisos"] and "não uma fonte oficial" in resultado["avisos"][0]
    # A tela recebe a leitura antes da Análise e nunca o hash da imagem.
    assert etapas == [resultado["extracao"]]
    assert set(resultado["extracao"]) == {"legibilidade", "texto", "campos", "alertas"}
    _, pergunta_analise = chat.poster_agents[1].complete.call_args_list[0].args
    assert "Futsal às 9h na Quadra Exemplo" in pergunta_analise


def test_cartaz_ilegivel_nao_chama_o_modelo_de_texto(chat):
    chat.poster_agents[0].cliente.complete.return_value = json.dumps(extracao("", "ilegivel"))

    resultado = chat.poster("Qual horário?", png())

    assert resultado["modo"] == "abstencao"
    assert resultado["itens"] == []
    chat.poster_agents[1].complete.assert_not_called()


def test_modelo_de_imagem_vem_da_configuracao(tmp_path, monkeypatch):
    monkeypatch.setenv("PONTOATIVO_OLLAMA_MODEL", "texto:1")
    monkeypatch.delenv("PONTOATIVO_OLLAMA_MODEL_IMAGEM", raising=False)
    assert Settings.from_env(root=tmp_path).image_model == "texto:1"
    monkeypatch.setenv("PONTOATIVO_OLLAMA_MODEL_IMAGEM", "visao:2")
    assert Settings.from_env(root=tmp_path).image_model == "visao:2"


class FakeChat:
    def __init__(self, result=None, error=None, extraction=None):
        self.result = result or {"modo": "multimodal", "resposta": "ok", "avisos": ["aviso"],
                                 "itens": [], "extracao": extracao()}
        self.error = error
        self.extraction = extraction if extraction is not None else extracao()
        self.calls = []

    def poster(self, question, content, on_extract=None):
        self.calls.append((question, content))
        if self.error is not None:
            raise self.error
        if on_extract:
            on_extract(self.extraction)
        return self.result


@pytest.fixture
def server(tmp_path: Path):
    fake = FakeChat()
    handler = partial(web.Handler, chat=fake, directory=str(tmp_path))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        yield httpd.server_address[1], fake
    finally:
        httpd.shutdown()
        httpd.server_close()


def _post(port, payload=None, *, raw=None, headers=None):
    body = raw if raw is not None else json.dumps(payload).encode("utf-8")
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request("POST", "/api/perguntar-imagem", body=body,
                 headers={"Content-Type": "application/json", **(headers or {})})
    response = conn.getresponse()
    data = response.read().decode("utf-8")
    conn.close()
    return response.status, response.getheader("Content-Type"), data


def _events(data):
    return [json.loads(line) for line in data.splitlines() if line]


def _payload(question="Qual horário?", image=None):
    return {"pergunta": question, "imagem": base64.b64encode(image or png()).decode("ascii")}


def test_rota_envia_as_etapas_em_ordem(server):
    port, fake = server

    status, content_type, data = _post(port, _payload("  Qual horário?  "))

    assert status == 200
    assert content_type.startswith("application/x-ndjson")
    events = _events(data)
    assert [e["etapa"] for e in events] == ["lendo", "extracao", "analisando", "resposta"]
    assert events[1]["extracao"]["texto"] == "Futsal às 9h na Quadra Exemplo"
    assert events[-1]["modo"] == "multimodal" and events[-1]["avisos"] == ["aviso"]
    assert fake.calls == [("Qual horário?", png())]


def test_rota_nao_anuncia_analise_de_cartaz_ilegivel(server):
    port, fake = server
    fake.extraction = extracao("", "ilegivel")

    _, _, data = _post(port, _payload())

    assert [e["etapa"] for e in _events(data)] == ["lendo", "extracao", "resposta"]


@pytest.mark.parametrize(("payload", "mensagem"), [
    ({"pergunta": "Qual horário?"}, "Anexe a imagem"),
    ({"pergunta": "", "imagem": "aGVsbG8="}, "pergunta"),
    ({"pergunta": "x" * 1001, "imagem": "aGVsbG8="}, "pergunta"),
    ({"pergunta": "Qual horário?", "imagem": "@@não é base64@@"}, "corrompida"),
    ({"pergunta": "Qual horário?", "imagem": base64.b64encode(b"arquivo falso.png").decode()}, "inválido"),
])
def test_rota_rejeita_envio_invalido_antes_do_modelo(server, payload, mensagem):
    port, fake = server

    status, content_type, data = _post(port, payload)

    assert status == 400
    assert content_type.startswith("application/json")
    assert mensagem in json.loads(data)["erro"]
    assert fake.calls == []


def test_rota_rejeita_gif_animado(server):
    port, fake = server
    buffer = io.BytesIO()
    Image.new("RGB", (10, 10)).save(buffer, format="GIF")

    status, _, data = _post(port, _payload(image=buffer.getvalue()))

    assert status == 400 and "PNG, JPEG ou WebP" in json.loads(data)["erro"]
    assert fake.calls == []


def test_rota_barra_termo_improprio(server):
    port, fake = server

    status, _, data = _post(port, _payload("onde tem quadra de sexo?"))

    assert status == 400 and "termo impróprio" in json.loads(data)["erro"]
    assert fake.calls == []


def test_rota_recusa_corpo_grande_sem_ler(server):
    port, fake = server

    status, _, data = _post(port, raw=b"{}", headers={"Content-Length": str(web.MAX_IMAGE_BODY + 1)})

    assert status == 413 and "5 MiB" in json.loads(data)["erro"]


def test_rota_recusa_outra_origem(server):
    port, fake = server

    status, _, _ = _post(port, _payload(), headers={"Origin": "https://exemplo.com"})

    assert status == 403
    assert fake.calls == []


@pytest.mark.parametrize(("erro", "mensagem"), [
    (ExtracaoInvalida("x"), "foto mais nítida"),
    (LLMUnavailable("x"), "indisponível"),
    (RuntimeError("x"), "não pôde ser concluída"),
])
def test_falhas_do_modelo_viram_etapa_de_erro(server, erro, mensagem):
    port, fake = server
    fake.error = erro

    status, _, data = _post(port, _payload())

    assert status == 200
    events = _events(data)
    assert [e["etapa"] for e in events] == ["lendo", "erro"]
    assert mensagem in events[-1]["erro"]

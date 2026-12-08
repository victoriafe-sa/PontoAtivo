from dataclasses import replace

import httpx
import pytest

from pontoativo_rag.configuracao import Settings
from pontoativo_rag.geracao import LLMUnavailable, OpenAIClient, OllamaClient
from pontoativo_rag.recursos import criar_cliente
from pontoativo_rag.versionamento import rastreabilidade, salvar_manifesto


def test_groq_selecionado_sem_alterar_padrao_local(monkeypatch, tmp_path):
    monkeypatch.setenv('PONTOATIVO_LLM_PROVIDER', 'groq')
    monkeypatch.delenv('PONTOATIVO_LLM_API_MODEL', raising=False)
    monkeypatch.delenv('PONTOATIVO_LLM_API_URL', raising=False)
    config = Settings.from_env(tmp_path)
    client = criar_cliente(config)
    assert client.model == 'openai/gpt-oss-120b'
    assert client.cliente.base_url == 'https://api.groq.com/openai/v1'
    assert isinstance(criar_cliente(replace(config, llm_provider='ollama')).cliente, OllamaClient)


@pytest.mark.parametrize('provider', ['groq', 'openai'])
def test_api_preserva_schema_timeout_e_nao_envia_opcoes_ollama(monkeypatch, provider):
    calls = []
    def post(url, **kwargs):
        calls.append((url, kwargs))
        return httpx.Response(200, request=httpx.Request('POST', url), json={
            'choices': [{'finish_reason': 'stop', 'message': {'content': ' {"ok":true} '}}]})
    monkeypatch.setattr(httpx.Client, "post", staticmethod(post))
    client = OpenAIClient('https://api.example.test/v1', 'modelo', 'segredo', provider=provider)
    schema = {'type': 'object', 'properties': {'ok': {'type': 'boolean'}}}
    assert client.complete('regras', 'pergunta', schema=schema, timeout_seconds=5, options={'num_predict': 100}) == '{"ok":true}'
    payload = calls[0][1]['json']
    assert payload['response_format']['json_schema']['schema'] == schema
    assert calls[0][1]['timeout'] == 5
    assert 'options' not in payload
    assert payload['reasoning_effort'] == ('low' if provider == 'groq' else 'none')
    assert calls[0][1]['follow_redirects'] is False


@pytest.mark.parametrize('status', [401, 429, 500])
def test_erros_nao_expoem_segredos(monkeypatch, status):
    def post(url, **kwargs):
        return httpx.Response(status, request=httpx.Request('POST', url), text='segredo pergunta privada')
    monkeypatch.setattr(httpx.Client, "post", staticmethod(post))
    with pytest.raises(LLMUnavailable) as error:
        OpenAIClient('https://api.example.test', 'modelo', 'segredo').complete('a', 'b')
    assert 'segredo' not in str(error.value)
    assert 'pergunta privada' not in str(error.value)


def test_sem_chave_nao_chama_api(monkeypatch):
    monkeypatch.setattr(httpx.Client, "post", staticmethod(lambda *a, **k: pytest.fail('não deve enviar')))
    with pytest.raises(LLMUnavailable):
        OpenAIClient('https://api.example.test', 'modelo', '').complete('a', 'b')


def test_recusa_resposta_truncada(monkeypatch):
    def post(url, **kwargs):
        return httpx.Response(200, request=httpx.Request('POST', url), json={
            'choices': [{'finish_reason': 'length', 'message': {'content': 'incompleta'}}]})
    monkeypatch.setattr(httpx.Client, "post", staticmethod(post))
    with pytest.raises(LLMUnavailable):
        OpenAIClient('https://api.example.test', 'modelo', 'segredo').complete('a', 'b')


def test_manifesto_registra_ingestao_sem_chave(tmp_path):
    from types import SimpleNamespace
    config = replace(Settings.from_env(tmp_path), llm_api_key='SEGREDO')
    catalog = tmp_path / 'catalogo.csv'
    catalog.write_text('id,fonte\n1,teste\n')
    manifest = salvar_manifesto(config, SimpleNamespace(started_at='2026-12-01T12:00:00Z', vectors_in_store=3, documents_failed=0), catalog)
    assert rastreabilidade(config)['ingestao']['id'] == manifest['id']
    assert 'SEGREDO' not in (config.generated_dir/'manifesto.json').read_text()
    assert 'SEGREDO' not in repr(config)
    assert rastreabilidade(replace(config, collection_name='outra'))['ingestao'] is None


@pytest.mark.parametrize('origin', ['http://exemplo.com', 'https://exemplo.com/caminho', 'https://usuario:senha@exemplo.com', 'https://exemplo.com?x=1'])
def test_tunel_exige_origem_https(origin):
    from pontoativo_rag.web import validar_origem_publica
    with pytest.raises(ValueError): validar_origem_publica(origin)


def test_tunel_aceita_origem_e_modo_local():
    from pontoativo_rag.web import validar_origem_publica
    assert validar_origem_publica('https://demo.example/') == 'https://demo.example'
    assert validar_origem_publica('') is None


def test_lista_estruturada_preserva_contrato_dos_agentes(monkeypatch):
    schema = {'type': 'array', 'items': {'type': 'string'}}

    def post(url, **kwargs):
        body = kwargs['json']
        envelope = body['response_format']['json_schema']['schema']
        assert envelope['type'] == 'object'
        assert envelope['properties']['itens'] == schema
        return httpx.Response(200, request=httpx.Request('POST', url), json={
            'choices': [{'finish_reason': 'stop', 'message': {'content': '{"itens":["futebol"]}'}}]})

    monkeypatch.setattr(httpx.Client, "post", staticmethod(post))
    client = OpenAIClient('https://api.example.test', 'modelo', 'segredo', provider='groq')
    assert client.complete('regras', 'pergunta', schema=schema) == '["futebol"]'


def test_api_repete_uma_vez_quando_retry_after_cabe_no_prazo(monkeypatch):
    retornos = iter([(429, {}), (200, {'choices': [
        {'finish_reason': 'stop', 'message': {'content': 'Tudo certo.'}}]})])

    def post(url, **kwargs):
        status, payload = next(retornos)
        return httpx.Response(status, request=httpx.Request('POST', url),
                              headers={'Retry-After': '0'}, json=payload)

    monkeypatch.setattr(httpx.Client, "post", staticmethod(post))
    client = OpenAIClient('https://api.example.test', 'modelo', 'segredo', provider='groq')
    assert client.complete('regras', 'pergunta', timeout_seconds=5) == 'Tudo certo.'


@pytest.mark.parametrize("statuses", [(503, 200), (503, 503), (429,)])
def test_gemini_repete_apenas_um_503(monkeypatch, statuses):
    import httpx
    from types import SimpleNamespace
    from pontoativo_rag.clientes_llm import GeminiClient, LLMUnavailable
    from pontoativo_rag.execucao import consulta

    config = SimpleNamespace(llm_api_model="gemini-3.5-flash-lite", llm_api_timeout=10,
                             llm_api_max_tokens=128)
    chamadas = []
    def enviar(request):
        chamadas.append(request)
        return httpx.Response(statuses[len(chamadas) - 1], json={"candidates": [
            {"finishReason": "STOP", "content": {"parts": [{"text": "resposta"}]}}
        ]})

    cliente = GeminiClient("teste", config)
    cliente.http.close()
    cliente.http = httpx.Client(transport=httpx.MockTransport(enviar), headers={"x-goog-api-key": "teste"})
    monkeypatch.setattr("pontoativo_rag.clientes_llm.time.sleep", lambda _: None)
    try:
        with consulta() as orcamento:
            if statuses[-1] == 200:
                assert cliente.complete("sistema", "pergunta") == "resposta"
            else:
                with pytest.raises(LLMUnavailable):
                    cliente.complete("sistema", "pergunta")
            assert orcamento.chamadas == len(statuses) - 1
        assert len(chamadas) == len(statuses)
    finally:
        cliente.close()


@pytest.mark.parametrize('lista', [False, True])
def test_azure_deepseek_json_e_transporte(monkeypatch, tmp_path, lista):
    import json
    monkeypatch.setenv('PONTOATIVO_LLM_PROVIDER', 'azure_deepseek')
    monkeypatch.setenv('PONTOATIVO_LLM_API_URL', 'https://recurso.openai.azure.com/openai/v1/')
    monkeypatch.setenv('PONTOATIVO_LLM_API_MODEL', 'meu-deployment')
    monkeypatch.setenv('PONTOATIVO_LLM_API_KEY', 'teste')
    monkeypatch.setenv('PONTOATIVO_DUVIDAS_PROVIDER', 'principal')
    config = Settings.from_env(tmp_path)
    calls = []
    content = '{"itens":["futebol"]}' if lista else '{"ok":true}'
    def post(url, **kwargs):
        calls.append((url, kwargs))
        return httpx.Response(200, request=httpx.Request('POST', url), json={
            'choices': [{'finish_reason': 'stop', 'message': {'content': content}}]})
    monkeypatch.setattr(httpx.Client, 'post', staticmethod(post))
    client = criar_cliente(config)
    schema = {'type': 'array', 'items': {'type': 'string'}} if lista else {'type': 'object'}
    try:
        result = json.loads(client.complete('regras', 'pergunta', schema=schema))
    finally:
        client.close()
    assert result == (['futebol'] if lista else {'ok': True})
    url, kwargs = calls[0]
    assert url == 'https://recurso.openai.azure.com/openai/v1/chat/completions'
    body = kwargs['json']
    assert body['model'] == 'meu-deployment'
    assert body['response_format'] == {'type': 'json_object'}
    assert 'JSON' in body['messages'][0]['content']
    assert body['max_tokens'] == config.llm_api_max_tokens
    assert not {'store', 'reasoning_effort', 'max_completion_tokens'} & body.keys()
    assert kwargs['headers']['Authorization'] == 'Bearer teste'


@pytest.mark.parametrize('content', ['invalido', '[]', '{"itens":null}', '{"itens":"texto"}'])
def test_azure_recusa_json_ou_lista_invalida(monkeypatch, content):
    def post(url, **kwargs):
        return httpx.Response(200, request=httpx.Request('POST', url), json={
            'choices': [{'finish_reason': 'stop', 'message': {'content': content}}]})
    monkeypatch.setattr(httpx.Client, 'post', staticmethod(post))
    client = OpenAIClient('https://recurso.openai.azure.com/openai/v1', 'modelo', 'teste',
                          provider='azure_deepseek')
    try:
        with pytest.raises(LLMUnavailable):
            client.complete('sistema', 'pergunta', schema={'type': 'array'})
    finally:
        client.close()


@pytest.mark.parametrize('url,model', [('', 'modelo'), ('https://recurso.azure.com', 'modelo'),
    ('http://recurso.azure.com/openai/v1', 'modelo'),
    ('https://recurso.azure.com/openai/v1?api-version=x', 'modelo'),
    ('https://recurso.azure.com/openai/v1', '')])
def test_azure_exige_endpoint_v1_e_deployment(monkeypatch, tmp_path, url, model):
    monkeypatch.setenv('PONTOATIVO_LLM_PROVIDER', 'azure_deepseek')
    monkeypatch.setenv('PONTOATIVO_LLM_API_URL', url)
    monkeypatch.setenv('PONTOATIVO_LLM_API_MODEL', model)
    with pytest.raises(ValueError):
        Settings.from_env(tmp_path)

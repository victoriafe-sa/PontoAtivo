"""Smoke real opt-in: nunca utiliza a chave de outro provedor por acidente."""
import json
import os

import pytest

from pontoativo_rag.configuracao import Settings
from pontoativo_rag.recursos import criar_cliente


@pytest.mark.integration
def test_deepseek_real_texto_e_json():
    if os.getenv('PONTOATIVO_TESTAR_DEEPSEEK') != '1':
        pytest.skip('Ative PONTOATIVO_TESTAR_DEEPSEEK=1 para chamadas pagas ao Azure')
    config = Settings.from_env()
    assert config.llm_provider == 'azure_deepseek', 'Selecione azure_deepseek'
    assert config.llm_api_key.strip(), 'Configure a chave localmente'
    client = criar_cliente(config)
    try:
        assert client.complete('Responda em português.', 'Diga olá em uma frase.').strip()
        result = json.loads(client.complete(
            'Extraia somente as modalidades citadas, em uma lista JSON.',
            'O local oferece futebol e vôlei.',
            schema={'type': 'array', 'items': {'type': 'string'}}))
        assert isinstance(result, list) and len(result) == 2
        assert {item.casefold() for item in result} == {'futebol', 'vôlei'}
    finally:
        client.close()

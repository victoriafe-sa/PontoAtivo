"""Consultas reais: executar explicitamente com -m integration."""
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from dotenv import load_dotenv

from pontoativo_rag.servicos_externos import ServicosExternos

pytestmark = pytest.mark.integration


@pytest.mark.parametrize('deslocamento', [0, 1])
def test_feriados_reais(deslocamento):
    ano = datetime.now(ZoneInfo('America/Sao_Paulo')).year + deslocamento
    feriados = ServicosExternos().feriados(ano)
    assert any(f['data'] == f'{ano}-12-25' and f['tipo'] == 'nacional' for f in feriados)
    assert any(f['data'] == f'{ano}-11-30' and f['tipo'] == 'distrital' for f in feriados)


def test_clima_real_e_fora_do_alcance():
    agora = datetime.now(ZoneInfo('America/Sao_Paulo')).replace(tzinfo=None)
    servicos = ServicosExternos()
    clima = servicos.clima(-15.8, -47.9, agora + timedelta(days=1))
    assert clima['disponivel'] is True
    assert isinstance(clima['temperatura'], (int, float))
    assert isinstance(clima['uv'], (int, float))
    assert clima['qualidade_ar'] is not None
    assert servicos.clima(-15.8, -47.9, agora + timedelta(days=20))['disponivel'] is False


@pytest.mark.parametrize('perfil', ['a_pe', 'cadeira_de_rodas'])
def test_rota_real(perfil):
    load_dotenv()
    chave = os.getenv('PONTOATIVO_ORS_API_KEY', '').strip()
    if not chave:
        pytest.skip('PONTOATIVO_ORS_API_KEY não configurada')
    rota = ServicosExternos(ors_key=chave).rota((-15.8, -47.9), (-15.79, -47.88), perfil)
    assert rota['distancia_m'] > 0
    assert rota['duracao_s'] > 0
    assert len(rota['linha']) >= 2
    assert all(len(ponto) == 2 for ponto in rota['linha'])
    assert rota['passos']
    assert all(passo['instrucao'] and passo['distancia_m'] >= 0 for passo in rota['passos'])
    assert rota['perfil'] == perfil

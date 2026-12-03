import importlib.util
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[2]


def script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT/'scripts'/f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_camada_distingue_ausencia_de_dado_e_alerta():
    camada = (ROOT/'site/data/seguranca-ras.js').read_text(encoding="utf-8").splitlines()[0]
    data = json.loads(camada.removeprefix("window.PA_SEGURANCA_RAS = ").removesuffix(";"))
    regions = {f['properties']['nome']: f['properties'] for f in data['features']}
    assert len(regions) == 37
    assert regions['CEILÂNDIA']['alerta'] is True
    assert regions['SIA']['alerta'] is True
    assert regions['ARAPOANGA']['alerta'] is None
    assert regions['SUDOESTE/OCTOGONAL']['taxa_100mil'] is not None
    assert 'gênero' in data['observacao']


def test_importa_gtfs_e_calcula_parada_mais_proxima(tmp_path):
    module = script('importar_paradas_gtfs')
    path = tmp_path/'feed.zip'
    with ZipFile(path, 'w') as z:
        z.writestr('stops.txt', 'stop_id,stop_name,stop_lat,stop_lon,location_type\na,Perto,-15.8,-47.9,0\nb,Longe,-15.9,-47.9,0\nc,Estação,-15.8,-47.9,1\nd,Fora,-20,-40,0\n')
    stops = module.ler_paradas(path)
    assert len(stops) == 2
    found = module.associar([{'id':'local','lat':-15.8001,'lon':-47.9}, {'id':'sem','lat':None}], stops)
    assert found['local']['id'] == 'a'
    assert 10 <= found['local']['distancia_m'] <= 12
    assert 'sem' not in found
    assert module.associar([{'id':'longe','lat':-16.1,'lon':-48.3}], stops) == {}


def test_gtfs_invalido_nao_cria_dados(tmp_path):
    module = script('importar_paradas_gtfs')
    path = tmp_path/'feed.zip'
    with ZipFile(path, 'w') as z: z.writestr('stops.txt', 'nome,latitude\na,NaN\n')
    with pytest.raises(ValueError, match='Cabeçalho'):
        module.ler_paradas(path)

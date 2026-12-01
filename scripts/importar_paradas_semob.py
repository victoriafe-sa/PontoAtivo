"""Gera o catálogo a partir de uma cópia do GeoJSON público da Semob-DF."""
import argparse
from bisect import bisect_left, bisect_right
from datetime import date
import json
from pathlib import Path
import re

from importar_paradas_gtfs import distancia

FONTE = ('https://geoserver.semob.df.gov.br/geoserver/semob/ows?service=WFS&version=1.0.0'
         '&request=GetFeature&typeName=semob%3Aponto_parada_v2025&outputFormat=application%2Fjson&srsName=EPSG%3A4326')


def gerar(feed, locais):
    features = feed['features']
    if not features or len(features) != feed['numberMatched']:
        raise ValueError('Resposta GeoJSON incompleta.')
    stops = []
    datas = set()
    for feature in features:
        props = feature['properties']
        geom = feature.get('geometry') or {}
        if not props['parada_ativa'] or geom.get('type') != 'Point':
            continue
        lon, lat = geom['coordinates']
        if not (-16.13 <= lat <= -15.42 and -48.37 <= lon <= -47.23):
            continue
        codigo = str(props['cod_parada_v2025'])
        stops.append((lat, lon, feature['id'], codigo, props.get('endereco') or f'Parada {codigo}'))
        datas.add(date.fromisoformat(props['dt_carga_dados'][:10]).isoformat())
    if not stops:
        raise ValueError('Sem paradas ativas com coordenadas no DF.')
    stops.sort()
    latitudes = [p[0] for p in stops]
    associados = {}
    for local in locais:
        lat, lon = local.get('lat'), local.get('lon')
        if lat is None or lon is None:
            continue
        # 0,028 grau de latitude supera o raio de busca de 3 km.
        candidatas = stops[bisect_left(latitudes, lat - 0.028):bisect_right(latitudes, lat + 0.028)]
        if not candidatas:
            continue
        metros, (plat, plon, fid, codigo, nome) = min(
            (distancia((lat, lon), p[:2]), p) for p in candidatas
        )
        if metros <= 3000:
            associados[local['id']] = {'id': fid, 'codigo': codigo, 'nome': nome,
                                      'lat': plat, 'lon': plon, 'distancia_m': round(metros)}
    return {'disponivel': True, 'fonte': FONTE, 'fonte_nome': 'Semob-DF · GeoServer',
            'data_fonte': ' a '.join(sorted({min(datas), max(datas)})),
            'consultado_em': date.fromisoformat(feed['timeStamp'][:10]).isoformat(),
            'locais': associados}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('geojson', type=Path)
    parser.add_argument('--locais', type=Path, default=Path('site/data/locais.js'))
    parser.add_argument('--output', type=Path, default=Path('site/data/paradas-proximas.json'))
    args = parser.parse_args()
    locais = json.loads(re.search(r'window\.PA_LOCAIS\s*=\s*(\[.*\]);?', args.locais.read_text()).group(1))
    result = gerar(json.loads(args.geojson.read_text()), locais)
    args.output.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(f"{len(result['locais'])} locais com parada próxima")

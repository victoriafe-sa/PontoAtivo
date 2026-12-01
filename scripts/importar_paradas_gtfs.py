"""Importa stops.txt de um GTFS verificado e calcula distância em linha reta.

Não baixa nem presume uma versão do feed. Fonte, data do dado e consulta são obrigatórias.
"""
import argparse
import csv
import io
import json
import math
import re
from datetime import date
from pathlib import Path
from zipfile import ZipFile


def distancia(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2-lat1)/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
    return 6371000 * 2 * math.asin(min(1, math.sqrt(h)))


def ler_paradas(path):
    with ZipFile(path) as archive:
        names = [n for n in archive.namelist() if n.rsplit('/', 1)[-1] == 'stops.txt']
        if len(names) != 1:
            raise ValueError('O GTFS precisa conter exatamente um stops.txt.')
        if archive.getinfo(names[0]).file_size > 20_000_000:
            raise ValueError('stops.txt excede 20 MB.')
        rows = csv.DictReader(io.StringIO(archive.read(names[0]).decode('utf-8-sig')))
        if not {'stop_id', 'stop_name', 'stop_lat', 'stop_lon'} <= set(rows.fieldnames or []):
            raise ValueError('Cabeçalho GTFS inválido.')
        stops = {}
        for row in rows:
            if row.get('location_type', '') not in ('', '0'): continue
            lat, lon = float(row['stop_lat']), float(row['stop_lon'])
            if not (-16.13 <= lat <= -15.42 and -48.37 <= lon <= -47.23): continue
            sid = row['stop_id'].strip()
            if not sid or sid in stops: raise ValueError('ID de parada vazio ou duplicado.')
            stops[sid] = {'id': sid, 'nome': row['stop_name'], 'lat': lat, 'lon': lon}
    if not stops: raise ValueError('Nenhuma parada válida do DF no feed.')
    return list(stops.values())


def associar(locais, stops, max_m=3000):
    result = {}
    for p in locais:
        if p.get('lat') is None or p.get('lon') is None: continue
        point = (p['lat'], p['lon'])
        stop = min(stops, key=lambda s: distancia(point, (s['lat'], s['lon'])))
        meters = distancia(point, (stop['lat'], stop['lon']))
        if meters <= max_m:
            result[p['id']] = {**stop, 'distancia_m': round(meters)}
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('gtfs', type=Path)
    parser.add_argument('--fonte', required=True)
    parser.add_argument('--data-fonte', required=True, type=date.fromisoformat)
    parser.add_argument('--consultado-em', required=True, type=date.fromisoformat)
    parser.add_argument('--locais', type=Path, default=Path('site/data/locais.js'))
    parser.add_argument('--output', type=Path, default=Path('site/data/paradas-proximas.json'))
    args = parser.parse_args()
    if not args.fonte.startswith('https://'): parser.error('Use uma URL HTTPS como fonte.')
    locais = json.loads(re.search(r'window\.PA_LOCAIS\s*=\s*(\[.*\]);?', args.locais.read_text()).group(1))
    stops = ler_paradas(args.gtfs)
    result = {'fonte': args.fonte, 'data_fonte': str(args.data_fonte), 'consultado_em': str(args.consultado_em),
              'observacao': 'Distância em linha reta; não indica trajeto, acessibilidade, linhas ou horários.',
              'locais': associar(locais, stops)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(f'{len(stops)} paradas; {len(result["locais"])} locais associados até 3 km.')

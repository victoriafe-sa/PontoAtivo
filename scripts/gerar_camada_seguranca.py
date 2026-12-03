"""Junta polígonos oficiais das RAs ao indicador anual, sem inferir recorte por gênero.

Uso: python3 scripts/gerar_camada_seguranca.py --limites /tmp/ras.geojson
Baixe /query?where=1%3D1&outFields=*&outSR=4326&f=geojson&geometryPrecision=5 da fonte abaixo.
"""
import argparse
import json
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONTE = "https://www.geoservicos.ide.df.gov.br/arcgis/rest/services/Publico/LIMITES/MapServer/1"


def chave(name):
    return ''.join(c for c in unicodedata.normalize('NFKD', name).lower() if c.isalnum())


def gerar(limites, indicadores, consultado_em):
    aliases = {"scia": "sciaestrutural", "solnascenteepordosol": "solnascentepordosol"}
    regions = {chave(k): v for k, v in indicadores['regioes'].items()}
    features = []
    for feature in limites['features']:
        name = feature['properties']['ra_nome']
        key = aliases.get(chave(name), chave(name))
        data = regions.get(key)
        features.append({'type': 'Feature', 'geometry': feature['geometry'], 'properties': {
            'nome': name, 'ano': indicadores['ano'],
            'taxa_100mil': data['taxa_100mil'] if data else None,
            'alerta': data['alerta'] if data else None,
            'vezes_media_df': data['vezes_media_df'] if data else None,
        }})
    return {'type': 'FeatureCollection', 'features': features, 'fonte_limites': FONTE,
            'consultado_em': consultado_em, 'fontes_indicador': indicadores['fontes'],
            'observacao': indicadores['observacao'] + ' Não há recorte por gênero. Limites territoriais atuais podem diferir dos usados nas estatísticas.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limites', type=Path, required=True)
    parser.add_argument('--consultado-em', required=True)
    args = parser.parse_args()
    indicadores = json.loads((ROOT/'dados/mapa/seguranca/seguranca_ras_2025.json').read_text())
    result = gerar(json.loads(args.limites.read_text()), indicadores, args.consultado_em)
    site_data = ROOT / "site" / "data"
    relatos = {
        nome: json.loads((site_data / f"{nome}.json").read_text(encoding="utf-8"))
        for nome in ("violencia-domestica-ras", "importunacao-sexual-ras")
    }
    linhas = [
        f"window.{variavel} = {json.dumps(valor, ensure_ascii=False, separators=(',', ':'))};"
        for variavel, valor in (("PA_SEGURANCA_RAS", result), ("PA_INDICADORES_SSP", relatos))
    ]
    (site_data / "seguranca-ras.js").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print(f"{len(result['features'])} RAs; {sum(f['properties']['taxa_100mil'] is None for f in result['features'])} sem dado")

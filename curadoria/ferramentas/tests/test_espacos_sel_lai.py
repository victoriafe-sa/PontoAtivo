"""Espaços da SEL-DF segundo a resposta LAI de 26/11/2026 (Despacho SEL/SUBELE)."""
import json
import unittest
from datetime import date
from pathlib import Path

from ferramentas.gerar_base import apply_sel_lai, legacy_evidence, validate_records

RAIZ = Path(__file__).resolve().parents[2]
FONTES = {s["id"]: s for s in json.loads((RAIZ / "data/curadoria/fontes.json").read_text(encoding="utf-8"))}
ITENS = {i["id"]: i for i in json.loads((RAIZ / "data/curadoria/espacos_sel_lai.json").read_text(encoding="utf-8"))}


def estadio_publicado(rid, end="Endereço antigo do OpenStreetMap"):
    rec = {"id": rid, "n": "Estádio", "t": "estadio", "ra": "Samambaia", "end": end, "lat": -15.88, "lon": -48.09,
           "geo": "OpenStreetMap (Nominatim), conferido com o limite oficial da RA", "mods": ["futebol"],
           "fonte": "Secretaria de Esporte e Lazer do DF – Espaços Esportivos", "data": "05/11/2026",
           "acc": {}, "ownership": "public", "reviewed_at": "2026-11-10"}
    rec["evidence"] = legacy_evidence(rec)
    return rec


class EspacosSelLaiTest(unittest.TestCase):
    def test_fonte_do_despacho_esta_cadastrada_como_oficial(self):
        self.assertEqual(FONTES["sel_df_lai_2026"]["kind"], "oficial")
        self.assertTrue(all(i["source_id"] == "sel_df_lai_2026" for i in ITENS.values()))

    def test_corrige_so_o_endereco_e_mantem_o_pino(self):
        by_id = {"sel-rorizao": estadio_publicado("sel-rorizao")}
        apply_sel_lai(by_id, ITENS["sel-rorizao"])
        rec = by_id["sel-rorizao"]
        self.assertEqual(rec["end"], "Centro Urbano, QR 301, Samambaia Sul")
        self.assertEqual((rec["lat"], rec["lon"]), (-15.88, -48.09))
        self.assertEqual(rec["evidence"]["address"]["source_id"], "sel_df_lai_2026")
        self.assertEqual(rec["evidence"]["address"]["level"], "oficial")

    def test_espacos_novos_e_pino_so_com_coordenada_de_origem_conhecida(self):
        by_id = {}
        for rid in ("sel-jk", "sel-defele", "sel-pavilhao"):
            apply_sel_lai(by_id, ITENS[rid])
        self.assertIsNotNone(by_id["sel-jk"]["lat"])
        self.assertEqual(by_id["sel-jk"]["ra"], "Paranoá")
        self.assertEqual(by_id["sel-jk"]["evidence"]["coordinates"]["source_id"], "osm")
        # O Defelê não foi encontrado no OpenStreetMap: entra com endereço e sem pino.
        defele = by_id["sel-defele"]
        self.assertIsNone(defele["lat"])
        self.assertEqual(defele["geo"], "Localização exata pendente")
        self.assertEqual(defele["evidence"]["coordinates"]["level"], "desconhecido")
        self.assertEqual(validate_records(list(by_id.values()), FONTES, date(2026, 11, 10)), [])


if __name__ == "__main__":
    unittest.main()

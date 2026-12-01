import json, tempfile, unittest
from pathlib import Path
from ferramentas.gerar_base import generate, read_js

class GeneratorTest(unittest.TestCase):
    def test_generator_is_idempotent_and_preserves_attribute_evidence(self):
        root=Path(__file__).parents[2]
        with tempfile.TemporaryDirectory() as td:
            a=Path(td)/"a.js"; b=Path(td)/"b.js"
            records=generate(root.parent/"site"/"data"/"locais.js",root/"data"/"curadoria",a)
            records2=generate(a,root/"data"/"curadoria",b)
            self.assertEqual(a.read_bytes(),b.read_bytes())
            park=next(x for x in records if x["id"]=="ibram-4")
            self.assertEqual(park["evidence"]["coordinates"]["level"],"oficial")
            self.assertEqual(park["evidence"]["accessibility"]["level"],"desconhecido")
            self.assertTrue(any(x.get("ownership")=="private" for x in records2))

if __name__ == "__main__": unittest.main()


def test_piscinas_documentadas_preservam_locais_e_regras():
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[3]
    records = read_js(root / 'site/data/locais.js')
    by_id = {r['id']: r for r in records}
    pools = [r for r in records if r['t'] == 'piscina']
    assert len(pools) == 14
    assert 'piscina-cop-sobradinho' not in by_id
    for pool in pools:
        parent = by_id[pool['parent_id']]
        assert pool['lat'] == parent['lat']
        assert pool.get('access_rule') == parent.get('access_rule')
        assert pool['acc'] == {}
        assert pool['evidence']['modalities']['source_id']
    assert by_id['priv-aabb']['t'] == 'clube'
    assert by_id['piscina-priv-aabb']['gratis'] is False

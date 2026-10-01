import json, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from fetch_nintendo_eu import parse_doc, piattaforma_da_doc, URL_EU, costruisci_query
FIX = os.path.join(os.path.dirname(__file__), "fixtures", "nintendo_eu_sample.json")
class TestNintendoEu(unittest.TestCase):
    def setUp(self):
        self.docs = json.load(open(FIX, encoding="utf-8"))["response"]["docs"]
    def test_url_e_paginata(self):
        self.assertIn("searching.nintendo-europe.com", URL_EU)
        q = costruisci_query(start=0, rows=500)
        self.assertIn("rows=500", q)
        self.assertIn("fq=type", q)
    def test_parsing_campi(self):
        g = parse_doc(self.docs[0])
        for k in ("titolo", "piattaforma", "cartuccia", "boxart", "publisher", "data_uscita"):
            self.assertIn(k, g)
        self.assertIn(g["piattaforma"], ("nsw1", "nsw2"))
    def test_classificazione_switch2(self):
        # 'bee' = Switch 2, 'hac' = Switch 1 (verificato sui facet)
        self.assertEqual(piattaforma_da_doc({"playable_on_txt": ["bee"], "system_type": ["nintendoswitch2"]}), "nsw2")
        self.assertEqual(piattaforma_da_doc({"playable_on_txt": ["hac"], "system_type": ["nintendoswitch_gamecard"]}), "nsw1")
    def test_ignoto_e_sentinella(self):
        self.assertTrue(piattaforma_da_doc({}).startswith("non-mappato-"))


class TestNintendoUs(unittest.TestCase):
    def test_url_e_header_pubblici(self):
        from fetch_nintendo_us import URL_US, HEADERS, INDEX
        self.assertEqual(INDEX, "ncom_game_en_us")
        self.assertTrue(HEADERS.get("X-Algolia-API-Key"))
    def test_parse_hit(self):
        from fetch_nintendo_us import parse_hit
        hit = {"objectID": "abc-123", "title": "Bayonetta™ 3", "slug": "bayonetta-3-switch",
               "horizontalHeaderImage": "https://assets.nintendo.com/image/upload/ncom/en_US/games/switch/b/bayonetta-3-switch/hero",
               "platform": "Nintendo Switch", "releaseDateDisplay": "2022",
               "publishers": ["Nintendo"], "genres": ["Action"]}
        g = parse_hit(hit)
        self.assertEqual(g["titolo"], "Bayonetta™ 3")
        self.assertEqual(g["piattaforma"], "nsw1")
        self.assertTrue(g["boxart"].startswith("https://assets.nintendo.com/"))
        self.assertEqual(g["fonte"], "nintendo_us")


class TestBarcodes(unittest.TestCase):
    def test_estrai_righe_rola(self):
        from fetch_barcodes import estrai_rola
        html = open(os.path.join(os.path.dirname(__file__), "fixtures", "rola_sample.html"),
                    encoding="utf-8", errors="replace").read()
        righe = estrai_rola(html)
        self.assertGreater(len(righe), 10)
        b, titolo, plat = righe[0]
        self.assertTrue(b.isdigit() and len(b) == 13)
        self.assertIn(plat, ("nsw1", "nsw2"))
    def test_suffisso_nsw2_riconosciuto(self):
        from fetch_barcodes import estrai_rola
        righe = estrai_rola('<a href="/884095225025.php">007: First Light NSW2</a> (884095225025)<br>')
        self.assertEqual(righe, [("0884095225025", "007: First Light", "nsw2")])
    def test_barcode_invalido_scartato(self):
        from fetch_barcodes import estrai_rola
        self.assertEqual(estrai_rola('<a href="/1.php">Fake NSW</a> (045496642999)<br>'), [])
    def test_solo_switch(self):
        from fetch_barcodes import estrai_rola
        self.assertEqual(estrai_rola('<a href="/2.php">88 Heroes PS4</a> (887195000318)<br>'), [])


class TestDeku(unittest.TestCase):
    DEKU = os.environ.get(
        "DEKU_DB",
        os.path.expanduser("~/hermes_workspace/compravendita/dekudeals-switch/deku_switch.sqlite"))
    def richiedi_db(self):
        """Il DB Deku vive sul computer dell'autore, fuori dal repository: su un clone
        fresco (o sul runner della CI) non c'e'. I test che lo aprono si SALTANO con un
        messaggio chiaro, invece di fallire per un file che non devono creare.
        `test_query_solo_lettura` non lo usa e resta eseguibile sempre."""
        if not os.path.exists(self.DEKU):
            raise unittest.SkipTest(
                f"DB Deku assente ({self.DEKU}): imposta DEKU_DB per eseguire questi test")

    def test_db_read_only_e_conteggio(self):
        self.richiedi_db()
        import hashlib
        from fetch_deku import leggi
        before = hashlib.sha256(open(self.DEKU, "rb").read()).hexdigest()
        righe = leggi(self.DEKU)
        after = hashlib.sha256(open(self.DEKU, "rb").read()).hexdigest()
        self.assertEqual(before, after, "il DB Deku e' stato MODIFICATO: deve essere read-only (A1)")
        self.assertEqual(len(righe), 1433)
        self.assertTrue(all(r["cartuccia"] for r in righe))
        # i listini restano GREZZI: la media si calcola in prezzo.py, non qui (DRY)
        for r in righe:
            self.assertIn("listini", r)
            self.assertNotIn("ancora", r)
    def test_query_solo_lettura(self):
        from fetch_deku import QUERY
        # si cerca 'UPDATE ' con lo spazio: la colonna si chiama `updated` e contiene la parola
        for vietato in ("INSERT ", "UPDATE ", "DELETE ", "DROP ", "ALTER "):
            self.assertNotIn(vietato, QUERY.upper())
    def test_copertura_listini_dichiarata(self):
        self.richiedi_db()
        from fetch_deku import leggi
        righe = leggi(self.DEKU)
        con_due = sum(1 for r in righe if len([v for v in r["listini"] if v]) == 2)
        senza = sum(1 for r in righe if not any(v for v in r["listini"]))
        self.assertEqual(con_due, 1142)      # misurato il 2026-09-30
        self.assertEqual(senza, 5)
class TestVinted(unittest.TestCase):
    def test_mediana(self):
        from fetch_vinted import mediana
        self.assertEqual(mediana([10, 20, 30]), 20)
        self.assertEqual(mediana([10, 20, 30, 40]), 25)
        self.assertIsNone(mediana([]))
    def test_sotto_tre_comparabili_non_si_pubblica(self):
        from fetch_vinted import statistiche
        self.assertIsNone(statistiche([10.0, 20.0]))
        s = statistiche([10.0, 20.0, 30.0])
        self.assertEqual(s["tipo"], "usato_mediano")
        self.assertEqual(s["valore"], 20.0)
        self.assertEqual(s["n"], 3)


if __name__ == "__main__":
    unittest.main()

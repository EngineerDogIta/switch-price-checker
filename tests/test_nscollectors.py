"""Import del censimento delle uscite FISICHE da r/NSCollectors.

Il file NON contiene codici a barre (verificato su tutti i 27 fogli): serve ad
aggiungere GIOCHI, non codici. Le colonne sono titolo, regione, data (seriale
Excel), Cart ID, editore, numero di catalogo, tiratura.

Il Cart ID ha forma LA-H-<CODICEGIOCO>-<REGIONE>: il codice gioco identifica il
titolo, il suffisso l'edizione regionale. E' il modo per riconoscere le versioni
localizzate.
"""
import json
import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))

FIXTURE = os.path.join(BASE, "tests", "fixtures", "nscollectors_sample.json")


class TestLetturaXlsx(unittest.TestCase):
    def setUp(self):
        import leggi_nscollectors as m
        self.m = m

    def test_legge_il_foglio_con_le_colonne_giuste(self):
        righe = self.m.righe_da_foglio(json.load(open(FIXTURE, encoding="utf-8"))["righe"])
        self.assertEqual(len(righe), 4)
        r = [x for x in righe if x["titolo"] == "Mario Tennis Aces"][0]
        self.assertEqual(r["regione"], "EUR")
        self.assertEqual(r["cart_id"], "LA-H-ALERA-EUR")
        self.assertEqual(r["editore"], "Nintendo")

    def test_converte_il_seriale_excel_in_data(self):
        """Le date sono numeri seriali Excel dal 1899-12-30: 44630 -> 2022-03-10."""
        import leggi_nscollectors as m
        self.assertEqual(m.da_seriale("44630"), "2022-03-10")
        self.assertEqual(m.da_seriale("42797"), "2017-03-03")
        self.assertEqual(m.da_seriale(""), "")

    def test_estrae_codice_gioco_e_regione_dal_cart_id(self):
        """LA-H-ALERA-EUR -> codice gioco ALERA, suffisso EUR. E' cosi' che si
        riconoscono le edizioni localizzate: stesso codice, suffisso diverso."""
        import leggi_nscollectors as m
        self.assertEqual(m.scompone_cart_id("LA-H-ALERA-EUR"), ("ALERA", "EUR"))
        self.assertEqual(m.scompone_cart_id("LA-H-AR9BE-EUR1"), ("AR9BE", "EUR1"))
        self.assertEqual(m.scompone_cart_id(""), (None, None))

    def test_estrae_la_tiratura_dall_edizione(self):
        """'Collectors (800), Limited (1500)' -> [('Collectors', 800), ('Limited', 1500)]."""
        import leggi_nscollectors as m
        self.assertEqual(m.tirature("Collectors (800), Limited (1500)"),
                         [["Collectors", 800], ["Limited", 1500]])
        self.assertEqual(m.tirature("Standard (4000)"), [["Standard", 4000]])
        self.assertEqual(m.tirature(""), [])

    def test_riconosce_l_edizione_limitata(self):
        import leggi_nscollectors as m
        self.assertTrue(m.edizione_limitata("Collectors (800), Limited (1500)"))
        self.assertFalse(m.edizione_limitata("Standard (4000)"))
        self.assertFalse(m.edizione_limitata(""))

    def test_scarta_le_righe_senza_titolo(self):
        finta = [{"titolo": "Buono", "cart_id": "LA-H-AAAAA-EUR"},
                 {"titolo": "   ", "cart_id": "LA-H-BBBBB-EUR"},
                 {"titolo": "Senza cart id", "cart_id": ""}]
        righe = self.m.righe_da_foglio(finta)
        titoli = [r["titolo"] for r in righe]
        self.assertIn("Buono", titoli)
        self.assertNotIn("   ", titoli)
        self.assertNotIn("Senza cart id", titoli)   # il Cart ID e' obbligatorio

    def test_normalizza_il_titolo_come_ingest(self):
        """La normalizzazione deve combaciare con quella del resto della pipeline,
        o il confronto col catalogo fallirebbe. I simboli (TM)/(R)/(C) spariscono;
        la punteggiatura diventa spazio, come fa ingest.py e come fa app.js."""
        import leggi_nscollectors as m
        self.assertEqual(m.norm_titolo("Mario Tennis Aces"), "mario tennis aces")
        # il (TM) va tolto, non trasformato in 'TM'
        self.assertEqual(m.norm_titolo("Pokémon™"), "pokemon")
        self.assertEqual(m.norm_titolo("Pokémon™: Let's Go!"), "pokemon let s go")
        self.assertEqual(m.norm_titolo("Pokémon: Lets Go"), "pokemon lets go")


class TestRegoleDiImport(unittest.TestCase):
    def test_tutti_nsw1(self):
        """Il file non contiene Switch 2 (0 occorrenze di 'switch 2' su 10.100 righe):
        tutto cio' che entra e' nsw1."""
        import leggi_nscollectors as m
        self.assertEqual(m.PIATTAFORMA, "nsw1")

    def test_solo_regione_eur(self):
        """Si importa il foglio EUR: le altre regioni hanno titoli che l'utente non
        trova nei negozi italiani."""
        import leggi_nscollectors as m
        self.assertEqual(m.REGIONE, "EUR")
        self.assertEqual(m.FOGLIO, "EUR")


if __name__ == "__main__":
    unittest.main()

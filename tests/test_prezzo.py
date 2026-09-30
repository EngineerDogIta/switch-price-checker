import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from prezzo import media_listini, verdetto
class TestMediaListini(unittest.TestCase):
    def test_due_listini_diversi(self):
        m = media_listini([49.99, 44.90])
        self.assertEqual(m["ancora"], 47.45)          # (49.99+44.90)/2 = 47.445 -> 47.45
        self.assertEqual(m["n"], 2)
        self.assertFalse(m["fonte_unica"])
        self.assertEqual(m["dispersione"], 0.1073)    # 4.99/47.445, arrotondato a 4 decimali
        self.assertFalse(m["incerta"])
    def test_due_listini_identici_non_dispersi(self):
        m = media_listini([49.99, 49.99])
        self.assertEqual(m["ancora"], 49.99)
        self.assertEqual(m["n"], 1)                    # valori DISTINTI
        self.assertEqual(m["dispersione"], 0.0)
        self.assertFalse(m["incerta"])
    def test_un_solo_listino_e_dichiarato(self):
        m = media_listini([39.90])
        self.assertEqual(m["ancora"], 39.90)
        self.assertEqual(m["n"], 1)
        self.assertTrue(m["fonte_unica"])
    def test_listino_alto_disperso_e_incerto(self):
        m = media_listini([19.99, 46.75])              # caso reale: 3D MiniGolf
        self.assertTrue(m["incerta"])                  # dispersione > 0.20
        self.assertGreater(m["dispersione"], 0.20)
    def test_nessun_listino(self):
        m = media_listini([])
        self.assertIsNone(m["ancora"])
        self.assertEqual(m["n"], 0)
    def test_valori_non_validi_ignorati(self):
        m = media_listini([None, 0, -5, 39.90])
        self.assertEqual(m["ancora"], 39.90)
        self.assertTrue(m["fonte_unica"])
class TestVerdetto(unittest.TestCase):
    def test_sovrapprezzato(self):
        v = verdetto(60, 45)
        self.assertEqual(v["codice"], "sovrapprezzato")
        self.assertAlmostEqual(v["rapporto"], 1.3333, places=3)
    def test_in_linea_dentro_tolleranza(self):
        self.assertEqual(verdetto(48, 45)["codice"], "in_linea")     # +6,7%
        self.assertEqual(verdetto(40, 45)["codice"], "in_linea")     # -11,1%
    def test_soglia_in_euro_protegge_i_giochi_economici(self):
        self.assertEqual(verdetto(24, 20)["codice"], "in_linea")
        self.assertEqual(verdetto(25, 20)["codice"], "sovrapprezzato")
    def test_affare(self):
        self.assertEqual(verdetto(30, 45)["codice"], "affare")
    def test_ancora_incerta_avvisa_ma_non_cambia_il_verdetto(self):
        v = verdetto(60, 45, ancora_incerta=True, ancora_dispersione=0.34)
        self.assertEqual(v["codice"], "sovrapprezzato")
        self.assertIn("divergono", v["avviso"])
        self.assertIn("34", v["avviso"])
    def test_dato_mancante_mai_zero(self):
        for prezzo, ancora in [(None, 45), (45, None), (45, 0)]:
            v = verdetto(prezzo, ancora)
            self.assertEqual(v["codice"], "dato_mancante")
            self.assertIsNone(v["rapporto"])
    def test_tolleranza_personalizzata(self):
        self.assertEqual(verdetto(51, 45, tolleranza=0.20)["codice"], "in_linea")
        self.assertEqual(verdetto(51, 45, tolleranza=0.10)["codice"], "sovrapprezzato")
if __name__ == "__main__":
    unittest.main()

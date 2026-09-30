import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from normalize import normalizza_titolo, normalizza_piattaforma
class TestTitolo(unittest.TestCase):
    def test_toglie_suffisso_piattaforma(self):
        self.assertEqual(normalizza_titolo("Advance Wars 1+2 ReBoot Camp NSW"),
                         normalizza_titolo("Advance Wars 1+2: ReBoot Camp"))
    def test_toglie_suffisso_switch2(self):
        self.assertEqual(normalizza_titolo("007: First Light NSW2"), "007 first light")
    def test_accento_e_punteggiatura_non_contano(self):
        self.assertEqual(normalizza_titolo("Pokémon™: Leggende Arceus"),
                         normalizza_titolo("pokemon leggende arceus"))
    def test_edizione_resta(self):
        self.assertNotEqual(normalizza_titolo("Foo Deluxe"), normalizza_titolo("Foo"))
    def test_entita_non_mappata_non_solleva(self):
        self.assertEqual(normalizza_titolo(None), "")
        self.assertEqual(normalizza_titolo(""), "")
class TestPiattaforma(unittest.TestCase):
    def test_suffissi(self):
        for raw, atteso in [("NSW", "nsw1"), ("NSW2", "nsw2"), ("SWITCH 2", "nsw2"),
                            ("Nintendo Switch", "nsw1"), ("Nintendo Switch 2", "nsw2")]:
            self.assertEqual(normalizza_piattaforma(raw), atteso)
    def test_ignoto_non_e_indovinato(self):
        self.assertEqual(normalizza_piattaforma("PS5"), "non-mappato-ps5")
if __name__ == "__main__":
    unittest.main()

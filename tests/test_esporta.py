import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from esporta import etichetta

class TestEtichetta(unittest.TestCase):
    def test_listino_fisico(self):
        self.assertEqual(etichetta("listino_fisico", None, "deku_deals"), "listino cartuccia")
    def test_listino_digitale(self):
        self.assertEqual(etichetta("listino_digitale", None, "deku_deals"),
                         "listino eShop (edizione digitale)")
    def test_minimo_singolare(self):
        self.assertEqual(etichetta("minimo_negozio_oggi", 1, "deku_deals"), "minimo in negozio oggi (1 offerta)")
    def test_minimo_plurale(self):
        self.assertEqual(etichetta("minimo_negozio_oggi", 3, "deku_deals"), "minimo in negozio oggi (3 offerte)")
    def test_usato_negozio(self):
        self.assertEqual(etichetta("usato_negozio", 0, "cex_it"), "Vendita usato")
    def test_acquisto_contanti(self):
        self.assertEqual(etichetta("acquisto_contanti", 0, "cex_it"), "Acquisto contanti")
    def test_permuta(self):
        self.assertEqual(etichetta("permuta", 0, "cex_it"), "Permuta")
    def test_usato_mediano(self):
        self.assertEqual(etichetta("usato_mediano", 3, "vinted_switch_deals"),
                         "usato mediano su 3 annunci Vinted")
    def test_tipo_ignoto_non_solleva(self):
        self.assertTrue(etichetta("tipo_nuovo", None, "fonte_x"))

if __name__ == "__main__":
    unittest.main()

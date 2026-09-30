import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from importa import iso_data, ean13_ok

class TestNormalizzatori(unittest.TestCase):
    def test_iso_data_da_italiano(self):
        self.assertEqual(iso_data("22/03/2025"), "2025-03-22")
    def test_iso_data_da_iso_e_idempotente(self):
        self.assertEqual(iso_data("2025-03-22"), "2025-03-22")
    def test_iso_data_anno_nudo(self):
        self.assertEqual(iso_data("2026"), "2026")
    def test_iso_data_tbd_e_vuoto_diventano_None(self):
        self.assertIsNone(iso_data("TBD")); self.assertIsNone(iso_data("")); self.assertIsNone(iso_data(None))
    def test_iso_data_spazzatura_diventa_None(self):
        self.assertIsNone(iso_data("prossimamente"))
    def test_ean13_ok(self):
        self.assertTrue(ean13_ok("0045496420352")); self.assertFalse(ean13_ok("123"))

if __name__ == "__main__":
    unittest.main()

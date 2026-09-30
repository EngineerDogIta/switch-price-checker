import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from normalize import ean13_valido, a_ean13, checksum_ean13, normalizza_scansione
class TestEan(unittest.TestCase):
    VALIDI = ["045496597986", "045496593919", "0045496400101", "860000790765", "884095225025"]
    INVALIDO = "045496642999"   # cifra di controllo attesa 9, calcolata 0
    def test_checksum(self):
        self.assertEqual(checksum_ean13("004549659798"), 6)
        self.assertEqual(checksum_ean13("004549664299"), 0)
    def test_a_ean13_padding(self):
        self.assertEqual(a_ean13("045496597986"), "0045496597986")
        self.assertEqual(a_ean13("0045496400101"), "0045496400101")
        self.assertIsNone(a_ean13("123"))
        self.assertIsNone(a_ean13(""))
        self.assertIsNone(a_ean13(None))
    def test_validi(self):
        for e in self.VALIDI:
            self.assertTrue(ean13_valido(a_ean13(e)), f"{e} dovrebbe essere valido")
    def test_invalido(self):
        self.assertFalse(ean13_valido(self.INVALIDO))
class TestNormalizzaScansione(unittest.TestCase):
    """Punto A: ogni formato che il decoder puo' restituire ha una regola esplicita."""
    def test_upc_a_diventa_ean13(self):
        r = normalizza_scansione("045496597986", "upc_a")
        self.assertEqual(r["ean"], "0045496597986")
        self.assertEqual(r["formato"], "upc_a")
    def test_ean13_passa(self):
        r = normalizza_scansione("0045496597986", "ean_13")
        self.assertEqual(r["ean"], "0045496597986")
    def test_ean8_non_e_un_gioco_ma_resta_leggibile(self):
        r = normalizza_scansione("12345670", "ean_8")
        self.assertIsNone(r["ean"])            # non lo si spaccia per un gioco
        self.assertEqual(r["formato"], "ean_8")
        self.assertIn("imballaggi", r["motivo"])
    def test_upc_e_non_si_indovina(self):
        r = normalizza_scansione("01234565", "upc_e")
        self.assertIsNone(r["ean"])
        self.assertIn("12 o 13", r["motivo"])   # non si espande: l'espansione non e' univoca
    def test_qr_con_ean_dentro(self):
        r = normalizza_scansione("0045496597986", "qr_code")
        self.assertEqual(r["ean"], "0045496597986")
        self.assertEqual(r["formato"], "qr_contiene_ean")
    def test_qr_con_url_che_contiene_un_ean(self):
        r = normalizza_scansione("https://esempio.it/gioco?id=0045496597986", "qr_code")
        self.assertEqual(r["ean"], "0045496597986")
    def test_qr_con_testo_qualsiasi(self):
        r = normalizza_scansione("Sconto 20% su Mario Kart", "qr_code")
        self.assertIsNone(r["ean"])
        self.assertEqual(r["formato"], "qr_testo")
        self.assertIn("Mario", r["testo"])      # il testo serve alla ricerca per titolo
    def test_formato_ignoto_dichiarato(self):
        r = normalizza_scansione("abc", "code_128")
        self.assertIsNone(r["ean"])
        self.assertIn("code_128", r["motivo"])
    def test_grezzo_vuoto(self):
        self.assertIsNone(normalizza_scansione("", "ean_13")["ean"])
        self.assertIsNone(normalizza_scansione(None, "ean_13")["ean"])
if __name__ == "__main__":
    unittest.main()

import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from importa import iso_data, ean13_ok, uid_da, codice_da_cart_id, chiave_da_uid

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

class TestUid(unittest.TestCase):
    E = "0045496420352"
    def test_preferisce_il_codice(self):
        # NB: il piano scriveva uid_da(..., "arms", "2017-06-16") == "nsw1:AABQA", che e'
        # incompatibile con la sua stessa uid_da e col test_codice_condiviso... (li' la data
        # produce il suffisso). Il caller (carica_catalogo) passa `disambigua` SOLO quando il
        # codice e' gia' stato visto con un'altra data: l'uscita base resta pulita.
        self.assertEqual(uid_da("nsw1", ["AABQA"], [self.E], "arms"), "nsw1:AABQA")
    def test_usa_il_cart_id_se_codice_gioco_e_vuoto(self):
        self.assertEqual(codice_da_cart_id("LA-H-AABQA-EUR"), "AABQA")
    def test_cart_id_con_editore_non_da_codice(self):
        self.assertIsNone(codice_da_cart_id("Silver Lining Interactive"))
    def test_codice_condiviso_con_data_diversa_si_disambigua(self):
        """Le 3 uscite di Human: Fall Flat condividono AFJWA: l'uid deve distinguerle."""
        self.assertEqual(uid_da("nsw1", ["AFJWA"], [], "human fall flat", "2020-10-02"),
                         "nsw1:AFJWA:2020-10-02")
        self.assertNotEqual(uid_da("nsw1", ["AFJWA"], [], "hff dream", "2023-08-18"),
                            uid_da("nsw1", ["AFJWA"], [], "hff anniv", "2020-10-02"))
    def test_senza_codice_usa_il_primo_ean(self):
        self.assertEqual(uid_da("nsw1", [], [self.E], "x", None), "nsw1:ean:0045496420352")
    def test_senza_niente_non_collassa_su_altre_righe(self):
        """IL TEST CHE REGGE TUTTO: 398 righe non hanno codice ne' EAN. Un segnaposto fisso
        le fonderebbe in un gioco solo (misurato: 2911 -> 2513 righe)."""
        a = uid_da("nsw1", [], [], "balatro", None)
        b = uid_da("nsw1", [], [], "city hunter", None)
        self.assertNotEqual(a, b)
        self.assertEqual(a, "nsw1:tmp:balatro")
    def test_chiave_da_uid(self):
        self.assertEqual(chiave_da_uid("nsw1:AABQA"), "codice")
        self.assertEqual(chiave_da_uid("nsw1:AABQA:2020-10-02"), "codice+data")
        self.assertEqual(chiave_da_uid("nsw1:ean:0045496420352"), "ean")
        self.assertEqual(chiave_da_uid("nsw1:tmp:balatro"), "provvisoria")


if __name__ == "__main__":
    unittest.main()

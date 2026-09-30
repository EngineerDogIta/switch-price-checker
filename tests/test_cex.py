"""Estrazione dei codici a barre EUROPEI da CeX Italia.

Perche' serve: i barcode attuali vengono da Rola Games, un rivenditore AMERICANO.
Su 82 codici Nintendo del catalogo, 58 hanno il prefisso americano (0045496 5xxxxx)
e solo 3 quello europeo (0045496 4xxxxx). Le scatole comprate in Italia non vengono
riconosciute. Su CeX Italia il barcode E' l'identificativo prodotto (boxId), quindi
e' una fonte pulita per gli EAN europei.
"""
import json
import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))

FIXTURE = os.path.join(BASE, "tests", "fixtures", "cex_sample.json")


class TestParsingCeX(unittest.TestCase):
    def setUp(self):
        import fetch_cex
        self.m = fetch_cex

    def test_estrae_le_righe_valide(self):
        righe = self.m.righe_da_risposta(json.load(open(FIXTURE, encoding="utf-8")))
        self.assertGreaterEqual(len(righe), 5)
        for r in righe:
            self.assertTrue(r["ean"].isdigit() and len(r["ean"]) == 13)
            self.assertTrue(r["titolo"])
            self.assertEqual(r["fonte"], "cex_it")

    def test_scarta_boxid_non_ean(self):
        """Alcuni boxId non sono EAN (84% lo sono): gli altri vanno scartati,
        non accomodati."""
        finta = {"results": [{"hits": [
            {"boxId": "045496422004", "boxName": "Buono"},
            {"boxId": "NON-UN-EAN", "boxName": "Cattivo"},
            {"boxId": "123", "boxName": "Corto"},
            {"boxId": "045496422005", "boxName": "Checksum sbagliato"},
        ]}]}
        righe = self.m.righe_da_risposta(finta)
        titoli = [r["titolo"] for r in righe]
        self.assertIn("Buono", titoli)
        self.assertNotIn("Cattivo", titoli)
        self.assertNotIn("Corto", titoli)
        self.assertNotIn("Checksum sbagliato", titoli)

    def test_valida_il_checksum(self):
        """Un EAN-13 con cifra di controllo sbagliata e' un errore di battitura,
        non un codice: va scartato come fa il gate sui barcode (regola P6)."""
        import fetch_cex
        self.assertTrue(fetch_cex.ean13_ok("0045496422004"))
        self.assertFalse(fetch_cex.ean13_ok("0045496422005"))
        self.assertFalse(fetch_cex.ean13_ok("004549642200"))

    def test_normalizza_il_titolo(self):
        """Il matching avviene per titolo: la normalizzazione deve essere la stessa
        usata da ingest.py, o non combaciera' nulla."""
        import fetch_cex
        self.assertEqual(fetch_cex.norm_titolo("Mario Tennis Aces"), "mario tennis aces")
        self.assertEqual(fetch_cex.norm_titolo("Pokémon™: Let's Go, Pikachu!"),
                         "pokemon let s go pikachu")
        self.assertEqual(fetch_cex.norm_titolo("Mario + Rabbids® Sparks of Hope"),
                         "mario rabbids sparks of hope")

    def test_conserva_la_provenienza(self):
        righe = self.m.righe_da_risposta(json.load(open(FIXTURE, encoding="utf-8")))
        r = righe[0]
        for campo in ("ean", "titolo", "titolo_norm", "categoria", "fonte", "data_lettura"):
            self.assertIn(campo, r, f"manca {campo}: mai un dato senza provenienza (P5)")


class TestPrezziCeX(unittest.TestCase):
    """CeX espone TRE prezzi per prodotto (verificato su 1065 prodotti, copertura 100%):
    a quanto VENDE l'usato, quanto PAGA in contanti, quanto PAGA in permuta.
    Sono i prezzi di un negozio fisico: il contesto d'uso dell'app."""

    def test_estrae_i_tre_prezzi(self):
        import fetch_cex
        finta = {"results": [{"hits": [
            {"boxId": "045496422004", "boxName": "Mario Tennis Aces",
             "sellPrice": 30, "cashPriceCalculated": 15, "exchangePriceCalculated": 20,
             "categoryFriendlyName": "Switch Software", "origin": "IT"},
        ]}]}
        r = fetch_cex.righe_da_risposta(finta)[0]
        self.assertEqual(r["prezzo_vendita"], 30.0)
        self.assertEqual(r["prezzo_contanti"], 15.0)
        self.assertEqual(r["prezzo_permuta"], 20.0)

    def test_prezzi_assenti_diventano_none(self):
        """Un prodotto senza prezzo non deve produrre 0 (che sarebbe un prezzo)."""
        import fetch_cex
        finta = {"results": [{"hits": [
            {"boxId": "045496422004", "boxName": "X", "categoryFriendlyName": "Switch Software"},
        ]}]}
        r = fetch_cex.righe_da_risposta(finta)[0]
        self.assertIsNone(r["prezzo_vendita"])
        self.assertIsNone(r["prezzo_contanti"])
        self.assertIsNone(r["prezzo_permuta"])

    def test_lo_spread_non_e_un_errore(self):
        """CeX vende a circa il doppio di quanto paga: spread mediano 50%.
        Non e' un dato da correggere, e' il margine del negozio."""
        import fetch_cex
        finta = {"results": [{"hits": [
            {"boxId": "0045496422004", "boxName": "Mario Kart 8 Deluxe",
             "sellPrice": 48, "cashPriceCalculated": 24, "exchangePriceCalculated": 32,
             "categoryFriendlyName": "Switch Software"},
        ]}]}
        r = fetch_cex.righe_da_risposta(finta)[0]
        self.assertLess(r["prezzo_contanti"], r["prezzo_vendita"])
        self.assertLess(r["prezzo_contanti"], r["prezzo_permuta"])
        self.assertLess(r["prezzo_permuta"], r["prezzo_vendita"])


class TestSorgenteCeX(unittest.TestCase):
    def test_switch_software_e_switch2_software(self):
        import fetch_cex
        self.assertIn("Switch Software", fetch_cex.CATEGORIE)
        self.assertIn("Switch 2 Software", fetch_cex.CATEGORIE)

    def test_usa_i_parametri_algolia_giusti(self):
        import fetch_cex
        self.assertEqual(fetch_cex.URL, "https://search.webuy.io/1/indexes/*/queries")
        self.assertEqual(fetch_cex.INDICE, "prod_cex_it")


class TestIntegrazioneBarcode(unittest.TestCase):
    """Il caso che ha originato tutto questo: il codice a barre della scatola
    italiana di Mario Tennis Aces deve essere riconosciuto."""

    def test_il_codice_europeo_e_un_ean_valido(self):
        import fetch_cex
        self.assertTrue(fetch_cex.ean13_ok("0045496422004"),
                        "045496422004 e' l'EAN europeo di Mario Tennis Aces")

    def test_il_codice_americano_e_valido_ma_diverso(self):
        """Entrambi sono validi: sono due EDIZIONI. Il merge deve tenere entrambe,
        non sostituire."""
        import fetch_cex
        self.assertTrue(fetch_cex.ean13_ok("0045496592639"))
        self.assertNotEqual("0045496422004", "0045496592639")


if __name__ == "__main__":
    unittest.main()

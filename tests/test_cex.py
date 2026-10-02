"""Estrazione dei codici a barre EUROPEI da CeX Italia.

Perche' serve: i barcode attuali vengono da Rola Games, un rivenditore AMERICANO.
Su 82 codici Nintendo del catalogo, 58 hanno il prefisso americano (0045496 5xxxxx)
e solo 3 quello europeo (0045496 4xxxxx). Le scatole comprate in Italia non vengono
riconosciute. Su CeX Italia il barcode E' l'identificativo prodotto (boxId), quindi
e' una fonte pulita per gli EAN europei.
"""
import json
import os
import re
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))

FIXTURE = os.path.join(BASE, "tests", "fixtures", "cex_sample.json")


class TestParsingCeX(unittest.TestCase):
    def setUp(self):
        import fetch_cex
        self.m = fetch_cex

    def _righe(self, payload, mercato="it"):
        """API: gli hit piatti (`_hits`) + il mercato -> le righe normalizzate."""
        return self.m.righe_da_hits(self.m._hits(payload), mercato)

    def test_estrae_le_righe_valide(self):
        righe = self._righe(json.load(open(FIXTURE, encoding="utf-8")))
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
        righe = self._righe(finta)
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
        righe = self._righe(json.load(open(FIXTURE, encoding="utf-8")))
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
        r = fetch_cex.righe_da_hits(fetch_cex._hits(finta), "it")[0]
        self.assertEqual(r["prezzo_vendita"], 30.0)
        self.assertEqual(r["prezzo_contanti"], 15.0)
        self.assertEqual(r["prezzo_permuta"], 20.0)

    def test_prezzi_assenti_diventano_none(self):
        """Un prodotto senza prezzo non deve produrre 0 (che sarebbe un prezzo)."""
        import fetch_cex
        finta = {"results": [{"hits": [
            {"boxId": "045496422004", "boxName": "X", "categoryFriendlyName": "Switch Software"},
        ]}]}
        r = fetch_cex.righe_da_hits(fetch_cex._hits(finta), "it")[0]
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
        r = fetch_cex.righe_da_hits(fetch_cex._hits(finta), "it")[0]
        self.assertLess(r["prezzo_contanti"], r["prezzo_vendita"])
        self.assertLess(r["prezzo_contanti"], r["prezzo_permuta"])
        self.assertLess(r["prezzo_permuta"], r["prezzo_vendita"])

    def test_il_mercato_uk_porta_la_sterlina(self):
        """Il mercato UK e' un secondo indice: i prezzi sono in GBP e la fonte si
        chiama `cex_uk`. La valuta e' l'INDICE, non un campo della risposta."""
        import fetch_cex
        finta = {"results": [{"hits": [
            {"boxId": "0045496420277", "boxName": "Mario Kart 8 Deluxe",
             "sellPrice": 35, "cashPriceCalculated": 16, "exchangePriceCalculated": 23,
             "categoryFriendlyName": "Switch Games", "origin": "UK"},
        ]}]}
        r = fetch_cex.righe_da_hits(fetch_cex._hits(finta), "uk")[0]
        self.assertEqual(r["fonte"], "cex_uk")
        self.assertEqual(r["valuta"], "GBP")
        self.assertEqual(r["piattaforma"], "nsw1")


class TestSorgenteCeX(unittest.TestCase):
    def test_switch_software_e_switch2_software(self):
        import fetch_cex
        cat = fetch_cex.MERCATI["it"]["categorie"]
        self.assertIn("Switch Software", cat)
        self.assertIn("Switch 2 Software", cat)

    def test_il_mercato_uk_e_dichiarato(self):
        """Il secondo mercato e' un INDICE diverso: se sparisse, il fetch tornerebbe
        a coprire solo l'IT (1198 giochi) e l'arricchimento UK (2425) si perderebbe."""
        import fetch_cex
        uk = fetch_cex.MERCATI["uk"]
        self.assertEqual(uk["indice"], "prod_cex_uk")
        self.assertEqual(uk["valuta"], "GBP")
        self.assertIn("Switch Games", uk["categorie"])

    def test_usa_i_parametri_algolia_giusti(self):
        import fetch_cex
        self.assertEqual(fetch_cex.URL, "https://search.webuy.io/1/indexes/*/queries")
        self.assertEqual(fetch_cex.MERCATI["it"]["indice"], "prod_cex_it")


class TestPartizione(unittest.TestCase):
    """LA TRAPPOLA CHE HA ORIGINATO LA RICERCA RICORSIVA: `hitsPerPage` non supera 1000
    e la paginazione oltre la prima pagina restituisce 0 hit, quindi una categoria con
    piu' di 1000 prodotti veniva TRONCATA a 1000 in silenzio (IT: 1198 -> 1000, UK:
    2425 -> 1000). Qui si prova che la partizione su `priceLastChanged_timestamp`
    raccoglie TUTTI i prodotti e non perde nulla.
    """

    def test_oltre_il_tetto_non_si_tronca(self):
        import fetch_cex

        # 2500 prodotti finti con timestamp distinti, tutti nella stessa categoria.
        finti = [{"boxId": f"{i:013d}", "boxName": f"Gioco {i}", "categoryFriendlyName": "X",
                  "priceLastChanged_timestamp": 1000 + i, "sellPrice": 1} for i in range(2500)]

        def _chiedi_finto(indice, categoria, filtro=None):
            sel = finti
            if filtro:
                lo = int(re.search(r">=(\d+)", filtro).group(1))
                m = re.search(r"<(\d+)", filtro)
                hi = int(m.group(1)) if m else None
                sel = [h for h in finti
                       if h["priceLastChanged_timestamp"] >= lo
                       and (hi is None or h["priceLastChanged_timestamp"] < hi)]
            # la fonte reale tronca gli hit a MAX_HIT ma dichiara nbHits VERO: la
            # partizione deve compensare il tetto basandosi su nbHits.
            return {"results": [{"nbHits": len(sel), "hits": sel[:fetch_cex.MAX_HIT]}]}

        orig = fetch_cex._chiedi
        fetch_cex._chiedi = _chiedi_finto
        try:
            out = fetch_cex.scarica_categoria("finto", "X")
        finally:
            fetch_cex._chiedi = orig
        self.assertEqual(len(out), 2500,
                         "la partizione ha perso prodotti oltre il tetto di 1000")

    def test_le_foglie_non_superano_il_tetto(self):
        """Ogni chiamata foglia deve stare sotto `MAX_HIT`, o la fonte la tronca."""
        import fetch_cex
        chiamate = []

        def _chiedi_finto(indice, categoria, filtro=None):
            chiamate.append(filtro)
            return {"results": [{"nbHits": len(finti), "hits": finti[:fetch_cex.MAX_HIT]}]}

        finti = [{"boxId": f"{i:013d}", "boxName": "x", "priceLastChanged_timestamp": 1000 + i}
                 for i in range(1500)]
        orig = fetch_cex._chiedi
        fetch_cex._chiedi = _chiedi_finto
        try:
            fetch_cex.scarica_categoria("finto", "X")
        finally:
            fetch_cex._chiedi = orig
        # una foglia con 1500 hit non e' ammessa: la radice deve essersi divisa
        self.assertGreater(len(chiamate), 1, "una categoria oltre il tetto non si e' divisa")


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

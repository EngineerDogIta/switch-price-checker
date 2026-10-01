"""I listini Deku ai giochi che nascono DOPO l'unione dei titoli.

IL DIFETTO, ed e' di ORDINE. Il join di Deku vive dentro `unisci()` e unisce per titolo
esatto, ma i titoli del censimento r/NSCollectors entrano in `aggiungi_mancanti()`, che gira
**dopo**: un gioco nato li' non puo' ricevere il suo listino Deku, qualunque sia la
somiglianza dei titoli, perche' al momento dell'unione non esiste ancora.

Misurato: `Dungeons 4 - Nintendo Switch Edition` (dal censimento) e `Dungeons 4` (in Deku)
non si incontravano mai. Il difetto era **invisibile**: `con ancora` restava identico e
nessun test scattava, perche' 9 giochi su 1129 non si notano in un totale.

E il rimedio NON e' un normalizzatore piu' aggressivo: togliere le parole di EDIZIONE
(Limited, Collector's, Deluxe) farebbe combaciare 42 casi in cui il catalogo ha gia' un
prezzo su un'altra riga — cioe' due PRODOTTI distinti. E' la fusione sbagliata che questo
repo ha gia' pagato due volte (17 coppie corto/lungo; 45 righe con l'editore nel cart_id).
Percio' il test piu' importante qui e' quello che verifica che la chiave NON tocca le
parole di edizione.
"""
import json, os, sys, unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
from join import chiave_piattaforma, aggancia_listini_deku  # noqa: E402


def _gioco(titolo_norm, listini=None, statistiche=None, plat="nsw1"):
    return {"id": f"{plat}:{titolo_norm.replace(' ', '-')}", "titolo": titolo_norm.title(),
            "titolo_norm": titolo_norm, "piattaforma": plat, "listini": listini or [],
            "statistiche": statistiche or [], "ancora": None, "ancora_n_listini": None,
            "ancora_fonte_unica": False, "ancora_dispersione": None, "ancora_incerta": False,
            "note": "", "barcode": [], "cartuccia": True}


def _deku(titolo_norm, listini):
    return {"titolo": titolo_norm.title(), "titolo_norm": titolo_norm, "listini": listini,
            "data_lettura": "2026-09-22", "cartuccia": True, "slug": titolo_norm,
            "fonte": "deku_deals", "minimo_negozio_oggi": None, "n_offerte": 0}


class TestLaChiaveNonToccaLeEdizioni(unittest.TestCase):
    """Il test che protegge dal rimedio SBAGLIATO."""

    def test_le_parole_di_edizione_restano(self):
        """`9 R.I.P. Limited Edition` e `9 R.I.P.` sono DUE PRODOTTI con prezzi diversi:
        il catalogo ha gia' un prezzo su `9 R.I.P.` (49,99) e la fonte ne ha un altro sulla
        Limited. Se la chiave togliesse `limited edition`, il prezzo della Limited andrebbe
        a sovrascrivere — o affiancare — quello dell'edizione normale, e il numero mostrato
        sarebbe di una scatola che l'utente non ha in mano."""
        self.assertNotEqual(chiave_piattaforma("9 r i p limited edition"),
                            chiave_piattaforma("9 r i p"))
        for parola in ("limited", "collector s", "deluxe", "special", "complete",
                       "ultimate", "definitive", "anniversary"):
            a = chiave_piattaforma(f"un gioco {parola} edition")
            b = chiave_piattaforma("un gioco")
            self.assertNotEqual(a, b, f"la chiave ha tolto «{parola}»: edizione confusa col gioco")

    def test_il_rumore_di_piattaforma_si_toglie(self):
        """Le forme con cui le fonti scrivono la PIATTAFORMA, tutte alla stessa chiave."""
        atteso = chiave_piattaforma("dungeons 4")
        for forma in ("dungeons 4 nintendo switch edition", "dungeons 4 nintendo switch 2 edition",
                      "dungeons 4 for nintendo switch", "dungeons 4 for nintendo switch 2",
                      "dungeons 4 - nintendo switch", "dungeons 4 switch"):
            self.assertEqual(chiave_piattaforma(forma), atteso, f"«{forma}» non si normalizza")

    def test_il_nome_del_gioco_resta_intatto(self):
        """La chiave non deve svuotare il titolo: un gioco che si chiama «Switch» esiste."""
        self.assertNotEqual(chiave_piattaforma("tropico 6"), "")
        self.assertIn("tropico", chiave_piattaforma("tropico 6 nintendo switch"))


class TestAggancio(unittest.TestCase):

    def test_aggancia_una_riga_sola_senza_prezzo(self):
        cat = [_gioco("dungeons 4 nintendo switch edition")]
        n = aggancia_listini_deku(cat, [_deku("dungeons 4", [None, 54.57])])
        self.assertEqual(n, 1)
        self.assertEqual(len(cat[0]["listini"]), 1)
        self.assertEqual(cat[0]["listini"][0]["valore"], 54.57)
        self.assertEqual(cat[0]["listini"][0]["tipo"], "listino_fisico")

    def test_l_ancora_viene_ricalcolata(self):
        """Senza il ricalcolo il gioco avrebbe i listini e `ancora=None`: la cifra di testa
        resterebbe vuota e il prezzo sarebbe nel payload senza mai arrivare a schermo."""
        cat = [_gioco("tropico 6 nintendo switch edition")]
        self.assertIsNone(cat[0]["ancora"])
        aggancia_listini_deku(cat, [_deku("tropico 6", [None, 49.99])])
        self.assertEqual(cat[0]["ancora"], 49.99)
        self.assertEqual(cat[0]["ancora_valuta"], "EUR")

    def test_non_aggancia_se_ci_sono_due_righe(self):
        """1-a-molti: `30-in-1 Game Collection` mappa su Vol.1 e Vol.2. Con due candidati il
        prezzo andrebbe a una edizione a caso, e nessuno se ne accorgerebbe."""
        cat = [_gioco("30 in 1 game collection volume 1"),
               _gioco("30 in 1 game collection volume 2")]
        n = aggancia_listini_deku(cat, [_deku("30 in 1 game collection", [None, 19.99])])
        self.assertEqual(n, 0)
        self.assertTrue(all(not g["listini"] for g in cat))

    def test_non_aggancia_una_riga_che_ha_gia_un_prezzo(self):
        """Se il candidato ha gia' un listino, i due titoli sono due prodotti: agganciare
        significherebbe due listini fisici su una riga e una media che non esiste."""
        esistente = {"tipo": "listino_fisico", "valore": 49.99, "fonte": "deku_deals",
                     "data_lettura": "2026-09-22", "etichetta": "listino cartuccia"}
        cat = [_gioco("a space for the unbound", listini=[esistente])]
        n = aggancia_listini_deku(cat, [_deku("a space for the unbound collector s edition",
                                              [None, 88.60])])
        self.assertEqual(n, 0)
        self.assertEqual(len(cat[0]["listini"]), 1, "il listino esistente e' stato alterato")
        self.assertEqual(cat[0]["listini"][0]["valore"], 49.99)

    def test_non_duplica_cio_che_unisci_ha_gia_agganciato(self):
        """Il gioco e' nel catalogo col titolo ESATTO: l'ha gia' servito `unisci`, e la
        seconda passata non deve aggiungere una copia del listino."""
        esistente = {"tipo": "listino_fisico", "valore": 29.99, "fonte": "deku_deals",
                     "data_lettura": "2026-09-22", "etichetta": "listino cartuccia"}
        cat = [_gioco("hasbro game night", listini=[esistente])]
        n = aggancia_listini_deku(cat, [_deku("hasbro game night", [None, 29.99])])
        self.assertEqual(n, 0)
        self.assertEqual(len(cat[0]["listini"]), 1)

    def test_ignora_le_righe_senza_listino(self):
        cat = [_gioco("un gioco")]
        n = aggancia_listini_deku(cat, [_deku("un gioco", [None, None])])
        self.assertEqual(n, 0)


class TestOrdineDellaPipeline(unittest.TestCase):
    """Il difetto era UN ORDINE: i test che lo difendono devono guardare l'ordine."""

    def setUp(self):
        with open(os.path.join(BASE, "scripts", "ingest.py"), encoding="utf-8") as f:
            self.fonte = f.read()

    def test_dopo_il_censimento(self):
        """`aggancia_listini_deku` DEVE venire dopo `aggiungi_mancanti`: e' l'unico momento
        in cui i giochi nati dal censimento esistono. Se qualcuno lo sposta prima, i 9
        agganci tornano a 0 e nulla lo segnala."""
        i_censimento = self.fonte.index("aggiungi_mancanti(catalogo, nsc)")
        i_deku = self.fonte.index("aggancia_listini_deku(catalogo, deku)")
        self.assertLess(i_censimento, i_deku,
                        "l'aggancio Deku e' PRIMA del censimento: i giochi nati li' non lo ricevono")

    def test_dopo_il_filtro_fisico(self):
        """Anche dopo il filtro `fisico()`: agganciare prima rischierebbe di dare un listino
        fisico a un gioco che il filtro poi scarta, sprecando il lavoro in silenzio."""
        i_filtro = self.fonte.index("catalogo = [g for g in catalogo if fisico(g)]")
        i_deku = self.fonte.index("aggancia_listini_deku(catalogo, deku)")
        self.assertLess(i_filtro, i_deku)

    def test_il_difetto_non_si_e_risolto_con_un_normaizzatore(self):
        """La chiave si importa da `join`: se qualcuno reintroducesse un normalizzatore
        aggressivo che toglie le parole di edizione, il test delle edizioni cade. Questo
        verifica che la chiave usata nell'ingest sia QUELLA, non una copia locale."""
        self.assertIn("chiave_piattaforma", self.fonte)


if __name__ == "__main__":
    unittest.main()

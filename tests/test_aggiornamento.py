"""Il ciclo di aggiornamento di un prezzo: la proprieta' che mancava.

DIFETTO CHE QUESTI TEST PRESIDIANO (provato eseguendo, non dedotto): prima della migrazione
0002, modificare un prezzo in una fonte e rilanciare la pipeline NON lo sostituiva: lo
affiancava. `1-2-Switch` si ritrovava con 49,99 E 53,32, e la cifra di testa della app
diventava 51,66 EUR — la media dei due, un prezzo che non esiste in nessun listino.
Causa: la chiave era UNIQUE(gioco_uid,tipo,fonte,data_lettura,valore), con `valore` DENTRO,
quindi "stesso giorno, valore diverso" era una riga nuova per SQLite.
"""
import json, os, sqlite3, subprocess, sys, tempfile, unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
from importa import salva_osservazione  # noqa: E402


def db_nuovo_vuoto():
    """Un DB con lo schema completo, senza importare il catalogo."""
    p = tempfile.mktemp(suffix=".sqlite")
    c = sqlite3.connect(p)
    with open(os.path.join(BASE, "db", "schema.sql"), encoding="utf-8") as f:
        c.executescript(f.read())
    c.row_factory = sqlite3.Row
    c.execute("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,stato_identita,identita_chiave)"
              " VALUES('nsw1:X','nsw1','X','x','confermata','codice')")
    c.execute("INSERT INTO fonte(fonte_id,nome,tipo) VALUES('deku_deals','eShop Nintendo','listino')")
    return p, c


def upsert_osservazione(c, uid, tipo, valore, fonte, data, n=None):
    """La funzione VERA usata da scripts/importa.py: il test non ne tiene una copia.

    `INSERT OR IGNORE` NON puo' aggiornare: con la chiave vecchia scartava silenziosamente
    il valore nuovo se coincideva con una riga esistente, e ne creava una seconda se il
    valore differiva. `salva_osservazione` usa un UPSERT e sostituisce.
    """
    salva_osservazione(c, uid, tipo, valore, fonte, data, n)


class TestAggiornamentoPrezzo(unittest.TestCase):
    def setUp(self):
        self.path, self.c = db_nuovo_vuoto()

    def tearDown(self):
        self.c.close()
        os.remove(self.path)

    def _valori(self, tipo="usato_negozio"):
        return [dict(r) for r in self.c.execute(
            "SELECT valore,data_lettura FROM osservazione WHERE gioco_uid='nsw1:X' AND tipo=?", (tipo,))]

    def test_una_sola_riga_per_gioco_tipo_fonte(self):
        """La chiave nuova: una fonte ha UN solo prezzo corrente per tipo."""
        upsert_osservazione(self.c, "nsw1:X", "usato_negozio", 30.0, "deku_deals", "2026-09-30")
        upsert_osservazione(self.c, "nsw1:X", "usato_negozio", 28.0, "deku_deals", "2026-10-15")
        upsert_osservazione(self.c, "nsw1:X", "usato_negozio", 26.0, "deku_deals", "2026-11-01")
        righe = self._valori()
        self.assertEqual(len(righe), 1, f"il prezzo si sta affiancando, non sostituendo: {righe}")
        self.assertEqual(righe[0]["valore"], 26.0)
        self.assertEqual(righe[0]["data_lettura"], "2026-11-01")

    def test_il_valore_superato_va_nello_storico(self):
        """Sostituire non e' perdere: il vecchio valore si archivia, con la sua data."""
        upsert_osservazione(self.c, "nsw1:X", "usato_negozio", 30.0, "deku_deals", "2026-09-30")
        upsert_osservazione(self.c, "nsw1:X", "usato_negozio", 28.0, "deku_deals", "2026-10-15")
        st = [dict(r) for r in self.c.execute(
            "SELECT valore,data_lettura FROM osservazione_storico WHERE gioco_uid='nsw1:X'")]
        self.assertEqual(st, [{"valore": 30.0, "data_lettura": "2026-09-30"}])
        upsert_osservazione(self.c, "nsw1:X", "usato_negozio", 26.0, "deku_deals", "2026-11-01")
        st = sorted(dict(r)["valore"] for r in self.c.execute(
            "SELECT valore FROM osservazione_storico WHERE gioco_uid='nsw1:X'"))
        self.assertEqual(st, [28.0, 30.0], "lo storico deve contenere TUTTI i valori superati")

    def test_la_stessa_data_con_valore_diverso_e_un_aggiornamento(self):
        """Il caso che ha prodotto la cifra inventata: stesso giorno, valore diverso."""
        upsert_osservazione(self.c, "nsw1:X", "listino_fisico", 49.99, "deku_deals", "2026-09-22")
        upsert_osservazione(self.c, "nsw1:X", "listino_fisico", 53.32, "deku_deals", "2026-09-22")
        righe = self._valori("listino_fisico")
        self.assertEqual(len(righe), 1, "stesso giorno + valore diverso NON deve creare due righe")
        self.assertEqual(righe[0]["valore"], 53.32)

    def test_la_cifra_di_testa_non_diventa_una_media_di_due_prezzi(self):
        """La app usa media_listini_fisici: se ci sono due valori, la cifra e' inventata."""
        from prezzo import media_listini_fisici
        upsert_osservazione(self.c, "nsw1:X", "listino_fisico", 49.99, "deku_deals", "2026-09-22")
        upsert_osservazione(self.c, "nsw1:X", "listino_fisico", 53.32, "deku_deals", "2026-10-15")
        listini = [{"tipo": r["tipo"], "valore": r["valore"]}
                   for r in self.c.execute("SELECT tipo,valore FROM osservazione WHERE gioco_uid='nsw1:X'")]
        m = media_listini_fisici(listini)
        self.assertEqual(m["ancora"], 53.32, "la cifra deve essere il prezzo NUOVO, non la media col vecchio")
        self.assertEqual(m["n"], 1)

    def test_non_si_archivia_un_valore_uguale_al_corrente(self):
        """Il CHECK chiude lo storico: ci entra solo cio' che e' stato davvero superato."""
        upsert_osservazione(self.c, "nsw1:X", "usato_negozio", 30.0, "deku_deals", "2026-09-30")
        with self.assertRaises(sqlite3.IntegrityError):
            self.c.execute("INSERT INTO osservazione_storico(gioco_uid,tipo,valore,fonte,data_lettura)"
                           " VALUES('nsw1:X','usato_negozio',30.0,'deku_deals','2026-09-30')")

    def test_fonti_diverse_restano_righe_diverse(self):
        """Il prezzo di CeX e quello di un'altra fonte non si sovrascrivono a vicenda."""
        upsert_osservazione(self.c, "nsw1:X", "usato_negozio", 30.0, "deku_deals", "2026-09-30")
        self.c.execute("INSERT INTO fonte(fonte_id,nome,tipo) VALUES('cex_it','CeX Italia','statistica')")
        upsert_osservazione(self.c, "nsw1:X", "usato_negozio", 22.0, "cex_it", "2026-09-30")
        righe = self._valori()
        self.assertEqual(len(righe), 2, "due fonti diverse devono restare due righe")
        self.assertEqual({r["valore"] for r in righe}, {30.0, 22.0})

    def test_il_valore_nullo_non_sovrascrive_un_prezzo_valido(self):
        """Una fonte che risponde senza prezzo non deve cancellare l'ultimo prezzo noto."""
        upsert_osservazione(self.c, "nsw1:X", "usato_negozio", 30.0, "deku_deals", "2026-09-30")
        upsert_osservazione(self.c, "nsw1:X", "usato_negozio", None, "deku_deals", "2026-10-15")
        righe = self._valori()
        self.assertEqual(len(righe), 1)
        self.assertEqual(righe[0]["valore"], 30.0,
                         "un aggiornamento nullo non deve cancellare il prezzo valido")


if __name__ == "__main__":
    unittest.main()

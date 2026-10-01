import glob, os, re, sqlite3, subprocess, sys, tempfile, unittest
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMA = os.path.join(BASE, "db", "schema.sql")

# Il numero di versione NON si scrive a mano qui: si deriva dalle migrazioni reali.
# Con un numero fisso, aggiungere la 0002 ha fatto fallire 3 test che non avevano
# nulla di sbagliato — il test controllava la cosa sbagliata (una costante invece
# dell'allineamento fra schema, migrazioni e DB).
MIGRAZIONI = sorted(glob.glob(os.path.join(BASE, "db", "migrazioni", "[0-9][0-9][0-9][0-9]_*.sql")))
VERSIONE_ATTESA = len(MIGRAZIONI)


def tabelle_attese():
    """I nomi delle tabelle dichiarate in db/schema.sql: l'attesa viene dal file, non da un elenco."""
    with open(SCHEMA, encoding="utf-8") as f:
        return set(re.findall(r"CREATE\s+TABLE\s+(\w+)", f.read(), re.IGNORECASE))


def nuovo_db():
    p = tempfile.mktemp(suffix=".sqlite")
    c = sqlite3.connect(p)
    with open(SCHEMA, encoding="utf-8") as f:
        c.executescript(f.read())
    return c

class TestSchema(unittest.TestCase):
    def test_user_version_allineata_alle_migrazioni(self):
        """schema.sql e' lo stato risultante della catena: la sua user_version deve
        coincidere col numero di migrazioni applicate, o un DB nuovo e un DB migrato
        divergono senza che nulla lo segnali."""
        v = nuovo_db().execute("PRAGMA user_version").fetchone()[0]
        self.assertEqual(v, VERSIONE_ATTESA,
                         f"schema.sql dichiara user_version={v} ma le migrazioni sono {VERSIONE_ATTESA}")

    def test_cart_id_rifiuta_un_nome_di_editore(self):
        c = nuovo_db()
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,stato_identita,cart_id)"
                      " VALUES('nsw1:x','nsw1','X','x','provvisoria','Silver Lining Interactive')")

    def test_codice_nintendo_puo_ripetersi_sulla_stessa_piattaforma(self):
        """Il codice identifica il gioco, non l'uscita: 3 uscite di Human: Fall Flat lo condividono."""
        c = nuovo_db()
        ins = ("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,stato_identita,identita_chiave,"
               "codice_nintendo) VALUES(?,?,?,?,?,?,?)")
        c.execute(ins, ("nsw1:AFJWA", "nsw1", "Human: Fall Flat", "human fall flat",
                        "confermata", "codice", "AFJWA"))
        c.execute(ins, ("nsw1:AFJWA:2020-10-02", "nsw1", "Human: Fall Flat Anniversary Edition",
                        "human fall flat anniversary edition", "confermata", "codice+data", "AFJWA"))
        n = c.execute("SELECT count(*) FROM gioco WHERE codice_nintendo='AFJWA'").fetchone()[0]
        self.assertEqual(n, 2)

    def test_identita_chiave_fuori_enum_rifiutata(self):
        c = nuovo_db()
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,stato_identita,identita_chiave)"
                      " VALUES('nsw1:x','nsw1','X','x','confermata','magia')")

    def test_tipo_osservazione_fuori_enum_rifiutato(self):
        c = nuovo_db()
        c.execute("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,stato_identita,identita_chiave)"
                  " VALUES('nsw1:a','nsw1','A','a','confermata','provvisoria')")
        c.execute("INSERT INTO fonte(fonte_id,nome,tipo) VALUES('x','X','listino')")
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("INSERT INTO osservazione(gioco_uid,tipo,fonte) VALUES('nsw1:a','prezzo_magico','x')")

    def test_data_in_formato_libero_rifiutata(self):
        c = nuovo_db()
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,stato_identita,data_uscita)"
                      " VALUES('nsw1:a','nsw1','A','a','confermata','22/03/2025')")

    def test_unicita_osservazione(self):
        c = nuovo_db()
        c.execute("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,stato_identita,identita_chiave)"
                  " VALUES('nsw1:a','nsw1','A','a','confermata','provvisoria')")
        c.execute("INSERT INTO fonte(fonte_id,nome,tipo) VALUES('x','X','listino')")
        ins = "INSERT INTO osservazione(gioco_uid,tipo,valore,fonte,data_lettura) VALUES('nsw1:a','listino_fisico',9.9,'x','2026-09-22')"
        c.execute(ins)
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute(ins)


class TestRunner(unittest.TestCase):
    """Task 1.4: `db.py init` e' idempotente — la baseline non si riapplica e
    user_version resta 1. Non basta guardare l'uscita: il test verifica che il DB
    non venga ricreato e che le tabelle siano ancora le 9 della baseline."""

    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".sqlite")
        os.close(fd)
        os.remove(self.db)

    def tearDown(self):
        for coda in ("", "-wal", "-shm"):
            try:
                os.remove(self.db + coda)
            except FileNotFoundError:
                pass

    def init(self):
        r = subprocess.run([sys.executable, os.path.join(BASE, "scripts", "db.py"),
                            "init", "--db", self.db],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, msg=f"init exit={r.returncode}\n{r.stdout}\n{r.stderr}")
        return r

    def test_init_da_zero_crea_lo_schema(self):
        r = self.init()
        self.assertIn("applicata 0001_baseline.sql", r.stdout)
        c = sqlite3.connect(self.db)
        self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], VERSIONE_ATTESA)
        presenti = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        mancanti = tabelle_attese() - presenti
        self.assertEqual(mancanti, set(),
                         f"schema.sql dichiara tabelle che il DB non ha dopo init: {mancanti}")

    def test_init_e_idempotente(self):
        self.init()
        r = self.init()
        self.assertNotIn("applicata", r.stdout)
        self.assertIn(f"DB gia' presente, user_version={VERSIONE_ATTESA}", r.stdout)
        self.assertIn(f"migrazioni da {VERSIONE_ATTESA + 1} a {VERSIONE_ATTESA}", r.stdout)


if __name__ == "__main__":
    unittest.main()

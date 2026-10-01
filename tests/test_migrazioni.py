"""Task 3.3 — il ciclo di revisione dello schema. Non riscrive mai `schema.sql`: ogni
modifica e' una NUOVA `db/migrazioni/000N_<nome>.sql` che `db.py init` applica una volta
sola. Qui si prova (a) che le migrazioni rispettano la convenzione della procedura e
(b) il CASO NEGATIVO del piano: un secondo `init` non riapplica nulla, non tocca
`user_version` e non ri-esegue una migrazione che riscrive dati.

Il test e' isolato: costruisce la catena in una cartella temporanea e punta `db.MIGRAZIONI`
li', quindi non tocca `db/migrazioni/` ne' il DB del progetto.
"""
import contextlib, glob, io, os, re, shutil, sqlite3, sys, tempfile, unittest, warnings

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
import db as dbmod

MIGRAZIONI_REALI = os.path.join(BASE, "db", "migrazioni")
BASELINE = os.path.join(MIGRAZIONI_REALI, "0001_baseline.sql")

# Una 0002 finta ma conforme alla procedura: dichiara RISCRIVE-DATI e chiude col PRAGMA.
# Se `init` la riapplicasse, l'editore diventerebbe 'X!!' invece di restare 'X!'.
MIG_0002 = """-- 0002_prova.sql (sintetica, solo per il test del ciclo)
-- RISCRIVE-DATI: gioco.editore
UPDATE gioco SET editore = editore || '!' WHERE editore IS NOT NULL;
PRAGMA user_version = 2;
"""


def _scrivi_chain(dest):
    """Copia la baseline reale in `dest` e la numera 0001, come farebbe la procedura."""
    os.makedirs(dest, exist_ok=True)
    shutil.copyfile(BASELINE, os.path.join(dest, "0001_baseline.sql"))


def _leggi(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def _sql_senza_commenti(sql):
    """Rimuove i commenti `-- ...` riga per riga: «ON DELETE CASCADE» o un DELETE citato
    in un commento non devono contare come riscrittura di dati.

    Si chiama `_sql_senza_commenti` e NON `_senza_commenti` di proposito: in `tests/comuni.py`
    esiste un `senza_commenti` per il JAVASCRIPT (`//` e `/* */`). Due funzioni con lo stesso
    nome e semantica diversa — un commento SQL e un commento JS non si tolgono allo stesso
    modo — sono la trappola piu' facile da scambiare per un duplicato da fondere.
    """
    return "\n".join(re.sub(r"--.*$", "", riga) for riga in sql.splitlines())


class TestConvenzioneMigrazioni(unittest.TestCase):
    """Le regole della procedura, verificate sui file veri: senza queste, una migrazione
    scritta male entra nel repo e rompe il ciclo al primo `init`."""

    def test_nome_e_versione_dichiarata_coincidono(self):
        for p in sorted(glob.glob(os.path.join(MIGRAZIONI_REALI, "[0-9][0-9][0-9][0-9]_*.sql"))):
            nome = os.path.basename(p)
            n_file = int(nome[:4])
            m = re.search(r"PRAGMA\s+user_version\s*=\s*(\d+)\s*;", _leggi(p))
            self.assertIsNotNone(m, f"{nome}: manca 'PRAGMA user_version = N;' in coda")
            self.assertEqual(int(m.group(1)), n_file,
                             f"{nome}: dichiara user_version={m.group(1)} ma il nome e' {n_file}")

    def test_ogni_migrazione_numerata_una_sola_volta(self):
        nums = [os.path.basename(p)[:4] for p in
                glob.glob(os.path.join(MIGRAZIONI_REALI, "[0-9][0-9][0-9][0-9]_*.sql"))]
        self.assertEqual(len(nums), len(set(nums)), f"numeri duplicati: {nums}")
        attesi = [f"{i:04d}" for i in range(1, len(nums) + 1)]
        self.assertEqual(sorted(nums), attesi, "la catena deve essere 0001..000N senza buchi")

    def test_chi_riscrive_dati_lo_dichiara(self):
        """UPDATE ... SET / DELETE FROM / INSERT ... ON CONFLICT DO UPDATE toccano righe
        esistenti: vanno dichiarati con `-- RISCRIVE-DATI:`. Un INSERT additivo no."""
        forma = re.compile(r"\b(UPDATE\s+\w+\s+SET|DELETE\s+FROM|ON\s+CONFLICT\s+DO\s+UPDATE)\b",
                           re.IGNORECASE)
        for p in sorted(glob.glob(os.path.join(MIGRAZIONI_REALI, "*.sql"))):
            sql = _leggi(p)
            riscrive = forma.search(_sql_senza_commenti(sql))
            if riscrive:
                self.assertIn("RISCRIVE-DATI:", sql,
                              f"{os.path.basename(p)} usa {riscrive.group(1)} ma non dichiara RISCRIVE-DATI")


class TestCicloDiRevisione(unittest.TestCase):
    """Il ciclo vero: applica solo le nuove, e un doppio init e' un no-op."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(suffix="-migrazioni")
        _scrivi_chain(self.dir)
        self.db = tempfile.mktemp(suffix=".sqlite")
        self._orig = dbmod.MIGRAZIONI
        dbmod.MIGRAZIONI = self.dir

    def tearDown(self):
        dbmod.MIGRAZIONI = self._orig
        shutil.rmtree(self.dir, ignore_errors=True)
        for coda in ("", "-wal", "-shm"):
            try:
                os.remove(self.db + coda)
            except FileNotFoundError:
                pass

    def init(self):
        # db.py apre i file di migrazione senza chiuderli (riga ~37): e' codice pre-esistente
        # che questo test non puo' toccare. Si silenzia il ResourceWarning per non sporcare
        # l'output della suite, senza mascherare nessun esito (non e' un controllo di correttezza).
        buf = io.StringIO()
        with warnings.catch_warnings(), contextlib.redirect_stdout(buf):
            warnings.simplefilter("ignore", ResourceWarning)
            rc = dbmod.init(self.db)
        self.assertEqual(rc, 0)
        return buf.getvalue()

    def versione(self):
        c = sqlite3.connect(self.db)
        v = c.execute("PRAGMA user_version").fetchone()[0]
        c.close()
        return v

    def semina_una_riga(self):
        c = sqlite3.connect(self.db)
        c.execute("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,editore,"
                  "stato_identita,identita_chiave) VALUES"
                  "('nsw1:AABQA','nsw1','ARMS','arms','X','confermata','codice')")
        c.commit(); c.close()

    def editore(self):
        c = sqlite3.connect(self.db)
        v = c.execute("SELECT editore FROM gioco WHERE uid='nsw1:AABQA'").fetchone()[0]
        c.close()
        return v

    def test_applica_solo_le_nuove_e_il_doppio_init_non_riapplica(self):
        # 1) catena con la sola baseline
        out1 = self.init()
        self.assertIn("applicata 0001_baseline.sql", out1)
        self.assertEqual(self.versione(), 1)
        self.semina_una_riga()

        # 2) arriva una migrazione NUOVA (convenzione della procedura)
        with open(os.path.join(self.dir, "0002_prova.sql"), "w", encoding="utf-8") as f:
            f.write(MIG_0002)
        out2 = self.init()
        self.assertIn("applicata 0002_prova.sql", out2)
        self.assertNotIn("applicata 0001_baseline.sql", out2, "la baseline non si riapplica")
        self.assertEqual(self.versione(), 2)
        self.assertEqual(self.editore(), "X!", "la migrazione deve riscrivere i dati una volta")

        # 3) CASO NEGATIVO del piano: doppio init -> nessuna riapplicazione, versione ferma,
        #    e la migrazione che riscrive dati NON deve raddoppiare la scrittura.
        out3 = self.init()
        self.assertNotIn("applicata", out3, f"un secondo init ha riapplicato qualcosa:\n{out3}")
        self.assertEqual(self.versione(), 2)
        self.assertEqual(self.editore(), "X!", "la 0002 e' stata riapplicata: editore raddoppiato")

    def test_health_esce_zero_dopo_la_catena(self):
        self.init()
        with open(os.path.join(self.dir, "0002_prova.sql"), "w", encoding="utf-8") as f:
            f.write(MIG_0002)
        self.init()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = dbmod.health(self.db)
        self.assertEqual(rc, 0, buf.getvalue())
        self.assertIn("user_version: 2", buf.getvalue())


if __name__ == "__main__":
    unittest.main()

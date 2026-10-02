"""Prova che il DB contiene tutto cio' che il catalogo di oggi usava. E' il test che
autorizza a cancellare i JSON nella Fase 5.

Le due attese del piano che NON tornavano sui dati reali sono state corrette QUI e
documentate nel docstring di ciascun test (vedi il report della Fase 3):
  - `test_ogni_statistica_e_nel_db`: il piano filtrava `if not s.get("titolo_norm")`,
    ma `importa.py` NON scarta quelle 15 statistiche: il DB ne ha 3173, non 3158.
    Il filtro rendeva il test rosso su dati corretti.
  - `test_ogni_barcode_valido_e_nel_db`: il piano leggeva `x.get("barcode")` dentro
    `barcode.json`, che invece usa la chiave `ean`: l'unione usciva 959, non 982.
    L'attesa corretta sono le 982 occorrenze EAN valide di `catalogo-grezzo.json` (l'unica
    fonte barcode che `importa.py` legge; `barcode.json` e' gia' fuso dentro di essa
    da `ingest.py` e non e' importato affatto).

ATTENZIONE — la sorgente del test e' `data/catalogo-grezzo.json`, NON `data/catalogo.json`.
Quest'ultimo e' l'USCITA della pipeline (lo scrive `scripts/esporta.py`): confrontare l'import
con l'export verificherebbe la cosa sbagliata e il test passerebbe per finta.
"""
import atexit, json, os, sqlite3, subprocess, sys, tempfile, unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))


def _ean_valido(e):
    """I 13 caratteri numerici non-ISBN (978*) sono gli EAN che l'import accetta."""
    return bool(e) and len(e) == 13 and e.isdigit() and not e.startswith("978")


# --- guardia di riproducibilita' -----------------------------------------------------------
# I test che seguono richiedono i DATI DI LAVORO (data/*.json, gitignorati per progetto perche'
# contengono listini raccolti localmente). Su un clone appena fatto non ci sono, e senza questa
# guardia la suite usciva con 10 rossi che sembrano un guasto invece di un prerequisito mancante.
# Si SALTA con un messaggio che dice cosa eseguire: un test che pretende lo stato di lavoro
# locale non deve travestirsi da test rosso.
def richiedi_dati(*nomi):
    """SkipTest se uno dei file di lavoro non c'e', con l'istruzione per produrlo."""
    import unittest as _u
    mancanti = [n for n in nomi
                if not os.path.exists(os.path.join(BASE, "data", n))
                and not os.path.exists(os.path.join(BASE, "data", "fonti", n))]
    if mancanti:
        raise _u.SkipTest(
            f"dati di lavoro assenti ({', '.join(mancanti)}): esegui prima la pipeline "
            f"(scripts/fetch_*.py -> scripts/ingest.py)")


class TestNonPerdita(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        richiedi_dati("catalogo-grezzo.json")
        cls.db = tempfile.mktemp(suffix=".sqlite")
        atexit.register(cls._pulisci)
        env = dict(os.environ, SWITCH_DB=cls.db)
        for cmd in (["python3", "scripts/db.py", "init"], ["python3", "scripts/importa.py"]):
            r = subprocess.run(cmd, cwd=BASE, env=env, capture_output=True, text=True)
            assert r.returncode == 0, r.stdout + r.stderr
        cls.c = sqlite3.connect(cls.db)
        cls.c.row_factory = sqlite3.Row
        with open(os.path.join(BASE, "data", "catalogo-grezzo.json"), encoding="utf-8") as f:
            cls.cat = json.load(f)["righe"]

    @classmethod
    def _pulisci(cls):
        for coda in ("", "-wal", "-shm"):
            try:
                os.remove(cls.db + coda)
            except FileNotFoundError:
                pass

    def test_conteggio_giochi(self):
        """Le righe di catalogo-grezzo.json sono TUTTE nel DB, piu' quelle create dagli overlay
        di `data/modifiche/` (`"nuovo": true`), che non passano da ingest.py."""
        n = self.c.execute("SELECT count(*) FROM gioco").fetchone()[0]
        self.assertGreaterEqual(n, len(self.cat), "una riga del catalogo e' stata PERSA")
        self.assertLessEqual(n - len(self.cat), 400, "troppi giochi in piu' del catalogo")

    def test_ogni_listino_e_nel_db(self):
        atteso = sum(len(g.get("listini") or []) for g in self.cat)
        n = self.c.execute(
            "SELECT count(*) FROM osservazione WHERE tipo LIKE 'listino_%'").fetchone()[0]
        self.assertGreaterEqual(n, atteso, "un listino del catalogo e' stato PERSO")
        self.assertLessEqual(n - atteso, 600, "troppi listini in piu': sono quelli degli overlay")

    def test_ogni_statistica_e_nel_db(self):
        """Tutte le statistiche di ogni gioco sono in `osservazione`.

        Il piano filtrava le righe con `titolo_norm` (le `usato_mediano`), credendo che
        l'import le scartasse come "chiave di join estranea". `importa.py` invece le
        importa: il filtro avrebbe fatto fallire il test su un DB giusto. Qui si pretende
        che siano TUTTE presenti — attesa piu' stretta, e coerente con
        `tests/test_importa.py::test_conteggio_osservazioni`.

        Il pavimento e' 3173 (valore storico): cresce quando i titoli del censimento
        ricevono i prezzi CeX che prima non li raggiungevano (misurato: 3173 -> 3422).
        """
        atteso = sum(len(g.get("statistiche") or []) for g in self.cat)
        self.assertGreaterEqual(atteso, 3173)
        n = self.c.execute(
            "SELECT count(*) FROM osservazione WHERE tipo NOT LIKE 'listino_%'").fetchone()[0]
        self.assertGreaterEqual(n, atteso, "una statistica del catalogo e' stata PERSA")
        self.assertLessEqual(n - atteso, 600, "troppe statistiche in piu': sono quelle degli overlay")

    def test_ogni_barcode_valido_e_nel_db(self):
        """Una riga EAN per OCCORRENZA valida in `catalogo-grezzo.json`.

        Il piano voleva l'unione di `catalogo.json` e `barcode.json`, ma `importa.py` non
        legge `barcode.json`: il merge avviene a monte in `ingest.py` (che lo passa a
        `unisci()`), e lo fa per un SOLO EAN per titolo — da qui il difetto storico dei
        giochi senza barcode. Contare anche `barcode.json` qui darebbe zero corrispondenze,
        perche' li' la chiave e' `ean` e non `barcode`.

        Il pavimento e' 982: cresce con l'ordine corretto del censimento (misurato: 982 -> 1116).
        """
        atteso = sum(1 for g in self.cat for e in (g.get("barcode") or []) if _ean_valido(e))
        n = self.c.execute("SELECT count(*) FROM codice_a_barre").fetchone()[0]
        self.assertEqual(n, atteso, f"DB={n} occorrenze-valide-in-catalogo={atteso}")
        self.assertGreaterEqual(n, 982)          # mai meno di quanto misurato

    def test_nessuna_etichetta_nel_db(self):
        cols = [r[1] for r in self.c.execute("PRAGMA table_info(osservazione)")]
        self.assertNotIn("etichetta", cols)
        testo = self.c.execute("SELECT count(*) FROM osservazione WHERE typeof(valore)='text'").fetchone()[0]
        self.assertEqual(testo, 0, "un valore non numerico e' un'etichetta entrata nel dato")

    def test_nessun_id_derivato_dal_titolo(self):
        """L'uid usa codice (e data), ean, o — ultima spiaggia — tmp:<titolo_norm>.
        Il titolo e' ammesso SOLO nel ripiego tmp:, dove non esiste identificatore esterno."""
        for r in self.c.execute("SELECT uid FROM gioco"):
            coda = r["uid"].split(":", 1)[1]
            if coda.startswith("tmp:") or coda.startswith("ean:"):
                continue
            testa = coda.split(":")[0]
            self.assertRegex(testa, r"^[A-Z0-9]{4,6}$", r["uid"])

    def test_health_cli_esce_zero(self):
        """`scripts/db.py health` deve uscire 0 sul DB appena importato.

        Test aggiunto (non previsto dal piano): in passato una query di health era rotta
        e NESSUN test la eseguiva, quindi il guasto usciva solo a mano. health() esegue i
        controlli come script non protetti da try/except: una query che cita una colonna
        inesistente solleva OperationalError -> traceback -> exit != 0, e questo test rosseggia.
        Si invoca via subprocess (non importando `db`) per provare l'entry point reale.
        """
        r = subprocess.run([sys.executable, os.path.join(BASE, "scripts", "db.py"),
                            "health", "--db", self.db],
                           cwd=BASE, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0,
                         msg=f"health exit={r.returncode}\n{r.stdout}\n{r.stderr}")
        self.assertIn("user_version", r.stdout)


if __name__ == "__main__":
    unittest.main()

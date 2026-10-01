"""Il DB tracciato deve contenere i dati che la pipeline ha scritto.

IL DIFETTO, misurato. `db/catalogo.sqlite` e' tracciato da git ed e' la fonte di verita'.
Ma SQLite gira in modalita' **WAL**: i dati scritti vivono nel file `-wal` finche' non
avviene un checkpoint, e `-wal`/`-shm` sono in `.gitignore` (giustamente, sono file di
lavoro). Quindi:

    DB su disco : 5633 osservazioni (il WAL le teneva)
    DB committato: 5609 osservazioni
    `git status` : "nessuna modifica"

Il commit non lo segnalava, e chi clona il repository riceve un catalogo piu' vecchio di
quello su cui i test sono passati. Ogni verifica fatta sul DB su disco conferma il lavoro,
perche' e' proprio il file sbagliato.

Il test qui sotto confronta il DB su disco con la versione **committata in HEAD** — e'
l'unico confronto che rivela la divergenza, perche' `git status` guarda solo il `.sqlite`.
"""
import os, shutil, sqlite3, subprocess, sys, tempfile, unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "db", "catalogo.sqlite")


def _conta(percorso):
    """Conta le righe leggendo una COPIA del file.

    Non si apre in `mode=ro` il file vivo: su un database in modalita' WAL l'apertura in
    sola lettura fallisce quando il file `-shm` non c'e' (SQLite deve poterlo creare), e il
    test fallirebbe con `unable to open database file` invece di misurare cio' che deve.
    La copia e' anche cio' che si vuole misurare: il CONTENUTO del `.sqlite`, senza WAL.
    """
    tmp = tempfile.mkdtemp()
    try:
        copia = os.path.join(tmp, "copia.sqlite")
        shutil.copyfile(percorso, copia)
        c = sqlite3.connect(copia)
        try:
            return {t: c.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
                    for t in ("gioco", "osservazione", "codice_a_barre")}
        finally:
            c.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


class TestIlDBTracciatoContieneIDati(unittest.TestCase):

    def test_nessun_wal_pendente_sul_db_tracciato(self):
        """Se esiste un `-wal` non vuoto accanto al DB, il file `.sqlite` NON contiene
        tutto: i dati stanno in un file che git non versiona. Il test guarda la dimensione
        del WAL, non solo la sua presenza (un WAL da 0 byte e' un residuo innocuo)."""
        wal = DB + "-wal"
        if os.path.exists(wal):
            self.assertEqual(os.path.getsize(wal), 0,
                             f"il WAL ha {os.path.getsize(wal)} byte non consolidati: il DB "
                             f"tracciato e' indietro. Esegui un checkpoint (db.chiudi()).")

    def test_il_db_su_disco_coincide_con_quello_committato(self):
        """Il confronto che `git status` non fa: la versione in HEAD contro quella viva."""
        if not os.path.exists(os.path.join(BASE, ".git")):
            self.skipTest("non e' un repository git")
        tmp = tempfile.mkdtemp()
        try:
            head = os.path.join(tmp, "head.sqlite")
            r = subprocess.run(["git", "show", "HEAD:db/catalogo.sqlite"],
                               cwd=BASE, capture_output=True)
            if r.returncode != 0 or not r.stdout:
                self.skipTest("db/catalogo.sqlite non e' in HEAD")
            with open(head, "wb") as f:
                f.write(r.stdout)
            vivo, committato = _conta(DB), _conta(head)
            # Le osservazioni sono il numero che dice se la pipeline ha scritto e il commit
            # no: e' il caso realmente accaduto (+24 osservazioni perse nel commit).
            self.assertEqual(
                vivo["osservazione"], committato["osservazione"],
                f"il DB committato ha {committato['osservazione']} osservazioni e quello su "
                f"disco {vivo['osservazione']}: il commit non include le ultime scritture")
            self.assertEqual(vivo["gioco"], committato["gioco"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TestLaChiusuraConsolidaIlWAL(unittest.TestCase):
    """La difesa a monte: chi scrive il DB deve usare `chiudi()`, non `close()`."""

    def test_gli_scrittori_usano_chiudi(self):
        """`importa.py` scrive e `esporta.py` riscrive: senza il checkpoint il WAL resta
        pieno e il commit perde le scritture. Il test guarda il SORGENTE, perche' il
        difetto si vede solo dopo un commit."""
        for nome in ("importa.py", "esporta.py"):
            with open(os.path.join(BASE, "scripts", nome), encoding="utf-8") as f:
                src = f.read()
            self.assertIn("chiudi(c)", src,
                          f"{nome} non chiama chiudi(): il WAL non viene consolidato e il DB "
                          f"committato resta indietro in silenzio")

    def test_chiudi_esiste_e_consolida(self):
        """La funzione deve fare un checkpoint VERO: verificato su un DB temporaneo, non
        leggendo il sorgente (una funzione che dice di consolidare e non lo fa e' peggio
        dell'assenza della funzione)."""
        sys.path.insert(0, os.path.join(BASE, "scripts"))
        from db import apri, chiudi
        tmp = tempfile.mkdtemp()
        try:
            p = os.path.join(tmp, "t.sqlite")
            c = apri(p)
            c.execute("CREATE TABLE x(v INTEGER)")
            c.execute("INSERT INTO x VALUES (1)")
            c.commit()
            self.assertTrue(os.path.exists(p + "-wal"), "il WAL non si e' creato: test non valido")
            chiudi(c)
            self.assertFalse(os.path.exists(p + "-wal") and os.path.getsize(p + "-wal") > 0,
                             "chiudi() non ha consolidato il WAL")
            # il dato deve essere leggibile dal solo file principale
            c2 = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
            self.assertEqual(c2.execute("SELECT count(*) FROM x").fetchone()[0], 1)
            c2.close()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()

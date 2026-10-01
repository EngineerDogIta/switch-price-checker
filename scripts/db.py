"""init | health | query  — il DB e' la fonte; ogni comando stampa su quale file lavora."""
import argparse, os, sqlite3, sys, glob
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.environ.get("SWITCH_DB", os.path.join(BASE, "db", "catalogo.sqlite"))
MIGRAZIONI = os.path.join(BASE, "db", "migrazioni")

def apri(path=DB):
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    c.execute("PRAGMA journal_mode = WAL")
    c.execute("PRAGMA busy_timeout = 5000")
    return c

def chiudi(c):
    """Chiude la connessione CONSOLIDANDO il WAL nel file principale.

    PERCHE' NON BASTA `c.close()`: in modalita' WAL i dati scritti vivono nel file
    `-wal` finche' non avviene un checkpoint, e `-wal`/`-shm` sono in `.gitignore`
    (giustamente: sono file di lavoro). Quindi il DB TRACCIATO puo' restare indietro
    rispetto a quello su disco **senza che `git status` lo segnali** — misurato: il
    .sqlite committato aveva 5609 osservazioni e la pipeline ne aveva scritte 5633,
    ma git vedeva il file come non modificato.

    La conseguenza e' grave proprio perche' e' silenziosa: chi clona il repository
    riceve un catalogo piu' vecchio di quello su cui i test sono passati, e qualunque
    verifica fatta sul DB su disco conferma il lavoro.

    `wal_checkpoint(TRUNCATE)` scrive il WAL nel DB e lo azzera. Se un'altra
    connessione lo tiene occupato il checkpoint non avviene (la tupla torna
    (1, ...)): in quel caso i dati sono al sicuro nel WAL, ma il file tracciato NON
    e' aggiornato, e va ripetuto a connessioni chiuse.
    """
    try:
        c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        c.close()


def migrazioni_disponibili():
    return sorted(glob.glob(os.path.join(MIGRAZIONI, "[0-9][0-9][0-9][0-9]_*.sql")))

def versione_attesa():
    return len(migrazioni_disponibili())

def init(path=DB):
    print(f"DB: {path}")
    if os.path.exists(path) and os.path.getsize(path) > 0:
        c = apri(path)
        v = c.execute("PRAGMA user_version").fetchone()[0]
        tab = c.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
        if v == 0 and tab > 0:
            c.execute("PRAGMA user_version = 1"); c.commit()
            print(f"adozione: DB esistente con {tab} tabelle -> user_version 1")
            v = 1
        print(f"DB gia' presente, user_version={v}; migrazioni da {v+1} a {versione_attesa()}")
        da = [p for p in migrazioni_disponibili()[v:]]
    else:
        da = migrazioni_disponibili()
    c = apri(path)
    for p in da:
        sql = open(p, encoding="utf-8").read()
        try:
            c.executescript("BEGIN;\n" + sql + "\nCOMMIT;")
        except Exception as e:
            c.rollback()
            print(f"MIGRAZIONE FALLITA {os.path.basename(p)}: {e}")
            return 1
        print(f"  applicata {os.path.basename(p)}")
    print(f"user_version = {c.execute('PRAGMA user_version').fetchone()[0]}")
    return 0

def health(path=DB):
    print(f"DB: {path}")
    if not os.path.exists(path):
        print("DB ASSENTE: esegui db.py init"); return 1
    c = apri(path)
    v = c.execute("PRAGMA user_version").fetchone()[0]
    print(f"  user_version: {v} (attesa {versione_attesa()})")
    rossi = 0
    # Obbligatorie: senza queste il DB non e' utilizzabile.
    for t in ("gioco", "osservazione", "codice_a_barre", "fonte", "costante"):
        try:
            n = c.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            print(f"  {t:20} {n:6} righe")
        except sqlite3.OperationalError as e:
            print(f"  {t:20} MANCANTE ({e})"); rossi += 1
    # Arrivate con una migrazione: assenti su un DB piu' vecchio sono legittime, ma
    # vanno mostrate — e' l'indicatore che dice se lo storico sta lavorando.
    for t in ("osservazione_storico",):
        try:
            n = c.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            print(f"  {t:20} {n:6} righe")
        except sqlite3.OperationalError:
            print(f"  {t:20} assente (arriva con la migrazione 0002)")
    controlli = [
        ("cart_id fuori dominio",
         "SELECT count(*) FROM gioco WHERE cart_id IS NOT NULL AND cart_id NOT GLOB 'LA-H-*-*'"),
        ("data_uscita non ISO",
         "SELECT count(*) FROM gioco WHERE data_uscita IS NOT NULL AND data_uscita NOT GLOB '[0-9][0-9][0-9][0-9]*'"),
        ("osservazioni senza fonte",
         "SELECT count(*) FROM osservazione o LEFT JOIN fonte f ON f.fonte_id = o.fonte WHERE f.fonte_id IS NULL"),
        ("giochi senza alcuna osservazione",
         "SELECT count(*) FROM gioco g WHERE NOT EXISTS (SELECT 1 FROM osservazione o WHERE o.gioco_uid=g.uid)"),
        ("orfani in osservazione",
         "SELECT count(*) FROM osservazione o LEFT JOIN gioco g ON g.uid=o.gioco_uid WHERE g.uid IS NULL"),
        # Il catalogo si chiama «solo versioni fisiche»: ogni gioco deve portare la PROVA
        # di esserlo. Un gioco dichiarato fisico senza evidenza e' una presunzione mostrata
        # come fatto — e' il difetto dei 88 giochi marcati `digitale` pur avendo un barcode.
        ("giochi fisici senza prova di uscita fisica",
         "SELECT count(*) FROM gioco WHERE supporto='cartuccia' AND (extra_json IS NULL"
         " OR json_extract(extra_json,'$.prova_fisico') IS NULL)"),
        ("giochi marcati digitali CON prova di uscita fisica",
         "SELECT count(*) FROM gioco WHERE supporto='digitale'"
         " AND json_extract(extra_json,'$.prova_fisico') IS NOT NULL"),
    ]
    for nome, q in controlli:
        n = c.execute(q).fetchone()[0]
        print(f"  {'ROSSO' if n and nome != 'giochi senza alcuna osservazione' else 'verde'} {nome}: {n}")
        if n and nome != "giochi senza alcuna osservazione":
            rossi += 1
    # La distribuzione delle prove e' un FATTO del catalogo, non un dettaglio: dice su cosa
    # si fonda ogni dichiarazione di uscita fisica. Un numero che sale senza che la prova sia
    # nominata non e' verificabile, quindi si elenca per tipo.
    try:
        prove = c.execute("""SELECT json_extract(extra_json,'$.prova_fisico') p, count(*) n
                             FROM gioco WHERE p IS NOT NULL GROUP BY p ORDER BY n DESC""").fetchall()
        if prove:
            print("  uscita fisica per prova: "
                  + " · ".join(f"{r[0]} {r[1]}" for r in prove))
    except sqlite3.OperationalError:
        pass
    return 1 if rossi else 0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("comando", choices=["init", "health", "query"])
    ap.add_argument("sql", nargs="?")
    ap.add_argument("--db", default=DB)
    a = ap.parse_args()
    if a.comando == "init":   sys.exit(init(a.db))
    if a.comando == "health": sys.exit(health(a.db))
    c = apri(a.db)
    for r in c.execute(a.sql): print(tuple(r))

if __name__ == "__main__":
    main()

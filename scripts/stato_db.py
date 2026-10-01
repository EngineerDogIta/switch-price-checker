"""Impronta LOGICA del catalogo, per confrontare due DB senza dipendere dal byte layout.

PERCHE' NON UN sha256 DEL FILE. SQLite non e' byte-riproducibile: pagina, freelist e
ordine fisico cambiano anche a parita' di contenuto, quindi due DB logicamente identici
hanno hash diversi e due DB diversi possono somigliarsi. Per l'anteprima nelle PR e per
la diagnosi serve l'impronta del CONTENUTO: le tabelle in ordine stabile, hashed.

Usage:
    stato_db.py                       # impronta del DB di progetto
    stato_db.py --db path.sqlite
    stato_db.py --json                # impronta + conteggi in JSON
"""
import argparse, hashlib, json, sqlite3, sys, os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db import DB

# Le tabelle che compongono il catalogo, nell'ordine in cui si confrontano. Le tabelle
# di servizio (import_run/import_fase, storico) NON entrano nell'impronta logica: sono
# registri, non dati, e cambiano a ogni run senza che il catalogo cambi.
TABELLE = ("fonte", "costante", "gioco", "codice_a_barre", "osservazione",
           "tiratura", "titolo_alt", "uscita_regionale", "cambio")


def _righe(c, tabella):
    """Righe di una tabella in ordine STABILE. L'ordine e' quello delle colonne ordinate:
    nessun ORDER BY rowid, che dipende dalla storia degli inserimenti."""
    colonne = [r[1] for r in c.execute(f"PRAGMA table_info({tabella})")]
    if not colonne:
        return colonne, []
    sel = ", ".join(f'"{k}"' for k in colonne)
    righe = [tuple(r) for r in c.execute(f"SELECT {sel} FROM {tabella} ORDER BY {sel}")]
    return colonne, righe


def impronta(percorso):
    c = sqlite3.connect(percorso)
    c.row_factory = None
    h = hashlib.sha256()
    conteggi = {}
    try:
        for t in TABELLE:
            try:
                colonne, righe = _righe(c, t)
            except sqlite3.OperationalError:
                continue
            conteggi[t] = len(righe)
            h.update(t.encode())
            h.update("\x1f".join(colonne).encode())
            for r in righe:
                h.update(repr(r).encode())
        try:
            conteggi["osservazione_storico"] = c.execute(
                "SELECT count(*) FROM osservazione_storico").fetchone()[0]
        except sqlite3.OperationalError:
            pass
    finally:
        c.close()
    return h.hexdigest(), conteggi


def main(argv=None):
    ap = argparse.ArgumentParser(description="Impronta logica del catalogo")
    ap.add_argument("--db", default=DB)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if not os.path.exists(a.db):
        print(f"DB assente: {a.db}", file=sys.stderr)
        return 1
    digest, conteggi = impronta(a.db)
    if a.json:
        print(json.dumps({"db": a.db, "impronta": digest, "conteggi": conteggi},
                         ensure_ascii=False, sort_keys=True))
    else:
        print(f"DB: {a.db}")
        print(f"  impronta logica: {digest}")
        print("  " + " · ".join(f"{k}={v}" for k, v in conteggi.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Materializza il template di modifica per UN gioco, dai valori correnti del DB.

E' il secondo livello del «template per elemento»: l'Issue Form chiede all'utente cosa
correggere, questo script gli mette davanti la scheda REALE di quel gioco (uid, titolo,
listini, barcode) e uno scheletro gia' conforme che deve solo compilare. Senza, chi
scrive l'overlay dovrebbe indovinare i nomi dei campi e l'uid esatto.

Il file generato NON e' una modifica valida finche' non si compila `motivo` e almeno
una voce in `modifiche`: applicarlo cosi' com'e' viene rifiutato da verifica_modifica.py
(«nessuna modifica dichiarata»), che e' la protezione voluta.

Usage:
    genera_modifica.py --uid nsw1:AABQA                  # stampa sulla stdout
    genera_modifica.py --uid nsw1:AABQA --out file.json  # scrive il file
    genera_modifica.py --search "mario"                  # elenca gli uid candidati
"""
import argparse, json, os, sqlite3, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db import DB
from verifica_modifica import slug_file


def _riga(c, uid):
    c.row_factory = sqlite3.Row
    g = c.execute("SELECT * FROM gioco WHERE uid=?", (uid,)).fetchone()
    if not g:
        return None
    oss = [dict(r) for r in c.execute(
        "SELECT tipo,valore,valuta,fonte,data_lettura,n FROM osservazione"
        " WHERE gioco_uid=? ORDER BY tipo", (uid,))]
    bc = [r[0] for r in c.execute(
        "SELECT ean13 FROM codice_a_barre WHERE gioco_uid=? ORDER BY ean13", (uid,))]
    correnti = {k: g[k] for k in ("titolo", "editore", "data_uscita", "cart_id", "edizione",
                                  "numero_catalogo", "supporto", "codice_nintendo")}
    return {"uid": uid, "correnti": correnti, "osservazioni": oss, "barcode": bc}


def template(scheda):
    """Lo scheletro da compilare. `_corrente` e' di sola lettura: serve a chi corregge,
    non viene applicato (verifica_modifica.py ignora le chiavi fuori da uid/modifiche)."""
    return {
        "uid": scheda["uid"],
        "nuovo": False,
        "motivo": "",
        "modifiche": {
            "gioco": {},
            "osservazioni": [],
            "barcode": [],
            "rimuovi_barcode": [],
        },
        "_corrente": scheda,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Genera il template di modifica per un gioco")
    ap.add_argument("--db", default=DB)
    ap.add_argument("--uid")
    ap.add_argument("--search", help="elenca gli uid il cui titolo contiene la stringa"
                                     " (accetta spazi: verranno trattati come '-')")
    ap.add_argument("--out", help="scrive qui (default: stdout)")
    a = ap.parse_args(argv)
    c = sqlite3.connect(a.db)
    try:
        if a.search:
            # `titolo_norm` non ha ne' spazi ne' punteggiatura: si normalizza il termine
            # allo stesso modo, altrimenti "1-2-switch" non trova nulla.
            from normalize import normalizza_titolo
            ago = normalizza_titolo(a.search)
            for uid, tit in c.execute(
                    "SELECT uid,titolo FROM gioco WHERE titolo_norm LIKE ?"
                    " ORDER BY titolo LIMIT 50", (f"%{ago}%",)):
                print(f"{uid}\t{tit}")
            return 0
        if not a.uid:
            ap.error("serve --uid (oppure --search)")
        scheda = _riga(c, a.uid)
    finally:
        c.close()
    if not scheda:
        print(f"uid {a.uid!r} non trovato nel DB {a.db}", file=sys.stderr)
        return 1
    testo = json.dumps(template(scheda), ensure_ascii=False, indent=2) + "\n"
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(testo)
        print(f"scritto {a.out}")
    else:
        sys.stdout.write(testo)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Domini canonici -> `data/catalogo.json` (il payload che `app.js` legge).

Il database SQLite non esiste piu': la FONTE di verita' e' `data/canonico/`
(vedi docs/plans/canonico-migrazione.md). Questo script ricostruisce le righe annidate
dai domini e scrive il payload, che e' un DERIVATO — non si modifica a mano.

L'ordine delle righe e' `uid` (deterministico). Il payload storico era ordinato per
`rowid` (artefatto d'import): il contenuto e' identico, cambia solo l'ordine dell'array.

Usage:
    esporta.py [--dominio data/canonico] [--out data/catalogo.json]
"""
import argparse, datetime, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from canonico import DOMINIO, confronta, etichetta, leggi, ricostruisci, scrivi_atomico

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(BASE, "data", "catalogo.json")

# `etichetta` e' ri-esportata: la usavano i test e `canonico.py`. Ora vive in
# `canonico.py` (unica implementazione); qui resta come alias per non rompere l'import.
__all__ = ["etichetta", "esporta", "main"]


def esporta(dominio=DOMINIO):
    """Il payload completo, con i metadati di pubblicazione `generato`/`data_lettura`
    (che cambiano a ogni run: non sono dati e non entrano nella parita')."""
    out = ricostruisci(dominio)
    return {
        "generato": datetime.datetime.now().isoformat(timespec="seconds"),
        "data_lettura": datetime.date.today().isoformat(),
        **out,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Canonico -> data/catalogo.json")
    ap.add_argument("--dominio", default=DOMINIO)
    ap.add_argument("--out", default=DEST)
    ap.add_argument("--baseline", default=None,
                    help="payload di riferimento: verifica la parita' per contenuto")
    a = ap.parse_args(argv)
    print(f"canonico: {a.dominio}")
    out = esporta(a.dominio)
    txt = json.dumps(out, ensure_ascii=False, indent=1)
    if "</script>" in txt:
        raise SystemExit("payload con '</script>': romperebbe l'HTML")
    scrivi_atomico(a.out, txt)
    con_ancora = sum(1 for r in out["righe"] if r["ancora"] is not None)
    print(f"  scritto {a.out}: {len(out['righe'])} righe")
    print(f"  ancora: {con_ancora}")
    if a.baseline:
        ok, dif, ordine = confronta(out, leggi(a.baseline))
        print("PARITA':", "OK" if ok else "FALLITA", "| ordine righe identico:", ordine)
        for d in dif[:20]:
            print("  -", d)
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

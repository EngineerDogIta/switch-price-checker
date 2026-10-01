"""Legge il DB Deku Deals esistente. READ-ONLY, sempre: e' citato dal README di compravendita/.
Qui si estraggono i listini GREZZI: la media la calcola prezzo.py (DRY)."""
import json, os, sqlite3, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from normalize import normalizza_titolo
DEKU_DB = os.environ.get(
    "DEKU_DB",
    os.path.expanduser("~/hermes_workspace/compravendita/dekudeals-switch/deku_switch.sqlite"))
QUERY = ("SELECT slug, titolo, msrp, msrp_raw, phys_min, dig_min, cartuccia, listino_card, updated, "
         "phys_prices FROM games WHERE cartuccia = 1 ORDER BY titolo")
def leggi(db_path=DEKU_DB):
    """1433 righe con cartuccia (verificato). Apre in sola lettura con URI mode=ro."""
    con = sqlite3.connect("file:" + db_path + "?mode=ro", uri=True)
    try:
        con.row_factory = sqlite3.Row
        rows = con.execute(QUERY).fetchall()
    finally:
        con.close()
    out = []
    for r in rows:
        titolo = (r["titolo"] or "").strip()
        listini = [r["msrp"], r["listino_card"]]      # [digitale, fisico] — None dove manca
        n_offerte = 0
        if r["phys_prices"]:
            try:
                n_offerte = len(json.loads(r["phys_prices"]))
            except Exception:
                n_offerte = 0
        out.append({
            "slug": r["slug"], "titolo": titolo, "titolo_norm": normalizza_titolo(titolo),
            "listini": listini,
            "cartuccia": bool(r["cartuccia"]),
            "minimo_negozio_oggi": r["phys_min"], "n_offerte": n_offerte,
            "fonte": "deku_deals",
            "data_lettura": (r["updated"] or "")[:10] or "2026-09-22",
        })
    return out
if __name__ == "__main__":
    righe = leggi()
    json.dump({"fonte": "deku_deals", "data_lettura": time.strftime("%Y-%m-%d"), "righe": righe},
              open("data/fonti/deku.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    con_due = sum(1 for r in righe if len([v for v in r["listini"] if v]) == 2)
    print(f"scritte {len(righe)} righe (cartuccia=1) — con due listini: {con_due}")

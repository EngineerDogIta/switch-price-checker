#!/usr/bin/env python3
"""Rigenera `data/canonico/releases.json` da `data/fonti/nswitch_uscite.json`.

PERCHE' ESISTE. La Fase 1 della migrazione esportava i domini dallo SQLite di nswitch-db con
`scripts/esporta_domini.py`: quello script e' stato cancellato insieme a `db/`, e non e' mai
stato committato (ne resta solo il `.pyc` in `scripts/__pycache__/`). Da allora
`fetch_nswitch.py` scrive `data/fonti/nswitch_uscite.json` e NESSUNO lo trasforma piu' nel
dominio canonico: `releases.json` e' una copia una tantum, versionata, che invecchia senza
che nulla lo segnali. Questo script chiude la catena.

LA REGOLA DI AGGANCIO e' quella documentata in `docs/plans/canonico-migrazione.md`:
`uid` = il gioco di `giochi.json` il cui CODICE BASE del `cart_id` coincide; `null` se nessun
gioco ha quel codice base (3.863 uscite su 9.463: restano nel file, e' copertura da
arricchire, non un errore). L'ordine e' `(cart_id, regione, chiave_naturale)`.

DERIVA DICHIARATA. Rigenerando oggi il file si ottengono **6 righe in piu' agganciate**
(5.606 invece di 5.600): sono le 6 uscite la cui base esiste in `giochi.json` ma che nel file
versionato hanno `uid: null`. Sono un'incoerenza dell'export vecchio, non una perdita: lo
verifica `test_releases_ha_uno_scrittore_e_rigenerarlo_non_perde_righe`.

Uso:
    python3 scripts/esporta_domini.py --prova   # misura e confronta, non scrive
    python3 scripts/esporta_domini.py           # scrive releases.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
from canonico import DOMINIO, codice_base_cart_id, scrivi_atomico  # noqa: E402

FONTE = os.path.join(BASE, "data", "fonti", "nswitch_uscite.json")
GIOCHI = os.path.join(DOMINIO, "giochi.json")
RELEASES = os.path.join(DOMINIO, "releases.json")

# I campi del dominio `releases`, nell'ordine in cui si scrivono. `uid` si calcola qui.
CAMPI = ("cart_id", "regione", "edizione", "numero_lp", "stato", "supporto",
         "data_uscita", "publisher", "chiave_naturale", "fonte", "data_lettura")


def indice_giochi(giochi_path=GIOCHI) -> dict[str, str]:
    """{codice_base: uid} — il PRIMO gioco per codice base, in ordine di `uid`.

    Si usa il primo e non "tutti": `uid` e' un campo singolo, e una base condivisa da piu'
    giochi (44 casi, 89 giochi) ne deve scegliere uno. L'ordine di `giochi.json` e' `uid`,
    quindi la scelta e' deterministica.
    """
    with open(giochi_path, encoding="utf-8") as f:
        giochi = json.load(f)
    out: dict[str, str] = {}
    for g in giochi:
        base = codice_base_cart_id(g.get("cart_id"))
        if base and base not in out:
            out[base] = g["uid"]
    return out


def rigenera(fonte=FONTE, giochi=GIOCHI):
    """Ritorna (righe, stat). Non scrive niente."""
    per_base = indice_giochi(giochi)
    with open(fonte, encoding="utf-8") as f:
        raw = json.load(f)["righe"]
    righe = []
    senza_base = 0
    for r in raw:
        base = codice_base_cart_id(r.get("cart_id"))
        uid = per_base.get(base) if base else None
        if uid is None:
            senza_base += 1
        riga = {c: r.get(c) for c in CAMPI}
        riga["uid"] = uid
        righe.append(riga)
    righe.sort(key=lambda r: (r["cart_id"] or "", r["regione"] or "", r["chiave_naturale"] or ""))
    return righe, {"totali": len(righe), "agganciate": len(righe) - senza_base,
                   "senza_base": senza_base}


def _chiave(r):
    return (r["cart_id"], r["regione"], r["chiave_naturale"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Rigenera releases.json dalla fonte nswitch")
    ap.add_argument("--fonte", default=FONTE)
    ap.add_argument("--giochi", default=GIOCHI)
    ap.add_argument("--out", default=RELEASES)
    ap.add_argument("--prova", action="store_true", help="misura e confronta, non scrive")
    a = ap.parse_args(argv)
    if not os.path.exists(a.fonte):
        print(f"ERRORE: {a.fonte} assente.\n  Esegui prima:  python3 scripts/fetch_nswitch.py",
              file=sys.stderr)
        return 1
    righe, stat = rigenera(a.fonte, a.giochi)
    print(f"releases: {stat['totali']} righe · agganciate {stat['agganciate']} · "
          f"senza codice base {stat['senza_base']}")

    vecchie = []
    if os.path.exists(a.out):
        with open(a.out, encoding="utf-8") as f:
            vecchie = json.load(f)
        kv, kn = {_chiave(r) for r in vecchie}, {_chiave(r) for r in righe}
        print(f"  differenze vs {os.path.relpath(a.out, BASE)}:")
        print(f"    righe: {len(vecchie)} -> {len(righe)}")
        print(f"    mancanti (presenti solo nel vecchio): {len(kv - kn)}")
        print(f"    nuove   (presenti solo nel nuovo):    {len(kn - kv)}")
        va = [r for r in vecchie if r["uid"]]
        na = [r for r in righe if r["uid"]]
        print(f"    agganciate: {len(va)} -> {len(na)}")
        # le righe con la stessa chiave ma uid diverso. DUE casi distinti, non uno:
        # (B) la riga aveva `uid: null` e ora e' agganciata — la deriva dichiarata (6);
        # (A) la riga aveva un altro uid perche' la base e' condivisa da piu' giochi e
        #     l'ordine di scelta e' cambiato (tie-break): la riga NON e' persa.
        idx_v = {_chiave(r): r.get("uid") for r in vecchie}
        cambiate = [(_chiave(r), idx_v[_chiave(r)], r["uid"]) for r in righe
                    if _chiave(r) in idx_v and idx_v[_chiave(r)] != r["uid"]]
        da_null = [c for c in cambiate if c[1] is None]
        riagganciate = [c for c in cambiate if c[1] is not None]
        if da_null:
            print(f"    uid agganciato su {len(da_null)} righe (erano null, ora agganciate):")
            for k, prima, dopo in da_null[:10]:
                print(f"      {k[0]} {k[1]}: {prima!r} -> {dopo!r}")
        if riagganciate:
            print(f"    uid ri-agganciato su {len(riagganciate)} righe (base condivisa da "
                  f"piu' giochi: tie-break, la riga resta):")
            for k, prima, dopo in riagganciate[:10]:
                print(f"      {k[0]} {k[1]}: {prima!r} -> {dopo!r}")

    if a.prova:
        print("PROVA: nessuna scrittura.")
        return 0
    scrivi_atomico(a.out, json.dumps(righe, ensure_ascii=False, indent=1) + "\n")
    print(f"scritto {a.out}: {len(vecchie)} -> {len(righe)} righe")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

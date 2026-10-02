#!/usr/bin/env python3
"""Fonde le righe gemelle `:ean:` in una sola riga, quella col codice Nintendo.

IL DIFETTO. Cinque giochi compaiono DUE volte nella lista di ricerca: una riga col codice
Nintendo (`nsw1:ARGTA`) e una con identita' EAN (`nsw1:ean:0045496596880`). I titoli
DIFFERISCONO (`sports` contro `nintendo switch sports`), ed e' la ragione per cui la
fusione per titolo di `unisci()` non le aveva mai unite.

PERCHE' NON SI CANCELLA LA RIGA «DUPLICATA». Il gemello `:ean:` porta boxart, `url_nintendo`,
EAN che l'altra riga non ha, e a volte TUTTI i prezzi. La fusione SPOSTA, non butta.

LA DECISIONE — QUALE SOPRAVVIVE. Sopravvive la riga col CODICE NINTENDO, per tre ragioni:
  1. e' la chiave esterna (`LA-H-ARGTA-EUR` sta stampata sulla confezione);
  2. e' la riga che la scansione gia' sceglie (`giocoDaBarcode()` preferisce `cart_id`);
  3. e' STABILE: `nsw1:<CODICE>` non cambia fra rigenerazioni, `nsw1:ean:<EAN>` dipende da
     quale EAN e' stato trovato per primo.

IL LOG PREZZI — dove sta la parte difficile. 4 delle 5 coppie hanno `(tipo, fonte)` IN
COLLISIONE (le stesse tre rilevazioni CeX lette su due righe). Il log e' append-only: non si
cancella, si marca `superato`. Regola:
  - `(tipo,fonte)` solo sul `:ean:`  -> evento NUOVO sul sopravvissuto, vecchio `superato`;
  - in collisione, `:ean:` piu' recente -> sostituzione (valore/data piu' recenti);
  - in collisione, sopravvissuto piu' recente -> il `:ean:` si marca solo `superato`.

IDEMPOTENTE: se una riga `:ean:` non ha piu' un gemello, non c'e' niente da fondere e lo
script lo dice. Non tocca le 29 coppie nsw1/nsw2 (piattaforme diverse: e' voluto) ne' le 159
righe `:ean:` che sono giochi DISTINTI (digital-only, senza codice Nintendo).

USO:
    fondi_righe_gemelle.py --prova   # misura e stampa, non scrive
    fondi_righe_gemelle.py           # scrive giochi.json e il log
"""
import argparse
import collections
import json
import os
import re
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
from join import chiave_piattaforma, chiave_titolo_base            # noqa: E402
from canonico import fold_prezzi, scrivi_atomico                   # noqa: E402

DOMINIO = os.path.join(BASE, "data", "canonico")
GIOCHI = os.path.join(DOMINIO, "giochi.json")
LOG = os.path.join(DOMINIO, "prezzi", "prezzi-2026.ndjson")
CORRENTE = os.path.join(DOMINIO, "prezzi", "prezzi_corrente.json")

# Campi che si assorbono SOLO se la riga che sopravvive NON li ha (mai sovrascrivere).
CAMPI_ASSORBIBILI = ("boxart", "data_uscita", "editore", "numero_catalogo", "regione_edizione",
                     "cart_id", "codice_nintendo")


def trova_gemelle(giochi):
    """{uid_gemella: riga_sopravvissuta} — righe `:ean:` che duplicano un gioco CON codice,
    stessa piattaforma. Criterio: le chiavi allentate dell'aggancio (i titoli differiscono)."""
    ean_rows = [g for g in giochi if ":ean:" in g["uid"]]
    coded = [g for g in giochi if ":ean:" not in g["uid"]]
    idx = collections.defaultdict(list)
    for g in coded:
        idx[(g["piattaforma"], chiave_piattaforma(g["titolo_norm"]))].append(g)
        idx[(g["piattaforma"], chiave_titolo_base(g["titolo_norm"]))].append(g)
    out = {}
    for e in ean_rows:
        for k in (chiave_piattaforma(e["titolo_norm"]), chiave_titolo_base(e["titolo_norm"])):
            c = idx.get((e["piattaforma"], k))
            if c:
                # fra piu' candidati scegli quello con lo STESSO titolo_norm, se c'e'
                stesso = [x for x in c if x["titolo_norm"] == e["titolo_norm"]]
                out[e["uid"]] = (stesso or c)[0]
                break
    return out


def fondi_riga(dst, src):
    """Assorbe `src` in `dst`. Ritorna il resoconto di cosa e' stato spostato."""
    res = {"ean": [], "alt": [], "campi": [], "extra": []}
    presenti = set(dst["barcode"])
    for e in src["barcode"]:
        if e not in presenti:
            dst["barcode"].append(e)
            res["ean"].append(e)
    dst["barcode"].sort()

    for t in src["titoli_alt"]:
        if t not in dst["titoli_alt"]:
            dst["titoli_alt"].append(t)
            res["alt"].append(t)

    for c in CAMPI_ASSORBIBILI:
        if not dst.get(c) and src.get(c):
            dst[c] = src[c]
            res["campi"].append(c)

    for k, v in src["extra"].items():
        if dst["extra"].get(k) in (None, "", False, 0) and v:
            dst["extra"][k] = v
            res["extra"].append(k)

    # `tirature` e' una lista di coppie: si unisce come gli EAN
    for t in src["tirature"]:
        if t not in dst["tirature"]:
            dst["tirature"].append(t)
    return res


def _archivia(ev, quando):
    """Marca un evento `superato` nella forma del repo: la CHIAVE e' `evento`
    (non un booleano) piu' `archiviato_il`. `fold_prezzi` legge `ev["evento"]`:
    un `superato: true` inventato NON archivia nulla, e il fold continua a servire
    il valore vecchio — il gate lo scopre come FK violata, non come prezzo sbagliato."""
    ev["evento"] = "superato"
    ev["archiviato_il"] = quando


def fondi_eventi(eventi, gemelle, seq_max, quando):
    """Sposta/marca gli eventi del log. Ritorna (eventi_nuovi, resoconto, seq_max).

    Il log e' append-only: gli eventi vecchi non si cancellano, si marcano `superato`.
    Un evento nuovo prende una `seq` piu' alta — l'ultimo per `(uid,tipo,fonte)` e' il
    valore corrente (vedi `fold_prezzi`).
    """
    res = {"spostati": [], "sostituiti": [], "marcati": []}
    nuovi = []
    for gemella, sopravvive in gemelle.items():
        ev_gem = [e for e in eventi if e.get("uid") == gemella and e.get("evento") != "superato"]
        idx_sop = {(e["tipo"], e["fonte"]): e for e in eventi
                   if e.get("uid") == sopravvive and e.get("evento") != "superato"}
        for e in ev_gem:
            chiave = (e["tipo"], e["fonte"])
            gia = idx_sop.get(chiave)
            if gia is None:
                # (tipo,fonte) solo sulla gemella: si SPOSTA (nuovo evento sul sopravvissuto)
                seq_max += 1
                nuovi.append({**e, "uid": sopravvive, "seq": seq_max,
                              "evento": "corrente", "archiviato_il": quando})
                _archivia(e, quando)
                res["spostati"].append((gemella, sopravvive, chiave))
            elif (e.get("data_lettura") or "") > (gia.get("data_lettura") or ""):
                # in collisione e il gemello e' piu' RECENTE: sostituzione
                seq_max += 1
                nuovi.append({**e, "uid": sopravvive, "seq": seq_max,
                              "evento": "corrente", "archiviato_il": quando})
                _archivia(gia, quando)
                _archivia(e, quando)
                res["sostituiti"].append((gemella, sopravvive, chiave))
            else:
                # in collisione e il sopravvissuto e' piu' recente (o pari): il gemello si marca
                _archivia(e, quando)
                res["marcati"].append((gemella, sopravvive, chiave))
    return nuovi, res, seq_max


def main(argv=None):
    ap = argparse.ArgumentParser(description="Fonde le righe gemelle :ean: nella riga col codice")
    ap.add_argument("--prova", action="store_true", help="misura e stampa, non scrive")
    a = ap.parse_args(argv)

    with open(GIOCHI, encoding="utf-8") as f:
        giochi = json.load(f)
    with open(LOG, encoding="utf-8") as f:
        eventi = [json.loads(l) for l in f if l.strip()]

    gemelle = {k: v["uid"] for k, v in trova_gemelle(giochi).items()}
    if not gemelle:
        print("nessuna riga `:ean:` duplica un gioco con codice: niente da fondere "
              "(idempotente)")
        return 0

    per_uid = {g["uid"]: g for g in giochi}
    seq_max = max(e["seq"] for e in eventi)
    totale = {"ean": 0, "alt": 0, "campi": 0, "extra": 0}
    for gemella, sopravvive in sorted(gemelle.items()):
        res = fondi_riga(per_uid[sopravvive], per_uid[gemella])
        for k in totale:
            totale[k] += len(res[k])
        print(f"  {per_uid[sopravvive]['titolo'][:42]:44} {gemella} -> {sopravvive}")
        if res["ean"]:
            print(f"       EAN assorbiti: {res['ean']}")
        if res["campi"] or res["extra"]:
            print(f"       campi: {res['campi']} | extra: {res['extra']}")

    quando = time.strftime("%Y-%m-%d %H:%M:%S")
    nuovi, res_ev, seq_max = fondi_eventi(eventi, gemelle, seq_max, quando)
    print(f"  eventi: {len(res_ev['spostati'])} spostati · {len(res_ev['sostituiti'])} sostituiti"
          f" · {len(res_ev['marcati'])} marcati `superato` · {len(nuovi)} nuovi")
    print(f"  Totali assorbiti: {totale}")

    # le righe gemelle escono dal catalogo
    rimaste = [g for g in giochi if g["uid"] not in gemelle]

    if a.prova:
        print("PROVA: nessun file scritto.")
        return 0

    tutti = sorted(eventi + nuovi, key=lambda e: e["seq"])
    snapshot = fold_prezzi(tutti)
    scrivi_atomico(GIOCHI, json.dumps(rimaste, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    scrivi_atomico(LOG, "\n".join(json.dumps(e, ensure_ascii=False, sort_keys=True)
                                  for e in tutti) + "\n")
    scrivi_atomico(CORRENTE, json.dumps(snapshot, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(f"scritto: giochi.json ({len(rimaste)} righe, -{len(gemelle)}), "
          f"log ({len(tutti)} eventi), snapshot ({len(snapshot)} giochi con prezzi)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

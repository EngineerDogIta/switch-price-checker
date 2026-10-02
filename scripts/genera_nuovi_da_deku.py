"""Genera gli overlay di `data/modifiche/` per le uscite fisiche di Deku che il catalogo non ha.

PERCHE' UNO SCRIPT E NON 196 FILE A MANO. Le uscite mancanti hanno 1-3 osservazioni e una prova
di uscita fisica ciascuna: scriverle a mano e' 196 occasioni di dimenticare la prova, e senza
prova `db.py health` e' ROSSO. Lo script le ricava dalla fonte, quindi la provenienza non si
inventa.

DUE CLASSI, misurate il 2026-10-01 su `data/fonti/deku.json` (1428 righe col listino):
  - FUSIONI: il titolo della fonte e' una variante di SCRITTURA di un gioco che c'e' gia' e che
    NON ha ancora un listino fisico. L'overlay sta sul gioco esistente. Dopo il fix di `join.py`
    le 6 misurate sono gia' servite: la classe e' vuota, e resta come rete.
  - 196 NUOVE: nessun candidato. Diventano un gioco con `"nuovo": true`, uid
    `nsw1:tmp:<titolo_norm>` (ultima spiaggia ammessa da `test_nonperdita`), prova
    `deku_deals:cartuccia`.

ORDINE DI ESECUZIONE: dopo `scripts/importa.py`. Il DB deve contenere GIA' gli agganci, o il
generatore conta come «nuove» le righe che l'aggancio ha appena servito.

Usage:
    genera_nuovi_da_deku.py --dry-run     # conta e stampa, non scrive
    genera_nuovi_da_deku.py               # scrive gli overlay mancanti
"""
import argparse, collections, json, os, sqlite3, sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
from join import chiave_piattaforma, chiave_scrittura          # noqa: E402
from verifica_modifica import slug_file                        # noqa: E402

DEKU = os.path.join(BASE, "data", "fonti", "deku.json")
DB = os.path.join(BASE, "db", "catalogo.sqlite")
MODIFICHE = os.path.join(BASE, "data", "modifiche")
PROVA_NUOVO = "deku_deals:cartuccia"


def _giochi_dal_db(percorso):
    """(titolo_norm, uid, piattaforma, ha_listino_fisico) di ogni gioco, dal DB."""
    c = sqlite3.connect("file:" + percorso + "?mode=ro", uri=True)
    try:
        righe = c.execute("SELECT titolo_norm, uid, piattaforma FROM gioco").fetchall()
        con_fisico = {r[0] for r in c.execute(
            "SELECT DISTINCT gioco_uid FROM osservazione WHERE tipo='listino_fisico'")}
        return [(t, u, p, u in con_fisico) for t, u, p in righe]
    finally:
        c.close()


def classifica(deku, giochi):
    """(fusioni, nuove). `fusioni` = [(riga_deku, uid_esistente)]; `nuove` = [riga_deku]."""
    norm = collections.defaultdict(list)
    for titolo_norm, uid, plat, _f in giochi:
        norm[titolo_norm].append((uid, plat))
    chiavi = {chiave_piattaforma(t) for t, _, _, _ in giochi}
    con_fisico = {uid for _, uid, _, f in giochi if f}
    i3, i4 = collections.defaultdict(list), collections.defaultdict(list)
    for titolo_norm, uid, _plat, _f in giochi:
        c3, c4 = chiave_scrittura(titolo_norm)
        i3[c3].append(uid)
        i4[c4].append(uid)

    fusioni, nuove = [], []
    for r in deku:
        if not any(v for v in (r["listini"] or [])):
            continue
        t = r["titolo_norm"]
        if t in norm or chiave_piattaforma(t) in chiavi:
            continue                                   # gia' servito: non e' un'uscita mancante
        c3, c4 = chiave_scrittura(t)
        cand = i3.get(c3) or i4.get(c4)
        if cand is not None and len(cand) == 1:
            # Fusioni solo se il candidato NON ha gia' un listino fisico: altrimenti la riga
            # Deku e' servita o e' un PRODOTTO diverso, e un overlay sostituirebbe un valore
            # corretto con quello della fonte (una correzione silenziosa, non una fusione).
            if cand[0] not in con_fisico:
                fusioni.append((r, cand[0]))
            continue
        nuove.append(r)                                # 0 candidati (o 2+: ambiguo, non si fonde)
    return fusioni, nuove


def osservazioni_di(r):
    """Le osservazioni della riga Deku. L'indice 0 e' il listino digitale, l'1 il fisico."""
    out = []
    for i, tipo in enumerate(("listino_digitale", "listino_fisico")):
        v = r["listini"][i]
        if v and v > 0:
            out.append({"tipo": tipo, "valore": round(float(v), 2), "valuta": "EUR",
                        "fonte": "deku_deals", "data_lettura": r["data_lettura"]})
    if r.get("minimo_negozio_oggi"):
        out.append({"tipo": "minimo_negozio_oggi",
                    "valore": round(float(r["minimo_negozio_oggi"]), 2), "valuta": "EUR",
                    "n": r.get("n_offerte") or 0, "fonte": "deku_deals",
                    "data_lettura": r["data_lettura"]})
    return out


def dati_fonte(r):
    """La provenienza, che NON e' una osservazione: non entra in nessuna media."""
    return {"fonte": "deku_deals", "slug": r["slug"], "listino_fonte": "listino_card"}


def overlay_fusione(r, uid):
    return {
        "uid": uid,
        "motivo": (f"Il listino della cartuccia di «{r['titolo']}» sta in Deku Deals sulla riga "
                   f"«{r['slug']}», che il catalogo non unisce perche' il titolo e' scritto in "
                   f"modo diverso. Stesso prodotto: il prezzo va sul gioco esistente invece di "
                   f"creare un secondo gioco."),
        "modifiche": {"gioco": {}, "osservazioni": osservazioni_di(r),
                      "barcode": [], "rimuovi_barcode": [], "dato": dati_fonte(r)},
    }


def overlay_nuovo(r):
    return {
        "uid": f"nsw1:tmp:{r['titolo_norm']}",
        "nuovo": True,
        "motivo": (f"Uscita fisica con cartuccia presente in Deku Deals (`{r['slug']}`) e assente "
                   f"dal catalogo. Il prezzo e' il listino della cartuccia letto dalla fonte il "
                   f"{r['data_lettura']}. La fonte non porta ne' un `cart_id` ne' un EAN, quindi "
                   f"l'identita' resta provvisoria e la prova di uscita fisica e' dichiarata da "
                   f"Deku stesso."),
        "modifiche": {
            "gioco": {"piattaforma": "nsw1", "titolo": r["titolo"], "supporto": "cartuccia",
                      "stato_identita": "provvisoria", "identita_chiave": "provvisoria",
                      "edizione_limitata": 0, "prova_fisico": PROVA_NUOVO},
            "osservazioni": osservazioni_di(r),
            "barcode": [], "rimuovi_barcode": [], "dato": dati_fonte(r),
        },
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--deku", default=DEKU)
    ap.add_argument("--db", default=DB)
    ap.add_argument("--cartella", default=MODIFICHE)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    with open(a.deku, encoding="utf-8") as f:
        deku = json.load(f)["righe"]
    giochi = _giochi_dal_db(a.db)
    fusioni, nuove = classifica(deku, giochi)
    print(f"giochi nel DB: {len(giochi)} | righe Deku col listino: "
          f"{sum(1 for r in deku if any(v for v in (r['listini'] or [])))}")
    print(f"  FUSIONI (variante di scrittura di un gioco esistente): {len(fusioni)}")
    print(f"  NUOVE (nessun candidato): {len(nuove)}")
    if a.dry_run:
        for r, uid in fusioni:
            print(f"    fusione: {r['titolo']!r} -> {uid}")
        for r in nuove[:5]:
            print(f"    nuova:   {r['titolo']!r} -> nsw1:tmp:{r['titolo_norm']}")
        return 0
    scritti = 0
    for r, uid in fusioni:
        o = overlay_fusione(r, uid)
        with open(os.path.join(a.cartella, slug_file(uid) + ".json"), "w",
                  encoding="utf-8") as f:
            json.dump(o, f, ensure_ascii=False, indent=2)
            f.write("\n")
        scritti += 1
    for r in nuove:
        o = overlay_nuovo(r)
        with open(os.path.join(a.cartella, slug_file(o["uid"]) + ".json"), "w",
                  encoding="utf-8") as f:
            json.dump(o, f, ensure_ascii=False, indent=2)
            f.write("\n")
        scritti += 1
    print(f"  overlay scritti: {scritti} in {a.cartella}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

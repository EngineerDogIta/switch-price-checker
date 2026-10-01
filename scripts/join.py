"""Unisce le fonti. REGOLA: ogni gioco esce con la stessa forma di prezzo.
ancora = media dei listini FISICI (via prezzo.py): l'app e' dedicata alle versioni con
cartuccia, quindi il listino digitale non entra nel metro. Le distribuzioni vanno in
`statistiche` e non diventano mai la ancora."""
import collections, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prezzo import media_listini_fisici
ETICHETTE = {0: "listino eShop (edizione digitale)", 1: "listino cartuccia"}
def aggancia_barcode(giochi, barcode):
    """1) chiave (titolo_norm, piattaforma); 2) piattaforma ignota risolta a favore del gioco.
    Mai fra console diverse (P3). Mai un orfano scartato in silenzio: resta con esito='orfano'."""
    idx, per_titolo = collections.defaultdict(list), collections.defaultdict(list)
    for b in barcode:
        idx[(b["titolo_norm"], b["piattaforma"])].append(b)
        per_titolo[b["titolo_norm"]].append(b)
    n, usati = 0, set()
    for g in giochi:
        candidati = idx.get((g["titolo_norm"], g["piattaforma"]), [])
        if not candidati:
            candidati = [b for b in per_titolo.get(g["titolo_norm"], [])
                         if b["piattaforma"] in ("da_risolvere", g["piattaforma"])][:1]
        for b in candidati:
            if b["ean"] not in g["barcode"]:
                g["barcode"].append(b["ean"])
                usati.add(b["ean"])
                n += 1
            b["esito"] = "agganciato"
    for b in barcode:
        if b["ean"] not in usati:
            b.setdefault("esito", "orfano")
    return n
def _riga_listino(indice, valore, data_lettura):
    return {"tipo": "listino_digitale" if indice == 0 else "listino_fisico",
            "valore": round(float(valore), 2), "fonte": "deku_deals",
            "data_lettura": data_lettura, "etichetta": ETICHETTE[indice]}
def uscita_fisica(g):
    """L'app e' dedicata alle versioni con CARTUCCIA: la domanda non e' «cosa dice la
    scheda», ma «esiste una scatola?». Le prove sono ordinate per FORZA, non per fonte:

      1. `nintendo_eu` dichiara `gamecard`  (la scheda stessa dice che c'e' la cartuccia)
      2. il gioco e' nel censimento r/NSCollectors  (censisce SOLO uscite fisiche)
      3. ha un barcode  (l'EAN e' stampato sulla scatola)
      4. ha un `listino_fisico`  (un prezzo di scatola)
      5. ha un codice o un cart_id  (il codice esiste perche' esiste un supporto)

    Restituisce (bool, prova) — la prova si riporta, cosi' il conteggio di cio' che
    resta senza prova e' misurabile e non un'opinione.

    PERCHE' NON SI USA IL VALORE DELLA FONTE. `nintendo_eu` pubblica UNA scheda per
    titolo: se il gioco ha sia edizione digitale sia scatola, la scheda puo' essere
    quella digitale e dice `cartuccia=False`. Misurato: 88 giochi con un barcode
    (quindi una scatola) erano marcati `digitale`; il loro record EU ha
    `cartuccia=False, physical_version_b=False`, e nessuna funzione alzava mai quel
    `False`. La marcatura nasceva da UN record, non dalla fusione delle prove.
    """
    if g.get("_eu_gamecard"):
        return True, "nintendo_eu:gamecard"
    if g.get("_nel_censimento"):
        return True, "censimento"
    if g.get("barcode"):
        return True, "barcode"
    if any(l.get("tipo") == "listino_fisico" for l in (g.get("listini") or [])):
        return True, "listino_fisico"
    if g.get("cart_id") or g.get("codice_gioco"):
        return True, "codice"
    return False, "nessuna"


def conta_per_prova(righe):
    """Quante uscite fisiche per ciascuna prova, e quante restano senza. Diagnostica:
    un numero che sale senza che la prova sia nominata non e' verificabile."""
    c = collections.Counter()
    for g in righe:
        ok, prova = uscita_fisica(g)
        c[prova] += 1
    return c


def unisci(eu, us, deku, barcode, vinted, ancore=None, censimento=()):
    per_id, per_titolo = {}, collections.defaultdict(list)
    per_norm = collections.defaultdict(list)
    def upsert(riga):
        plat = riga["piattaforma"]
        key = f"{plat}:{riga['titolo_norm'].replace(' ', '-')}"
        g = per_id.get(key)
        if g is None:
            g = {"id": key, "titolo": riga["titolo"], "titolo_norm": riga["titolo_norm"],
                 "piattaforma": plat, "cartuccia": bool(riga.get("cartuccia")),
                 "publisher": riga.get("publisher", ""), "data_uscita": riga.get("data_uscita", ""),
                 "boxart": riga.get("boxart", ""), "barcode": [], "listini": [],
                 "statistiche": [], "ancora": None, "ancora_tipo": "listino_medio",
                 "ancora_n_listini": None, "ancora_fonte_unica": False,
                 "ancora_dispersione": None, "ancora_incerta": False, "note": ""}
            per_id[key] = g
            per_titolo[riga["titolo_norm"]].append(key)
            per_norm[riga["titolo_norm"]].append(key)
        for campo in ("boxart", "publisher", "data_uscita"):
            if not g.get(campo) and riga.get(campo):
                g[campo] = riga[campo]
        # prove di uscita fisica: si ACCUMULANO, non si sovrascrivono. Un `or` che parte
        # dal valore della prima fonte resta False se quella fonte ha la scheda digitale.
        if riga.get("cartuccia"):
            g["_eu_gamecard"] = True
        return g
    for r in eu:
        upsert(r)
    for r in us:
        upsert(r)
    # il censimento e' per titolo: si marca la PROVA, non il flag (vedi uscita_fisica)
    for tn in censimento:
        for key in per_norm.get(tn, []):
            per_id[key]["_nel_censimento"] = True
    vinted_per_titolo = collections.defaultdict(list)
    for v in vinted:
        vinted_per_titolo[v["titolo_norm"]].append(v)
    for r in deku:
        for key in per_titolo.get(r["titolo_norm"], []):
            g = per_id[key]
            g["cartuccia"] = g["cartuccia"] or r["cartuccia"]
            for i, val in enumerate(r["listini"]):
                if val and val > 0:
                    g["listini"].append(_riga_listino(i, val, r["data_lettura"]))
            # statistiche: un solo esemplare per tipo, cosi' un titolo che combacia con piu'
            # righe di una fonte non produce voci duplicate.
            tipi_presenti = {s["tipo"] for s in g["statistiche"]}
            if r.get("minimo_negozio_oggi") and "minimo_negozio_oggi" not in tipi_presenti:
                g["statistiche"].append({
                    "tipo": "minimo_negozio_oggi", "valore": round(float(r["minimo_negozio_oggi"]), 2),
                    "n": r.get("n_offerte") or 0, "fonte": "deku_deals",
                    "data_lettura": r["data_lettura"],
                    "etichetta": "minimo in negozio oggi (%d offerte)" % (r.get("n_offerte") or 0)})
                tipi_presenti.add("minimo_negozio_oggi")
            if "usato_mediano" not in tipi_presenti:
                for v in vinted_per_titolo.get(r["titolo_norm"], []):
                    g["statistiche"].append(v)
                    tipi_presenti.add("usato_mediano")
                    break
    aggancia_barcode(list(per_id.values()), barcode)
    for g in per_id.values():
        visti, unici = set(), []
        for l in g["listini"]:
            if (l["tipo"], l["valore"]) not in visti:
                visti.add((l["tipo"], l["valore"]))
                unici.append(l)
        g["listini"] = sorted(unici, key=lambda x: x["tipo"])
        # Solo listini FISICI: l'app e' dedicata alle versioni con cartuccia, quindi
        # il prezzo digitale non entra nel metro di confronto.
        m = media_listini_fisici(g["listini"])
        g["ancora"] = m["ancora"]
        g["ancora_n_listini"] = m["n"] or None
        g["ancora_fonte_unica"] = m["fonte_unica"]
        g["ancora_dispersione"] = m["dispersione"] or None
        g["ancora_incerta"] = m["incerta"]
        if m["incerta"]:
            g["note"] = ("i due listini divergono del %d%%: la media e' un riferimento poco affidabile"
                         % round(m["dispersione"] * 100))
        g["statistiche"] = sorted(g["statistiche"], key=lambda x: x["tipo"])
    return sorted(per_id.values(), key=lambda x: (x["piattaforma"], x["titolo_norm"]))

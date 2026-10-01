#!/usr/bin/env python3
"""Codici a barre EUROPEI da CeX Italia (it.webuy.com), via l'indice Algolia prod_cex_it.

Perche' serve: data/barcode.json viene da Rola Games, un rivenditore americano.
Su 82 barcode Nintendo del catalogo, 58 hanno prefisso USA (0045496 5xxxxx) e solo 3
quello europeo (0045496 4xxxxx): le scatole comprate in Italia non vengono riconosciute.

Su CeX Italia il barcode E' l'identificativo prodotto (boxId) e `origin` vale IT:
EAN e titolo arrivano dalla stessa riga, quindi non vanno dedotti.

Limite dell'API: hitsPerPage massimo 1000 e la paginazione oltre la prima pagina
restituisce 0 risultati (verificato 2026-09-30: nbHits 1198, pagina 1 -> 0 hit).
Percio' si spezza con un filtro sull'intervallo numerico dei boxId.

Nessuna dipendenza esterna: solo stdlib.
"""
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(BASE, "data", "fonti", "cex.json")

URL = "https://search.webuy.io/1/indexes/*/queries"
APP = "LNNFEEWZVA"
KEY = "bf79f2b6699e60a18ae330a1248b452c"       # public search key, stabile (skill cex-webuy)
INDICE = "prod_cex_it"
CATEGORIE = ("Switch Software", "Switch 2 Software")
MAX_HIT = 1000


def normalizza_ean(codice):
    """Porta un codice a 13 cifre: CeX memorizza alcuni boxId in forma UPC-A a 12
    cifre, senza lo zero iniziale (es. '045496420260' per Mario Kart 8 Deluxe, il
    cui EAN europeo e' '0045496420260'). E' la stessa normalizzazione di
    `a_ean13` in normalize.py, che l'app rispecchia."""
    c = re.sub(r"\D", "", str(codice or ""))
    if len(c) == 12:
        return "0" + c
    return c if len(c) == 13 else ""


def ean13_ok(codice):
    """Stessa regola del gate (P6): 13 cifre e checksum valido. Stretta di proposito:
    la normalizzazione 12->13 la fa `normalizza_ean`, prima di questa."""
    c = str(codice or "")
    if not (c.isdigit() and len(c) == 13):
        return False
    d = [int(x) for x in c]
    somma = sum(d[i] * (1 if i % 2 == 0 else 3) for i in range(12))
    return (10 - somma % 10) % 10 == d[12]


def norm_titolo(s):
    """Stessa normalizzazione di ingest.py: se divergono, il match fallisce.
    I simboli (TM)/(R)/(C) vanno tolti PRIMA di NFKD, che li trasformerebbe in 'TM'."""
    s = re.sub(r"[\u2122\u00ae\u00a9]", " ", str(s or ""))
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def _chiedi(categoria, filtro=None):
    """Una richiesta Algolia. `filtro` e' un filtro numerico opzionale su boxId."""
    r0 = {
        "indexName": INDICE,
        "query": "",
        "hitsPerPage": MAX_HIT,
        "facetFilters": [[f"categoryFriendlyName:{categoria}"]],
        "attributesToRetrieve": ["*"],
    }
    if filtro:
        r0["filters"] = filtro
    body = {"requests": [r0]}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("X-Algolia-Application-Id", APP)
    req.add_header("X-Algolia-API-Key", KEY)
    req.add_header("User-Agent", "Mozilla/5.0")
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read().decode())


def _num(v):
    """Un prezzo di CeX, o None. Zero e' 'nessun prezzo', non un prezzo."""
    if v is None or v == "" or v == 0:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def righe_da_risposta(payload):
    """Trasforma la risposta Algolia in righe piatte. Scarta i boxId che non sono
    EAN-13 validi (sul campione reale l'84% lo e'; CeX usa a volte la forma UPC-A
    a 12 cifre, normalizzata da normalizza_ean).

    Salva TRE prezzi, perche' CeX ne espone tre e servono a rispondere a domande
    diverse: a quanto si compra l'usato in negozio, quanto un negozio paga in
    contanti, quanto paga in permuta. Tutti i 1065 prodotti Switch li hanno."""
    hits = []
    for risultato in payload.get("results", []):
        hits.extend(risultato.get("hits", []))
    oggi = time.strftime("%Y-%m-%d")
    righe = []
    for h in hits:
        ean = normalizza_ean(h.get("boxId"))     # CeX usa a volte la forma UPC-A a 12 cifre
        titolo = (h.get("boxName") or "").strip()
        if not titolo or not ean13_ok(ean):
            continue
        categoria = h.get("categoryFriendlyName") or ""
        righe.append({
            "ean": ean,
            "titolo": titolo,
            "titolo_norm": norm_titolo(titolo),
            "categoria": categoria,
            "piattaforma": "nsw2" if "Switch 2" in categoria else "nsw1",
            "origine": h.get("origin") or "",
            # i tre prezzi: a quanto vende, quanto paga in contanti, quanto in permuta
            "prezzo_vendita": _num(h.get("sellPrice")),
            "prezzo_contanti": _num(h.get("cashPriceCalculated")),
            "prezzo_permuta": _num(h.get("exchangePriceCalculated")),
            "negozi": len(h.get("stores") or []),
            "fonte": "cex_it",
            "data_lettura": oggi,
        })
    return righe


def scarica():
    """Scarica tutte le categorie. Se una supera MAX_HIT si spezza in due meta'
    per numero di prodotto, perche' la paginazione non funziona."""
    per_ean = {}
    for categoria in CATEGORIE:
        primo = _chiedi(categoria)
        res = primo["results"][0]
        n = res["nbHits"]
        print(f"  {categoria}: nbHits={n}")
        righe = righe_da_risposta(primo)
        if n > MAX_HIT:
            visti = sorted(int(h["boxId"]) for h in res["hits"] if str(h.get("boxId", "")).isdigit())
            mezzo = visti[len(visti) // 2]
            for filtro in (f"boxId<{mezzo}", f"boxId>={mezzo}"):
                parte = _chiedi(categoria, filtro)
                righe.extend(righe_da_risposta(parte))
                print(f"    + {filtro}: {parte['results'][0]['nbHits']} hit")
        for r in righe:
            per_ean[r["ean"]] = r            # dedup per EAN
    return list(per_ean.values())


def main():
    righe = scarica()
    os.makedirs(os.path.dirname(DEST), exist_ok=True)
    json.dump({"generato": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "fonte": "cex_it (it.webuy.com, indice Algolia prod_cex_it)",
               "righe": righe},
              open(DEST, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"scritte {len(righe)} righe in {DEST}")
    n_sw2 = sum(1 for r in righe if r["piattaforma"] == "nsw2")
    print(f"  Switch 1: {len(righe) - n_sw2} | Switch 2: {n_sw2}")


if __name__ == "__main__":
    main()

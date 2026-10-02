#!/usr/bin/env python3
"""Codici a barre e prezzi di negozio da CeX, via l'indice Algolia (`prod_cex_*`).

DUE MERCATI, e la differenza decide la copertura:
  - `cex_it` (it.webuy.com) -> `data/fonti/cex.json`, prezzi in EUR. E' la fonte
    europea: su 82 barcode Nintendo del catalogo, 58 hanno il prefisso USA e solo 3
    quello europeo, quindi senza CeX le scatole comprate in Italia non si riconoscono.
    Su CeX il barcode E' l'identificativo prodotto (`boxId`), con `origin` IT.
  - `cex_uk` (uk.webuy.com) -> `data/fonti/cex_uk.json`, prezzi in GBP. Aggiunto il
    2026-10-02 perche' l'indice UK espone **2425** giochi Switch contro i 1198 dell'IT,
    e copre i titoli che l'IT non tratta (`Farming Simulator`, `Into the Breach`, ...).

LA PAGINAZIONE NON FUNZIONA (`hitsPerPage` massimo 1000, `page>0` -> 0 hit;
verificato 2026-10-02). E il filtro `boxId<...` NON partiziona (boxId non e' un
attributo filtrabile in questo indice: `numericFilters: boxId<...` -> 0 hit). Si
partiziona invece su `priceLastChanged_timestamp`, che **e'** filtrabile, con una
ricerca ricorsiva a meta' intervallo: ogni chiamata che supera 1000 hit si divide in
due, finche' ogni foglia ne ha <= 1000. Verificato: IT 1000 -> 1198, UK 1000 -> 2425.

Nessuna dipendenza esterna: solo stdlib.
"""
import argparse
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTI = os.path.join(BASE, "data", "fonti")
# I DEST sono costanti di modulo nella forma canonica del repo (vedi tests/test_ciclo_aggiornamento.py):
# il percorso di scrittura di un fetcher deve essere riconoscibile e dentro `data/`.
DEST = os.path.join(BASE, "data", "fonti", "cex.json")
DEST_UK = os.path.join(BASE, "data", "fonti", "cex_uk.json")

# I due mercati. `indice` e `categorie` vengono dalla faccia del sito; `valuta` e'
# l'INDICE del prezzo (non un campo: gli hit non portano `currency`).
# ATTENZIONE ai NOMI DEI CAMPI, che differiscono fra gli indici: l'IT legge
# `sellPrice`/`cashPriceCalculated`/`exchangePriceCalculated`, ma il nome della
# categoria e' `categoryFriendlyName` in entrambi (`Switch Software` / `Switch Games`).
MERCATI = {
    "it": {
        "indice": "prod_cex_it",
        "categorie": ("Switch Software", "Switch 2 Software"),
        "valuta": "EUR",
        "origine": "IT",
        "dest": DEST,
    },
    "uk": {
        "indice": "prod_cex_uk",
        "categorie": ("Switch Games", "Switch 2 Games"),
        "valuta": "GBP",
        "origine": "UK",
        "dest": DEST_UK,
    },
}

URL = "https://search.webuy.io/1/indexes/*/queries"
APP = "LNNFEEWZVA"
KEY = "bf79f2b6699e60a18ae330a1248b452c"       # public search key, stabile (skill cex-webuy)
MAX_HIT = 1000
TS_MAX = 10 ** 12                              # limite superiore dell'intervallo dei timestamp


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


def _chiedi(indice, categoria, filtro=None):
    """Una richiesta Algolia. `filtro` e' un filtro opzionale (es. sull'intervallo
    dei `priceLastChanged_timestamp`)."""
    r0 = {
        "indexName": indice,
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


def _risposta(payload):
    """La prima risposta di una richiesta multi-query: `nbHits` e' il conteggio VERO,
    `hits` e' troncato a `hitsPerPage`. La partizione deve guardare `nbHits`, o una
    foglia con 2500 prodotti sembra completa solo perche' ne ha restituiti 1000."""
    risultati = payload.get("results", [])
    if not risultati:
        return {"nbHits": 0, "hits": []}
    r = risultati[0]
    return {"nbHits": r.get("nbHits", len(r.get("hits", []))), "hits": r.get("hits", [])}


def _hits(payload):
    hits = []
    for risultato in payload.get("results", []):
        hits.extend(risultato.get("hits", []))
    return hits


def _num(v):
    """Un prezzo di CeX, o None. Zero e' 'nessun prezzo', non un prezzo."""
    if v is None or v == "" or v == 0:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _ts(h):
    try:
        return int(h.get("priceLastChanged_timestamp") or 0)
    except (TypeError, ValueError):
        return 0


def scarica_categoria(indice, categoria, profondita_max=14):
    """Tutte le righe di una categoria, partizionando su `priceLastChanged_timestamp`.

    PERCHE' UNA RICERCA RICORSIVA. `hitsPerPage` non supera 1000 e la paginazione
    oltre la prima pagina restituisce 0 hit: una categoria con piu' di 1000 prodotti
    (IT 1198, UK 2425) verrebbe TRONCATA a 1000 in silenzio. Il filtro numerico sui
    timestamp funziona, quindi ogni nodo che supera 1000 hit si divide a meta'
    intervallo finche' ogni foglia sta sotto il tetto.
    """
    fuori = {}

    def rec(lo, hi, profondita):
        filtro = f"priceLastChanged_timestamp>={lo}"
        if hi < TS_MAX:
            filtro += f" AND priceLastChanged_timestamp<{hi}"
        risposta = _risposta(_chiedi(indice, categoria, filtro))
        hits = risposta["hits"]
        # SI GUARDA `nbHits`, non `len(hits)`: gli hit sono troncati a `hitsPerPage`,
        # quindi una foglia con 2500 prodotti ne restituisce 1000 e sembrerebbe completa.
        if risposta["nbHits"] <= MAX_HIT:
            for h in hits:
                fuori[h["boxId"]] = h
            return
        if profondita >= profondita_max:
            # Non si perde nulla in silenzio: si tiene cio' che c'e' e lo si DICHIARA.
            print(f"    ATTENZIONE: profondita' massima su {indice}/{categoria} "
                  f"[{lo},{hi}): {risposta['nbHits']} hit, la partizione si ferma", file=sys.stderr)
            for h in hits:
                fuori[h["boxId"]] = h
            return
        ts = sorted(_ts(h) for h in hits)
        mezzo = ts[len(ts) // 2] if ts else (lo + hi) // 2
        if mezzo <= lo:
            mezzo = lo + 1
        rec(lo, mezzo, profondita + 1)
        rec(mezzo, hi, profondita + 1)

    rec(0, TS_MAX, 0)
    return fuori


def scarica(mercato):
    """Tutte le categorie del mercato, dedup per `boxId` (EAN)."""
    conf = MERCATI[mercato]
    per_box = {}
    for categoria in conf["categorie"]:
        righe = scarica_categoria(conf["indice"], categoria)
        print(f"  {conf['indice']}/{categoria}: {len(righe)} prodotti")
        per_box.update(righe)
    return list(per_box.values())


def righe_da_hits(hits, mercato):
    """Hit Algolia -> righe piatte. Scarta i boxId che non sono EAN-13 validi (CeX usa
    a volte la forma UPC-A a 12 cifre, normalizzata da `normalizza_ean`).

    TRE prezzi, perche' CeX ne espone tre e rispondono a domande diverse: a quanto si
    compra l'usato in negozio, quanto un negozio paga in contanti, quanto paga in permuta.
    """
    conf = MERCATI[mercato]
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
            "origine": h.get("origin") or conf["origine"],
            "valuta": conf["valuta"],
            # i tre prezzi: a quanto vende, quanto paga in contanti, quanto in permuta
            "prezzo_vendita": _num(h.get("sellPrice")),
            "prezzo_contanti": _num(h.get("cashPriceCalculated")),
            "prezzo_permuta": _num(h.get("exchangePriceCalculated")),
            "negozi": len(h.get("stores") or []),
            "fonte": "cex_" + mercato,
            "data_lettura": oggi,
        })
    return righe


def main(argv=None):
    ap = argparse.ArgumentParser(description="EAN e prezzi di negozio da CeX")
    ap.add_argument("--mercato", choices=sorted(MERCATI), default=None,
                    help="un solo mercato; senza, si scaricano entrambi")
    a = ap.parse_args(argv)
    mercati = [a.mercato] if a.mercato else sorted(MERCATI)
    for mercato in mercati:
        conf = MERCATI[mercato]
        righe = righe_da_hits(scarica(mercato), mercato)
        os.makedirs(os.path.dirname(conf["dest"]), exist_ok=True)
        with open(conf["dest"], "w", encoding="utf-8") as f:
            json.dump({"generato": time.strftime("%Y-%m-%dT%H:%M:%S"),
                       "fonte": f"cex_{mercato} ({conf['indice']}, {conf['valuta']})",
                       "valuta": conf["valuta"],
                       "righe": righe}, f, ensure_ascii=False, separators=(",", ":"))
        n_sw2 = sum(1 for r in righe if r["piattaforma"] == "nsw2")
        print(f"scritte {len(righe)} righe in {conf['dest']}")
        print(f"  Switch 1: {len(righe) - n_sw2} | Switch 2: {n_sw2}")


if __name__ == "__main__":
    main()

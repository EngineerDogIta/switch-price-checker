"""Catalogo Nintendo US. Chiave Algolia pubblica: e' quella che le pagine nintendo.com servono al browser.
Verificato 2026-09-30: nbHits=8941, facet platform['Nintendo Switch']=7319. Index IT/EU: NON esistono (404)."""
import json, os, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from normalize import normalizza_titolo
URL_US = "https://u3b6gr4ua3-dsn.algolia.net/1/indexes/ncom_game_en_us/query"
HEADERS = {"X-Algolia-API-Key": "c4da8be7fd29f0f5bfa42920b0a99dc7",
           "X-Algolia-Application-Id": "U3B6GR4UA3",
           "Content-Type": "application/json",
           "User-Agent": "switch-price-checker/1.0 (uso personale)"}
INDEX = "ncom_game_en_us"
def parse_hit(hit):
    plat = "nsw2" if "switch 2" in (hit.get("platform") or "").lower() else "nsw1"
    titolo = (hit.get("title") or "").strip()
    return {
        "id": f"{plat}:{normalizza_titolo(titolo).replace(' ', '-')}",
        "titolo": titolo, "titolo_norm": normalizza_titolo(titolo), "piattaforma": plat,
        "boxart": hit.get("horizontalHeaderImage") or "",
        "slug_us": hit.get("slug") or "",
        "publisher": (hit.get("publishers") or [""])[0],
        "generi": hit.get("genres") or [],
        "data_uscita_us": hit.get("releaseDateDisplay") or "",
        "objectID": hit.get("objectID"),
        "fonte": "nintendo_us",
    }
def _post(body, tentativi=3):
    data = json.dumps(body).encode("utf-8")
    for n in range(tentativi):
        try:
            req = urllib.request.Request(URL_US, data=data, headers=HEADERS, method="POST")
            with urllib.request.urlopen(req, timeout=45) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            if n == tentativi - 1:
                raise
            print(f"  retry {n+1}: {e}", file=sys.stderr)
            time.sleep(2 * (n + 1))
def scarica_tutto(hits_per_page=250, max_pagine=15, out="data/fonti/nintendo_us.json"):
    """Forma SINGLE-INDEX: il corpo e' {"params": "..."} e la risposta e' l'oggetto diretto.
    Due vincoli misurati il 2026-09-30 su questo endpoint:
      - la forma multi-index {"requests":[...]} risponde 400 "Unknown parameter: requests";
      - l'indice usa il dedup ('distinct'), quindi hitsPerPage * distinct deve essere <= 1000:
        hitsPerPage=500 funziona, 1000 no. Con il filtro piattaforma: 7297 titoli, 5 pagine.
    """
    righe, pagina = [], 0
    filtro = urllib.parse.quote('[["platform:Nintendo Switch"]]')

    def chiedi(pag):
        return _post({"params": "query=&hitsPerPage=%d&page=%d&facetFilters=%s"
                                % (hits_per_page, pag, filtro)})

    d = chiedi(0)
    nb, nb_pages = d.get("nbHits", 0), d.get("nbPages", 1)
    print(f"  US nbHits={nb} nbPages={nb_pages} (filtro piattaforma)")
    while pagina < min(max_pagine, nb_pages):
        if pagina:
            d = chiedi(pagina)
        hits = d.get("hits", [])
        righe.extend(parse_hit(h) for h in hits)
        print(f"  US pagina {pagina}: {len(hits)} titoli")
        pagina += 1
        if not hits:
            break
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump({"fonte": "nintendo_us", "url": URL_US, "data_lettura": time.strftime("%Y-%m-%d"),
               "righe": righe}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return righe
if __name__ == "__main__":
    r = scarica_tutto()
    print(f"scritti {len(r)} giochi US")

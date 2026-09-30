"""Catalogo Nintendo Europe: Solr aperto. Verificato 2026-09-30: numFound=19831, HAC=19202, BEE=631."""
import json, os, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from normalize import normalizza_titolo
URL_EU = "https://searching.nintendo-europe.com/en/select"
UA = "switch-price-checker/1.0 (uso personale)"
def costruisci_query(start=0, rows=500, fq='type:"game"'):
    """Filtro OBBLIGATORIO sulla console. Senza `playable_on_txt:(hac OR bee)` l'indice
    restituisce il catalogo di TUTTE le console Nintendo (Game Boy, DS, Wii U...) e il
    catalogo si riempie di piattaforme 'non-mappato-', che il gate giustamente rifiuta.
    Verificato 2026-09-30: hac=19202, bee=631."""
    params = [("q", "*"),
              ("fq", fq),
              ("fq", 'playable_on_txt:("hac" OR "bee")'),
              ("rows", str(rows)), ("start", str(start)), ("wt", "json"),
              ("fl", "title,system_names_txt,playable_on_txt,system_type,physical_version_b,"
                     "digital_version_b,image_url_sq_s,publisher,pretty_date_s,url,fs_id")]
    return URL_EU + "?" + urllib.parse.urlencode(params)
def _get(url, tentativi=3):
    for n in range(tentativi):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=45) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            if n == tentativi - 1:
                raise
            print(f"  retry {n+1}: {e}", file=sys.stderr)
            time.sleep(2 * (n + 1))
def piattaforma_da_doc(doc):
    """Convenzione Nintendo: 'hac' = Switch 1, 'bee' = Switch 2 (verificato sui facet)."""
    blob = " ".join(list(doc.get("playable_on_txt") or []) + list(doc.get("system_type") or []))
    flat = blob.replace("_", "")
    if "bee" in blob or "nintendoswitch2" in flat:
        return "nsw2"
    if "hac" in blob or "nintendoswitch" in flat:
        return "nsw1"
    return "non-mappato-" + normalizza_titolo(blob).replace(" ", "-")[:30]
def parse_doc(doc):
    titolo = (doc.get("title") or "").strip()
    piattaforma = piattaforma_da_doc(doc)
    types = " ".join(doc.get("system_type") or []).lower()
    url = doc.get("url") or ""
    return {
        "id": f"{piattaforma}:{normalizza_titolo(titolo).replace(' ', '-')}",
        "titolo": titolo,
        "titolo_norm": normalizza_titolo(titolo),
        "piattaforma": piattaforma,
        "cartuccia": ("gamecard" in types or "cartridg" in types),
        "physical_version_b": bool(doc.get("physical_version_b")),
        "digital_version_b": bool(doc.get("digital_version_b")),
        "boxart": doc.get("image_url_sq_s") or "",
        "publisher": doc.get("publisher") or "",
        "data_uscita": (doc.get("pretty_date_s") or "").strip(),
        "url_nintendo": ("https://www.nintendo.com" + url) if url.startswith("/") else url,
        "fs_id": doc.get("fs_id"),
    }
def scarica_tutto(rows=500, max_pagine=60, out="data/nintendo_eu.json"):
    giochi, start, pagina = [], 0, 0
    while pagina < max_pagine:
        d = _get(costruisci_query(start=start, rows=rows))
        docs = d["response"]["docs"]
        giochi.extend(parse_doc(x) for x in docs)
        num = d["response"]["numFound"]
        print(f"  EU pagina {pagina}: {start}->{start+len(docs)} (su {num})")
        start += len(docs)
        pagina += 1
        if not docs or start >= num:
            break
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump({"fonte": "nintendo_eu", "url": URL_EU, "data_lettura": time.strftime("%Y-%m-%d"),
               "righe": giochi}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return giochi
if __name__ == "__main__":
    g = scarica_tutto(rows=int(sys.argv[1]) if len(sys.argv) > 1 else 500)
    print(f"scritti {len(g)} giochi")

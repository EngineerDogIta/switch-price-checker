"""Barcode -> gioco. Rola Games (rivenditore, tabella pubblica) + Open Products Facts (ODbL).
Unica fonte di barcode esistente: nessun altro dataset open ha l'EAN (verificato 2026-09-30:
titledb, NX-DB, nswdb e No-Intro hanno title ID e seriali ma ZERO barcode).
Misurato 2026-09-30: 1983 righe totali -> ~472 con EAN valido (una pagina puo' cambiare)."""
import html, json, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from normalize import normalizza_titolo, normalizza_piattaforma, a_ean13
URL_ROLA = "https://www.rolagames.com/TitleListing.php"
URL_OPF = "https://world.openproductsfacts.org/api/v2/search"
UA = "switch-price-checker/1.0 (uso personale)"
_RIGA_ROLA = re.compile(r'<a href="/(\d{8,14})\.php"[^>]*>(.*?)</a>\s*\((\d{8,14})\)', re.S | re.I)
_CODA_PIATTAFORMA = re.compile(r"[\s\-–]*\b(NSW2|NSW|Nintendo\s+Switch\s*2|Nintendo\s+Switch)\b[\s\-–]*$", re.I)
def estrai_rola(pagina_html):
    """[(ean13, titolo_pulito, piattaforma)] solo per NSW/NSW2 con EAN valido. Scarta il resto."""
    out = []
    for _fs_id, titolo_raw, barcode_raw in _RIGA_ROLA.findall(pagina_html):
        titolo = html.unescape(re.sub(r"\s+", " ", titolo_raw)).strip()
        plat = normalizza_piattaforma(titolo)
        if plat not in ("nsw1", "nsw2"):
            continue
        ean = a_ean13(barcode_raw)          # scarta i malformati (P6)
        if not ean:
            continue
        out.append((ean, _CODA_PIATTAFORMA.sub("", titolo).strip(" -–"), plat))
    return out
def _get_text(url, tentativi=3):
    for n in range(tentativi):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception as e:
            if n == tentativi - 1:
                raise
            print(f"  retry {n+1}: {e}", file=sys.stderr)
            time.sleep(3 * (n + 1))
def scarica_opf(pages=6, page_size=100):
    """Open Products Facts, brand Nintendo. Verificato: brands_tags=nintendo -> 51 prodotti."""
    out = {}
    for p in range(1, pages + 1):
        url = URL_OPF + "?" + urllib.parse.urlencode(
            {"brands_tags": "nintendo", "page_size": page_size, "page": p,
             "fields": "code,product_name,brands"})
        try:
            d = json.loads(_get_text(url))
        except Exception as e:
            print(f"  OPF pagina {p} saltata: {e}", file=sys.stderr)
            break
        for prod in d.get("products", []):
            ean = a_ean13(prod.get("code") or "")
            nome = (prod.get("product_name") or "").strip()
            if ean and nome:
                out[ean] = {"titolo": nome, "piattaforma": "da_risolvere"}
        if p * page_size >= d.get("count", 0):
            break
    return out
def leggi_cex():
    """EAN europei da CeX Italia (scripts/fetch_cex.py).

    Perche' serve: Rola Games e' un rivenditore AMERICANO. Su 82 barcode Nintendo
    del catalogo, 58 hanno il prefisso USA (0045496 5xxxxx) e solo 3 quello europeo
    (0045496 4xxxxx), quindi le scatole comprate in Italia non vengono riconosciute.
    Su CeX il barcode E' l'identificativo prodotto, con origin IT.
    """
    percorso = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "data", "fonti", "cex.json")
    if not os.path.exists(percorso):
        return []
    out = []
    for r in json.load(open(percorso, encoding="utf-8"))["righe"]:
        out.append({"ean": r["ean"], "titolo": r["titolo"], "titolo_norm": r["titolo_norm"],
                    "piattaforma": r.get("piattaforma", "nsw1"), "fonte": "cex_it",
                    "fonte_url": "https://it.webuy.com", "data_lettura": r["data_lettura"]})
    return out
def costruisci(out="data/fonti/barcode.json"):
    righe = []
    for ean, titolo, plat in estrai_rola(_get_text(URL_ROLA)):
        righe.append({"ean": ean, "titolo": titolo, "titolo_norm": normalizza_titolo(titolo),
                      "piattaforma": plat, "fonte": "rolagames",
                      "fonte_url": URL_ROLA, "data_lettura": time.strftime("%Y-%m-%d")})
    visti = {r["ean"] for r in righe}
    for ean, v in scarica_opf().items():
        if ean in visti:
            continue
        righe.append({"ean": ean, "titolo": v["titolo"], "titolo_norm": normalizza_titolo(v["titolo"]),
                      "piattaforma": "da_risolvere", "fonte": "openproductsfacts",
                      "fonte_url": URL_OPF, "data_lettura": time.strftime("%Y-%m-%d")})
        visti.add(ean)
    # Gli EAN europei vengono da CeX: senza questo, rigenerare i barcode cancellerebbe
    # l'arricchimento europeo, perche' questo file viene sovrascritto ogni volta.
    cex = leggi_cex()
    for r in cex:
        if r["ean"] not in visti:
            righe.append(r)
            visti.add(r["ean"])
    print(f"  barcode: {len(righe)} totali | di cui europei da CeX: {len(cex)}")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump({"righe": righe, "totale": len(righe)}, open(out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    return righe
if __name__ == "__main__":
    r = costruisci()
    print(f"barcode totali {len(r)}  nsw1={sum(1 for x in r if x['piattaforma']=='nsw1')}  "
          f"nsw2={sum(1 for x in r if x['piattaforma']=='nsw2')}")

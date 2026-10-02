#!/usr/bin/env python3
"""Cambio EUR/USD/GBP per convertire i prezzi delle fonti estere.

PERCHE' ESISTE QUESTO FILE. Le fonti di prezzo non sono tutte in euro: CeX UK vende in
sterline. L'app deve poter mostrare l'equivalente in euro, ma e' **offline-first** per
progetto (funziona in aereo, e in negozio il segnale spesso non c'e'): chiedere il tasso
al momento della visualizzazione sarebbe un requisito di rete, e senza rete il prezzo
sparirebbe.

Quindi il tasso si scarica **ORA**, al momento della rigenerazione dei dati, e si salva
nel canonico con la sua DATA e la sua FONTE. L'app converte in locale, in modo deterministico,
e accanto all'importo convertito puo' mostrare il cambio usato e il giorno. Un numero
senza il suo tasso e la sua data sarebbe indistinguibile da un prezzo in euro.

Scrive su data/fonti/cambi.json: NON e' la fonte di verita'. La fonte e'
data/canonico/riferimenti.json (sezione `cambio`).
"""
import json, os, sys, time
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(BASE, "data", "fonti", "cambi.json")

# L'API aperta della BCE: nessuna chiave, nessun limite, licenza riusabile.
# Restituisce i tassi con base EUR: 1 EUR = X valuta estera.
URL = "https://api.frankfurter.app/latest"
VALUTE = ("USD", "GBP")
FONTE = "frankfurter.app (tassi di riferimento BCE)"


def scarica(valute=VALUTE, timeout=30):
    """-> {valuta: {'tasso': EUR per 1 unita' estera, 'data': iso, 'fonte': str}}

    L'API da' EUR -> X. Serve l'inverso: quanti EUR vale UNA unita' di X. Si divide,
    e si tiene il tasso INVERSO perche' e' quello che serve a convertire un prezzo
    estero in euro: eur = prezzo * tasso.
    """
    q = URL + "?from=EUR&to=" + ",".join(valute)
    req = urllib.request.Request(q, headers={"User-Agent": "switch-price-checker"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.loads(r.read().decode())
    data = d.get("date") or time.strftime("%Y-%m-%d")
    tassi = d.get("rates") or {}
    out = {}
    for v in valute:
        eur_x = tassi.get(v)
        if not eur_x:
            continue
        out[v] = {"tasso": round(1.0 / float(eur_x), 6), "data": data, "fonte": FONTE}
    return {"generato": time.strftime("%Y-%m-%dT%H:%M:%S"), "fonte": FONTE, "righe": out}


def main():
    try:
        d = scarica()
    except Exception as e:
        # Un fallimento di rete non deve rompere la pipeline: senza tassi la conversione
        # si limita a non avvenire, e il prezzo estero resta mostrato nella sua valuta.
        print(f"  cambio: NON scaricato ({type(e).__name__}: {e})", file=sys.stderr)
        return 1
    os.makedirs(os.path.dirname(DEST), exist_ok=True)
    with open(DEST, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print(f"  cambio: {len(d['righe'])} valute in {DEST} (tassi del {list(d['righe'].values())[0]['data']})")
    for v, x in d["righe"].items():
        print(f"    1 {v} = {x['tasso']:.6f} EUR")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Statistiche dall'usato Vinted. Non e' un listino: e' una distribuzione, e si dichiara come tale."""
import json, os, statistics, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from normalize import normalizza_titolo
VINTED_SRC = os.environ.get(
    "VINTED_SRC",
    os.path.expanduser("~/hermes_workspace/compravendita/vinted/occasioni-switch/"
                       "vinted_switch_deals.json"))
MIN_COMPARABILI = 3
def mediana(valori):
    """Mediana robusta. None su lista vuota (mai 0)."""
    puliti = [float(v) for v in valori if isinstance(v, (int, float)) and v > 0]
    return None if not puliti else float(statistics.median(puliti))
def statistiche(valori):
    """None sotto MIN_COMPARABILI: due annunci non fanno un mercato."""
    puliti = [float(v) for v in valori if isinstance(v, (int, float)) and v > 0]
    if len(puliti) < MIN_COMPARABILI:
        return None
    return {"tipo": "usato_mediano", "valore": round(float(statistics.median(puliti)), 2),
            "n": len(puliti), "fonte": "vinted_switch_deals",
            "data_lettura": time.strftime("%Y-%m-%d"),
            "etichetta": f"usato mediano su {len(puliti)} annunci Vinted"}
def _prezzo_da_annuncio(a):
    for chiave in ("prezzo", "price", "prezzo_totale", "total_price", "amount"):
        v = a.get(chiave)
        if isinstance(v, (int, float)) and v > 0:
            return float(v)
    return None
def raccogli(src=VINTED_SRC, out="data/fonti/vinted.json"):
    """{titolo_norm: [prezzi]} -> una statistica per titolo con >= 3 comparabili."""
    if not os.path.exists(src):
        print(f"  ATTENZIONE: {src} assente, nessuna statistica usato", file=sys.stderr)
        json.dump({"righe": []}, open(out, "w", encoding="utf-8"))
        return []
    d = json.load(open(src, encoding="utf-8"))
    annunci = d if isinstance(d, list) else (d.get("annunci") or d.get("righe") or d.get("deals") or [])
    per_titolo = {}
    for a in annunci:
        if not isinstance(a, dict):
            continue
        t = a.get("titolo") or a.get("title") or a.get("nome") or ""
        p = _prezzo_da_annuncio(a)
        if t and p:
            per_titolo.setdefault(normalizza_titolo(t), []).append(p)
    righe = []
    for tn, prezzi in per_titolo.items():
        s = statistiche(prezzi)
        if s:
            righe.append(dict(s, titolo_norm=tn))
    json.dump({"righe": righe, "totale": len(righe)}, open(out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    return righe
if __name__ == "__main__":
    righe = raccogli()
    print(f"titoli con usato mediano pubblicabile (>= {MIN_COMPARABILI} comparabili): {len(righe)}")

"""DB -> data/catalogo.json. Riproduce il contratto che app.js legge (vedi piano §5).
Nessun derivato e' salvato: ancora* si ricalcola qui, in un solo punto."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db import apri, chiudi, DB
from prezzo import media_listini_fisici
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(BASE, "data", "catalogo.json")

def etichetta(tipo, n, fonte):
    if tipo == "listino_fisico":   return "listino cartuccia"
    if tipo == "listino_digitale": return "listino eShop (edizione digitale)"
    if tipo == "minimo_negozio_oggi":
        k = n or 1
        return f"minimo in negozio oggi ({k} offert{'a' if k == 1 else 'e'})"
    if tipo == "usato_negozio":    return "Vendita usato"
    if tipo == "acquisto_contanti":return "Acquisto contanti"
    if tipo == "permuta":          return "Permuta"
    if tipo == "usato_mediano":
        return f"usato mediano su {n} annunci Vinted"
    return tipo.replace("_", " ")          # tipo nuovo: non rompe la resa


def esporta(c):
    cost = {r["chiave"]: json.loads(r["valore"]) for r in c.execute("SELECT chiave,valore FROM costante")}
    ancore = {k: cost[k] for k in ("tolleranza","soglia_eur","soglia_dispersione","min_comparabili_usato")
              if k in cost}
    for k in ("nota_tolleranza","nota_soglia_eur","nota_ancora"):
        if k in cost: ancore[k] = cost[k]
    # I tassi di cambio sono DATI per l'app: le permettono di convertire in euro i prezzi
    # di fonti estere (CeX UK vende in sterline) SENZA rete, che e' il vincolo del progetto.
    # Ogni tasso porta la sua data: un importo convertito con un cambio vecchio non e' lo
    # stesso numero di un importo in euro, e l'app deve poterlo dire.
    cambi = {r["valuta"]: {"tasso": r["tasso"], "data": r["data_lettura"], "fonte": r["fonte"]}
             for r in c.execute("SELECT valuta,tasso,fonte,data_lettura FROM cambio ORDER BY valuta")}
    righe = []
    for g in c.execute("SELECT * FROM gioco ORDER BY rowid"):
        oss = list(c.execute("SELECT tipo,valore,valuta,fonte,data_lettura,n FROM osservazione"
                             " WHERE gioco_uid=? ORDER BY tipo,data_lettura", (g["uid"],)))
        listini = [{"tipo": o["tipo"], "valore": o["valore"], "valuta": o["valuta"] or "EUR",
                    "fonte": o["fonte"], "data_lettura": o["data_lettura"],
                    "etichetta": etichetta(o["tipo"], o["n"], o["fonte"])}
                   for o in oss if o["tipo"].startswith("listino_")]
        stat = [{"tipo": o["tipo"], "valore": o["valore"], "valuta": o["valuta"] or "EUR",
                 "n": o["n"], "fonte": o["fonte"], "data_lettura": o["data_lettura"],
                 "etichetta": etichetta(o["tipo"], o["n"], o["fonte"])}
                for o in oss if not o["tipo"].startswith("listino_")]
        m = media_listini_fisici(listini)          # stessa funzione che usa il gate: una sola verita'
        righe.append({
            "id": g["uid"], "titolo": g["titolo"], "titolo_norm": g["titolo_norm"],
            "piattaforma": g["piattaforma"], "cartuccia": g["supporto"] == "cartuccia",
            "publisher": g["editore"], "data_uscita": g["data_uscita"] or "",
            "boxart": g["boxart"], "barcode": [r["ean13"] for r in c.execute(
                "SELECT ean13 FROM codice_a_barre WHERE gioco_uid=? ORDER BY ean13", (g["uid"],))],
            "listini": listini, "statistiche": stat,
            "ancora": m["ancora"], "ancora_tipo": "listino_medio", "ancora_n_listini": m["n"],
            "ancora_valuta": m.get("valuta") or "EUR",
            "ancora_fonte_unica": len({l["fonte"] for l in listini if l["tipo"] == "listino_fisico"}) == 1,
            "ancora_dispersione": m["dispersione"], "ancora_incerta": bool(m["incerta"]),
            "note": "", "cart_id": g["cart_id"], "codice_gioco": g["codice_nintendo"],
            "numero_catalogo": g["numero_catalogo"], "edizione": g["edizione"],
            "edizione_limitata": bool(g["edizione_limitata"]), "regione_edizione": g["regione_edizione"],
            "tirature": [[r["tipo"], r["quantita"]] for r in c.execute(
                "SELECT tipo,quantita FROM tiratura WHERE gioco_uid=?", (g["uid"],))],
        })
    out = {"generato": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
           "data_lettura": cost.get("data_lettura") or __import__("datetime").date.today().isoformat(),
           "ancore": ancore, "cambi": cambi, "righe": righe}
    txt = json.dumps(out, ensure_ascii=False, indent=1)
    if "</script>" in txt: raise SystemExit("payload con '</script>': romperebbe l'HTML")
    open(DEST, "w", encoding="utf-8").write(txt)
    return righe


def main(percorso=DB):
    print(f"DB: {percorso}")
    c = apri(percorso)
    righe = esporta(c)
    # chiudi() consolida il WAL: l'esportatore e' l'ultimo che tocca il DB nella pipeline,
    # ed e' il punto in cui il file tracciato deve coincidere con quello su disco.
    chiudi(c)
    print(f"  scritto {DEST}: {len(righe)} righe")
    print(f"  ancora: {sum(1 for r in righe if r['ancora'] is not None)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

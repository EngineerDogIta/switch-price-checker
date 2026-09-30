"""Orchestratore: fonti grezze -> data/catalogo.json. Solo stdlib."""
import json, os, sys, time
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
from join import unisci
def carica(nome, default=None):
    p = os.path.join(BASE, "data", nome)
    if not os.path.exists(p):
        print(f"  ATTENZIONE: {nome} assente, uso vuoto", file=sys.stderr)
        return default if default is not None else {"righe": []}
    return json.load(open(p, encoding="utf-8"))
def main():
    eu = carica("nintendo_eu.json")["righe"]
    us = carica("nintendo_us.json")["righe"]
    deku = carica("deku.json")["righe"]
    barcode = carica("barcode.json")["righe"]
    vinted = carica("vinted.json")["righe"]
    ancore = carica("ancore.json", {"tolleranza": 0.15, "soglia_eur": 5.0})
    catalogo = unisci(eu, us, deku, barcode, vinted, ancore)
    for g in catalogo:
        g["cartuccia"] = bool(g.get("cartuccia"))

    # DECISIONE DELL'UTENTE: solo edizione fisica con cartuccia.
    # Senza questo filtro il catalogo e' ~23600 titoli (in gran parte solo digitali) e il
    # 95% resta senza prezzo, perche' i listini Deku coprono i fisici. Un gioco entra se
    # e' marcatto cartuccia/edizione fisica OPPURE se ha un barcode o un listino fisico.
    def fisico(g):
        return (g.get("cartuccia") or g.get("barcode")
                or any(l["tipo"] == "listino_fisico" for l in g.get("listini", [])))

    totale = len(catalogo)
    catalogo = [g for g in catalogo if fisico(g)]

    out = os.path.join(BASE, "data", "catalogo.json")
    json.dump({"generato": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "data_lettura": time.strftime("%Y-%m-%d"),
               "ancore": ancore, "righe": catalogo},
              open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    n = len(catalogo)
    con_ancora = sum(1 for g in catalogo if g["ancora"] is not None)
    con_bc = sum(1 for g in catalogo if g["barcode"])
    incerte = sum(1 for g in catalogo if g["ancora_incerta"])
    senza_listino = sum(1 for g in catalogo if not g["listini"])
    print(f"catalogo: {n} giochi fisici -> {out}  (scartati {totale - n} solo-digitali)")
    print(f"  con ancora: {con_ancora} ({100.0*con_ancora/n:.1f}%)")
    print(f"  con barcode: {con_bc} ({100.0*con_bc/n:.1f}%)")
    print(f"  ancore incerte (listini divergenti >20%): {incerte}")
    print(f"  senza alcun listino (ancora=None): {senza_listino}")
    print(f"  nsw1={sum(1 for g in catalogo if g['piattaforma']=='nsw1')} "
          f"nsw2={sum(1 for g in catalogo if g['piattaforma']=='nsw2')}")
if __name__ == "__main__":
    main()

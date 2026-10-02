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


def extra(campo):
    """Una chiave di `gioco.extra_json`, o None. UNICA lettura: `extra_json` e' testo e un
    valore corrotto non deve far cadere l'export (un `json.loads` nudo solleverebbe)."""
    if not campo:
        return None
    try:
        return (json.loads(campo) or {}).get("dato")
    except (ValueError, TypeError):
        return None


def valore_extra(campo, chiave):
    """Una chiave qualsiasi di `extra_json` (es. `cart_id_grezzo`), o None.

    PERCHE' NON E' UNA COLONNA. Questi campi vivono in `extra_json` per la scelta dello
    schema (YAGNI): sono rari e non interrogati. Ma erano anche ILLEGGIBILI — conservati
    nel DB e assenti dal payload — e un dato che nessuno puo' leggere non e' un dato.
    """
    if not campo:
        return None
    try:
        return (json.loads(campo) or {}).get(chiave)
    except (ValueError, TypeError):
        return None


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
            # L'ANAGRAFICA DEL GIOCO. Quattro informazioni che il DB aveva e il payload
            # scartava in silenzio (regola di scripts/build.py: le chiavi sono esplicite).
            # Ognuna si dichiara ASSENTE quando non c'e': mai un valore inventato.
            #   url_nintendo    la scheda ufficiale: un FATTO verificabile, non una stringa
            #                   da citare (manca su 832 giochi su 3115)
            #   stato_identita / identita_chiave  DA COSA il gioco e' identificato (codice,
            #                   EAN, o titolo provvisorio): dice quanto fidarsi dell'aggancio
            #   provenienza     da dove viene un prezzo importato da un overlay (lo slug
            #                   della fonte): senza, il numero non si puo' risalire
            #   cart_id_grezzo  il valore originale di un `cart_id` che NON era un codice
            #                   (un nome di editore, 47 giochi): il dato era conservato e
            #                   invisibile
            "url_nintendo": g["url_nintendo"],
            "stato_identita": g["stato_identita"], "identita_chiave": g["identita_chiave"],
            "provenienza": extra(g["extra_json"]),
            "cart_id_grezzo": valore_extra(g["extra_json"], "cart_id_grezzo"),
            "numero_catalogo": g["numero_catalogo"], "edizione": g["edizione"],
            "edizione_limitata": bool(g["edizione_limitata"]), "regione_edizione": g["regione_edizione"],
            "tirature": [[r["tipo"], r["quantita"]] for r in c.execute(
                "SELECT tipo,quantita FROM tiratura WHERE gioco_uid=?", (g["uid"],))],
            # La REGIONE DELL'ETICHETTA: il suffisso del `cart_id` (EUR/USA/JPN/...).
            # E' un fatto della scatola, non un'opinione: si ricava dal `cart_id`, non
            # si deduce dal titolo. `None` quando il `cart_id` manca (563 giochi) e
            # l'app lo dichiara assente invece di inventarlo.
            "regione_cartuccia": (g["cart_id"] or "").rsplit("-", 1)[-1] if g["cart_id"] else None,
            "uscite_regionali": uscite_di(c, g["cart_id"]),
        })
    out = {"generato": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
           "data_lettura": cost.get("data_lettura") or __import__("datetime").date.today().isoformat(),
           "ancore": ancore, "cambi": cambi, "righe": righe}
    txt = json.dumps(out, ensure_ascii=False, indent=1)
    if "</script>" in txt: raise SystemExit("payload con '</script>': romperebbe l'HTML")
    open(DEST, "w", encoding="utf-8").write(txt)
    return righe


def uscite_di(c, cart_id):
    """Le uscite regionali che condividono il CODICE BASE del `cart_id` del gioco.

    Perche' il codice base e non il `cart_id` intero: l'utente vuole vedere le
    VARIANTI DI REGIONE dello stesso gioco. Minecraft e' LA-H-AEUCA-EUR (EU e AUS),
    -JPN (JP e KOR) e -USA (US): filtrare sul `cart_id` intero mostrerebbe una regione
    sola e le altre tre sparirebbero.

    `regione` e' la REGIONE DELL'ETICHETTA (dove e' stampata la confezione), NON il
    paese di vendita: `LA-H-<CODICE>-EUR` copre l'Unione Europea E l'Australia
    (misurato: le uscite AUS hanno quasi sempre lo stesso `cart_id` delle EU). Per
    questo l'app non scrive mai «italiana» o «spagnola»: le uscite IT nella fonte
    sono 0.
    """
    if not cart_id or "-" not in cart_id:
        return []
    # Il `cart_id` ha QUATTRO parti: `LA-H-<CODICE>-<REGIONE>` (es. LA-H-AEUCA-EUR).
    # Il codice base e' tutto tranne l'ULTIMA parte. Sbagliarlo (prendendo le prime
    # due) da' `LA-H`, che come prefisso matcha OGNI uscita della tabella: e' successo,
    # e il payload e' esploso a 1,9 GB con 3527 uscite su ogni gioco.
    base = cart_id.rsplit("-", 1)[0]
    return [
        {"regione": r["regione"], "cart_id": r["cart_id"], "edizione": r["edizione"],
         "numero_lp": r["numero_lp"], "stato": r["stato"], "data_uscita": r["data_uscita"],
         "fonte": r["fonte"], "data_lettura": r["data_lettura"]}
        for r in c.execute(
            """SELECT regione, cart_id, edizione, numero_lp, stato, data_uscita,
                      fonte, data_lettura
                 FROM uscita_regionale
                WHERE cart_id LIKE ? || '-%' ESCAPE '\\'
                ORDER BY regione, edizione""", (base.replace("%", "\\%").replace("_", "\\_"),))
    ]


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

"""Legge le USCITE FISICHE REGIONALI dal DB di nswitch-db. READ-ONLY, sempre.

PERCHE' ESISTE. nswitch-db e' il catalogo curato dall'utente: e' l'unica fonte che sa
DI QUALE REGIONE E' L'ETICHETTA di una scatola (`cart_id` = LA-H-<CODICE>-<REGIONE>) e
quali varianti regionali esistono per lo stesso gioco. Il nostro catalogo sa il prezzo,
non l'etichetta: i due si agganciano per `cart_id`, con una join misurata del 100%.

COSA NON SI PORTA. Solo i campi ad alta copertura. I campi dei GIOCHI di nswitch-db
(descrizione, giocatori_max_locale, dimensioni_dati_gb, linguaggio_interfaccia) sono
NULL al ~99% (misurato: 27 su 4628) e non si promettono. Il barcode NON esiste in
nswitch-db: l'EAN resta un dato del nostro catalogo.

IL PATH E' CAMBIATO ed e' configurabile: `NSWITCH_DB` lo sovrascrive. Il repository
dell'utente e' in riordino, quindi il percorso non si scrive a mano nel codice.
"""
import json
import os
import sqlite3
import sys
import time

NSWITCH_DB = os.environ.get(
    "NSWITCH_DB",
    os.path.expanduser("~/hermes_workspace/projects/nswitch-db/data/catalogo.db"))

# La colonna del supporto si chiama `tipo`, non `nome` (il piano diceva `nome`:
# misurato, `tipologie_supporto` ha `id_supporto, tipo, descrizione`).
QUERY = """
SELECT u.cart_id,
       r.codice          AS regione,
       u.edizione_info   AS edizione,
       u.numero_lp,
       u.stato,
       ts.tipo           AS supporto,
       u.solo_ciab,
       u.data_uscita,
       p.nome            AS publisher,
       u.chiave_naturale
  FROM uscite_fisiche u
  JOIN regioni r             ON r.id_regione = u.id_regione
  JOIN tipologie_supporto ts ON ts.id_supporto = u.id_supporto
  LEFT JOIN publishers p     ON p.id_pub = u.id_pub
 WHERE u.cart_id IS NOT NULL AND u.cart_id <> ''
   AND ts.tipo = 'Cartuccia fisica'
   AND (u.solo_ciab IS NULL OR u.solo_ciab = 0)
 ORDER BY u.cart_id, r.codice, u.chiave_naturale
"""


BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(BASE, "data", "fonti", "nswitch_uscite.json")


def leggi(db_path=NSWITCH_DB):
    """Apre in sola lettura con URI mode=ro, come fetch_deku.py: la fonte e' di un
    altro progetto e non si tocca mai.

    Il filtro a monte e' la difesa del vincolo «solo versioni fisiche»: le righe
    `Codice in scatola (CIAB)` sono scatole SENZA cartuccia (448 nel DB completo) e
    `solo_ciab = 1` le marca. Sui NOSTRI cart_id il filtro oggi non toglie nulla
    (misurato: 3527/3527 «Cartuccia fisica», 3527 solo_ciab NULL) — e' la difesa per
    il domani, quando la fonte crescera'.

    `data_sources` NON si legge: tutte le 10843 righe della fonte hanno
    `id_source = 5` (NSCollectors) — sarebbe la stessa stringa su ogni riga e non
    direbbe nulla sulla singola uscita. La provenienza la dichiara il file stesso
    (`fonte: "nswitch_db"`) e ogni riga porta la sua `chiave_naturale`.
    """
    con = sqlite3.connect("file:" + db_path + "?mode=ro", uri=True)
    try:
        con.row_factory = sqlite3.Row
        rows = con.execute(QUERY).fetchall()
    finally:
        con.close()
    oggi = time.strftime("%Y-%m-%d")
    out = []
    for r in rows:
        out.append({
            "cart_id": r["cart_id"],
            "regione": r["regione"],
            "edizione": r["edizione"],
            "numero_lp": r["numero_lp"],
            "stato": r["stato"],
            "supporto": r["supporto"],
            "data_uscita": r["data_uscita"],
            "publisher": r["publisher"],
            "chiave_naturale": r["chiave_naturale"],
            "fonte": "nswitch_db",
            "data_lettura": oggi,
        })
    return out


if __name__ == "__main__":
    righe = leggi()
    with open(DEST, "w", encoding="utf-8") as f:
        json.dump({"generato": time.strftime("%Y-%m-%dT%H:%M:%S"),
                   "fonte": "nswitch_db (uscite fisiche regionali, dati curati)",
                   "righe": righe}, f, ensure_ascii=False, separators=(",", ":"))
    # La fonte si cattura INTERA (come `deku.json`: 1433 giochi dalla fonte, 1140
    # agganciati al catalogo): il filtro per i nostri cart_id lo fa il join in
    # esporta.py. Filtrare qui legherebbe il file allo stato del catalogo, e un gioco
    # aggiunto domani non troverebbe la sua uscita regionale senza un nuovo fetch.
    print(f"scritte {len(righe)} uscite in {DEST}")

"""Importa i JSON raccolti nel DB. Ogni fase e' tracciata in import_fase e ripartibile."""
import hashlib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db import apri, chiudi, DB
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATI = os.path.join(BASE, "data")

FONTI = [
    ("deku_deals",          "deku_deals",     "listino",     "https://www.nintendo.it/",  None),
    ("cex_it",              "CeX Italia",     "statistica",  "https://it.webuy.com/",     None),
    ("vinted_switch_deals", "Vinted",         "statistica",  "https://www.vinted.it/",    None),
    ("nscollectors",        "r/NSCollectors", "censimento",  None,                        None),
    ("cataloghi",           "Cataloghi",      "catalogo",    None,                        None),
    ("cambi",               "Cambio BCE",     "cambio",      "https://frankfurter.app/",  None),
    ("nswitch_db",          "nswitch-db",     "catalogo",    None,                        None),
]

# Campi di nintendo_eu.json non mappati su colonne: entrano in gioco.extra_json (YAGNI schema).
EXTRA = ("fs_id", "physical_version_b", "digital_version_b", "cartuccia", "url_nintendo")


def iso_data(v):
    """gg/mm/aaaa -> aaaa-mm-gg; ISO resta; anno nudo resta; TBD/vuoto/ignoto -> None."""
    s = (v or "").strip()
    if not s: return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s): return s
    if re.fullmatch(r"\d{4}", s): return s
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m:
        g, me, a = m.groups()
        return f"{a}-{int(me):02d}-{int(g):02d}"
    return None


def ean13_ok(codice):
    return bool(re.fullmatch(r"\d{13}", codice or ""))


def uid_da(piattaforma, codici, eans, titolo_norm, disambigua=None):
    """Identita' STABILE dell'USCITA. Vedi D1 e D8.

    `codici` e' una lista ordinata di candidati, dal piu' affidabile: il codice da
    `codice_gioco`, poi quello ricavato dal `cart_id`. Il primo valido vince.
    L'ultima spiaggia e' `tmp:<titolo_norm>`: NON un segnaposto fisso, o 398 righe
    collassano in un gioco solo (misurato: da 2911 giochi a 2513).
    """
    for cod in codici or []:
        cod = (cod or "").strip().upper()
        if re.fullmatch(r"[A-Z0-9]{4,6}", cod):
            return f"{piattaforma}:{cod}:{disambigua}" if disambigua else f"{piattaforma}:{cod}"
    for e in eans or []:
        if ean13_ok(e):
            return f"{piattaforma}:ean:{e}"
    return f"{piattaforma}:tmp:{titolo_norm}"


def codice_da_cart_id(cart_id):
    """'LA-H-AABQA-EUR' -> 'AABQA'. None se il campo non e' un codice (45 righe hanno un editore)."""
    m = re.fullmatch(r"LA-H-([A-Z0-9]{4,6})-[A-Z0-9]+", (cart_id or "").strip())
    return m.group(1) if m else None


def chiave_da_uid(uid):
    """Per la colonna identita_chiave. Distingue una chiave forte da un titolo di ripiego."""
    coda = uid.split(":", 1)[1]
    if coda.startswith("tmp:"): return "provvisoria"
    if coda.startswith("ean:"): return "ean"
    return "codice+data" if coda.count(":") >= 1 else "codice"


def dettagli_nscollectors(c, uid):
    """edizione / limitata / tirature del censimento fisico, indicizzate per codice cartuccia."""
    global _NSC
    if "_NSC" not in globals():
        p = os.path.join(DATI, "fonti", "nscollectors.json")
        if not os.path.exists(p):
            _NSC = {}
        else:
            idx = {}
            with open(p, encoding="utf-8") as f:
                for r in json.load(f)["righe"]:
                    cod = (r.get("codice_gioco") or "").strip().upper()
                    if cod: idx[cod] = r
            _NSC = idx
    cod = None
    if uid.startswith(tuple(f"{p}:" for p in ("nsw1", "nsw2"))) and ":ean:" not in uid and ":tmp:" not in uid:
        cod = uid.split(":", 1)[1].split(":")[0]     # regge anche uid con la disambiguazione (codice:data)
    r = _NSC.get(cod) if cod else None
    if not r:
        return None, False, []
    return r.get("edizione") or None, bool(r.get("edizione_limitata")), (r.get("tirature") or [])


def salva_osservazione(c, uid, tipo, valore, fonte, data_lettura, n=None):
    """Registra un'osservazione: se esiste gia' per (gioco,tipo,fonte), la SOSTITUISCE.

    Perche' non `INSERT OR IGNORE`: quella non sa aggiornare. Con la chiave vecchia
    (che conteneva `valore`) scartava in silenzio il valore nuovo se coincideva con una
    riga esistente, e ne creava una seconda quando differiva — misurato: `1-2-Switch` con
    49,99 E 53,32, cifra di testa 51,66 EUR, un prezzo che non esiste in nessun listino.

    Il valore superato non si perde: il trigger `tr_osservazione_archivia` lo sposta in
    `osservazione_storico`. Una lettura NUOVA senza valore non cancella un prezzo valido
    (principio preso da pokecollector: non si sovrascrive un prezzo buono con un vuoto).
    """
    if valore is None:
        c.execute("""INSERT OR IGNORE INTO osservazione(gioco_uid,tipo,valore,valuta,fonte,data_lettura,n)
                     VALUES(?,?,NULL,'EUR',?,?,?)""",
                  (uid, tipo, fonte, data_lettura, n))
        return
    c.execute("""INSERT INTO osservazione(gioco_uid,tipo,valore,valuta,fonte,data_lettura,n)
                 VALUES(?,?,?,'EUR',?,?,?)
                 ON CONFLICT(gioco_uid,tipo,fonte) DO UPDATE SET
                   valore       = excluded.valore,
                   data_lettura = excluded.data_lettura,
                   n            = excluded.n""",
              (uid, tipo, valore, fonte, data_lettura, n))


def carica_catalogo(c):
    with open(os.path.join(DATI, "catalogo-grezzo.json"), encoding="utf-8") as f:
        righe = json.load(f)["righe"]
    for f in FONTI:
        c.execute("INSERT OR IGNORE INTO fonte(fonte_id,nome,tipo,url,licenza) VALUES(?,?,?,?,?)", f)
    c.execute("INSERT INTO import_run(iniziato_il,stato,fonte) VALUES(datetime('now'),'aperto','catalogo-grezzo.json')")
    run = c.execute("SELECT last_insert_rowid()").fetchone()[0]
    letti = scritti = 0
    visti, usati_uid = {}, set()   # codice -> data gia' usata; uid gia' emessi (D8)
    for r in righe:
        letti += 1
        eans = [e for e in (r.get("barcode") or []) if ean13_ok(e) and not e.startswith("978")]
        data = iso_data(r.get("data_uscita"))
        cod = (r.get("codice_gioco") or "").strip().upper()
        cod = cod if re.fullmatch(r"[A-Z0-9]{4,6}", cod) else None
        # il cart_id contiene il codice: recupera dove codice_gioco e' vuoto
        cod_cart = codice_da_cart_id(r.get("cart_id"))
        # se il codice e' gia' usato con un'ALTRA data, questa e' un'uscita diversa (D8)
        cod_eff = cod or cod_cart
        dis = data if (cod_eff and visti.get(cod_eff) and visti[cod_eff] != data) else None
        if cod_eff: visti.setdefault(cod_eff, data)
        uid = uid_da(r["piattaforma"], [cod, cod_cart], eans, r["titolo_norm"], dis)
        if uid in usati_uid:                      # stesso codice E stessa data: resta unico
            uid = f"{uid}:{hashlib.sha1(r['titolo_norm'].encode()).hexdigest()[:6]}"
        usati_uid.add(uid)
        cart, reg = None, None
        m = re.fullmatch(r"(LA-H-[A-Z0-9]+)-([A-Z0-9]+)", (r.get("cart_id") or "").strip())
        # cart_id conserva la forma COMPLETA 'LA-H-<codice>-<regione>': e' il dominio che lo
        # schema impone (CHECK cart_id GLOB 'LA-H-*-*') e che db.py health verifica. Il piano
        # scriveva m.group(1) ('LA-H-<codice>', senza regione), che il CHECK rifiuta.
        if m: cart, reg = m.group(0), m.group(2)
        num = r.get("numero_catalogo")
        if num in ("Standard", "", None): num = None
        edizione, limitata, tir = dettagli_nscollectors(c, uid)
        ex = {}
        if r.get("cart_id") and not cart:
            # 45 righe con un NOME DI EDITORE + 2 con due cart_id separati da ' / '
            # (47 totali): il valore originale va in extra_json, niente perdita di dati.
            ex["cart_id_grezzo"] = r["cart_id"]
        # LA PROVA di uscita fisica. Il fatto (`supporto`) e la sua evidenza viaggiano
        # insieme: senza la prova, `supporto='cartuccia'` e' una dichiarazione che nessuno
        # puo' verificare. Calcolata da `uscita_fisica()` in join.py, che pesa tutte le
        # fonti in ordine di forza (gamecard EU -> censimento -> barcode -> listino -> codice).
        if r.get("prova_fisico"):
            ex["prova_fisico"] = r["prova_fisico"]
        c.execute("""INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,editore,data_uscita,supporto,
                     codice_nintendo,cart_id,regione_cartuccia,numero_catalogo,edizione,edizione_limitata,
                     regione_edizione,boxart,stato_identita,identita_chiave,extra_json)
                     VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                     ON CONFLICT(uid) DO UPDATE SET
                       titolo=excluded.titolo, editore=COALESCE(excluded.editore,gioco.editore),
                       data_uscita=COALESCE(excluded.data_uscita,gioco.data_uscita),
                       cart_id=COALESCE(excluded.cart_id,gioco.cart_id),
                       regione_cartuccia=COALESCE(excluded.regione_cartuccia,gioco.regione_cartuccia),
                       numero_catalogo=COALESCE(excluded.numero_catalogo,gioco.numero_catalogo),
                       edizione=COALESCE(excluded.edizione,gioco.edizione),
                       boxart=COALESCE(excluded.boxart,gioco.boxart)""",
                  (uid, r["piattaforma"], r["titolo"], r["titolo_norm"], r.get("publisher"),
                   data, "cartuccia" if r.get("cartuccia") else "digitale",
                   cod, cart, reg, num, edizione, 1 if limitata else 0, r.get("regione_edizione"),
                   r.get("boxart"), "confermata" if (cod or eans) else "provvisoria",
                   chiave_da_uid(uid), json.dumps(ex, ensure_ascii=False)))
        for e in eans:
            c.execute("INSERT OR IGNORE INTO codice_a_barre(ean13,gioco_uid,fonte,data_lettura)"
                      " VALUES(?,?,'cataloghi',?)", (e, uid, r.get("data_lettura")))
        for o in (r.get("listini") or []):
            salva_osservazione(c, uid, o["tipo"], o.get("valore"), o["fonte"], o.get("data_lettura"))
        for s in (r.get("statistiche") or []):
            # NIENTE filtro su `titolo_norm`: le 15 voci che lo portano sono osservazioni
            # VERE (usato_mediano da vinted, col titolo_norm identico a quello del gioco).
            # Scartarle perdeva 15 osservazioni su dati corretti.
            salva_osservazione(c, uid, s["tipo"], s.get("valore"), s["fonte"],
                               s.get("data_lettura"), s.get("n"))
        for t, q in (tir or []):
            c.execute("INSERT OR REPLACE INTO tiratura(gioco_uid,tipo,quantita) VALUES(?,?,?)", (uid, t, q))
        c.execute("INSERT OR IGNORE INTO titolo_alt(gioco_uid,titolo) VALUES(?,?)", (uid, r["titolo_norm"]))
        scritti += 1
    c.execute("UPDATE import_run SET finito_il=datetime('now'), stato='ok' WHERE run_id=?", (run,))
    c.execute("INSERT INTO import_fase(run_id,fase,letti,scritti,scartati) VALUES(?,?,?,?,0)",
              (run, "catalogo-grezzo.json", letti, scritti))
    return letti, scritti


def arricchisci_nintendo(c):
    """Arricchisce i giochi con url_nintendo e i campi non mappati di nintendo_eu.json,
    agganciando per (piattaforma, titolo_norm): il dataset Nintendo NON ha il codice."""
    p = os.path.join(DATI, "nintendo_eu.json")
    if not os.path.exists(p):
        return 0
    with open(p, encoding="utf-8") as f:
        righe = json.load(f)["righe"]
    n = 0
    for r in righe:
        if r.get("piattaforma") not in ("nsw1", "nsw2"): continue
        row = c.execute("SELECT uid, extra_json FROM gioco WHERE piattaforma=? AND titolo_norm=?",
                        (r["piattaforma"], r["titolo_norm"])).fetchone()
        if not row: continue
        ex = json.loads(row["extra_json"] or "{}")
        for k in EXTRA:
            if r.get(k) is not None: ex[k] = r[k]
        c.execute("UPDATE gioco SET url_nintendo=COALESCE(url_nintendo,?), extra_json=? WHERE uid=?",
                  (r.get("url_nintendo"), json.dumps(ex, ensure_ascii=False), row["uid"]))
        n += 1
    return n


def carica_costanti(c):
    with open(os.path.join(DATI, "fonti", "ancore.json"), encoding="utf-8") as f:
        a = json.load(f)
    for k in ("tolleranza", "soglia_eur", "soglia_dispersione", "min_comparabili_usato"):
        c.execute("INSERT OR REPLACE INTO costante(chiave,valore,nota) VALUES(?,?,?)",
                  (k, json.dumps(a[k]), None))
    for k in ("nota_tolleranza", "nota_soglia_eur", "nota_ancora"):
        c.execute("INSERT OR REPLACE INTO costante(chiave,valore,nota) VALUES(?,?,NULL)",
                  (k, json.dumps(a.get(k))))


def carica_cambi(c):
    """I tassi di cambio nel DB, con la loro DATA e la loro FONTE.

    Il tasso serve all'app per convertire in euro i prezzi di fonti estere (CeX UK vende
    in sterline). L'app e' offline-first: non puo' chiedere il tasso al momento della
    visualizzazione. Si scarica alla rigenerazione dei dati e si salva qui, cosi' il
    numero convertito e' verificabile — accanto si mostra il cambio usato e il giorno.

    Se `cambi.json` manca (nessuna rete durante il fetch) l'import NON fallisce: senza
    tassi la conversione semplicemente non avviene, e il prezzo estero resta nella sua
    valuta invece di essere convertito con un tasso inventato.
    """
    p = os.path.join(DATI, "fonti", "cambi.json")
    if not os.path.exists(p):
        print("  cambi.json assente: esegui scripts/fetch_cambi.py per la conversione in euro")
        return 0
    with open(p, encoding="utf-8") as f:
        d = json.load(f)
    n = 0
    for valuta, x in (d.get("righe") or {}).items():
        if not x.get("tasso") or not x.get("data"):
            continue
        c.execute("INSERT INTO cambio(valuta,base,tasso,fonte,data_lettura)"
                  " VALUES(?,'EUR',?,?,?)"
                  " ON CONFLICT(valuta,base) DO UPDATE SET"
                  "   tasso=excluded.tasso, fonte=excluded.fonte, data_lettura=excluded.data_lettura",
                  (valuta, float(x["tasso"]), x.get("fonte") or "cambi", x["data"]))
        n += 1
    return n


def carica_uscite_nswitch(c):
    """Le uscite fisiche regionali da `data/fonti/nswitch_uscite.json` (F1a di F3).

    UPSERT sulla PK (cart_id, regione, chiave_naturale): la fonte puo' essere
    riletta quante volte si vuole senza duplicare, e una riga aggiornata a monte
    sostituisce quella vecchia invece di affiancarla. `fonte` e `data_lettura`
    viaggiano con la riga (la provenienza e' una dimensione).
    """
    percorso = os.path.join(DATI, "fonti", "nswitch_uscite.json")
    if not os.path.exists(percorso):
        print("  nswitch_uscite.json assente: salto l'import delle uscite regionali")
        return 0
    with open(percorso, encoding="utf-8") as f:
        dati = json.load(f)
    # SINCRONIZZAZIONE PER SOSTITUZIONE, non per accumulo. La fonte e' un'ISTANTANEA
    # (il DB di nswitch-db a una certa data), non un flusso di osservazioni con una
    # storia da conservare: `uscite_regionali` e' un fatto di catalogo, non un prezzo.
    # Con il solo UPSERT le righe che escono dalla fonte resterebbero — e' successo:
    # un primo import senza filtro aveva lasciato 5936 righe, e il conteggio leggeva
    # 9463 invece di 3527. Si cancellano SOLO le righe di questa fonte.
    c.execute("DELETE FROM uscita_regionale WHERE fonte = 'nswitch_db'")
    # SI CARICA LA FONTE INTERA, non solo cio' che si aggancia OGGI — e il costo e'
    # stato MISURATO, non stimato. Un filtro per i soli `cart_id` del catalogo
    # sembrava una economia: le 5936 righe su giochi che non abbiamo sarebbero "peso
    # morto in un file tracciato". Falso: la dimensione del DB e' IDENTICA (7,0 MB con
    # 3527 righe e con 9463 — il file e' dominato da `gioco` e `osservazione`), mentre
    # il filtro TOGLIE il dato a 1398 giochi su 2356 che hanno una variante regionale
    # diversa da EU/AUS. E senza le righe degli altri giochi il join per codice base
    # non trova le varianti -JPN / -USA dello STESSO gioco (Minecraft: AUS+EU senza,
    # AUS+EU+JP+KOR+US con).
    righe = dati.get("righe", [])
    n = 0
    for r in righe:
        c.execute(
            """INSERT INTO uscita_regionale
                 (cart_id, regione, edizione, numero_lp, stato, supporto,
                  data_uscita, publisher, chiave_naturale, fonte, data_lettura)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(cart_id, regione, chiave_naturale) DO UPDATE SET
                 edizione=excluded.edizione, numero_lp=excluded.numero_lp,
                 stato=excluded.stato, supporto=excluded.supporto,
                 data_uscita=excluded.data_uscita, publisher=excluded.publisher,
                 data_lettura=excluded.data_lettura""",
            (r["cart_id"], r["regione"], r.get("edizione"), r.get("numero_lp"),
             r["stato"], r["supporto"], r.get("data_uscita"), r.get("publisher"),
             r["chiave_naturale"], r.get("fonte") or "nswitch_db", r.get("data_lettura")))
        n += 1
    return n


def main(percorso=DB):
    print(f"DB: {percorso}")
    c = apri(percorso)
    letti, scritti = carica_catalogo(c)
    carica_costanti(c)
    n_cambi = carica_cambi(c)
    n_uscite = carica_uscite_nswitch(c)
    n = arricchisci_nintendo(c)
    # Le CORREZIONI MANUALI si applicano in coda: l'import riscrive cio' che le fonti
    # dicono, l'overlay decide l'ultima parola (vedi applica_modifiche.py). Applicarle
    # prima le farebbe cancellare dall'UPSERT dell'import.
    import applica_modifiche
    mod = applica_modifiche.applica(c)
    if mod["saltati"]:
        # Un overlay invalido non si ignora in silenzio: il gate della PR avrebbe
        # dovuto fermarlo prima, e se e' arrivato qui il catalogo NON va rigenerato.
        c.rollback()
        for percorso, problemi in mod["saltati"]:
            print(f"MODIFICA RIFIUTATA {percorso}")
            for m in problemi:
                print(f"  - {m}")
        print(f"{len(mod['saltati'])} overlay invalido/i: import annullato, DB invariato")
        chiudi(c)
        return 1
    c.commit()
    print(f"  catalogo-grezzo.json: letti {letti} · scritti {scritti}")
    print(f"  nintendo_eu.json: arricchiti {n}")
    print(f"  nswitch_uscite.json: uscite regionali {n_uscite}")
    print(f"  modifiche applicate: {mod['file']} overlay")
    if n_cambi:
        tassi = " · ".join(f"1 {r[0]} = {r[1]} EUR ({r[2]})" for r in c.execute(
            "SELECT valuta,tasso,data_lettura FROM cambio ORDER BY valuta"))
        print(f"  cambi: {tassi}")
    print(f"  gioco={c.execute('SELECT count(*) FROM gioco').fetchone()[0]}"
          f" osservazione={c.execute('SELECT count(*) FROM osservazione').fetchone()[0]}"
          f" barcode={c.execute('SELECT count(*) FROM codice_a_barre').fetchone()[0]}"
          f" uscita_regionale={c.execute('SELECT count(*) FROM uscita_regionale').fetchone()[0]}")
    # chiudi() e non c.close(): consolida il WAL nel file del DB, che e' quello TRACCIATO.
    # Senza, i dati scritti restano in un file che git non versiona e il DB del repository
    # resta indietro in silenzio (misurato: 5609 committate contro 5633 scritte).
    chiudi(c)
    return 0


if __name__ == "__main__":
    sys.exit(main())

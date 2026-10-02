"""Applica al DB gli overlay di correzione per-gioco (data/modifiche/*.json).

PERCHE' ESISTE, e perche' NON e' `importa.py`. Le fonti (deku, cex, nintendo) fanno
UPSERT su `gioco` e riscrivono cio' che l'utente corregge a mano: se una correzione
vivesse solo nel DB, il prossimo import la cancellerebbe. L'overlay e' la SORGENTE
testuale della correzione e si applica SEMPRE IN CODA all'import: cosi' l'ultima
parola spetta a chi ha corretto, e la correzione e' revisionabile come diff di testo
(il DB binario non lo e').

DETERMINISMO E IDEMPOTENZA. Gli overlay si applicano in ordine stabile (uid, poi nome
file). Ogni operazione e' un UPSERT o un INSERT OR IGNORE, quindi applicare due volte
lo stesso overlay porta allo stesso stato logico: e' la proprieta' che rende sicura la
rigenerazione da parte del bot (workflow `rigenera-db.yml`).

Il DB si tocca solo con `db.apri()/chiudi()`: senza il checkpoint del WAL il file
tracciato resterebbe indietro in silenzio (vedi la docstring di db.chiudi()).

Usage:
    applica_modifiche.py [--db db/catalogo.sqlite] [--cartella data/modifiche]
"""
import argparse, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db import apri, chiudi, DB
from importa import salva_osservazione
from normalize import normalizza_titolo
from verifica_modifica import elenca_file, verifica_overlay, contesto_dal_db, CARTELLA

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Colonne di `gioco` che un overlay puo' scrivere. L'uid non e' in elenco: e'
# l'identita' e non si cambia con una correzione. `titolo_norm` si ricalcola.
COLONNE_GIOCO = ("editore", "data_uscita", "supporto", "codice_nintendo", "cart_id",
                 "regione_cartuccia", "numero_catalogo", "edizione", "edizione_limitata",
                 "regione_edizione", "boxart", "url_nintendo", "stato_identita",
                 "identita_chiave")


def _valore_colonna(k, v):
    if k == "edizione_limitata":
        return 1 if v in (True, 1, "1") else 0
    return v


def _crea_gioco(c, uid, gioco):
    """Inserisce un gioco nuovo. Le colonne obbligatorie senza valore prendono un default
    coerente con lo schema: la correzione puo' completarle subito dopo con un UPDATE."""
    piattaforma = gioco["piattaforma"]
    titolo = gioco["titolo"]
    valori = {
        "uid": uid, "piattaforma": piattaforma, "titolo": titolo,
        "titolo_norm": normalizza_titolo(titolo),
        "supporto": gioco.get("supporto") or "cartuccia",
        "stato_identita": gioco.get("stato_identita") or "provvisoria",
        "identita_chiave": gioco.get("identita_chiave") or "provvisoria",
    }
    colonne = list(valori)
    c.execute(f"INSERT INTO gioco({','.join(colonne)}) VALUES({','.join('?' * len(colonne))})",
              [valori[k] for k in colonne])


def _aggiorna_gioco(c, uid, gioco):
    coppie = [(k, _valore_colonna(k, v)) for k, v in gioco.items() if k in COLONNE_GIOCO]
    if not coppie:
        return 0
    set_ = ", ".join(f"{k}=?" for k, _ in coppie)
    c.execute(f"UPDATE gioco SET {set_} WHERE uid=?", [v for _, v in coppie] + [uid])
    return len(coppie)


def _cart_id_del_gioco(c, uid):
    r = c.execute("SELECT cart_id FROM gioco WHERE uid=?", (uid,)).fetchone()
    return r[0] if r else None


def _rimuovi(c, uid):
    """Cancella un gioco e cio' che non cade per cascata.

    `osservazione`, `codice_a_barre`, `tiratura`, `titolo_alt` hanno ON DELETE CASCADE.
    `uscita_regionale` NO (la sua chiave e' il cart_id, non l'uid): va ripulita a mano,
    altrimenti restano in catalogo uscite regionali di un gioco che non esiste piu'."""
    cart = _cart_id_del_gioco(c, uid)
    if cart:
        c.execute("DELETE FROM uscita_regionale WHERE cart_id=?", (cart,))
    c.execute("DELETE FROM gioco WHERE uid=?", (uid,))


def applica(c, cartella=CARTELLA, solo=None):
    """Applica gli overlay a una connessione aperta. NON committa e NON chiude.

    Ritorna {"file": n, "osservazioni": n, "barcode": n, "rimossi": n, "saltati": [...]}.
    `solo` limita ai percorsi indicati (per i test). Valida ogni overlay PRIMA di
    applicarlo: un overlay invalido non deve lasciare il DB a meta'.
    """
    percorsi = list(solo) if solo is not None else elenca_file(cartella)
    uid_esistenti, fonti = contesto_dal_db_conn(c)
    # ordine deterministico: per uid, poi per nome file
    def chiave(percorso):
        try:
            with open(percorso, encoding="utf-8") as f:
                d = json.load(f)
            return (str(d.get("uid") or ""), os.path.basename(percorso))
        except (OSError, json.JSONDecodeError):
            return ("", os.path.basename(percorso))
    percorsi = sorted(percorsi, key=chiave)

    stats = {"file": 0, "osservazioni": 0, "barcode": 0, "rimossi": 0, "saltati": []}
    for percorso in percorsi:
        with open(percorso, encoding="utf-8") as f:
            dati = json.load(f)
        problemi = verifica_overlay(dati, uid_esistenti, fonti)
        if problemi:
            stats["saltati"].append((percorso, problemi))
            continue
        uid = dati["uid"]
        mod = dati["modifiche"]
        # `nuovo: true` = «crea se manca». Alla seconda applicazione (il bot rigira su un DB
        # che gia' contiene il gioco) il gioco NON si ricrea: l'INSERT violerebbe la PRIMARY KEY
        # su `uid` e farebbe fallire l'intero overlay, fermando la rigenerazione.
        if dati.get("nuovo") and uid not in uid_esistenti:
            _crea_gioco(c, uid, mod["gioco"])
            uid_esistenti.add(uid)
        if mod.get("gioco"):
            _aggiorna_gioco(c, uid, {k: v for k, v in mod["gioco"].items()
                                     if k not in ("piattaforma", "titolo")})
            if "titolo" in mod["gioco"] or "piattaforma" in mod["gioco"]:
                _aggiorna_titolo(c, uid, mod["gioco"])
            if mod["gioco"].get("prova_fisico"):
                _scrivi_prova_fisico(c, uid, mod["gioco"]["prova_fisico"])
        if mod.get("dato"):
            _scrivi_dato_fonte(c, uid, mod["dato"])
        # `titolo_alt` e' la tabella dei titoli alternativi (alias) di un gioco. `importa.py` la
        # popola per le righe di catalogo; un gioco CREATO da un overlay non ci passava, e
        # l'alias restava 0 per le 196 uscite nuove. La chiave e' (gioco_uid,titolo): INSERT OR
        # IGNORE, quindi e' idempotente come il resto dell'overlay.
        if dati.get("nuovo"):
            titolo = (mod.get("gioco") or {}).get("titolo")
            if titolo:
                c.execute("INSERT OR IGNORE INTO titolo_alt(gioco_uid,titolo) VALUES(?,?)",
                          (uid, normalizza_titolo(titolo)))
        for o in mod.get("osservazioni") or []:
            tipo = o["tipo"]
            fonte = o.get("fonte") or "manuale_prezzo"
            # UNA CORREZIONE VINCE SULLE FONTI. La chiave di `osservazione` e'
            # (gioco,tipo,fonte): senza questa cancellazione una lettura manuale
            # affiancherebbe quella della fonte, e l'export ne farebbe la MEDIA —
            # di nuovo un prezzo che non esiste (l'equivoco che la migrazione 0002
            # ha rimosso dentro la stessa fonte, ma che resta fra fonti diverse).
            # Chi corregge dichiara il valore giusto: le altre fonti per lo stesso
            # tipo lasciano il posto. Il valore superato non si perde: si archivia
            # in `osservazione_storico` DOPO la cancellazione (il trigger dello
            # storico rifiuta un valore che coincide ancora con la riga corrente).
            vecchi = list(c.execute(
                "SELECT valore,valuta,fonte,data_lettura,n FROM osservazione"
                " WHERE gioco_uid=? AND tipo=? AND fonte<>?", (uid, tipo, fonte)))
            c.execute("DELETE FROM osservazione WHERE gioco_uid=? AND tipo=? AND fonte<>?",
                      (uid, tipo, fonte))
            for v in vecchi:
                c.execute("INSERT OR IGNORE INTO osservazione_storico"
                          "(gioco_uid,tipo,valore,valuta,fonte,data_lettura,n)"
                          " VALUES(?,?,?,?,?,?,?)",
                          (uid, tipo, v["valore"], v["valuta"], v["fonte"],
                           v["data_lettura"], v["n"]))
            salva_osservazione(c, uid, tipo, o.get("valore"), fonte,
                               o.get("data_lettura"), o.get("n"))
            stats["osservazioni"] += 1
        for b in mod.get("barcode") or []:
            c.execute("INSERT OR IGNORE INTO codice_a_barre(ean13,gioco_uid,fonte,data_lettura)"
                      " VALUES(?,?,?,?)",
                      (str(b["ean13"]).strip(), uid, b.get("fonte") or "manuale",
                       b.get("data_lettura")))
            stats["barcode"] += 1
        for e in mod.get("rimuovi_barcode") or []:
            c.execute("DELETE FROM codice_a_barre WHERE ean13=? AND gioco_uid=?",
                      (str(e).strip(), uid))
        if mod.get("rimuovi"):
            _rimuovi(c, uid)
            uid_esistenti.discard(uid)
            stats["rimossi"] += 1
        stats["file"] += 1
    return stats


def _scrivi_prova_fisico(c, uid, prova):
    """`prova_fisico` non e' una colonna: vive in `gioco.extra_json`. Il merge conserva le altre
    chiavi gia' presenti (cart_id_grezzo, fs_id, ...): un UPDATE che sovrascrivesse l'intero
    extra_json le cancellerebbe in silenzio."""
    r = c.execute("SELECT extra_json FROM gioco WHERE uid=?", (uid,)).fetchone()
    ex = json.loads((r["extra_json"] if r else None) or "{}")
    ex["prova_fisico"] = prova
    c.execute("UPDATE gioco SET extra_json=? WHERE uid=?",
              (json.dumps(ex, ensure_ascii=False), uid))


def _scrivi_dato_fonte(c, uid, valori):
    """La provenienza di un dato portato da un overlay, in `gioco.extra_json`.

    `deku.json` non porta ne' codice ne' EAN: lo `slug` di Deku e' l'unico riferimento esterno,
    e senza di esso il prezzo nel DB non e' verificabile risalendo alla fonte. E' un DATO, non
    un'osservazione: in `osservazione` finirebbe in una media.
    """
    r = c.execute("SELECT extra_json FROM gioco WHERE uid=?", (uid,)).fetchone()
    ex = json.loads((r["extra_json"] if r else None) or "{}")
    ex["dato"] = valori
    c.execute("UPDATE gioco SET extra_json=? WHERE uid=?",
              (json.dumps(ex, ensure_ascii=False), uid))


def _aggiorna_titolo(c, uid, gioco):
    titolo = gioco.get("titolo")
    if titolo is None:
        return
    c.execute("UPDATE gioco SET titolo=?, titolo_norm=? WHERE uid=?",
              (titolo, normalizza_titolo(titolo), uid))


def contesto_dal_db_conn(c):
    """Come contesto_dal_db ma su una connessione gia' aperta."""
    uid = {r[0] for r in c.execute("SELECT uid FROM gioco")}
    fonti = {r[0] for r in c.execute("SELECT fonte_id FROM fonte")}
    return uid, fonti


def _registra_run(c, stats):
    c.execute("INSERT INTO import_run(iniziato_il,finito_il,stato,fonte)"
              " VALUES(datetime('now'),datetime('now'),'ok','modifiche')")
    run = c.execute("SELECT last_insert_rowid()").fetchone()[0]
    c.execute("INSERT INTO import_fase(run_id,fase,letti,scritti,scartati) VALUES(?,?,?,?,?)",
              (run, "applica_modifiche", stats["file"] + len(stats["saltati"]),
               stats["file"], len(stats["saltati"])))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Applica data/modifiche/*.json al DB")
    ap.add_argument("--db", default=DB)
    ap.add_argument("--cartella", default=CARTELLA)
    a = ap.parse_args(argv)
    print(f"DB: {a.db}")
    c = apri(a.db)
    try:
        stats = applica(c, a.cartella)
        if stats["saltati"]:
            c.rollback()
            for percorso, problemi in stats["saltati"]:
                print(f"GATE FAIL {percorso}")
                for m in problemi:
                    print(f"  - {m}")
            print(f"{len(stats['saltati'])} overlay invalido/i: nessuna modifica applicata")
            return 1
        _registra_run(c, stats)
        c.commit()
    finally:
        # chiudi() consolida il WAL: e' l'unico modo perche' il file tracciato
        # contenga davvero le correzioni (vedi db.chiudi()).
        chiudi(c)
    print(f"  overlay applicati: {stats['file']}"
          f" · osservazioni: {stats['osservazioni']}"
          f" · barcode: {stats['barcode']}"
          f" · rimossi: {stats['rimossi']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

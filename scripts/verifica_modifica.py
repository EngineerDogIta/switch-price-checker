"""Valida un file di modifica per-gioco (data/modifiche/*.json) PRIMA che tocchi il DB.

PERCHE' ESISTE. Il flusso PR controllato fa scrivere ai contributori un piccolo JSON
testuale, non il database binario (che genera solo il bot). Ma un JSON libero puo'
portare un tipo di osservazione fuori enum, un cart_id che viola il CHECK dello schema,
un EAN senza cifra di controllo, o un `usato_mediano` con meno di 3 comparabili: tutti
casi che il DB o il gate `verify.py` rifiuterebbero DOPO, con un errore oscuro. Qui si
rifiutano PRIMA, con un messaggio che nomina il campo e la regola.

Le regole sono le stesse dello schema e del gate, lette dai moduli che le possiedono
(normalize.ean13_valido, normalize.normalizza_titolo): non si duplicano qui.

Usage:
    verifica_modifica.py data/modifiche/*.json             # struttura + regole
    verifica_modifica.py --cartella data/modifiche         # tutti gli overlay reali
    verifica_modifica.py --db db/catalogo.sqlite file.json # + esistenza uid/fonte
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from normalize import ean13_valido, normalizza_titolo

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARTELLA = os.path.join(BASE, "data", "modifiche")

# I tipi ammessi sono quelli del CHECK di schema.sql: aggiungerne uno qui senza
# aggiornare la tabella farebbe fallire il DB a import gia' avvenuto.
TIPI_OSSERVAZIONE = ("listino_fisico", "listino_digitale", "minimo_negozio_oggi",
                     "usato_negozio", "acquisto_contanti", "permuta", "usato_mediano")
TIPI_LISTINO = ("listino_fisico", "listino_digitale")

# Colonne di `gioco` scrivibili da un overlay. L'uid NON e' qui: e' l'identita', non
# si cambia con una correzione (le osservazioni ci puntano con ON DELETE CASCADE).
# per una nuova uscita si usa "nuovo": true, che richiede piattaforma e titolo.
COLONNE_GIOCO = ("editore", "data_uscita", "supporto", "codice_nintendo", "cart_id",
                 "regione_cartuccia", "numero_catalogo", "edizione", "edizione_limitata",
                 "regione_edizione", "boxart", "url_nintendo", "stato_identita",
                 "identita_chiave", "prova_fisico")
COLONNE_GIOCO_NUOVO = ("piattaforma", "titolo") + COLONNE_GIOCO

# Le PROVE di uscita fisica ammesse: le stesse che `join.uscita_fisica()` produce, piu'
# `deku_deals:cartuccia` per le uscite la cui fonte dichiara il formato ma non porta ne' codice
# ne' EAN. Un gioco `cartuccia` senza prova fa fallire `db.py health`, quindi un overlay che crea
# un'uscita fisica DEVE poter dichiarare la sua prova: il vocabolario e' CHIUSO.
PROVE_FISICO = ("nintendo_eu:gamecard", "censimento", "barcode", "listino_fisico",
                "deku_deals:cartuccia", "codice")
FORME_ISO = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
FONTE_PREZZO_DEFAULT = "manuale_prezzo"
FONTE_DATI_DEFAULT = "manuale"


def slug_file(uid):
    """Nome file stabile e portabile da un uid: niente ':' (invalido su Windows).

    L'uid resta l'autorita' dentro il file; il nome e' solo un'etichetta. Il suffisso
    hash evita le collisioni fra due uid che producono lo stesso slug.
    """
    import hashlib
    slug = re.sub(r"[^0-9a-zA-Z]+", "-", uid or "").strip("-").lower()
    return f"{slug or 'gioco'}--{hashlib.sha1((uid or '').encode()).hexdigest()[:8]}"


def _errore(problemi, msg):
    problemi.append(msg)


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _ha_modifica_sostanziale(mod):
    """True se c'e' almeno un cambiamento vero. Un `gioco` con soli null, o una lista
    vuota, non e' una modifica: il template generato da genera_modifica.py NON deve
    passare la validazione finche' non lo si compila."""
    gioco = mod.get("gioco")
    if isinstance(gioco, dict) and any(v is not None and v != "" for v in gioco.values()):
        return True
    if mod.get("rimuovi"):
        return True
    if isinstance(mod.get("barcode"), list) and mod["barcode"]:
        return True
    if isinstance(mod.get("rimuovi_barcode"), list) and mod["rimuovi_barcode"]:
        return True
    for o in mod.get("osservazioni") or []:
        if isinstance(o, dict) and o.get("valore") is not None:
            return True
    return False


def verifica_overlay(dati, uid_esistenti=None, fonti=None):
    """Ritorna la lista dei problemi (vuota = overlay valido).

    `uid_esistenti` e `fonti` sono opzionali: se forniti (dal DB) si verifica anche che
    l'uid esista e che la fonte sia registrata. Senza, si valida la sola struttura.
    """
    p = []
    if not isinstance(dati, dict):
        return ["il file non e' un oggetto JSON"]

    uid = dati.get("uid")
    if not isinstance(uid, str) or not uid.strip():
        _errore(p, "campo 'uid' mancante o vuoto")
    nuovo = bool(dati.get("nuovo"))
    if uid_esistenti is not None:
        # `nuovo: true` significa «crea se manca», NON «deve essere nuova». Il workflow
        # `rigenera-db.yml` riapplica TUTTI gli overlay di `data/modifiche/` a ogni run, partendo
        # dal DB del commit precedente: se un uid dichiarato `nuovo` fosse invalido quando esiste
        # gia', il primo run creerebbe il gioco e il secondo dichiarerebbe l'overlay rotto —
        # `applica_modifiche.py` uscirebbe 1 e il bot non rigenererebbe piu' il catalogo, in
        # silenzio. Misurato: 196 uscite di Deku -> 196 overlay invalidi al secondo run.
        # Il conflitto che conta e' l'opposto: un overlay che NON dichiara `nuovo` e punta a un
        # uid inesistente (sotto), perche' li' l'utente credeva di correggere un gioco che c'e'.
        if not nuovo and uid not in uid_esistenti:
            _errore(p, f"uid {uid!r}: non esiste nel DB (per crearlo, aggiungi \"nuovo\": true)")

    if not isinstance(dati.get("motivo"), str) or not dati["motivo"].strip():
        _errore(p, "campo 'motivo' mancante: ogni modifica deve dire perche'")

    mod = dati.get("modifiche")
    if not isinstance(mod, dict):
        _errore(p, "campo 'modifiche' mancante o non oggetto")
        return p

    ammesse = ("gioco", "osservazioni", "barcode", "rimuovi_barcode", "rimuovi", "dato")
    ignote = set(mod) - set(ammesse)
    if ignote:
        _errore(p, f"chiavi di 'modifiche' non riconosciute: {sorted(ignote)}")
    if not _ha_modifica_sostanziale(mod):
        _errore(p, "nessuna modifica concreta: compila almeno un campo di 'gioco',"
                   " un'osservazione con valore, un barcode, o 'rimuovi'")

    _verifica_gioco(p, mod.get("gioco"), nuovo)
    _verifica_osservazioni(p, mod.get("osservazioni"), fonti)
    _verifica_barcode(p, mod.get("barcode"), mod.get("rimuovi_barcode"), fonti)

    # `dato`: la PROVENIENZA di un prezzo importato da un overlay (fonte + slug + quale campo
    # della fonte). NON e' un'osservazione — in `osservazione` finirebbe in una media, e un
    # prezzo di fonte non e' una media — e per questo vive come chiave di `modifiche` accanto a
    # `gioco`, non dentro `osservazioni`. Un `dato` da solo NON e' una modifica sostanziale:
    # e' la provenienza di un'altra modifica.
    dato = mod.get("dato")
    if dato is not None:
        if not isinstance(dato, dict):
            _errore(p, "'dato' deve essere un oggetto")
        else:
            fonte_d = dato.get("fonte")
            if not isinstance(fonte_d, str) or not fonte_d.strip():
                _errore(p, "'dato.fonte': mancante (un prezzo senza provenienza non e' un dato)")
            elif fonti is not None and fonte_d not in fonti:
                _errore(p, f"'dato.fonte' {fonte_d!r}: non registrata nella tabella 'fonte'")

    r = mod.get("rimuovi")
    if r is not None and not isinstance(r, bool):
        _errore(p, "'rimuovi' deve essere true/false")
    if r and not dati["motivo"].strip():
        _errore(p, "'rimuovi': true richiede un motivo non vuoto")

    if nuovo and not mod.get("gioco"):
        _errore(p, "un gioco nuovo richiede almeno 'gioco' con piattaforma e titolo")
    return p


def _verifica_gioco(p, gioco, nuovo):
    if gioco is None:
        return
    if not isinstance(gioco, dict):
        _errore(p, "'gioco' deve essere un oggetto")
        return
    ammesse = COLONNE_GIOCO_NUOVO if nuovo else COLONNE_GIOCO
    ignote = set(gioco) - set(ammesse)
    if ignote:
        _errore(p, f"'gioco': colonne non scrivibili o inesistenti: {sorted(ignote)}")
    if nuovo:
        for k in ("piattaforma", "titolo"):
            if not str(gioco.get(k) or "").strip():
                _errore(p, f"gioco nuovo: '{k}' obbligatorio e non vuoto")
    if "piattaforma" in gioco and gioco["piattaforma"] not in ("nsw1", "nsw2"):
        _errore(p, f"piattaforma {gioco['piattaforma']!r}: ammesse 'nsw1','nsw2'")
    if gioco.get("supporto") not in (None, "cartuccia", "digitale"):
        _errore(p, "'supporto': ammessi 'cartuccia','digitale'")
    if gioco.get("stato_identita") not in (None, "confermata", "provvisoria"):
        _errore(p, "'stato_identita': ammessi 'confermata','provvisoria'")
    if gioco.get("identita_chiave") not in (None, "codice", "codice+data", "ean", "provvisoria"):
        _errore(p, "'identita_chiave': valore fuori enum")
    lim = gioco.get("edizione_limitata")
    if lim is not None and (isinstance(lim, bool) is False and lim not in (0, 1)):
        _errore(p, "'edizione_limitata': ammessi 0/1 o true/false")
    cart = gioco.get("cart_id")
    if cart is not None and not re.fullmatch(r"LA-H-[A-Z0-9]+-[A-Z0-9]+", str(cart).strip()):
        _errore(p, f"cart_id {cart!r}: atteso il dominio 'LA-H-<codice>-<regione>'")
    prova = gioco.get("prova_fisico")
    if prova is not None and prova not in PROVE_FISICO:
        _errore(p, f"'prova_fisico' {prova!r}: fuori dal vocabolario {PROVE_FISICO} "
                   f"(vedi join.uscita_fisica: la prova si dichiara, non si inventa)")
    data = gioco.get("data_uscita")
    if data is not None and not FORME_ISO.match(str(data).strip()):
        _errore(p, f"data_uscita {data!r}: atteso ISO aaaa[-mm[-gg]]")


def _verifica_osservazioni(p, oss, fonti):
    if oss is None:
        return
    if not isinstance(oss, list):
        _errore(p, "'osservazioni' deve essere una lista")
        return
    visti = set()
    for i, o in enumerate(oss):
        dove = f"osservazioni[{i}]"
        if not isinstance(o, dict):
            _errore(p, f"{dove}: non e' un oggetto")
            continue
        tipo = o.get("tipo")
        if tipo not in TIPI_OSSERVAZIONE:
            _errore(p, f"{dove}.tipo {tipo!r}: fuori enum {TIPI_OSSERVAZIONE}")
        fonte = o.get("fonte", FONTE_PREZZO_DEFAULT)
        if not isinstance(fonte, str) or not fonte.strip():
            _errore(p, f"{dove}.fonte: mancante (default {FONTE_PREZZO_DEFAULT})")
        elif fonti is not None and fonte not in fonti:
            _errore(p, f"{dove}.fonte {fonte!r}: non registrata nella tabella 'fonte'"
                      f" (per i prezzi manuali usa {FONTE_PREZZO_DEFAULT!r})")
        chiave = (tipo, fonte)
        if chiave in visti:
            _errore(p, f"{dove}: (tipo,fonte)={chiave} duplicato nell'overlay")
        visti.add(chiave)
        val = o.get("valore")
        if val is not None and not _is_num(val):
            _errore(p, f"{dove}.valore {val!r}: atteso numero o null")
        elif _is_num(val) and val < 0:
            _errore(p, f"{dove}.valore {val!r}: negativo")
        n = o.get("n")
        if n is not None and not isinstance(n, int):
            _errore(p, f"{dove}.n {n!r}: atteso intero o null")
        if tipo == "usato_mediano" and (not isinstance(n, int) or n < 3):
            _errore(p, f"{dove}: usato_mediano con n={n!r}: servono >=3 comparabili (regola di verify.py)")
        dl = o.get("data_lettura")
        if dl is not None and not FORME_ISO.match(str(dl).strip()):
            _errore(p, f"{dove}.data_lettura {dl!r}: atteso ISO aaaa-mm-gg")


def _verifica_barcode(p, bc, rimuovi, fonti):
    if bc is not None:
        if not isinstance(bc, list):
            _errore(p, "'barcode' deve essere una lista")
        else:
            for i, b in enumerate(bc):
                dove = f"barcode[{i}]"
                if not isinstance(b, dict):
                    _errore(p, f"{dove}: non e' un oggetto")
                    continue
                ean = str(b.get("ean13") or "").strip()
                if not ean13_valido(ean):
                    _errore(p, f"{dove}.ean13 {ean!r}: EAN-13 non valido (cifra di controllo)")
                elif ean.startswith("978"):
                    _errore(p, f"{dove}.ean13 {ean!r}: prefisso 978 (libro, non gioco)")
                fonte = b.get("fonte", FONTE_DATI_DEFAULT)
                if fonti is not None and fonte not in fonti:
                    _errore(p, f"{dove}.fonte {fonte!r}: non registrata")
    if rimuovi is not None:
        if not isinstance(rimuovi, list):
            _errore(p, "'rimuovi_barcode' deve essere una lista di EAN")
        else:
            for i, e in enumerate(rimuovi):
                if not ean13_valido(str(e or "").strip()):
                    _errore(p, f"rimuovi_barcode[{i}] {e!r}: EAN-13 non valido")


def contesto_dal_db(percorso):
    """(uid_esistenti, fonti) letti dal DB, per le verifiche che richiedono lo stato."""
    import sqlite3
    c = sqlite3.connect(percorso)
    try:
        uid = {r[0] for r in c.execute("SELECT uid FROM gioco")}
        fonti = {r[0] for r in c.execute("SELECT fonte_id FROM fonte")}
    finally:
        c.close()
    return uid, fonti


def elenca_file(cartella=CARTELLA):
    """Gli overlay da applicare: esclude template e schema (prefisso '_' o nome schema)."""
    if not os.path.isdir(cartella):
        return []
    out = []
    for nome in sorted(os.listdir(cartella)):
        if not nome.endswith(".json"):
            continue
        if nome.startswith("_") or nome == "schema.json":
            continue
        out.append(os.path.join(cartella, nome))
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    db = cartella = None
    for flag in ("--db", "--cartella"):
        if flag in argv:
            i = argv.index(flag)
            valore = argv[i + 1]
            del argv[i:i + 2]
            if flag == "--db":
                db = valore
            else:
                cartella = valore
    if "-h" in argv or "--help" in argv or (not argv and not cartella):
        print(__doc__)
        return 0 if argv else 1
    # `--cartella` elenca con la stessa logica dell'applicazione (esclude template e
    # schema). Anche i percorsi passati a mano saltano i file non-modifica, cosi' un glob
    # della shell (`data/modifiche/*.json`) non fa fallire il gate su `_template.json`.
    def _e_overlay(p):
        nome = os.path.basename(p)
        return not (nome.startswith("_") or nome == "schema.json")
    percorsi = [p for p in (argv or elenca_file(cartella or CARTELLA)) if _e_overlay(p)]
    uid_esistenti = fonti = None
    if db:
        uid_esistenti, fonti = contesto_dal_db(db)
    problemi_totali = 0
    for percorso in percorsi:
        try:
            with open(percorso, encoding="utf-8") as f:
                dati = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            print(f"GATE FAIL {percorso}: {e}")
            problemi_totali += 1
            continue
        problemi = verifica_overlay(dati, uid_esistenti, fonti)
        if problemi:
            problemi_totali += len(problemi)
            print(f"GATE FAIL {percorso}")
            for m in problemi:
                print(f"  - {m}")
        else:
            print(f"ok {percorso}")
    if problemi_totali:
        print(f"{problemi_totali} problema/i: nessuna modifica applicata")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

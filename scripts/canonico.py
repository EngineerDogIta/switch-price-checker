"""I domini canonici di `data/canonico/`: lettura, fold dei prezzi, ricostruzione del
payload. Solo stdlib, nessun database.

E' la FONTE di verita' del catalogo (decisione dell'utente: le modifiche sono manuali).
Il payload `data/catalogo.json` e l'artefatto `app/index.html` sono DERIVATI: si
ricostruiscono da qui e non si modificano a mano.

QUATTRO DOMINI, divisi per CICLO DI VITA (vedi docs/ideas/catalogo-json-canonico.md):
  giochi.json              anagrafica stabile, 1 oggetto per gioco, ordine `uid`
  releases.json            TUTTE le uscite regionali (anche le non agganciate)
  riferimenti.json         costante + cambio + fonte
  prezzi/prezzi-YYYY.ndjson  log append-only, 1 evento per riga, shardato per anno
  prezzi/prezzi_corrente.json  snapshot = fold(log), cache O(1) verificata

PERCHE' IL FOLD E' PER (uid,tipo,fonte). E' la chiave di `osservazione`; l'overlay
storico cancellava le altre fonti dello stesso tipo per far vincere la correzione.
Lo stato corrente e' l'evento con `seq` massimo per (uid,tipo,fonte), e un `superato`
con seq massimo significa "non piu' corrente".

ORDINE DELLE RIGHE. Il payload e' ordinato per `uid` (deterministico). Il payload
storico era ordinato per `rowid` (artefatto d'import, non un fatto): la differenza e'
solo l'ordine dell'array, il contenuto e' identico. Vedi docs/plans/canonico-migrazione.md.
"""
import glob, json, os, tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOMINIO = os.path.join(BASE, "data", "canonico")


# ---------------------------------------------------------------- I/O

def leggi(percorso):
    with open(percorso, encoding="utf-8") as f:
        return json.load(f)


def scrivi_atomico(percorso, contenuto):
    """tempfile + os.replace: un crash a meta' scrittura non lascia un file troncato."""
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(percorso), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(contenuto)
        os.replace(tmp, percorso)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def leggi_log_prezzi(cartella_prezzi):
    """Tutti gli eventi degli shard, in ordine di `seq`. Lo shard e' archiviazione:
    il fold non deve dipendere da quale file contiene un evento."""
    eventi = []
    for nome in sorted(os.listdir(cartella_prezzi)):
        if nome.startswith("prezzi-") and nome.endswith(".ndjson"):
            with open(os.path.join(cartella_prezzi, nome), encoding="utf-8") as f:
                for riga in f:
                    riga = riga.strip()
                    if riga:
                        eventi.append(json.loads(riga))
    eventi.sort(key=lambda e: e["seq"])
    return eventi


# ---------------------------------------------------------------- logica

def etichetta(tipo, n, fonte):
    """L'etichetta italiana di un'osservazione. UNICA implementazione (la usa la
    ricostruzione e `esporta.py` la ri-esporta)."""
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


def codice_base_cart_id(cart_id):
    """'LA-H-AEUCA-EUR' -> 'LA-H-AEUCA'. L'app raggiunge le uscite per codice base."""
    if not cart_id or "-" not in cart_id:
        return None
    return cart_id.rsplit("-", 1)[0]


def _data_it(iso):
    """`2021-09-17` -> `17/09/2021`. Resta perche' l'integrazione esterna puo' introdurre
    una data tra le caratteristiche, e questa e' la forma con cui il valore deve arrivare
    — GIA' testo, che il render non interpreta (la `data_uscita` del gioco, oggi, vive
    nella «Scheda della scatola», per regione)."""
    p = str(iso or "").split("-")
    return f"{p[2]}/{p[1]}/{p[0]}" if len(p) == 3 else str(iso or "")


def caratteristiche_di(g, uscite=None):
    """Le caratteristiche per-gioco nella forma ESTENSIBILE: coppie `[chiave, valore]`.

    PERCHE' UNA LISTA APERTA E NON CAMPI FISSI. La gestione delle informazioni per
    cartuccia viene integrata dall'ESTERNO: un campo nuovo non deve richiedere una
    modifica del render (`app.js`). L'app raggruppa per CATEGORIA (dal registro in
    `riferimenti.json` -> `categorie` nel payload), non per nome di campo: una chiave
    che il registro non conosce finisce in coda sotto «Altre informazioni». Nulla si
    scarta in silenzio.

    I VALORI SONO GIA' TESTO (date incluse): il render non interpreta. Un valore vuoto
    o nullo NON entra: la voce sparisce invece di mostrare un'etichetta senza dato.

    `data_uscita` ENTRA SOLO SE NESSUNA USCITA REGIONALE PORTA UNA DATA. La «Scheda
    della scatola» mostra le uscite con la loro data, per regione; quando ci sono, quella
    e' la data giusta (piu' precisa, con la regione) e aggiungere qui la data del gioco
    darebbe DUE date diverse non qualificate che si contraddicono — misurato: 975 giochi
    (ASTRONEER: 13/01/2022 a livello gioco, 18/02/2022 per l'uscita EU). Ma i giochi
    senza uscite datate (oggi: le 512 senza alcuna uscita) perderebbero l'UNICA data
    disponibile («Sonic Mania» 2017-08-15). La condizione guarda le DATE delle uscite,
    non la loro presenza: se una uscita esiste ma non e' datata, la data del gioco e'
    l'unica e va mostrata (caso oggi non raggiungibile — 0 uscite senza data — ma la
    regola non deve dipendere da questo).
    Un `data_uscita` di SOLO ANNO (3 giochi nella fonte) non e' una data: mostrarlo come
    «Data di uscita 2026» prometterebbe una precisione che il dato non ha. Va sotto
    «Anno di uscita», che dice cio' che si sa.
    `edizione`/`tirature` sono gia' nell'intestazione della scheda.
    """
    voci = []
    if g.get("editore"):
        voci.append(["editore", g["editore"]])
    if g.get("codice_nintendo"):
        voci.append(["codice_nintendo", g["codice_nintendo"]])
    data = g.get("data_uscita")
    if data and not any(u.get("data_uscita") for u in (uscite or [])):
        if len(str(data)) == 4 and str(data).isdigit():
            voci.append(["anno_uscita", str(data)])
        else:
            voci.append(["data_uscita", _data_it(data)])
    if g.get("edizione_limitata"):
        voci.append(["edizione_limitata", "s\u00ec"])
    return voci


# IL REGISTRO DELLE CARATTERISTICHE: chiave -> etichetta italiana, con l'ordine delle
# CATEGORIE. E' l'UNICO punto che nomina i campi: l'app raggruppa per categoria e non
# conosce i nomi, quindi una chiave nuova qui (o arrivata dall'integrazione esterna)
# compare senza toccare `app.js`; una chiave che il registro non copre finisce in coda
# sotto «Altre informazioni».
#
# `cart_id` NON e' un campo di questo dominio: vive sulla RIGA del payload (derivato da
# `giochi.json` in `ricostruisci_riga`), non in `giochi.json`, quindi `caratteristiche_di`
# non lo emette mai. La voce e' qui per una ragione precisa: la sezione «Etichetta» della
# scheda mostra il `cart_id` INTERO (il codice stampato sulla confezione) e prende
# l'etichetta da QUESTO registro — l'unico punto che nomina i campi — invece di
# scriverne una seconda copia nel render.
CATEGORIE_CARATTERISTICHE = [
    {"nome": "Identit\u00e0", "chiavi": {
        "editore": "Editore",
        "codice_nintendo": "Codice Nintendo",
        "cart_id": "Codice confezione",
        "data_uscita": "Data di uscita",
        "anno_uscita": "Anno di uscita",
    }},
    {"nome": "Edizione", "chiavi": {
        "edizione_limitata": "Edizione limitata",
    }},
]


def fold_prezzi(eventi):
    """Regola unica: per (uid,tipo,fonte) vince l'evento con `seq` massimo; se e'
    `superato`, la chiave non e' corrente. Riproduce `prezzi_corrente.json`."""
    ultimo = {}
    for ev in eventi:
        k = (ev["uid"], ev["tipo"], ev["fonte"])
        if k not in ultimo or ev["seq"] > ultimo[k]["seq"]:
            ultimo[k] = ev
    corrente = {}
    for (uid, _tipo, _fonte), ev in ultimo.items():
        if ev["evento"] != "corrente":
            continue
        corrente.setdefault(uid, []).append({
            "tipo": ev["tipo"], "valore": ev["valore"], "valuta": ev["valuta"],
            "fonte": ev["fonte"], "data_lettura": ev["data_lettura"], "n": ev["n"],
            "seq": ev["seq"],
        })
    for uid in corrente:
        # ordine del payload: tipo, poi data_lettura; a parita' l'ordine fisico = `seq`.
        corrente[uid].sort(key=lambda o: (o["tipo"], o["data_lettura"] or "", o["seq"]))
        for o in corrente[uid]:
            del o["seq"]
    return corrente


def indice_release(releases):
    """Le uscite per codice base, ordinate come il payload: `regione, edizione`. Il
    payload le annida su OGNI gioco che condivide la base: non si usa l'`uid` della
    singola release (alcune basi sono condivise da piu' giochi)."""
    per_base = {}
    for r in releases:
        base = codice_base_cart_id(r["cart_id"])
        if base is None:
            continue
        per_base.setdefault(base, []).append(r)
    for base in per_base:
        per_base[base].sort(key=lambda r: (r["regione"] or "", r["edizione"] or ""))
    return per_base


def uscite_di(per_base, cart_id):
    base = codice_base_cart_id(cart_id)
    if base is None:
        return []
    return [{"regione": r["regione"], "cart_id": r["cart_id"], "edizione": r["edizione"],
             "numero_lp": r["numero_lp"], "stato": r["stato"], "data_uscita": r["data_uscita"],
             "fonte": r["fonte"], "data_lettura": r["data_lettura"]}
            for r in per_base.get(base, [])]


def ricostruisci_riga(g, oss_correnti, per_base):
    """Una riga del payload: `giochi.json` + osservazioni correnti (dal fold) + uscite.
    Replica campo per campo la vecchia `esporta.esporta`."""
    from prezzo import media_listini_fisici
    oss = sorted(oss_correnti.get(g["uid"], []),
                 key=lambda o: (o["tipo"], o["data_lettura"] or ""))
    listini = [{"tipo": o["tipo"], "valore": o["valore"], "valuta": o["valuta"] or "EUR",
                "fonte": o["fonte"], "data_lettura": o["data_lettura"],
                "etichetta": etichetta(o["tipo"], o["n"], o["fonte"])}
               for o in oss if o["tipo"].startswith("listino_")]
    stat = [{"tipo": o["tipo"], "valore": o["valore"], "valuta": o["valuta"] or "EUR",
             "n": o["n"], "fonte": o["fonte"], "data_lettura": o["data_lettura"],
             "etichetta": etichetta(o["tipo"], o["n"], o["fonte"])}
            for o in oss if not o["tipo"].startswith("listino_")]
    m = media_listini_fisici(listini)
    cart_id = g["cart_id"]
    uscite = uscite_di(per_base, cart_id)
    return {
        "id": g["uid"], "titolo": g["titolo"], "titolo_norm": g["titolo_norm"],
        "piattaforma": g["piattaforma"], "cartuccia": g["supporto"] == "cartuccia",
        "publisher": g["editore"], "data_uscita": g["data_uscita"] or "",
        "boxart": g["boxart"], "barcode": list(g["barcode"]),
        "listini": listini, "statistiche": stat,
        "ancora": m["ancora"], "ancora_tipo": "listino_medio", "ancora_n_listini": m["n"],
        "ancora_valuta": m.get("valuta") or "EUR",
        "ancora_fonte_unica": len({l["fonte"] for l in listini if l["tipo"] == "listino_fisico"}) == 1,
        "ancora_dispersione": m["dispersione"], "ancora_incerta": bool(m["incerta"]),
        "note": "", "cart_id": cart_id, "codice_gioco": g["codice_nintendo"],
        "numero_catalogo": g["numero_catalogo"], "edizione": g["edizione"],
        "edizione_limitata": bool(g["edizione_limitata"]), "regione_edizione": g["regione_edizione"],
        "tirature": [[t, q] for t, q in g["tirature"]],
        "regione_cartuccia": (cart_id or "").rsplit("-", 1)[-1] if cart_id else None,
        "uscite_regionali": uscite,
        # Il contenitore ESTENSIBILE: coppie [chiave, valore] gia' testuali. La chiave
        # e' l'unico contratto; il registro delle categorie viaggia una volta per payload.
        # `data_uscita` entra solo se non e' gia' fra le uscite (vedi `caratteristiche_di`).
        "caratteristiche": caratteristiche_di(g, uscite),
    }


def ricostruisci(dominio=DOMINIO):
    """Ritorna {ancore, cambi, righe} dal canonico. Senza `generato`/`data_lettura`:
    sono metadati di pubblicazione, non dati."""
    giochi = leggi(os.path.join(dominio, "giochi.json"))
    releases = leggi(os.path.join(dominio, "releases.json"))
    rif = leggi(os.path.join(dominio, "riferimenti.json"))
    eventi = leggi_log_prezzi(os.path.join(dominio, "prezzi"))
    corrente = fold_prezzi(eventi)

    cost = {k: json.loads(v) for k, v in rif["costante"].items()}
    ancore = {k: cost[k] for k in ("tolleranza", "soglia_eur", "soglia_dispersione",
                                   "min_comparabili_usato") if k in cost}
    for k in ("nota_tolleranza", "nota_soglia_eur", "nota_ancora"):
        if k in cost:
            ancore[k] = cost[k]
    cambi = {v: {"tasso": x["tasso"], "data": x["data_lettura"], "fonte": x["fonte"]}
             for v, x in rif["cambio"].items()}

    per_base = indice_release(releases)
    righe = [ricostruisci_riga(g, corrente, per_base)
             for g in sorted(giochi, key=lambda g: g["uid"])]
    return {"ancore": ancore, "cambi": cambi,
            "categorie": CATEGORIE_CARATTERISTICHE, "righe": righe}


def confronta(a, b):
    """Parita' per CONTENUTO. Ritorna (ok, differenze, ordine_uguale). Le righe si
    confrontano per `id`; `generato`/`data_lettura` si escludono. L'ordine non e' un errore."""
    dif = []
    for k in ("ancore", "cambi"):
        if a.get(k) != b.get(k):
            dif.append(f"top-level '{k}' diverso")
    ra = {r["id"]: r for r in a["righe"]}
    rb = {r["id"]: r for r in b["righe"]}
    if set(ra) != set(rb):
        dif.append(f"id mancanti {len(set(rb)-set(ra))} extra {len(set(ra)-set(rb))}")
    ndiff = sum(1 for i in set(ra) & set(rb) if ra[i] != rb[i])
    if ndiff:
        dif.append(f"{ndiff} righe con contenuto diverso")
    return (not dif, dif, [r["id"] for r in a["righe"]] == [r["id"] for r in b["righe"]])

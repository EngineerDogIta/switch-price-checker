"""Unisce le fonti. REGOLA: ogni gioco esce con la stessa forma di prezzo.
ancora = media dei listini FISICI (via prezzo.py): l'app e' dedicata alle versioni con
cartuccia, quindi il listino digitale non entra nel metro. Le distribuzioni vanno in
`statistiche` e non diventano mai la ancora."""
import collections, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prezzo import media_listini_fisici
ETICHETTE = {0: "listino eShop (edizione digitale)", 1: "listino cartuccia"}

# Rumore di PIATTAFORMA nei titoli: le fonti lo scrivono, il catalogo no.
# Non e' un'edizione — e' la stessa scatola descritta in due modi.
_RUMORE_PIATTAFORMA = [
    r"\bfor\s+nintendo\s+switch\s*2\b", r"\bfor\s+nintendo\s+switch\b",
    r"\bnintendo\s+switch\s*2\s+edition\b", r"\bnintendo\s+switch\s+edition\b",
    r"\bswitch\s*2\s+edition\b", r"\bswitch\s+edition\b",
    r"\bnintendo\s+switch\s*2\b", r"\bnintendo\s+switch\b",
    r"\bswitch\s*2\b", r"\bswitch\b",
]


def chiave_piattaforma(titolo_norm):
    """La chiave che lega un titolo di fonte al titolo del catalogo quando l'unica
    differenza e' come si scrive la PIATTAFORMA.

    PERCHE' NON UN NORMAIZZATORE PIU' AGGRESSIVO. Misurato sui 211 orfani di Deku:
    togliere le parole di EDIZIONE (Limited, Collector's, Deluxe, Complete...) farebbe
    combaciare 42 casi in cui il catalogo ha GIA' un prezzo su un'altra riga — cioe' due
    PRODOTTI distinti con prezzi distinti (`9 R.I.P. Limited Edition` contro `9 R.I.P.`),
    ed e' la fusione sbagliata che questo repo ha gia' pagato due volte. Una parola di
    edizione NON si toglie mai: e' un prodotto diverso.

    Restano 9 casi in cui la sola differenza e' il suffisso di piattaforma, e li' la
    fusione e' sicura perche' il gioco e' lo stesso. Il resto (202) non e' un problema di
    stringhe: sono giochi che il catalogo non ha.
    """
    n = re.sub(r"\b(tm|r)\b", " ", titolo_norm)
    for p in _RUMORE_PIATTAFORMA:
        n = re.sub(p, " ", n)
    # La punteggiatura residua va tolta come fa normalizza_titolo: togliendo «nintendo
    # switch» da «dungeons 4 - nintendo switch» resta il separatore «-», e la chiave
    # «dungeons 4 -» non combacerebbe con «dungeons 4». Il titolo del gioco non si tocca:
    # qui si normalizza la punteggiatura, non si cancellano parole.
    return " ".join(re.sub(r"[^a-z0-9]+", " ", n).split())

def ricalcola_ancora(g):
    """L'ancora di un gioco dai suoi listini FISICI. UN SOLO punto: `unisci()` e
    `aggancia_listini_deku()` devono calcolare la stessa cosa, o i giochi agganciati dopo
    l'unione avrebbero un'ancora vecchia (o assente) mentre gli altri l'avrebbero nuova."""
    m = media_listini_fisici(g["listini"])
    g["ancora"] = m["ancora"]
    g["ancora_n_listini"] = m["n"] or None
    g["ancora_fonte_unica"] = m["fonte_unica"]
    g["ancora_dispersione"] = m["dispersione"] or None
    g["ancora_valuta"] = m.get("valuta") or "EUR"
    g["ancora_incerta"] = m["incerta"]
    if m["incerta"]:
        g["note"] = ("i due listini divergono del %d%%: la media e' un riferimento poco affidabile"
                     % round(m["dispersione"] * 100))
    return g


def aggancia_listini_deku(catalogo, deku):
    """I listini Deku ai giochi nati DOPO l'unione. Restituisce quanti ne ha agganciati.

    IL DIFETTO, ed e' di ORDINE (il terzo di questo repo). Il join di Deku vive dentro
    `unisci()` e unisce per titolo esatto. Ma i titoli del censimento r/NSCollectors entrano
    in `aggiungi_mancanti()`, che gira **dopo**: un gioco nato li' non puo' ricevere il suo
    listino Deku, qualunque sia la somiglianza dei titoli, perche' al momento dell'unione
    **non esiste ancora**. Misurato: `Dungeons 4 - Nintendo Switch Edition` (dal censimento)
    e `Dungeons 4` (in Deku) non si incontrano mai. La correzione dell'ordine fatta a
    settembre copri' barcode e CeX; Deku da' il LISTINO, cioe' la cifra di testa, e li' era
    rimasto fuori.

    TRE CONDIZIONI, perche' unire titoli e' la mossa che questo repo ha gia' sbagliato due
    volte (17 coppie corto/lungo, 45 righe con l'editore nel cart_id):
      1. la chiave toglie SOLO il rumore di piattaforma — mai le parole di edizione;
      2. UN SOLO candidato: con due righe il prezzo andrebbe a una edizione a caso
         (`30-in-1 Game Collection` -> Vol.1 e Vol.2);
      3. il candidato NON ha gia' un listino: se ne ha uno, i due titoli sono due PRODOTTI
         con prezzi distinti (`9 R.I.P. Limited Edition` contro `9 R.I.P.` gia' prezzato).
    """
    orfani = collections.defaultdict(list)
    for g in catalogo:
        if not g["listini"]:
            orfani[chiave_piattaforma(g["titolo_norm"])].append(g)
    n = 0
    for r in deku:
        if not any(v for v in (r["listini"] or [])):
            continue
        if per_titolo_esatto(catalogo, r["titolo_norm"]):
            continue                     # gia' agganciato da unisci(): non si duplica
        cand = orfani.get(chiave_piattaforma(r["titolo_norm"]), [])
        if len(cand) != 1:
            continue
        g = cand[0]
        for i, val in enumerate(r["listini"]):
            if val and val > 0:
                g["listini"].append(_riga_listino(i, val, r["data_lettura"]))
        if r.get("minimo_negozio_oggi") and not any(
                s["tipo"] == "minimo_negozio_oggi" for s in g["statistiche"]):
            g["statistiche"].append({
                "tipo": "minimo_negozio_oggi", "valore": round(float(r["minimo_negozio_oggi"]), 2),
                "n": r.get("n_offerte") or 0, "fonte": "deku_deals",
                "data_lettura": r["data_lettura"],
                "etichetta": "minimo in negozio oggi (%d offerte)" % (r.get("n_offerte") or 0)})
        g["listini"] = sorted(g["listini"], key=lambda x: x["tipo"])
        g["statistiche"] = sorted(g["statistiche"], key=lambda x: x["tipo"])
        ricalcola_ancora(g)
        orfani.pop(chiave_piattaforma(g["titolo_norm"]), None)
        n += 1
    return n


def per_titolo_esatto(catalogo, titolo_norm):
    """Gli uid che il join per titolo esatto ha gia' servito, per non contarli due volte."""
    return [g["id"] for g in catalogo if g["titolo_norm"] == titolo_norm]


def aggancia_barcode(giochi, barcode):
    """1) chiave (titolo_norm, piattaforma); 2) piattaforma ignota risolta a favore del gioco.
    Mai fra console diverse (P3). Mai un orfano scartato in silenzio: resta con esito='orfano'."""
    idx, per_titolo = collections.defaultdict(list), collections.defaultdict(list)
    for b in barcode:
        idx[(b["titolo_norm"], b["piattaforma"])].append(b)
        per_titolo[b["titolo_norm"]].append(b)
    n, usati = 0, set()
    for g in giochi:
        candidati = idx.get((g["titolo_norm"], g["piattaforma"]), [])
        if not candidati:
            candidati = [b for b in per_titolo.get(g["titolo_norm"], [])
                         if b["piattaforma"] in ("da_risolvere", g["piattaforma"])][:1]
        for b in candidati:
            if b["ean"] not in g["barcode"]:
                g["barcode"].append(b["ean"])
                usati.add(b["ean"])
                n += 1
            b["esito"] = "agganciato"
    for b in barcode:
        if b["ean"] not in usati:
            b.setdefault("esito", "orfano")
    return n
def _riga_listino(indice, valore, data_lettura):
    return {"tipo": "listino_digitale" if indice == 0 else "listino_fisico",
            "valore": round(float(valore), 2), "fonte": "deku_deals",
            "data_lettura": data_lettura, "etichetta": ETICHETTE[indice]}
def uscita_fisica(g):
    """L'app e' dedicata alle versioni con CARTUCCIA: la domanda non e' «cosa dice la
    scheda», ma «esiste una scatola?». Le prove sono ordinate per FORZA, non per fonte:

      1. `nintendo_eu` dichiara `gamecard`  (la scheda stessa dice che c'e' la cartuccia)
      2. il gioco e' nel censimento r/NSCollectors  (censisce SOLO uscite fisiche)
      3. ha un barcode  (l'EAN e' stampato sulla scatola)
      4. ha un `listino_fisico`  (un prezzo di scatola)
      5. ha un codice o un cart_id  (il codice esiste perche' esiste un supporto)

    Restituisce (bool, prova) — la prova si riporta, cosi' il conteggio di cio' che
    resta senza prova e' misurabile e non un'opinione.

    PERCHE' NON SI USA IL VALORE DELLA FONTE. `nintendo_eu` pubblica UNA scheda per
    titolo: se il gioco ha sia edizione digitale sia scatola, la scheda puo' essere
    quella digitale e dice `cartuccia=False`. Misurato: 88 giochi con un barcode
    (quindi una scatola) erano marcati `digitale`; il loro record EU ha
    `cartuccia=False, physical_version_b=False`, e nessuna funzione alzava mai quel
    `False`. La marcatura nasceva da UN record, non dalla fusione delle prove.
    """
    if g.get("_eu_gamecard"):
        return True, "nintendo_eu:gamecard"
    if g.get("_nel_censimento"):
        return True, "censimento"
    if g.get("barcode"):
        return True, "barcode"
    if any(l.get("tipo") == "listino_fisico" for l in (g.get("listini") or [])):
        return True, "listino_fisico"
    if g.get("cart_id") or g.get("codice_gioco"):
        return True, "codice"
    return False, "nessuna"


def conta_per_prova(righe):
    """Quante uscite fisiche per ciascuna prova, e quante restano senza. Diagnostica:
    un numero che sale senza che la prova sia nominata non e' verificabile."""
    c = collections.Counter()
    for g in righe:
        ok, prova = uscita_fisica(g)
        c[prova] += 1
    return c


def unisci(eu, us, deku, barcode, vinted, ancore=None, censimento=()):
    per_id, per_titolo = {}, collections.defaultdict(list)
    per_norm = collections.defaultdict(list)
    def upsert(riga):
        plat = riga["piattaforma"]
        key = f"{plat}:{riga['titolo_norm'].replace(' ', '-')}"
        g = per_id.get(key)
        if g is None:
            g = {"id": key, "titolo": riga["titolo"], "titolo_norm": riga["titolo_norm"],
                 "piattaforma": plat, "cartuccia": bool(riga.get("cartuccia")),
                 "publisher": riga.get("publisher", ""), "data_uscita": riga.get("data_uscita", ""),
                 "boxart": riga.get("boxart", ""), "barcode": [], "listini": [],
                 "statistiche": [], "ancora": None, "ancora_tipo": "listino_medio",
                 "ancora_n_listini": None, "ancora_fonte_unica": False,
                 "ancora_dispersione": None, "ancora_incerta": False, "note": ""}
            per_id[key] = g
            per_titolo[riga["titolo_norm"]].append(key)
            per_norm[riga["titolo_norm"]].append(key)
        for campo in ("boxart", "publisher", "data_uscita"):
            if not g.get(campo) and riga.get(campo):
                g[campo] = riga[campo]
        # prove di uscita fisica: si ACCUMULANO, non si sovrascrivono. Un `or` che parte
        # dal valore della prima fonte resta False se quella fonte ha la scheda digitale.
        if riga.get("cartuccia"):
            g["_eu_gamecard"] = True
        return g
    for r in eu:
        upsert(r)
    for r in us:
        upsert(r)
    # il censimento e' per titolo: si marca la PROVA, non il flag (vedi uscita_fisica)
    for tn in censimento:
        for key in per_norm.get(tn, []):
            per_id[key]["_nel_censimento"] = True
    vinted_per_titolo = collections.defaultdict(list)
    for v in vinted:
        vinted_per_titolo[v["titolo_norm"]].append(v)
    for r in deku:
        for key in per_titolo.get(r["titolo_norm"], []):
            g = per_id[key]
            g["cartuccia"] = g["cartuccia"] or r["cartuccia"]
            for i, val in enumerate(r["listini"]):
                if val and val > 0:
                    g["listini"].append(_riga_listino(i, val, r["data_lettura"]))
            # statistiche: un solo esemplare per tipo, cosi' un titolo che combacia con piu'
            # righe di una fonte non produce voci duplicate.
            tipi_presenti = {s["tipo"] for s in g["statistiche"]}
            if r.get("minimo_negozio_oggi") and "minimo_negozio_oggi" not in tipi_presenti:
                g["statistiche"].append({
                    "tipo": "minimo_negozio_oggi", "valore": round(float(r["minimo_negozio_oggi"]), 2),
                    "n": r.get("n_offerte") or 0, "fonte": "deku_deals",
                    "data_lettura": r["data_lettura"],
                    "etichetta": "minimo in negozio oggi (%d offerte)" % (r.get("n_offerte") or 0)})
                tipi_presenti.add("minimo_negozio_oggi")
            if "usato_mediano" not in tipi_presenti:
                for v in vinted_per_titolo.get(r["titolo_norm"], []):
                    g["statistiche"].append(v)
                    tipi_presenti.add("usato_mediano")
                    break
    aggancia_barcode(list(per_id.values()), barcode)
    for g in per_id.values():
        visti, unici = set(), []
        for l in g["listini"]:
            if (l["tipo"], l["valore"]) not in visti:
                visti.add((l["tipo"], l["valore"]))
                unici.append(l)
        g["listini"] = sorted(unici, key=lambda x: x["tipo"])
        # Solo listini FISICI: l'app e' dedicata alle versioni con cartuccia, quindi
        # il prezzo digitale non entra nel metro di confronto.
        ricalcola_ancora(g)
        g["statistiche"] = sorted(g["statistiche"], key=lambda x: x["tipo"])
    return sorted(per_id.values(), key=lambda x: (x["piattaforma"], x["titolo_norm"]))

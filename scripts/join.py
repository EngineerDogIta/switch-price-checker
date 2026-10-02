"""Unisce le fonti. REGOLA: ogni gioco esce con la stessa forma di prezzo.
ancora = media dei listini FISICI (via prezzo.py): l'app e' dedicata alle versioni con
cartuccia, quindi il listino digitale non entra nel metro. Le distribuzioni vanno in
`statistiche` e non diventano mai la ancora."""
import collections, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prezzo import media_listini_fisici
ETICHETTE = {0: "listino eShop (edizione digitale)", 1: "listino cartuccia"}
# Il tipo di listino per INDICE: l'indice 0 e' sempre il listino digitale, l'1 il fisico.
# UNICA definizione: la usano `_riga_listino()` (per nominare il tipo) e l'aggancio Deku (per
# saltare un tipo gia' presente). Due copie divergono in silenzio, e il sintomo sarebbe un
# listino digitale che finisce nella media delle cartucce.
_TIPO_LISTINO = ("listino_digitale", "listino_fisico")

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

    I 9 casi in cui la sola differenza e' il suffisso di piattaforma sono GIA' nel catalogo: li
    aggancia `unisci()` per questa stessa chiave. Il resto (196) e' di due generi diversi e li
    separa `residuo_deku()`: 128 varianti di EDIZIONE (un altro prodotto, da creare come uscita
    nuova) e 68 titoli che il catalogo non ha. Nessuno dei 196 e' un problema di stringhe.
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


def _ha_listino_fisico(g):
    return any(l.get("tipo") == "listino_fisico" for l in (g.get("listini") or []))


def chiave_scrittura(titolo_norm):
    """Le due chiavi di SCRITTURA dello stesso titolo, dalla piu' stretta alla piu' larga.

    PERCHE' ESISTE, e perche' e' l'ULTIMO dei ripieghi. `unisci()` unisce per titolo esatto,
    `chiave_piattaforma()` toglie il rumore di piattaforma. Restano le differenze di SCRITTURA
    dello stesso titolo — misurate il 2026-10-01 sui titoli Deku che il catalogo non ha:
      `Asterix & Obelix XXL 3 - The Crystal Menhir`  <->  `Asterix & Obelix XXL3: ...`
      `The Witcher 3: Wild Hunt`                      <->  `Witcher 3: Wild Hunt, The`
    Sono 6 su 202: la stragrande maggioranza (196) NON ha alcun candidato e non va fusa.

    `compatto` toglie spazi e punteggiatura; `ordinato` ordina le parole (l'articolo finale
    «The»). NON toccano mai le parole di EDIZIONE: e' la stessa regola di `chiave_piattaforma`,
    e per questo `limited edition` resta una chiave diversa.
    """
    return (re.sub(r"[^a-z0-9]+", "", titolo_norm),
            " ".join(sorted(titolo_norm.split())))


def chiave_titolo_base(titolo_norm):
    """La chiave per AGGANCIARE un identificatore esterno (l'EAN), non per unire i giochi.

    PERCHE' ESISTE, e perche' le tre chiavi di sopra non bastano. `chiave_piattaforma()`
    toglie il rumore di piattaforma, `chiave_scrittura()` lega `The X` / `X, The`. Ma la
    scrittura dell'ARTICOLO IN CODA produce anche una seconda differenza: l'ordine delle
    parole. Misurato il 2026-10-02 sul caso reale dell'utente:

        `legend of zelda tears of the kingdom the`   (catalogo)
        `legend of zelda tears of the kingdom`       (fonte CeX IT e barcode.json)

    `chiave_scrittura()` su questo titolo produce anche `kingdom legend of of tears the
    the zelda`, che non combacia con niente: la riga resta orfana e l'EAN della scatola
    italiana non entra. Toglie l'articolo INIZIALE e quello IN Coda e rende irrilevante
    l'ordine: sono le due scritture dello stesso titolo. Sull'esempio sopra basta una
    parola su otto, quindi il rischio di accostare due prodotti diversi e' alto e la
    chiave va usata SOLO con UN candidato (o con la piu' stretta delle chiavi).

    NON tocca MAI le parole di EDIZIONE (regola P3 di `chiave_piattaforma`): «Complete
    Adventure» non e' «The Complete Adventure». La differenza c'e' ed e' voluta: quella
    regola e' la ragione per cui questo repo non ha fuso 42 prodotti distinti.
    """
    parole = titolo_norm.split()
    if parole and parole[0] in ("the", "a", "an"):
        parole = parole[1:]
    if parole and parole[-1] in ("the", "a", "an"):
        parole = parole[:-1]
    return " ".join(sorted(parole))


def _candidato_deku(per_norm, orfani, r):
    """Il gioco a cui appartiene una riga Deku, e il motivo. UNICO criterio: lo usano sia
    l'aggancio sia la diagnosi del residuo (`residuo_deku`), cosi' un gioco che la diagnosi
    dichiara «non agganciabile» e' esattamente quello che l'aggancio salta.

    Restituisce (gioco, esito). Esiti: `servito` (ha gia' il listino fisico), `titolo`,
    `chiave`, `scrittura`, `ambiguo`, `nessuno`.
    """
    omonimi = per_norm.get(r["titolo_norm"], [])
    if any(_ha_listino_fisico(g) for g in omonimi):
        return None, "servito"
    if len(omonimi) == 1:
        return omonimi[0], "titolo"
    if len(omonimi) > 1:
        return None, "ambiguo"
    for nome, chiave in (("chiave", chiave_piattaforma(r["titolo_norm"])),
                         ("scrittura", chiave_scrittura(r["titolo_norm"])[0]),
                         ("scrittura", chiave_scrittura(r["titolo_norm"])[1])):
        cand = orfani.get(chiave, [])
        if len(cand) == 1:
            return cand[0], nome
        if len(cand) > 1:
            return None, "ambiguo"
    return None, "nessuno"


def aggancia_listini_deku(catalogo, deku):
    """I listini Deku ai giochi nati DOPO l'unione. Restituisce quanti giochi ha agganciato.

    DUE DIFETTI, in ordine di scoperta.

    (1) L'ORDINE, il terzo di questo repo. Il join di Deku vive dentro `unisci()` e unisce per
    titolo esatto, ma i titoli del censimento r/NSCollectors entrano in `aggiungi_mancanti()`,
    che gira **dopo**: un gioco nato li' non poteva ricevere il suo listino Deku, qualunque
    fosse la somiglianza dei titoli, perche' al momento dell'unione non esisteva ancora.
    Misurato: `Dungeons 4 - Nintendo Switch Edition` (dal censimento) e `Dungeons 4` (in Deku)
    non si incontravano mai. Corretto a settembre: questa funzione gira dopo il censimento.

    (2) LA PRESUNZIONE, ed e' quello che questa versione corregge. La guardia
    `per_titolo_esatto(catalogo, r["titolo_norm"])` saltava la riga quando nel catalogo ESISTEVA
    un gioco con quel titolo, leggendo **l'esistenza del titolo come prova dell'aggancio**.
    Falso: `unisci()` unisce per titolo esatto e quei giochi non hanno ancora alcun listino —
    sono i titoli entrati dal censimento, con `cart_id` e nessun prezzo. Misurato il
    2026-10-01: **130 coppie** (gioco senza listino fisico, riga Deku col titolo esatto e
    `listino_card`), **118 giochi recuperabili** (`1971 Project Helios: Collector's Edition`
    39,90 · `Bakugan: Champions of Vestroia` 48,58 · `20XX / 30XX` 39,99 · `Among Us: Crewmate
    Edition` 36,99), e questa seconda passata agganciava **0**. Con la correzione, in due giri
    (agganci + chiave di scrittura): `listino_fisico` 1138 -> 1262 e osservazioni 5633 -> 5948.

    TRE CONDIZIONI, perche' unire titoli e' la mossa che questo repo ha gia' sbagliato due volte
    (17 coppie corto/lungo, 45 righe con l'editore nel cart_id):
      1. le tre chiavi tolgono SOLO il rumore di piattaforma e le differenze di SCRITTURA — mai
         le parole di edizione;
      2. UN SOLO candidato: con due righe il prezzo andrebbe a una edizione a caso
         (`30-in-1 Game Collection` -> Vol.1 e Vol.2), con due omonimi a un gioco a caso;
      3. il candidato NON ha GIA' un `listino_fisico`: se ce l'ha, la riga e' stata servita e i
         due titoli sono due PRODOTTI con prezzi distinti (`9 R.I.P. Limited Edition` contro
         `9 R.I.P.` gia' prezzato).
    Il tipo gia' presente sulla riga viene saltato: due `listino_digitale` sullo stesso gioco
    sarebbero due prezzi eShop diversi, e il primo e' quello letto da `unisci()`.

    Il resto delle righe Deku (196 su 1428, misurate il 2026-10-01) ha un titolo che il catalogo
    non ha: non si indovina, si conta in `residuo_deku()` e non entra nel catalogo.
    """
    per_norm = collections.defaultdict(list)
    for g in catalogo:
        per_norm[g["titolo_norm"]].append(g)
    orfani = collections.defaultdict(list)
    for g in catalogo:
        if not g["listini"]:
            for k in (chiave_piattaforma(g["titolo_norm"]), *chiave_scrittura(g["titolo_norm"])):
                orfani[k].append(g)
    n = 0
    for r in deku:
        if not any(v for v in (r["listini"] or [])):
            continue
        g, _esito = _candidato_deku(per_norm, orfani, r)
        if g is None:
            continue
        aggiunti = 0
        for i, val in enumerate(r["listini"]):
            if val and val > 0 and not any(l["tipo"] == _TIPO_LISTINO[i] for l in g["listini"]):
                g["listini"].append(_riga_listino(i, val, r["data_lettura"]))
                aggiunti += 1
        if not aggiunti:
            continue                     # nessun listino: niente minimo, niente ricalcolo
        stat = _minimo_negozio_oggi(r)
        if stat and not any(s["tipo"] == "minimo_negozio_oggi" for s in g["statistiche"]):
            g["statistiche"].append(stat)
        g["listini"] = sorted(g["listini"], key=lambda x: x["tipo"])
        g["statistiche"] = sorted(g["statistiche"], key=lambda x: x["tipo"])
        ricalcola_ancora(g)
        for k in (chiave_piattaforma(g["titolo_norm"]), *chiave_scrittura(g["titolo_norm"])):
            orfani.pop(k, None)
        n += 1
    return n


def residuo_deku(catalogo, deku):
    """Le righe Deku col listino che restano fuori dal catalogo, in DUE gruppi.

    PERCHE' ESISTE. Un residuo non dichiarato e' indistinguibile da un guasto. La differenza
    fra i due gruppi decide il lavoro:
      - `edizione_variante`: il titolo del catalogo e' un PREFISSO di quello della fonte
        (`9 R.I.P.` / `9 R.I.P. Limited Edition`). Sono due PRODOTTI.
      - `titolo_nuovo`: il catalogo non ha nulla di simile. Lacuna di copertura.

    «SERVITA» si prova con gli STESSI criteri dell'aggancio: titolo esatto, chiave di
    piattaforma, oppure chiave di scrittura. Il prefisso invece NON e' un criterio di servizio —
    e' la classificazione di cio' che resta.

    Si chiama DOPO `aggancia_listini_deku`: chiamarla prima conterebbe come residuo le righe
    che l'aggancio ha appena servito.
    """
    titoli = {g["titolo_norm"] for g in catalogo}
    chiavi = {chiave_piattaforma(g["titolo_norm"]) for g in catalogo}
    scritt = set()
    for g in catalogo:
        scritt.update(chiave_scrittura(g["titolo_norm"]))
    lunghi = [t for t in titoli if len(t) >= 6]     # sotto 6 caratteri il prefisso non dice nulla
    classi = {"edizione_variante": [], "titolo_nuovo": []}
    for r in deku:
        if not any(v for v in (r["listini"] or [])):
            continue
        t = r["titolo_norm"]
        c3, c4 = chiave_scrittura(t)
        if t in titoli or chiave_piattaforma(t) in chiavi or c3 in scritt or c4 in scritt:
            continue                                # servita dal catalogo: non e' residuo
        if any(t.startswith(x + " ") or t.startswith(x + ":") for x in lunghi):
            classi["edizione_variante"].append(r["titolo"])
        else:
            classi["titolo_nuovo"].append(r["titolo"])
    return classi


def aggancia_barcode(giochi, barcode, candidato_unico=False):
    """Aggancia gli EAN ai giochi. Due modalita', e la differenza e' la REGOLA, non un dettaglio.

    1) `candidato_unico=False` (default, usato da `unisci()`): si raccolgono TUTTI i
    candidati del titolo compatibili con la piattaforma. Prima si prendeva `[:1]`, cioe'
    il PRIMO della lista, e un conflitto uno-a-molti (due scatole dello stesso titolo)
    perdeva in silenzio. Misurato il 2026-10-02: 196 titoli di `barcode.json` portano
    piu' di un EAN e il `[:1]` ne scartava 231.

    2) `candidato_unico=True` (usato da `arricchisci_barcode()`): un solo EAN per gioco,
    mai due. Serve perche' quel percorso NON ha un elenco di righe di fonte da cui
    prendere tutti i codici: prende un EAN da ogni chiave, e con la chiave nuova
    (l'articolo in coda, che lega due SCRITTURE dello stesso titolo) due EAN diversi
    finirebbero sullo stesso gioco. Misurato su Zelda TotK: il barcode.json porta
    `0045496597092` e `0045496478759` sotto lo stesso titolo, e sono due scatole diverse.

    L'orfano non si scarta MAI in silenzio: resta con esito='orfano'.
    """
    idx, per_titolo = collections.defaultdict(list), collections.defaultdict(list)
    for b in barcode:
        idx[(b["titolo_norm"], b["piattaforma"])].append(b)
        per_titolo[b["titolo_norm"]].append(b)
    n, usati = 0, set()
    for g in giochi:
        candidati = idx.get((g["titolo_norm"], g["piattaforma"]), [])
        if not candidati:
            candidati = [b for b in per_titolo.get(g["titolo_norm"], [])
                         if b["piattaforma"] in ("da_risolvere", g["piattaforma"])]
        if candidato_unico:
            # UN solo EAN nuovo per gioco: il primo candidato che ne porta uno nuovo.
            candidati = [b for b in candidati if b["ean"] not in g["barcode"]][:1]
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
    """Una riga di listino. UNICA costruzione: `unisci()` e `aggancia_listini_deku()` devono
    produrre la stessa forma, o i giochi agganciati dopo l'unione avrebbero listini che il resto
    della pipeline non riconosce (l'ancora li ignora, l'etichetta li mostra male)."""
    return {"tipo": _TIPO_LISTINO[indice], "valore": round(float(valore), 2),
            "fonte": "deku_deals", "data_lettura": data_lettura, "etichetta": ETICHETTE[indice]}


def _minimo_negozio_oggi(r):
    """La statistica «minimo in negozio oggi», o None se la fonte non la porta.

    UNICA costruzione: la usavano `unisci()` e `aggancia_listini_deku()`. Tre copie di un
    dizionario a sei campi sono tre posti in cui dimenticare `fonte` o `n`.
    """
    if not r.get("minimo_negozio_oggi"):
        return None
    return {"tipo": "minimo_negozio_oggi", "valore": round(float(r["minimo_negozio_oggi"]), 2),
            "n": r.get("n_offerte") or 0, "fonte": "deku_deals",
            "data_lettura": r["data_lettura"],
            "etichetta": "minimo in negozio oggi (%d offerte)" % (r.get("n_offerte") or 0)}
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
            stat = _minimo_negozio_oggi(r)
            if stat and "minimo_negozio_oggi" not in tipi_presenti:
                g["statistiche"].append(stat)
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

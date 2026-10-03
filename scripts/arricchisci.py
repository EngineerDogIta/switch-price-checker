"""Arricchisce il canonico (`data/canonico/`) con le fonti gia' in casa.

PERCHE' ESISTE. Il report di copertura (2026-10-02) misura i buchi: 2000 giochi senza
EAN, 1934 senza numero di catalogo, 2310 senza regione dell'edizione, 1422 senza alcun
prezzo. Una parte di quei buchi NON richiede una fonte nuova: il dato e' gia' nelle
fonti che la pipeline importa (`data/fonti/`), ma non era mai stato riportato nel
canonico. Questo script lo fa, con regole DICHIARATE, e lo rifa' in modo idempotente
quando le fonti si aggiornano.

COSA ARRICCHISCE, e da dove (ogni regola richiede un match UNICO — vedi sotto):

  Anagrafica (`giochi.json`) da `data/fonti/nscollectors.json` (censimento fisico EUR):
    - `cart_id`, `codice_nintendo`, `regione_cartuccia`  (il cart_id mancava su 563 giochi
      presenti nel censimento: il codice era ricavabile, non raccolto);
    - `regione_edizione`  (il suffisso regionale del cart_id: e' un campo derivabile, non
      un'informazione nuova);
    - `numero_catalogo`  (il numero di catalogo dell'etichetta, es. `SuRG #129`: si prende
      SOLO il valore non-`Standard`, che e' una tiratura, non un numero di catalogo);
    - `edizione` + `tirature` + `edizione_limitata`  (dall'`Edition Info` del censimento).
  Anagrafica da `data/canonico/releases.json`:
    - `data_uscita`  (dalle uscite regionali, quando il gioco non ha la data).
  Prezzi (`barcode`) da `data/fonti/cex.json` (IT, EUR) e `data/fonti/cex_uk.json` (UK, GBP):
    - `barcode[]`  (gli EAN sono l'`boxId` di CeX; l'IT copre la scatola italiana, l'UK i
      titoli che l'IT non tratta).
  Prezzi (log + snapshot) dalle stesse due fonti:
    - `usato_negozio`, `acquisto_contanti`, `permuta`  (le tre quotazioni di negozio).

LA REGOLA CHE VALE PER TUTTO: **match UNICO, o non si tocca.** Un arricchimento per solo
titolo (o per un prefisso) fonderebbe due PRODOTTI distinti — l'errore che questo repo ha
gia' pagato due volte (`9 R.I.P. Limited Edition` contro `9 R.I.P.`). Quindi ogni
recupero usa le stesse tre chiavi di `join.chiave_piattaforma`/`chiave_scrittura` (mai le
parole di edizione) e pretende UN solo candidato; se ce ne sono due, si salta e si conta.
La chiave di scrittura e' l'ultimo ripiego e serve solo a legare varianti di SCRITTURA
(«The X» / «X, The»), non di edizione.

LA VALUTA DEI PREZZI. L'app serve il negozio italiano: per ogni tipo si sceglie il prezzo
in EUR (`cex_it`) e si usa il Regno Unito (`cex_uk`) SOLO per riempire un buco di tipo.
Un blocco con due valute non viene mai creato — una media fra euro e sterline non e' un
prezzo (stessa regola di `media_listini_fisici`).

USO:
    arricchisci.py --prova    # misura e stampa, non scrive nulla
    arricchisci.py            # scrive (atomico) canonico, log e snapshot
"""
import argparse
import collections
import json
import os
import re
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
from canonico import DOMINIO, fold_prezzi, scrivi_atomico          # noqa: E402
from join import chiave_piattaforma, chiave_scrittura, chiave_titolo_base   # noqa: E402
from normalize import ean13_valido                                 # noqa: E402

FONTI = os.path.join(BASE, "data", "fonti")

# Un cart_id valido per il canonico: `LA-H-<CODICE>-<REGIONE>`. NON basta `^LA-H-.+-.+$`:
# `.+` assorbe anche `" / "`, quindi una cella con DUE codici (`"LA-H-ATPDA-EUR / LA-H-ATPDC-EUR"`)
# passava come «valida». La regola qui e' esplicita: nessun `" / "`, e la regione e' l'ultima
# parte (`EUR`, `EUR1`, `USA1`). E' la stessa forma che valida `verify.cart_id_valido`.
_CART_ID_VALIDO = re.compile(r"^LA-H-.+-[A-Z]{3}[0-9]?$")


def cart_id_di_forma_valida(cart_id) -> bool:
    """La forma di un `cart_id`, senza `" / "`. Vedi `verify.cart_id_valido` per il perche'."""
    cid = (cart_id or "").strip()
    if not cid or " / " in cid or "/" in cid:
        return False
    return bool(_CART_ID_VALIDO.match(cid))
# I tre tipi di statistica di negozio e il campo CeX che li porta.
TIPI_NEGOZIO = (("usato_negozio", "prezzo_vendita"),
                ("acquisto_contanti", "prezzo_contanti"),
                ("permuta", "prezzo_permuta"))


# ------------------------------------------------------------------ input

def _leggi(percorso, default=None):
    if not os.path.exists(percorso):
        print(f"  ATTENZIONE: {os.path.relpath(percorso, BASE)} assente, salto",
              file=sys.stderr)
        return default
    with open(percorso, encoding="utf-8") as f:
        d = json.load(f)
    return d["righe"] if isinstance(d, dict) else d


def _indice_per_chiavi(righe):
    """{titolo_norm: [righe]} + gli indici ALLENTATI per piattaforma, scrittura e articolo.

    UNICA costruzione: la usano barcode e prezzi, cosi' le due regole non possono
    divergere (un gioco che riceve l'EAN deve ricevere anche il prezzo).
    """
    per_titolo = collections.defaultdict(list)
    for r in righe:
        per_titolo[r["titolo_norm"]].append(r)
    per_plat, per_scrittura, per_articolo = (collections.defaultdict(list) for _ in range(3))
    for k, v in per_titolo.items():
        per_plat[chiave_piattaforma(k)].extend(v)
        a, b = chiave_scrittura(k)
        per_scrittura[a].extend(v)
        per_scrittura[b].extend(v)
        per_articolo[chiave_titolo_base(k)].extend(v)
    return per_titolo, per_plat, per_scrittura, per_articolo


def _candidato(g, indici, solo_strette=False):
    """Il candidato UNICO per un gioco, e la chiave che l'ha trovato.

    Ritorna (riga, esito) con esito in {titolo, piattaforma, scrittura, articolo} o
    (None, None). Le chiavi allentate sono accettate SOLO se danno UN candidato: con due
    si salta.

    L'ordine dei ripieghi va DALLA PIU' STRETTA alla PIU' LARGA, e l'ultimo e' la chiave
    dell'ARTICOLO IN CODA (`chiave_titolo_base`): e' quella che lega
    `legend of zelda tears of the kingdom` a `... kingdom the`, ed e' anche la piu'
    rischiosa (basta una parola su otto), quindi sta in fondo e con UN candidato solo.

    `solo_strette=True` limita al titolo ESATTO. Serve a chi ha un'identita' PROVVISORIA
    (vedi `arricchisci_barcode`): le chiavi allentate decidono un'identita' che il
    canonico ha dichiarato non decisa, e creano una riga doppia.
    """
    per_titolo, per_plat, per_scrittura, per_articolo = indici
    esatto = per_titolo.get(g["titolo_norm"], [])
    if esatto:
        # gli omonimi sono lo STESSO titolo normalizzato: si prende il primo, come fa
        # `unisci()` (il titolo esatto e' la chiave piu' forte).
        return esatto[0], "titolo"
    if solo_strette:
        return None, None
    for esito, chiave, tab in (("piattaforma", chiave_piattaforma(g["titolo_norm"]), per_plat),
                               ("scrittura", chiave_scrittura(g["titolo_norm"])[0], per_scrittura),
                               ("scrittura", chiave_scrittura(g["titolo_norm"])[1], per_scrittura),
                               ("articolo", chiave_titolo_base(g["titolo_norm"]), per_articolo)):
        cand = tab.get(chiave, [])
        if len(cand) == 1:
            return cand[0], esito
        if len(cand) > 1:
            return None, "ambiguo"
    return None, None


# ------------------------------------------------------------------ anagrafica

def arricchisci_anagrafica(giochi, nsc, releases, conta):
    """Riempe i campi dell'anagrafica che le fonti gia' portavano. Idempotente: agisce
    solo sui campi vuoti."""
    nsc_per_titolo = collections.defaultdict(list)
    for r in nsc:
        nsc_per_titolo[r["titolo_norm"]].append(r)

    def base(cart_id):
        return cart_id.rsplit("-", 1)[0] if cart_id and "-" in cart_id else None

    rel_per_base = collections.defaultdict(list)
    for r in releases:
        b = base(r["cart_id"])
        if b:
            rel_per_base[b].append(r)

    # codici gia' rivendicati da un ALTRO titolo: un codice che altri usa non si riassegna
    rivendicati = collections.defaultdict(set)
    for g in giochi:
        if g["codice_nintendo"]:
            rivendicati[g["codice_nintendo"]].add(g["titolo_norm"])

    for g in giochi:
        tn = g["titolo_norm"]

        # 0. RIPARAZIONE: un cart_id che contiene DUE codici (`"LA-H-ATPDA-EUR / LA-H-ATPDC-EUR"`)
        #    non e' un cart_id. Succedeva per due giochi, ed e' rimasto nel canonico perche' i
        #    passi sotto non correggono mai un campo valorizzato. Il censimento ora ne produce due
        #    righe separate (una per codice): si RIPARA dal censimento quando c'e', altrimenti si
        #    tiene il PRIMO codice — quello del titolo, stando alla convenzione del foglio.
        if g["cart_id"] and not cart_id_di_forma_valida(g["cart_id"]):
            candidati = [r for r in nsc_per_titolo.get(tn, [])
                         if cart_id_di_forma_valida(r.get("cart_id"))]
            if candidati:
                g["cart_id"] = candidati[0]["cart_id"]
                g["codice_nintendo"] = candidati[0].get("codice_gioco") or g["codice_nintendo"]
            else:
                g["cart_id"] = g["cart_id"].split(" / ")[0].strip()
            suffix = g["cart_id"].rsplit("-", 1)[-1]
            if len(suffix) >= 3:
                # Sempre allineato al NUOVO cart_id: se restasse `EUR1` accanto a un `...-EUR`
                # i due campi si contraddirebbero (regione_cartuccia e' il suffisso del cart_id).
                g["regione_cartuccia"] = suffix
            conta["cart_id_riparato"] = conta.get("cart_id_riparato", 0) + 1

        # 1. cart_id + codice + regione: dal censimento, riga valida e senza ambiguita'
        if not g["cart_id"]:
            righe = [r for r in nsc_per_titolo.get(tn, [])
                     if cart_id_di_forma_valida(r.get("cart_id"))]
            codici = {r["codice_gioco"] for r in righe if r.get("codice_gioco")}
            if righe and len(codici) <= 1:
                if not any(rivendicati.get(c) and rivendicati[c] != {tn} for c in codici):
                    g["cart_id"] = righe[0]["cart_id"]
                    g["codice_nintendo"] = righe[0]["codice_gioco"] or g["codice_nintendo"]
                    g["regione_cartuccia"] = righe[0]["cart_id"].rsplit("-", 1)[-1]
                    conta["cart_id"] += 1

        # 2. regione_edizione: e' il suffisso regionale del cart_id (campo derivabile).
        #    Il censimento puo' avere un suffisso piu' preciso (`EUR1`), che prevale.
        if g["cart_id"] and not g["regione_edizione"]:
            suff = g["cart_id"].rsplit("-", 1)[-1]
            for r in nsc_per_titolo.get(tn, []):
                if r.get("suffisso_regione"):
                    suff = r["suffisso_regione"]
                    break
            g["regione_edizione"] = suff
            conta["regione_edizione"] += 1

        # 3. numero_catalogo: SOLO il numero d'etichetta (non `Standard`, che e' una
        #    tiratura e non un numero di catalogo). Un valore solo, o si salta.
        if not g.get("numero_catalogo"):
            vals = {r["numero_catalogo"] for r in nsc_per_titolo.get(tn, [])
                    if r.get("numero_catalogo") and r["numero_catalogo"] != "Standard"}
            if len(vals) == 1:
                g["numero_catalogo"] = vals.pop()
                conta["numero_catalogo"] += 1

        # 4. edizione + tirature: dall'`Edition Info` del censimento, se non c'e' gia'.
        if not g.get("edizione"):
            eds = {r["edizione"] for r in nsc_per_titolo.get(tn, []) if r.get("edizione")}
            if len(eds) == 1:
                r = next(r for r in nsc_per_titolo[tn] if r.get("edizione"))
                g["edizione"] = r["edizione"]
                g["edizione_limitata"] = 1 if r.get("edizione_limitata") else 0
                if r.get("tirature"):
                    g["tirature"] = [[t, q] for t, q in r["tirature"]]
                conta["edizione"] += 1

        # 5. data_uscita: dalle uscite regionali (la prima rilasciata), se manca.
        if not g["data_uscita"] and g["cart_id"]:
            cand = [r for r in rel_per_base.get(base(g["cart_id"]), []) if r.get("data_uscita")]
            eu = [r for r in cand if r["regione"] == "EU"]
            scelta = sorted(eu or cand, key=lambda r: r["data_uscita"])
            if scelta:
                g["data_uscita"] = scelta[0]["data_uscita"]
                conta["data_uscita"] += 1
    return giochi


# ------------------------------------------------------------------ barcode

def ean_recuperabili(giochi, fonti):
    """Le righe di fonte che sono una PERDITA, non un residuo. Ritorna [(fonte, ean, uid)].

    PERCHE' ESISTE, ED E' IL GATE DELLA COPERTURA. `verify.py` non aveva alcuna soglia di
    RECUPERO: un EAN che entra in una fonte e non raggiunge nessun gioco spariva senza un
    errore. E' la forma esatta dei «96 giochi senza il loro barcode» gia' pagati una volta.

    Il residuo grezzo (1638 righe il 2026-10-02) e' FISIOLOGICO: sono giochi che il
    catalogo non ha. La sottoclasse che conta e' un'ALTRA, e ha TRE condizioni, tutte
    necessarie, o si contano come perdite cose che non lo sono:

      1. il gioco ESISTE in catalogo, e' SENZA EAN, e il candidato e' UNICO;
      2. il candidato si trova con lo STESSO criterio dell'aggancio — le righe con
         `stato_identita: 'provvisoria'` accettano solo il titolo esatto
         (`_candidato(..., solo_strette=True)`). Senza questa condizione il gate
         dichiarerebbe recuperabili 24 righe che l'aggancio salta DI PROPOSITO: sono i
         giochi `nsw1:tmp:…`, duplicati per titolo di una riga confermata;
      3. l'EAN non e' in NESSUN gioco del catalogo, E il gioco candidato e' SENZA alcun EAN.
         Se un'altra riga l'ha gia' preso — e' il caso di `nsw1:AXN7A` e della sua gemella
         `nsw1:ean:…`, che portano lo stesso codice — non e' una perdita: e' un EAN
         assegnato una volta sola. E se il gioco un EAN ce l'ha gia' (magari da un'altra
         fonte), la riga di fonte in piu' e' la SECONDA scatola dello stesso titolo:
         l'aggancio ne prende una per gioco, di proposito.

    Solo le tre condizioni insieme dicono «la fonte conosce il gioco, il gioco e' in casa,
    SENZA codice, e il codice non arriva». Misurato: con la definizione larga (solo la 1)
    33 righe; con la 1+2, 3 righe (tutte di giochi che un EAN l'avevano gia' preso altrove);
    con la definizione corretta, 0 — che e' il valore atteso a valle dei Task 1-2.
    """
    in_catalogo = {e for g in giochi for e in g["barcode"]}
    recuperabili = []
    for etichetta, righe in fonti:
        indici = _indice_per_chiavi([r for r in righe if ean13_valido(r["ean"])])
        for g in giochi:
            if g["barcode"]:
                continue
            r, _esito = _candidato(g, indici,
                                   solo_strette=g.get("stato_identita") == "provvisoria")
            if r and r["ean"] not in in_catalogo:
                recuperabili.append((etichetta, r["ean"], g["uid"]))
    return recuperabili


def arricchisci_barcode(giochi, fonti):
    """Aggiunge UN EAN per gioco dalle fonti a barre in casa.

    `fonti` e' una tupla di elenchi di righe: `(cex_it, cex_uk, barcode)`. Il `barcode.json`
    (Rola Games + Open Products Facts) era una fonte di EAN che la pipeline NON portava nel
    canonico: l'ingest la usa, questo arricchimento no — e il gate della copertura lo ha
    trovato, perche' contava `the walking dead the final season` (riga di `barcode.json`)
    come una perdita mentre nessuno la leggeva. Aggiungere la terza fonte chiude anche
    quella classe: misurato, +1 EAN su `nsw1:APV9A`.

    Il primo per titolo ESATTO, poi piattaforma, poi scrittura, poi l'articolo in coda
    (vedi `_candidato`). UNO SOLO per gioco: qui le righe di fonte sono indicizzate una
    volta e le chiavi allentate possono pescare due EAN diversi dello stesso titolo
    (misurato su Zelda TotK: `0045496597092` e `0045496478759`, due scatole diverse), e
    in questo percorso non c'e' l'elenco dei candidati da prendere tutti.

    E UNA GUARDIA SULL'IDENTITA'. I giochi con `stato_identita: 'provvisoria'` (398, nati
    dal dump nintendo_eu senza codice) NON esistono nel canonico quando parte la pipeline:
    sono creati da `esporta.py`, e per titolo identico a un gioco confermato producono una
    RIGA DOPPIA — misurato: `nsw1:tmp:the legend of zelda links awakening` compare accanto
    a `nsw1:AR3NA`, e la chiave articolo agganciava lo stesso EAN a tutte e due. Un EAN
    agganciato a due righe non e' un arricchimento: e' un'identita' decisa a meta'. Per
    quelle righe valgono SOLO le chiavi strette (il titolo esatto), e l'EAN che il canone
    ha gia' preso non si riprende.
    """
    # Gli indici si costruiscono UNA volta: farlo dentro il ciclo dei giochi sarebbe
    # O(2919 x righe) e ricostruirebbe lo stesso indice 2919 volte.
    indici = [_indice_per_chiavi([r for r in righe if ean13_valido(r["ean"])]) for righe in fonti]
    aggiunti = 0
    visti = collections.defaultdict(set)      # ean -> gli uid che l'hanno gia' preso
    for g in giochi:
        presenti = set(g["barcode"])
        righe = []
        for tab in indici:
            r, _esito = _candidato(g, tab,
                                   solo_strette=g.get("stato_identita") == "provvisoria")
            if r:
                righe.append(r)
        nuovi = {r["ean"] for r in righe
                 if r["ean"] not in presenti and not visti[r["ean"]]}
        if nuovi:
            g["barcode"] = sorted(presenti | nuovi)
            aggiunti += 1
        for e in nuovi:
            visti[e].add(g["uid"])
    return aggiunti


# ------------------------------------------------------------------ prezzi

def eventi_prezzi(giochi, cex, corrente, seq_iniziale):
    """Le statistiche di negozio mancanti, come eventi del log.

    UNA SOLA VALUTA PER GIOCO, e il perche' non e' ovvio. `riepilogoPrezzi` raggruppa i
    TIPI in due blocchi (acquisto / ritiro): un gioco col minimo Deku in EUR e l'usato di
    CeX in GBP avrebbe un blocco con DUE valute, e la media fra euro e sterline non e' un
    prezzo (stessa regola di `media_listini_fisici`). Non basta quindi scegliere la valuta
    per TIPO: si sceglie il MERCATO per GIOCO.
      - se il gioco ha gia' prezzi in una valuta, si usa il mercato di quella valuta
        (EUR -> cex_it, GBP -> cex_uk) e si riempiono solo i buchi;
      - se il gioco non ha alcun prezzo, si prende il primo mercato che ne ha uno
        (l'IT, che e' il mercato dell'app, poi il Regno Unito).
    """
    indici = [(mercato, _indice_per_chiavi(righe))
              for mercato, righe in (("cex_it", cex[0]), ("cex_uk", cex[1]))]
    VALUTA = {"cex_it": "EUR", "cex_uk": "GBP"}
    nuovi = []
    seq = seq_iniziale
    for g in giochi:
        oss = corrente.get(g["uid"], [])
        presenti = {o["tipo"] for o in oss}
        valute = {o["valuta"] for o in oss}
        if len(valute) > 1:
            continue                       # gia' misto: non lo si peggiora, non lo si tocca
        # il mercato del gioco: quello della valuta che ha gia', o il primo con un prezzo
        if valute:
            valuta = next(iter(valute))
            mercati = [m for m, _ in indici if VALUTA[m] == valuta]
        else:
            mercati = [m for m, _ in indici]
        trovati = {m: _candidato(g, tab)[0] for m, tab in indici}
        if not valute:
            mercati = [m for m in mercati if trovati.get(m)] or []
            mercati = mercati[:1]          # UN solo mercato per gioco: niente valute miste
        for tipo, campo in TIPI_NEGOZIO:
            if tipo in presenti:
                continue
            for mercato in mercati:
                r = trovati.get(mercato)
                if r and r.get(campo):
                    seq += 1
                    nuovi.append({
                        "seq": seq, "uid": g["uid"], "tipo": tipo,
                        "valore": round(float(r[campo]), 2), "valuta": VALUTA[mercato],
                        "fonte": mercato, "data_lettura": r["data_lettura"],
                        "n": r.get("negozi") or 0, "origine": "fonte", "evento": "corrente",
                        "archiviato_il": time.strftime("%Y-%m-%d %H:%M:%S"),
                    })
                    presenti.add(tipo)
                    break
    return nuovi


# ------------------------------------------------------------------ main

def _leggi_log():
    eventi = []
    cartella = os.path.join(DOMINIO, "prezzi")
    for nome in sorted(os.listdir(cartella)):
        if nome.startswith("prezzi-") and nome.endswith(".ndjson"):
            with open(os.path.join(cartella, nome), encoding="utf-8") as f:
                for riga in f:
                    if riga.strip():
                        eventi.append(json.loads(riga))
    eventi.sort(key=lambda e: e["seq"])
    return eventi


def arricchisci_riferimenti():
    """Dichiara in `riferimenti.json` le fonti che l'arricchimento usa. E' un requisito
    del gate: ogni `fonte` citata nei prezzi deve esistere in `riferimenti.fonte`, o
    l'arricchimento introduce una FK rotta."""
    percorso = os.path.join(DOMINIO, "riferimenti.json")
    with open(percorso, encoding="utf-8") as f:
        rif = json.load(f)
    aggiunte = 0
    for chiave, nome, url in (("cex_uk", "CeX Regno Unito", "https://uk.webuy.com/"),):
        if chiave not in rif["fonte"]:
            rif["fonte"][chiave] = {"licenza": None, "nome": nome, "tipo": "statistica",
                                    "url": url}
            aggiunte += 1
    return rif, aggiunte


def main(argv=None):
    ap = argparse.ArgumentParser(description="Arricchisce il canonico dalle fonti in casa")
    ap.add_argument("--prova", action="store_true", help="misura e stampa, non scrive")
    a = ap.parse_args(argv)

    giochi = _leggi(os.path.join(DOMINIO, "giochi.json"))
    releases = _leggi(os.path.join(DOMINIO, "releases.json"))
    nsc = _leggi(os.path.join(FONTI, "nscollectors.json"), default=[]) or []
    cex_it = _leggi(os.path.join(FONTI, "cex.json"), default=[]) or []
    cex_uk = _leggi(os.path.join(FONTI, "cex_uk.json"), default=[]) or []
    # `barcode.json` (Rola Games + Open Products Facts): una fonte di EAN che l'ingest usa e
    # che questo arricchimento NON leggeva. Il gate della copertura l'ha trovata.
    barcode = _leggi(os.path.join(FONTI, "barcode.json"), default=[]) or []
    eventi = _leggi_log()
    corrente = json.load(open(os.path.join(DOMINIO, "prezzi", "prezzi_corrente.json"),
                              encoding="utf-8"))

    conta = collections.Counter()
    prima_ean = {g["uid"]: set(g["barcode"]) for g in giochi}
    prima_con_ean = sum(1 for g in giochi if g["barcode"])
    prima_prezzi = sum(1 for g in giochi if g["uid"] in corrente)
    arricchisci_anagrafica(giochi, nsc, releases, conta)
    n_bc = arricchisci_barcode(giochi, (cex_it, cex_uk, barcode))
    nuovi = eventi_prezzi(giochi, (cex_it, cex_uk), corrente, max(e["seq"] for e in eventi))
    rif, n_fonti = arricchisci_riferimenti()

    # I NUMERI DELL'ARRICCHIMENTO. Il conteggio «N giochi hanno ricevuto un EAN nuovo»
    # e' un numero di GIOCHI, non di EAN: con la chiave nuova un gioco puo' ricevere piu'
    # di un codice (e' il caso di Zelda TotK: la scatola IT `0045496478759` e la sua
    # variante `0045496597092`). Si stampano tutti e due, o il numero che il diff
    # dichiara non e' rimisurabile.
    ean_prima = sum(len(v) for v in prima_ean.values())
    ean_dopo = sum(len(g["barcode"]) for g in giochi)
    nuovi_dettaglio = [(g["uid"], sorted(set(g["barcode"]) - prima_ean[g["uid"]]))
                       for g in giochi if set(g["barcode"]) - prima_ean[g["uid"]]]
    print(f"anagrafica: {dict(conta)}")
    print(f"barcode: {n_bc} giochi con almeno un EAN nuovo · "
          f"EAN {ean_prima} -> {ean_dopo} (+{ean_dopo - ean_prima}) · "
          f"giochi con EAN {prima_con_ean} -> {sum(1 for g in giochi if g['barcode'])}")
    print(f"prezzi: {len(nuovi)} eventi nuovi "
          f"({sum(1 for g in giochi if g['uid'] in corrente or any(e['uid'] == g['uid'] for e in nuovi))} "
          f"giochi con almeno un prezzo)")
    print(f"riferimenti: {n_fonti} fonti dichiarate")

    if a.prova:
        print("PROVA: nessun file scritto.")
        return 0

    scrivi_atomico(os.path.join(DOMINIO, "giochi.json"),
                   json.dumps(giochi, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    if n_fonti:
        scrivi_atomico(os.path.join(DOMINIO, "riferimenti.json"),
                       json.dumps(rif, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    if nuovi:
        tutti = sorted(eventi + nuovi, key=lambda e: e["seq"])
        scrivi_atomico(os.path.join(DOMINIO, "prezzi", "prezzi-2026.ndjson"),
                       "\n".join(json.dumps(e, ensure_ascii=False, sort_keys=True) for e in tutti) + "\n")
        snapshot = fold_prezzi(tutti)
        scrivi_atomico(os.path.join(DOMINIO, "prezzi", "prezzi_corrente.json"),
                       json.dumps(snapshot, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
        print(f"scritto: giochi.json, log ({len(tutti)} eventi), "
              f"snapshot ({len(snapshot)} giochi con prezzi)")
    else:
        print("scritto: giochi.json (nessun prezzo nuovo)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

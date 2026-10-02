"""Orchestratore: fonti grezze -> data/catalogo-grezzo.json. Solo stdlib.

Questo file e' l'INGRESSO dell'arricchimento, non l'uscita della pipeline: l'uscita che la web
app consuma e' data/catalogo.json, e la produce scripts/esporta.py dal canonico
(data/canonico/). Se l'ingresso e l'uscita della pipeline fossero lo stesso file, il primo
export renderebbe l'import non riproducibile (provato: 45+2 righe perdevano cart_id_grezzo).
"""
import collections, json, os, sys, time
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
from join import unisci, uscita_fisica, chiave_piattaforma, aggancia_listini_deku
DATI = os.path.join(BASE, "data")
# Sorgenti storici riordinati in data/fonti/ (Task 5.2). NON e' una cancellazione:
# deku/cex/vinted/barcode/nscollectors contengono prezzi, EAN ed edizioni che il
# canonico non ha, sono l'unica copia di recupero. nintendo_eu.json resta in data/
# (enorme, non riproducibile, e letto dall'arricchimento).
FONTI = os.path.join(DATI, "fonti")
def carica(nome, default=None, cartella=None):
    p = os.path.join(cartella or DATI, nome)
    if not os.path.exists(p):
        print(f"  ATTENZIONE: {nome} assente in {os.path.relpath(cartella or DATI, BASE)}, uso vuoto",
              file=sys.stderr)
        return default if default is not None else {"righe": []}
    return json.load(open(p, encoding="utf-8"))
def ean13_valido(codice):
    """Stessa regola del gate (P6): 13 cifre e checksum valido."""
    c = str(codice or "")
    if not (c.isdigit() and len(c) == 13):
        return False
    d = [int(x) for x in c]
    somma = sum(d[i] * (1 if i % 2 == 0 else 3) for i in range(12))
    return (10 - somma % 10) % 10 == d[12]


def unisci_barcode(gioco, per_titolo):
    """Aggiunge al gioco TUTTI gli EAN europei trovati per il suo titolo normalizzato,
    SENZA togliere i barcode gia' presenti: edizione europea e americana dello
    stesso gioco hanno EAN diversi e l'utente puo' avere in mano l'una o l'altra.

    per_titolo: {titolo_norm: [ean, ...]}
    Restituisce (barcode_ordinati, quanti_aggiunti).

    PERCHE' UNA LISTA E NON UN EAN SOLO. Fino al 2026-10-02 questa funzione prendeva
    `per_titolo[titolo_norm]`, cioe' UN solo EAN (il primo arrivato nelle fonti), e un
    titolo che le fonti portano con DUE scatole diverse perdeva la seconda in silenzio.
    Misurato il 2026-10-02: 196 titoli di `barcode.json` portano piu' di un EAN, 231 EAN
    in tutto che il dizionario scalare scartava — fra cui la scatola italiana di Super
    Smash Bros. Ultimate. La regola «UN SOLO EAN per titolo» era il LIMITE STRUTTURALE del
    merge per titolo, non una scelta: i candidati dello stesso titolo sono le scatole
    della stessa edizione e vanno tenute TUTTE.
    """
    presenti = list(gioco.get("barcode") or [])
    aggiunti = 0
    for ean in per_titolo.get(gioco.get("titolo_norm")) or []:
        if ean and ean13_valido(ean) and ean not in presenti:
            presenti.append(ean)
            aggiunti += 1
    return sorted(presenti), aggiunti


def gioco_da_nscollectors(r):
    """Un titolo del censimento fisico r/NSCollectors diventa un gioco del catalogo.

    NON ha listini ne' barcode: il file non contiene prezzi (verificato su tutti i
    fogli). Inventarli violerebbe la regola P5. L'app dira' onestamente che non sa
    dirlo, e il gioco si arricchira' quando CeX portera' codici e prezzi.
    """
    return {
        "id": f"{r['piattaforma']}:{r['titolo_norm']}",
        "titolo": r["titolo"],
        "titolo_norm": r["titolo_norm"],
        "piattaforma": r["piattaforma"],
        "cartuccia": True,                       # il file censice uscite con cartuccia
        "barcode": [],
        "listini": [],
        "statistiche": [],
        "ancora": None,
        "ancora_tipo": "listino_medio",
        "ancora_n_listini": None,
        "ancora_fonte_unica": False,
        "ancora_dispersione": None,
        "ancora_incerta": False,
        "publisher": r.get("editore") or "",
        "data_uscita": r.get("data_uscita") or "",
        # informazioni di edizione (il gate vieta 'rif'/'rif_tipo'/'edizione_rara')
        "cart_id": r.get("cart_id") or "",
        "codice_gioco": r.get("codice_gioco") or "",
        "regione_edizione": r.get("suffisso_regione") or "",
        "edizione": r.get("edizione") or "",
        "edizione_limitata": bool(r.get("edizione_limitata")),
        "tirature": r.get("tirature") or [],
        "numero_catalogo": r.get("numero_catalogo") or "",
        "note": "",
    }


# Etichette dei prezzi CeX. Sono DATI, non consigli: soggetto + fonte, nessun
# imperativo e nessun aggettivo di giudizio.
ETICHETTE_CEX = {
    "usato_negozio": "Vendita usato",
    "acquisto_contanti": "Acquisto contanti",
    "permuta": "Permuta",
}


def statistiche_da_cex(r):
    """I tre prezzi di CeX come voci di statistiche[], ognuna con fonte e data.

    CeX vende a circa il doppio di quanto paga (spread mediano 50%): sono tre
    informazioni diverse, non tre modi di dire la stessa cosa.
    """
    out = []
    for campo, tipo in (("prezzo_vendita", "usato_negozio"),
                        ("prezzo_contanti", "acquisto_contanti"),
                        ("prezzo_permuta", "permuta")):
        v = r.get(campo)
        if v is None:
            continue
        out.append({
            "tipo": tipo,
            "valore": round(float(v), 2),
            "n": r.get("negozi") or 0,
            "fonte": r.get("fonte") or "cex_it",
            "data_lettura": r.get("data_lettura") or "",
            "etichetta": ETICHETTE_CEX[tipo],
        })
    return out


def aggiungi_statistiche_cex(gioco, r):
    """Aggiunge le statistiche di CeX senza duplicare i tipi gia' presenti.

    Se un tipo c'e' gia' (da una fonte diversa), si tiene quello: i prezzi non si
    sovrascrivono mai, come per il merge dei barcode.
    """
    presenti = {s["tipo"] for s in gioco.setdefault("statistiche", [])}
    for s in statistiche_da_cex(r):
        if s["tipo"] not in presenti:
            gioco["statistiche"].append(s)
            presenti.add(s["tipo"])
    return gioco


def aggiungi_mancanti(righe, nuovi):
    """Aggiunge i titoli assenti dal catalogo e arricchisce i presenti col Cart ID.

    Regola: un gioco che ha GIA' dei listini non va mai toccato nei prezzi. Al
    massimo si aggiungono le informazioni di edizione che mancavano.

    IMPORTANTE: r/NSCollectors censice SOLO uscite fisiche, quindi un titolo che
    compare li' e' fisico anche se nel catalogo era marcato come solo-digitale.
    Senza questo, il titolo verrebbe 'arricchito' invece che aggiunto e poi
    scartato dal filtro sul fisico: 361 titoli sparivano cosi'.

    Restituisce (righe_aggiornate, quanti_aggiunti).
    """
    per_norm = {g["titolo_norm"]: g for g in righe}
    aggiunti = 0
    for r in nuovi:
        g = per_norm.get(r["titolo_norm"])
        if g is None:
            g = gioco_da_nscollectors(r)
            righe.append(g)
            per_norm[r["titolo_norm"]] = g
            aggiunti += 1
        else:
            # il titolo e' censito come uscita fisica: lo e' anche nel catalogo
            g["cartuccia"] = True
            # arricchisci solo cio' che manca: mai sovrascrivere i prezzi
            for campo in ("cart_id", "codice_gioco", "regione_edizione", "tirature",
                          "numero_catalogo"):
                if not g.get(campo) and r.get(campo) not in (None, "", []):
                    g[campo] = r[campo]
            if not g.get("edizione") and r.get("edizione"):
                g["edizione"] = r["edizione"]
                g["edizione_limitata"] = bool(r.get("edizione_limitata"))
    return righe, aggiunti


def main():
    eu = carica("nintendo_eu.json")["righe"]
    us = carica("nintendo_us.json", cartella=FONTI)["righe"]
    deku = carica("deku.json", cartella=FONTI)["righe"]
    barcode = carica("barcode.json", cartella=FONTI)["righe"]
    vinted = carica("vinted.json", cartella=FONTI)["righe"]
    ancore = carica("ancore.json", {"tolleranza": 0.15, "soglia_eur": 5.0}, cartella=FONTI)
    cex = carica("cex.json", {"righe": []}, cartella=FONTI)["righe"]
    # il censimento serve DUE volte: come insieme di prove (per `uscita_fisica`) e come
    # fonte di titoli da aggiungere. Si legge una volta sola.
    nsc = carica("nscollectors.json", {"righe": []}, cartella=FONTI)["righe"]
    titoli_censiti = {r["titolo_norm"] for r in nsc if r.get("titolo_norm")}
    # barcode dei cataloghi a barre, indicizzati per titolo: il merge e' per titolo
    # perche' NESSUNA fonte barcode porta il codice Nintendo (nessun LA-H-, nessun
    # nsuId): verificato su barcode.json (1598 righe) e cex.json (1063). L'unico
    # identificatore esterno e' l'EAN, e serve a TROVARE il gioco, non a nominarlo.
    barcode_per_titolo = collections.defaultdict(list)
    for r in barcode:
        if r.get("ean") and r.get("titolo_norm"):
            barcode_per_titolo[r["titolo_norm"]].append(r["ean"])
    catalogo = unisci(eu, us, deku, barcode, vinted, ancore, censimento=titoli_censiti)
    for g in catalogo:
        g["cartuccia"] = bool(g.get("cartuccia"))

    # --- titoli fisici da r/NSCollectors (fonte: leggi_nscollectors.py) ---
    # PRIMA dell'arricchimento, di proposito: `aggiungi_mancanti()` INSERISCE giochi
    # nuovi, e un gioco inserito dopo l'arricchimento non lo riceve mai. Tenuto qui,
    # i titoli del censimento ricevono anche EAN e prezzi di negozio.
    # Misurato quando stava dopo: 96 giochi senza il loro barcode, 85 senza i prezzi CeX,
    # 122 senza i listini Deku — tutti titoli presenti SOLO nel censimento.
    if nsc:
        catalogo, n_agg = aggiungi_mancanti(catalogo, nsc)
        print(f"  r/NSCollectors: {len(nsc)} titoli letti, {n_agg} aggiunti al catalogo")
        print(f"    totale giochi ora: {len(catalogo)}")
    else:
        print("  data/fonti/nscollectors.json assente: esegui scripts/leggi_nscollectors.py")

    # --- barcode dai cataloghi a barre (fonte: fetch_barcodes.py) ---
    # Va dopo `aggiungi_mancanti`: un gioco creato dopo l'unione non riceverebbe mai il suo
    # codice a barre (misurato: 96 giochi senza il loro barcode quando stava prima).
    # `unisci_barcode()` ora porta TUTTI gli EAN dello stesso titolo, non il primo: due
    # scatole italiane dello stesso gioco sono due candidati, e la seconda non si perde.
    if barcode_per_titolo:
        n_bc = 0
        for g in catalogo:
            g["barcode"], agg = unisci_barcode(g, barcode_per_titolo)
            n_bc += agg
        print(f"  barcode dai cataloghi: {len(barcode_per_titolo)} titoli, {n_bc} aggiunti")

    # --- barcode EUROPEI da CeX Italia (fonte: fetch_cex.py) ---
    # I barcode di serie vengono da Rola Games, un rivenditore americano: solo 3
    # codici Nintendo su 82 erano europei. Su CeX il barcode E' l'id prodotto.
    if cex:
        per_titolo = collections.defaultdict(list)
        for r in cex:
            per_titolo[r["titolo_norm"]].append(r["ean"])
        n_bc_cex = 0
        for g in catalogo:
            g["barcode"], agg = unisci_barcode(g, per_titolo)
            n_bc_cex += agg
        print(f"  barcode europei da CeX: {len(per_titolo)} titoli, {n_bc_cex} aggiunti")
    else:
        print("  data/fonti/cex.json assente: esegui scripts/fetch_cex.py per gli EAN europei")

    # --- prezzi di negozio fisico da CeX (fonte: fetch_cex.py) ---
    # CeX espone tre prezzi per prodotto: a quanto vende l'usato, quanto paga in
    # contanti, quanto paga in permuta. E' il contesto d'uso dell'app: il negozio.
    if cex:
        per_titolo_prezzi = {}
        for r in cex:
            per_titolo_prezzi.setdefault(r["titolo_norm"], r)
        n_stat = 0
        for g in catalogo:
            r = per_titolo_prezzi.get(g["titolo_norm"])
            if r:
                prima = len(g.get("statistiche") or [])
                aggiungi_statistiche_cex(g, r)
                n_stat += len(g["statistiche"]) - prima
        print(f"  prezzi di negozio da CeX: {n_stat} statistiche aggiunte")

    # --- `cartuccia` e' la CONCLUSIONE della fusione, non il valore di una fonte ---
    # `uscita_fisica()` pesa tutte le prove, in ordine di forza. Prima di questa regola
    # il flag nasceva dal PRIMO record (la scheda nintendo_eu, che per un gioco con
    # entrambe le edizioni puo' essere quella digitale) e nessuno lo alzava piu':
    # `cartuccia = cartuccia or r["cartuccia"]` puo' solo peggiorare. Misurato: 88
    # giochi con un barcode — cioe' con una scatola — marcati `digitale`.
    # Ora si riporta ANCHE la prova, cosi' cio' che resta senza prova e' misurabile.
    per_prova = {}
    for g in catalogo:
        ok, prova = uscita_fisica(g)
        g["cartuccia"] = bool(g.get("cartuccia")) or ok
        g["prova_fisico"] = prova
        per_prova[prova] = per_prova.get(prova, 0) + 1
    print("  uscita fisica per prova: "
          + " · ".join(f"{k} {v}" for k, v in sorted(per_prova.items(), key=lambda x: -x[1])))
    senza_prova = per_prova.get("nessuna", 0)
    if senza_prova:
        print(f"    {senza_prova} giochi senza alcuna prova di uscita fisica: marchiati "
              f"'cartuccia' e' una PRESUNZIONE, non un fatto")

    # DECISIONE DELL'UTENTE: solo edizione fisica con cartuccia.
    # Senza questo filtro il catalogo e' ~23600 titoli (in gran parte solo digitali) e il
    # 95% resta senza prezzo, perche' i listini Deku coprono i fisici. Un gioco entra se
    # e' marcatto cartuccia/edizione fisica OPPURE se ha un barcode o un listino fisico.
    def fisico(g):
        return (g.get("cartuccia") or g.get("barcode")
                or any(l["tipo"] == "listino_fisico" for l in g.get("listini", [])))

    totale = len(catalogo)
    catalogo = [g for g in catalogo if fisico(g)]

    # I listini Deku ai giochi nati DOPO l'unione. Il join di unisci() gira per titolo
    # esatto e i titoli del censimento entrano QUI, quindi fino a ieri un gioco nato dal
    # censimento non poteva ricevere il suo listino: «Dungeons 4 - Nintendo Switch Edition»
    # e «Dungeons 4» non si incontravano mai. Il difetto vero non era il 213 (le stringhe),
    # era l'ORDINE — ed era invisibile perche' `con ancora` restava identico.
    n_dek = aggancia_listini_deku(catalogo, deku)
    print(f"  listini Deku agganciati dopo il censimento (rumore di piattaforma): {n_dek}")
    rimasti = sum(1 for r in deku if any(v for v in (r["listini"] or []))
                  and not any(g["titolo_norm"] == r["titolo_norm"] or
                              chiave_piattaforma(g["titolo_norm"]) == chiave_piattaforma(r["titolo_norm"])
                              for g in catalogo))
    print(f"  righe Deku con listino ancora fuori dal catalogo: {rimasti} "
          f"su {sum(1 for r in deku if any(v for v in (r['listini'] or [])))}")

    out = os.path.join(BASE, "data", "catalogo-grezzo.json")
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

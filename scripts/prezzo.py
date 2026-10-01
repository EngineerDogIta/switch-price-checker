"""L'ancora del verdetto e il verdetto stesso. UNICA implementazione in Python
(gemella di quella in app/app.js). Nessuna scala di priorita': la ancora e' la media
dei listini FISICI disponibili (decisione dell'utente: l'app e' dedicata alle versioni
con cartuccia, quindi il listino digitale non entra nel metro), cosi' ogni gioco e'
giudicato con lo stesso metro."""
TOLLERANZA = 0.15      # misurato il 2026-09-30: a 0.10, 341 giochi su 1142 (29,9%) venduti al
SOGLIA_EUR = 5.0       # scarto minimo assoluto perche' un verdetto sia emesso
SOGLIA_DISPERSIONE = 0.20   # oltre questa divergenza fra listini la ancora e' dichiarata incerta
# Un solo gioco con ancore in valute diverse resta senza ancora (vedi media_listini_fisici).
def _r2(x):
    """Arrotondamento a 2 decimali stabile (evita il 47.44499999)."""
    return float(f"{x:.2f}")
def _r4(x):
    """Arrotondamento a 4 decimali: la dispersione e' un rapporto, non un prezzo."""
    return float(f"{x:.4f}")
def media_listini(valori):
    """La ancora del verdetto. `valori` = listini (None/0/negativi ignorati).
    Ritorna {"ancora", "n", "fonte_unica", "dispersione", "incerta", "minimo", "massimo"}.
    Si contano i VALORI DISTINTI: due listini identici sono una sola informazione, non due.
    """
    validi = sorted({_r2(v) for v in valori if isinstance(v, (int, float)) and v and v > 0})
    if not validi:
        return {"ancora": None, "n": 0, "fonte_unica": False, "dispersione": 0.0,
                "incerta": False, "minimo": None, "massimo": None}
    minimo, massimo = validi[0], validi[-1]
    ancora = _r2(sum(validi) / len(validi))
    centro = (minimo + massimo) / 2.0
    dispersione = _r4((massimo - minimo) / centro) if centro else 0.0
    return {"ancora": ancora, "n": len(validi), "fonte_unica": len(validi) == 1,
            "dispersione": dispersione, "incerta": dispersione > SOGLIA_DISPERSIONE,
            "minimo": minimo, "massimo": massimo}
def media_listini_fisici(listini):
    """L'ancora calcolata sui SOLI listini fisici (decisione dell'utente: l'app e'
    dedicata alle versioni con cartuccia, quindi il prezzo di un file non e' il metro
    di una scatola). Scarta i listini di tipo 'listino_digitale'.

    Riceve le RIGHE dei listini (con il campo `tipo`), non i valori: e' l'unico punto
    in cui il filtro vive, cosi' join.py e il gate non possono divergere. Senza
    listini fisici l'ancora e' None: e' corretto, perche' per quel gioco non abbiamo
    un riferimento fisico.

    VALUTE DIVERSE NON SI MEDIANO. Le fonti non sono tutte in euro (CeX UK vende in
    sterline): la media di 40 EUR e 30 GBP non e' ne' un prezzo in euro ne' un prezzo
    in sterline, e' un numero che non esiste, e nessuno dei due lettori lo
    riconoscerebbe come falso. Se i listini fisici hanno valute diverse l'ancora e'
    None: la riga di listino ripiega sul riferimento disponibile, mostrato nella sua
    valuta con il cambio accanto.
    """
    fisici = [l for l in listini if l.get("tipo") == "listino_fisico"]
    valute = {l.get("valuta") or "EUR" for l in fisici}
    if len(valute) > 1:
        return {"ancora": None, "n": 0, "fonte_unica": False, "dispersione": 0.0,
                "incerta": False, "minimo": None, "massimo": None,
                "valute_miste": sorted(valute)}
    m = media_listini([l["valore"] for l in fisici])
    m["valuta"] = (valute.pop() if valute else "EUR")
    return m
def verdetto(prezzo_negozio, ancora, ancora_incerta=False, ancora_dispersione=None,
             tolleranza=TOLLERANZA, soglia_eur=SOGLIA_EUR):
    """{"codice", "testo", "rapporto", "avviso"}. Il codice e' un identificatore stabile,
    il testo e' italiano e leggibile in negozio."""
    if prezzo_negozio is None or ancora is None or ancora <= 0:
        return {"codice": "dato_mancante", "testo": "riferimento non disponibile",
                "rapporto": None, "avviso": ""}
    r = prezzo_negozio / ancora
    scarto = abs(prezzo_negozio - ancora)
    avviso = ""
    if ancora_incerta:
        avviso = ("i due listini divergono del %d%%: riferimento poco affidabile"
                  % round((ancora_dispersione or 0) * 100))
    fuori = scarto >= soglia_eur
    if fuori and r > 1 + tolleranza:
        codice = "sovrapprezzato"
        testo = "SOVRAPPREZZATO: +%d%% rispetto alla media dei listini" % round((r - 1) * 100)
    elif fuori and r < 1 - tolleranza:
        codice = "affare"
        testo = "affare: -%d%% rispetto alla media dei listini" % round((1 - r) * 100)
    else:
        codice = "in_linea"
        testo = "in linea con la media dei listini"
    return {"codice": codice, "testo": testo, "rapporto": round(r, 4), "avviso": avviso}

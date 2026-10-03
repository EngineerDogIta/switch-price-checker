"""Il gate. Solo stdlib. Esce non-zero al primo problema.
Usage: verify.py [--catalogo PATH] [--html PATH]"""
import argparse, json, os, re, sys
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
from normalize import ean13_valido, FORMATI_CODICE, normalizza_scansione
from prezzo import media_listini_fisici
MIN_NSW1, MIN_NSW2 = 500, 50
SOGLIA_INCOERENZA_ANCORA = 0.011
def cart_id_valido(cid: str) -> bool:
    """La FORMA di un `cart_id`: `PREFISSO-CODICE-REGIONE`, con la regione a tre lettere e
    l'eventuale numero (`EUR`, `EUR1`, `USA1`), e nessun `" / "` (due codici in una cella).

    PERCHE' UN PARSER E NON UN GLOB, e perche' NON un elenco di prefissi.

    Il gate usava `re.fullmatch(r"LA-H-.*-.*")`: `.*` accetta QUALUNQUE cosa, compreso
    `'LA-H-ATPDA-EUR / LA-H-ATPDC-EUR'` — due codici in una cella, l'unico errore di FORMATO
    vero presente nei dati. E stringere il pattern non funziona: `LA-H-[A-Z0-9]+-[A-Z]+`
    respinge 86 `cart_id`, di cui 81 sono varianti legittime `...-EUR1`.

    I PREFISSI NON SONO UN DOMINIO (decisione D3 dell'utente): sono un dettaglio di formato.
    Il catalogo usa `LA-H` (7.358), `LB-H` (3), `LC-H` (2), `LD-H` (1) — tutti titoli reali,
    e domani ne arrivera' un altro. Dichiarare l'insieme significherebbe respingere un titolo
    legittimo finche' nessuno aggiorna una costante; NON dichiararlo costa che un prefisso
    storpiato (`LX-H-...`) passi. Il costo scelto e' il secondo, ed e' il minore: il difetto
    vero — il campo con due codici — e' di FORMA, e la forma si valida senza elenchi.

    LE PARTI SONO TRE O QUATTRO. `LA-H-AAABA-EUR` ne ha quattro; `LA&H-BDWKB-USA` (Fitness
    Boxing 3) e `LA-BHKSA-USA` (SCHiM) ne hanno TRE, e sono titoli reali: la prima parte e'
    il prefisso di prodotto, quindi la regione e' sempre l'ULTIMA. Contare le parti rigide
    respingerebbe quei due titoli.
    """
    if not cid or "/" in cid:
        return False
    parti = cid.split("-")
    if len(parti) < 3:
        return False
    regione = parti[-1]
    return bool(re.fullmatch(r"[A-Z]{3}[0-9]?", regione))
def _fail(msg):
    print("GATE FAIL: " + msg)
    sys.exit(1)
def verifica_catalogo(cat):
    righe = cat.get("righe")
    if not righe:
        _fail("catalogo vuoto")
    print(f"  righe: {len(righe)}")
    per_plat, ancore_incerte = {}, 0
    for g in righe:
        per_plat[g["piattaforma"]] = per_plat.get(g["piattaforma"], 0) + 1
        if g.get("ancora_tipo") != "listino_medio":
            _fail(f"{g['id']}: ancora_tipo={g.get('ancora_tipo')!r}, atteso 'listino_medio'")
        for vietato in ("rif", "rif_tipo", "edizione_rara"):
            if vietato in g:
                _fail(f"{g['id']}: campo '{vietato}' della rev.1 ancora presente (scala eliminata)")
        if g["ancora"] is not None:
            m = media_listini_fisici(g.get("listini", []))
            if m["ancora"] is None or abs(m["ancora"] - g["ancora"]) > SOGLIA_INCOERENZA_ANCORA:
                _fail(f"{g['id']}: ancora={g['ancora']} incoerente coi listini fisici (media={m['ancora']})")
            if (g.get("ancora_n_listini") or 0) != (m["n"] or 0):
                _fail(f"{g['id']}: ancora_n_listini={g.get('ancora_n_listini')} ma i listini fisici distinti sono {m['n']}")
            if bool(g.get("ancora_incerta")) != bool(m["incerta"]):
                _fail(f"{g['id']}: ancora_incerta incoerente (dispersione {m['dispersione']})")
        elif any(l["tipo"] == "listino_fisico" for l in g.get("listini", [])):
            _fail(f"{g['id']}: ha listini fisici ma ancora=None")
        for l in g.get("listini", []):
            for campo in ("tipo", "valore", "fonte", "data_lettura", "etichetta"):
                if campo not in l:
                    _fail(f"{g['id']}: listino senza il campo '{campo}' (P5: mai un numero senza fonte)")
            if l["tipo"] not in ("listino_digitale", "listino_fisico"):
                _fail(f"{g['id']}: tipo listino inatteso {l['tipo']!r}")
        # I tipi ammessi. Aggiungerne uno senza aggiornare questa tupla fa fallire
        # la build: e' voluto, cosi' un tipo nuovo non entra in silenzio.
        TIPI_STATISTICA = ("minimo_negozio_oggi", "usato_mediano",
                           "usato_negozio", "acquisto_contanti", "permuta")
        for s in g.get("statistiche", []):
            if s["tipo"] not in TIPI_STATISTICA:
                _fail(f"{g['id']}: statistica di tipo inatteso {s['tipo']!r}")
            if s["tipo"] == "usato_mediano" and (s.get("n") or 0) < 3:
                _fail(f"{g['id']}: usato_mediano con n={s.get('n')} (<3 comparabili)")
        for e in g.get("barcode", []):
            if not ean13_valido(e):
                _fail(f"{g['id']}: barcode non valido {e} (P6)")
        if g["piattaforma"].startswith("non-mappato"):
            _fail(f"{g['id']}: piattaforma non mappata {g['piattaforma']}")
        if g.get("cartuccia") and g["piattaforma"] not in ("nsw1", "nsw2"):
            _fail(f"{g['id']}: cartuccia su piattaforma {g['piattaforma']}")
        if g.get("ancora_incerta"):
            ancore_incerte += 1
    print("  per piattaforma: " + json.dumps(per_plat))
    # Il catalogo contiene titoli censiti ma senza listini (arrivano da
    # r/NSCollectors, che non ha prezzi). La copertura dei prezzi va quindi misurata
    # fra i giochi PER CUI UN LISTINO FISICO ESISTE: altrimenti aggiungere un titolo
    # nuovo abbasserebbe la percentuale senza che nulla sia rotto. Da quando l'app e'
    # dedicata alle SOLE versioni fisiche, la base sono i listini FISICI: gli 11 giochi
    # con solo listino digitale sono legittimamente senza ancora.
    con_bc = sum(1 for g in righe if g.get("barcode"))
    con_anc = sum(1 for g in righe if g["ancora"] is not None)
    con_list = sum(1 for g in righe if g.get("listini"))
    con_list_fis = sum(1 for g in righe
                       if any(l["tipo"] == "listino_fisico" for l in g.get("listini") or []))
    base_anc = con_list_fis if con_list_fis else len(righe)
    cop_bc = 100.0 * con_bc / len(righe)
    cop_anc = 100.0 * con_anc / base_anc
    print(f"  copertura barcode: {con_bc}/{len(righe)} = {cop_bc:.1f}%")
    print(f"  giochi con listini: {con_list}/{len(righe)} ({100.0*con_list/len(righe):.1f}%)"
          f"  di cui fisici: {con_list_fis}")
    print(f"  copertura ancora (fra i giochi con listini FISICI): {con_anc}/{base_anc} = {cop_anc:.1f}%")
    print(f"  di cui senza ancora: {con_list_fis - con_anc}")
    print(f"  ancore incerte:    {ancore_incerte} ({100.0*ancore_incerte/len(righe):.1f}%)")
    if cop_bc == 0.0:
        _fail("copertura barcode 0%: il join coi barcode non ha funzionato")
    if cop_bc >= 100.0:
        _fail("copertura barcode 100%: sospetto, quasi certamente un join troppo aggressivo")
    # Le edizioni regionali hanno EAN diversi: se dopo l'arricchimento fossero
    # rimasti solo codici americani, le scatole italiane resterebbero invisibili.
    nint = [e for g in righe for e in g.get("barcode", []) if e.startswith("0045496")]
    if nint:
        eu = sum(1 for e in nint if e[7] in "24")
        us = sum(1 for e in nint if e[7] == "5")
        print(f"  barcode Nintendo: {len(nint)} | europei: {eu} | americani: {us}")
        if eu == 0:
            _fail("nessun barcode europeo Nintendo: il merge con CeX non ha funzionato")
    # NESSUNA riga con identita' EAN deve duplicare un gioco GIA' presente col codice
    # Nintendo: sarebbe il gioco che compare DUE volte in lista (il difetto chiuso il
    # 2026-10-02 da `scripts/fondi_righe_gemelle.py`). Il conteggio si STAMPA perche' e'
    # la prova che il lavoro copre tutto; si FALLISCE solo se risale, o la fusione e'
    # stata disfatta in silenzio. Le righe `:ean:` senza un gemello col codice sono
    # giochi DISTINTI (digital-only): non si toccano, e non fanno fallire.
    from join import chiave_piattaforma, chiave_titolo_base
    ean_rows = [g for g in righe if ":ean:" in g["id"]]
    senza_codice = [g for g in righe if ":ean:" not in g["id"]]
    indici = set()
    for g in senza_codice:
        indici.add((g["piattaforma"], chiave_piattaforma(g["titolo_norm"])))
        indici.add((g["piattaforma"], chiave_titolo_base(g["titolo_norm"])))
    dup = {(g["piattaforma"], chiave_piattaforma(g["titolo_norm"]), chiave_titolo_base(g["titolo_norm"]))
           for g in ean_rows
           if (g["piattaforma"], chiave_piattaforma(g["titolo_norm"])) in indici
           or (g["piattaforma"], chiave_titolo_base(g["titolo_norm"])) in indici}
    print(f"  righe identita'-EAN: {len(ean_rows)} (di cui {len(dup)} duplicano un gioco "
          f"con codice: atteso 0)")
    if dup:
        _fail(f"{len(dup)} righe `:ean:` duplicano un gioco gia' presente: il gioco compare "
              f"due volte in lista {sorted(dup)[:3]}")
    # I prezzi di negozio fisico vengono da CeX: se sparissero, l'app tornerebbe a
    # mostrare solo listini online senza che nulla segnali il guasto.
    n_vendita = sum(1 for g in righe
                    if any(s["tipo"] == "usato_negozio" for s in g.get("statistiche", [])))
    n_contanti = sum(1 for g in righe
                     if any(s["tipo"] == "acquisto_contanti" for s in g.get("statistiche", [])))
    print(f"  prezzi di negozio: vendita usato {n_vendita} | acquisto contanti {n_contanti}")
    if n_vendita < 500:
        _fail(f"prezzi 'usato_negozio' solo per {n_vendita} giochi: "
              "il merge dei prezzi CeX non ha funzionato")
    # Ogni gioco che HA listini FISICI deve avere un'ancora: questo e' l'errore vero,
    # ed e' questo che va intercettato (prima era coperto dalla soglia sul totale).
    # Gli 11 giochi con SOLO listino digitale non hanno ancora ed e' corretto: l'app
    # e' dedicata alle sole versioni fisiche.
    if con_list_fis - con_anc > 0:
        _fail(f"{con_list_fis - con_anc} giochi hanno listini fisici ma ancora=None: il calcolo e' rotto")
    if cop_anc < 50.0:
        _fail(f"copertura ancora {cop_anc:.1f}% fra i giochi con listini fisici: "
              "i prezzi stanno sparendo, non e' un effetto dell'import")
    if per_plat.get("nsw1", 0) < MIN_NSW1:
        _fail(f"nsw1={per_plat.get('nsw1',0)}: atteso >= {MIN_NSW1}")
    if per_plat.get("nsw2", 0) < MIN_NSW2:
        _fail(f"nsw2={per_plat.get('nsw2',0)}: atteso >= {MIN_NSW2}")
    return len(righe)
def verifica_domini(dominio):
    """I vincoli di forma del catalogo, applicati ai domini canonici testuali.
    Solo stdlib. Copre i vincoli di FORMA e l'integrita' referenziale; i due gap
    strutturali (append-only dello storico, cascata) vivono nei test + gate della PR,
    perche' non sono validabili su uno snapshot (vedi docs/plans/canonico-migrazione.md).

    A differenza di `verifica_catalogo` (che valida il PAYLOAD derivato), questa valida
    la FONTE: e' qui che devono mordere i CHECK, o un dato corrotto entra nel canonico.
    """
    import glob as _glob
    giochi = json.load(open(os.path.join(dominio, "giochi.json"), encoding="utf-8"))
    releases = json.load(open(os.path.join(dominio, "releases.json"), encoding="utf-8"))
    rif = json.load(open(os.path.join(dominio, "riferimenti.json"), encoding="utf-8"))
    corr = json.load(open(os.path.join(dominio, "prezzi", "prezzi_corrente.json"), encoding="utf-8"))
    eventi = []
    for p in sorted(_glob.glob(os.path.join(dominio, "prezzi", "prezzi-*.ndjson"))):
        for riga in open(p, encoding="utf-8"):
            riga = riga.strip()
            if riga:
                eventi.append(json.loads(riga))

    uids = set()
    TIPI_OBS = ("listino_fisico", "listino_digitale", "minimo_negozio_oggi", "usato_negozio",
                "acquisto_contanti", "permuta", "usato_mediano")
    for g in giochi:
        if g["uid"] in uids:
            _fail(f"giochi: uid duplicato {g['uid']!r}")
        uids.add(g["uid"])
        if g["piattaforma"] not in ("nsw1", "nsw2"):
            _fail(f"{g['uid']}: piattaforma fuori dominio {g['piattaforma']!r}")
        if g["supporto"] not in ("cartuccia", "digitale"):
            _fail(f"{g['uid']}: supporto fuori dominio {g['supporto']!r}")
        if g["edizione_limitata"] not in (0, 1):
            _fail(f"{g['uid']}: edizione_limitata {g['edizione_limitata']!r} (atteso 0/1)")
        cid = g.get("cart_id")
        if cid is not None and not cart_id_valido(cid):
            _fail(f"{g['uid']}: cart_id di forma non valida: {cid!r}")
        d = g.get("data_uscita")
        if d is not None and not re.fullmatch(r"\d{4}(-\d{2})?(-\d{2})?", str(d)):
            _fail(f"{g['uid']}: data_uscita non ISO {d!r}")
        for e in g.get("barcode", []):
            if not ean13_valido(e):
                _fail(f"{g['uid']}: barcode non valido {e} (P6)")
        for t, q in g.get("tirature", []):
            if not isinstance(t, str) or (q is not None and not isinstance(q, int)):
                _fail(f"{g['uid']}: tiratura malformata {[t, q]!r}")

    # integrita' referenziale releases -> giochi (il CHECK che un FK farebbe)
    visti_pk = set()
    for r in releases:
        pk = (r["cart_id"], r["regione"], r["chiave_naturale"])
        if pk in visti_pk:
            _fail(f"releases: PK duplicata {pk!r}")
        visti_pk.add(pk)
        # Il campo che LEGA i due domini va validato QUI, dove e' denso (7.366 valori distinti
        # contro i 2.397 di `giochi.json`), non solo dove e' raro. Prima si richiedeva solo
        # "non vuoto", e un `cart_id` corrotto entrava in silenzio e restava per sempre.
        cid_r = r["cart_id"]
        if not (cid_r or "").strip():
            _fail("releases: cart_id vuoto")
        if not cart_id_valido(cid_r):
            _fail(f"releases: cart_id di forma non valida: {cid_r!r}")
        if r["stato"] not in ("rilasciata", "annunciata"):
            _fail(f"releases: stato fuori dominio {r['stato']!r}")
        if r.get("uid") is not None and r["uid"] not in uids:
            _fail(f"releases: uid inesistente {r['uid']!r} (FK violata)")

    # fonte referenziata dai prezzi deve esistere in riferimenti.fonte
    fonti = set(rif["fonte"])
    for uid, oss in corr.items():
        if uid not in uids:
            _fail(f"prezzi: gioco inesistente {uid!r} (FK violata)")
        visti = set()
        for o in oss:
            if o["tipo"] not in TIPI_OBS:
                _fail(f"{uid}: tipo osservazione fuori enum {o['tipo']!r}")
            if o["fonte"] not in fonti:
                _fail(f"{uid}: fonte inesistente {o['fonte']!r} (FK violata)")
            if o["valore"] is not None and not isinstance(o["valore"], (int, float)):
                _fail(f"{uid}: valore non numerico {o['valore']!r} (guard typeof)")
            k = (o["tipo"], o["fonte"])
            if k in visti:
                _fail(f"{uid}: (tipo,fonte) duplicato nello snapshot {k!r} (UNIQUE)")
            visti.add(k)

    # il log e' la fonte: la tabella di fold deve essere ORDINATA e con seq unici
    seq = [e["seq"] for e in eventi]
    if seq != sorted(seq) or len(set(seq)) != len(seq):
        _fail("prezzi: `seq` non unico o fuori ordine nel log")
    print(f"  domini: {len(giochi)} giochi · {len(releases)} releases · {len(eventi)} eventi"
          f" · {sum(len(v) for v in corr.values())} prezzi correnti")
    return len(giochi)


def verifica_codici():
    """Il risolutore dei codici (punto A) deve restare coerente col decoder: un formato
    che il decoder puo' restituire e che il risolutore non conosce e' un buco silenzioso."""
    casi = [("045496597986", "upc_a", "0045496597986"),
            ("0045496597986", "ean_13", "0045496597986"),
            ("0045496597986", "qr_code", "0045496597986")]
    for grezzo, formato, atteso in casi:
        r = normalizza_scansione(grezzo, formato)
        if r["ean"] != atteso:
            _fail(f"normalizza_scansione({grezzo!r}, {formato!r}) -> {r['ean']!r}, atteso {atteso!r}")
    for f in ("ean_13", "ean_8", "upc_a", "upc_e", "qr_code"):
        if f not in FORMATI_CODICE:
            _fail(f"formato {f!r} assente da FORMATI_CODICE: il risolutore non lo gestisce")
        r = normalizza_scansione("12345670", f)
        if not r.get("formato"):
            _fail(f"formato {f!r}: risoluzione senza campo 'formato'")
    print("  risolutore codici: 5 formati gestiti, nessun buco")
def verifica_html(path, righe_attese):
    """L'artefatto deve contenere ogni riga del payload e NON dipendere da una CDN."""
    html = open(path, encoding="utf-8").read()
    mm = re.search(r'<script id="dati" type="application/json">(.*?)</script>', html, re.S)
    if not mm:
        _fail('HTML: blocco <script id="dati"> mancante')
    dati = json.loads(mm.group(1))
    if len(dati["righe"]) != righe_attese:
        _fail(f"HTML: {len(dati['righe'])} righe incorporate, attese {righe_attese}")
    # Il difetto gia' pagato: l'artefatto pubblicato portava `ancora` vecchie e il gate
    # usciva "GATE OK". Qui si verifica il VALORE, non il numero di righe.
    for g in dati["righe"]:
        m = media_listini_fisici(g.get("listini", []))
        if g.get("ancora") != m["ancora"]:
            _fail(f"HTML: {g['id']} ancora={g.get('ancora')} ma dai listini incorporati "
                  f"la media e' {m['ancora']}: l'artefatto e' stantio")
    print("  HTML: ancore incorporate coerenti coi listini incorporati")
    # app.js e style.css sono file ESTERNI (solo i DATI sono incorporati nell'HTML):
    # le costanti vanno quindi cercate in app/app.js, non nell'HTML.
    js_p = os.path.join(os.path.dirname(path), "app.js")
    if not os.path.exists(js_p):
        _fail("app/app.js assente: la pagina non funzionerebbe")
    js = open(js_p, encoding="utf-8").read()
    # SOGLIA_EUR e TOLLERANZA: 1 uso ciascuna = solo la `const`.
    # I conteggi sono SCESI quando e' stata eliminata verdetto() (task B6): era l'ultima
    # a usare entrambe le soglie (prima: 3 e 2, poi 2 e 1 dopo prezzoOnesto, ora 1 e 1).
    # Ora l'app non emette alcun giudizio — confrontoPrezzo() restituisce solo numeri —
    # quindi le due soglie NON hanno piu' uso: restano come costanti documentate, e il
    # gate le esige ancora come `const …` (atteso 1) perche' fanno parte del contratto
    # dei dati (ANCORE.tolleranza / .soglia_eur). Non vanno cancellate in silenzio: se un
    # domani tornano utili, l'uso va ripristinato qui.
    # Se cambi questi numeri, aggiorna il commento: e' la sola difesa contro la
    # duplicazione silenziosa delle soglie.
    # `SOGLIA_EUR` e' passata da 1 a 2 con la SCALA dei riferimenti (2026-10-03): la soglia
    # della scala E' la stessa del progetto (`riferimenti.json`), quindi si riprende invece
    # di duplicarla. Se qualcuno tornasse a un secondo `const SOGLIA_*`, questo lo intercetta.
    for cost, atteso in (("const ANCORE", 1), ("const TOLLERANZA", 1),
                         ("TOLLERANZA", 1), ("SOGLIA_EUR", 2), ("const GIOCHI", 1)):
        n = js.count(cost)
        if n != atteso:
            _fail(f"app.js: '{cost}' compare {n} volte (attese {atteso})")
    # l'HTML deve puntare ai file esterni, e il polyfill deve venire PRIMA di app.js
    for asset in ("app.js", "style.css", "vendor/barcode-detector-polyfill.min.js"):
        if asset not in html:
            _fail(f"HTML: manca il riferimento a {asset}")
    # il commento non deve contenere 'app.js' prima del tag del polyfill (bug noto)
    i_poly, i_app = html.find("barcode-detector-polyfill.min.js"), html.find("app.js")
    if i_poly == -1 or i_app == -1 or i_poly > i_app:
        _fail("HTML: il polyfill non precede app.js (il pin non sarebbe attivo)")
    # app.js NON puo' essere un modulo ES: su file:// il CORS lo blocca e l'app resta muta
    if re.search(r'<script[^>]+src=["\']app\.js["\'][^>]*type=["\']module', html):
        _fail('HTML: app.js caricato come type="module" -> su file:// non esegue')
    print(f"  HTML: {len(dati['righe'])} righe incorporate, costanti e ordine degli script ok")
def verifica_vendor(path_app):
    """Il punto C: il wasm deve essere LOCALE. Se il polyfill non ha il pin, in modalita'
    aereo la prima scansione finisce sulla CDN e fallisce: guasto silenzioso, non dettaglio."""
    js_p = os.path.join(path_app, "vendor", "barcode-detector-polyfill.min.js")
    wasm_p = os.path.join(path_app, "vendor", "zxing_reader.wasm")
    if not os.path.exists(js_p) or not os.path.exists(wasm_p):
        _fail("vendor assente: esegui scripts/vendor.py")
    js = open(js_p, encoding="utf-8").read()
    # il pin e' la riga che vendor.py aggiunge in coda al bundle per sovrascrivere locateFile
    if "switch-price-checker: wasm locale" not in js:
        _fail("vendor: manca il pin del percorso locale (la scansione offline fallirebbe)")
    if "zxing_reader.wasm" not in js:
        _fail("vendor: il pin non nomina zxing_reader.wasm")
    if "prepareZXingModule" not in js:
        _fail("vendor: il pin non chiama prepareZXingModule: la CDN resterebbe attiva")
    if "fastly.jsdelivr.net" in js:
        print("  vendor: nota — il bundle upstream contiene fastly.jsdelivr.net, neutralizzato dal pin")
    dim = os.path.getsize(wasm_p)
    if dim < 1000000:
        _fail(f"vendor: wasm di {dim} byte, atteso ~1093289 (v3.1.3). Versione sbagliata?")
    print(f"  vendor: wasm locale {dim} byte, pin di locateFile presente")
def verifica_copertura_ean():
    """Il gate della COPERTURA: un EAN di fonte che ha il gioco in catalogo non sparisce in silenzio.

    PERCHE' FALLISCE SOLO SU QUESTA CLASSE, e non sul residuo. Il residuo e' fisiologico:
    misurato il 2026-10-02, 1638 righe di fonte portano un EAN che non entra in nessun gioco,
    e la ragione e' che il catalogo quel gioco non ce l'ha. Una soglia assoluta su quel
    numero sarebbe un test che si impara a disattivare, e non direbbe nulla di azionabile.

    La classe che conta e' un'ALTRA: il gioco ESISTE in catalogo, e' SENZA quell'EAN, e il
    candidato e' UNICO — cioe' la fonte conosce il gioco, il gioco e' in casa, e il codice
    non arriva. Quella e' una PERDITA. Si misura con lo stesso criterio dell'aggancio
    (`arricchisci._candidato`), o il gate dichiarerebbe recuperabile cio' che l'aggancio
    salta di proposito (le righe con `stato_identita: provvisoria`).

    Il gate NON si disattiva se le fonti non sono in casa: le fonti sono di lavoro,
    gitignorate. In quel caso la copertura non e' misurabile e si dichiara.
    """
    from arricchisci import ean_recuperabili
    percorsi = [("cex.json", "cex_it"), ("cex_uk.json", "cex_uk"), ("barcode.json", "barcode")]
    presenti, fonti = [], []
    for nome, etichetta in percorsi:
        p = os.path.join(BASE, "data", "fonti", nome)
        if not os.path.exists(p):
            continue
        righe = json.load(open(p, encoding="utf-8"))
        fonti.append((etichetta, righe["righe"] if isinstance(righe, dict) else righe))
        presenti.append(nome)
    if not fonti:
        print("  copertura EAN: fonti di lavoro assenti, non misurabile")
        return
    giochi = json.load(open(os.path.join(BASE, "data", "canonico", "giochi.json"),
                            encoding="utf-8"))
    recuperabili = ean_recuperabili(giochi, fonti)
    per_fonte = {}
    for etichetta, ean, _uid in recuperabili:
        per_fonte[etichetta] = per_fonte.get(etichetta, 0) + 1
    print(f"  copertura EAN: recuperabili {len(recuperabili)} "
          f"({', '.join(f'{k} {v}' for k, v in sorted(per_fonte.items())) or 'nessuna'})"
          f" su {len(fonti)} fonti ({len(giochi)} giochi)")
    if recuperabili:
        _fail(f"{len(recuperabili)} righe di fonte hanno il gioco GIA' in catalogo e non "
              f"sono agganciate: {sorted({u for _, _, u in recuperabili})[:5]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalogo", default=os.path.join(BASE, "data", "catalogo.json"))
    ap.add_argument("--html", default=None)
    a = ap.parse_args()
    if not os.path.exists(a.catalogo):
        print("GATE FAIL: %s assente." % a.catalogo)
        print("  I dati non sono versionati: rigenerali con")
        print("    python3 scripts/fetch_nintendo_eu.py && python3 scripts/fetch_nintendo_us.py \\")
        print("      && python3 scripts/fetch_barcodes.py && python3 scripts/fetch_deku.py \\")
        print("      && python3 scripts/fetch_vinted.py && python3 scripts/ingest.py")
        sys.exit(1)
    cat = json.load(open(a.catalogo, encoding="utf-8"))
    n = verifica_catalogo(cat)
    # I domini canonici, quando presenti, sono la FONTE: i loro CHECK sono validati qui.
    dominio = os.path.join(BASE, "data", "canonico")
    if os.path.exists(os.path.join(dominio, "giochi.json")):
        verifica_domini(dominio)
    verifica_codici()
    html = a.html or os.path.join(BASE, "app", "index.html")
    # l'artefatto si confronta col CATALOGO DEL PROGETTO, non con quello passato con
    # --catalogo: un catalogo di prova non deve far fallire l'app gia' costruita.
    artefatto = os.path.join(BASE, "data", "catalogo.json")
    if os.path.exists(html) and os.path.exists(artefatto):
        n_artefatto = len(json.load(open(artefatto, encoding="utf-8"))["righe"])
        verifica_html(html, n_artefatto)
        verifica_vendor(os.path.join(BASE, "app"))
    else:
        print("  (app/index.html non ancora costruito: salto le asserzioni sull'artefatto)")
    verifica_copertura_ean()
    print("GATE OK")
if __name__ == "__main__":
    main()

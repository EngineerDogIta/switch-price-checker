"""RICOGNIZIONE EAN — esiste una fonte che, dato un TITOLO, restituisca l'EAN della
scatola Nintendo Switch italiana?

SOLA MISURA, NESSUN AGGANCIO AL CATALOGO. Questo script non scrive nel dominio, non tocca
`data/canonico/**` e non modifica `fetch_barcodes.py`: risponde con numeri alla domanda e
basta. La decisione di agganciare (o no) un EAN al catalogo e' del padre.

PERCHE' ESISTE. Gli EAN Nintendo europei in casa sono saturi: su 2919 giochi solo 109 hanno
un codice `00454964…` (scatola europea), e le due fonti in casa — CeX IT (142 EAN Nintendo
EU) e CeX UK (145) — hanno l'intersezione col catalogo GIA' sfruttata (0 e 2 recuperabili).
Il buco non si chiude con un'altra passata sulle fonti in casa: serve una fonte NUOVA che
risolva la direzione TITOLO -> EAN, cioe' l'opposto di cio' che fa `fetch_barcodes.py` (che
da un elenco di retailer estrae gli EAN e li aggancia per titolo).

LA DIREZIONE CONTA PIU' DELLA DIMENSIONE. Un database che risponde «questo EAN e' quale
gioco?» (ScanDex, Wikidata) non serve a riempire i buchi: noi ABBIAMO i titoli in cerca del
codice. Le fonti di questa ricognizione sono scelte perche' l'EAN sta NEL PATH dell'URL del
prodotto, non in un campo da interpretare.

LA TRAPPOLA CHE DECIDE IL VERDETTO — la console NON e' nel risultato di ricerca. Cercando
«Nickelodeon All Star Brawl» (che in catalogo e' Switch) la ricerca per TITOLO restituisce
anche l'EAN della versione PS4, PS5 e Xbox: lo stesso titolo vive su piu' console, e il
codice della scatola corretta e' UNO solo. La console si legge solo seguendo il link del
prodotto (`/videogame/<console>/<slug>/<EAN>`) — una richiesta in piu' per candidato. Senza
quel passo il «recuperabile» include i codici PS4/PS5/Xbox, ed e' un falso positivo.
`--console` fa quel passo e misura quanti sono DAVVERO Switch.

LE FONTI PROVATE (URL della ricerca, estrattore `estrai_<fonte>`):
  - giochi.unilibro.it   POST /videogames/ff  {search: <titolo>}
      la riga di risultato porta `<div class="category-list">…</div>` e il link
      `.../videogame/<EAN>`: la CATEGORIA distingue un gioco da un amiibo o da una guida;
  - lafeltrinelli.it     GET /search?query=<titolo>
      ogni scheda porta `data-ean="<EAN>"` accanto al titolo (`class="cc-title"`);
  - soloperaffare.it     GET /index.php?route=product/search&search=<titolo>
      l'EAN sta nel NOME del prodotto e nel path del link (12 o 13 cifre).

LE FONTI SCARTATE, e il perche' (provate, non solo elencate):
  - compumail.dk: risponde 403 (Cloudflare) a ogni richiesta non-browser;
  - openproductsfacts.org, `category=nintendo+switch+video-games`: la categoria non esiste
    in quella istanza (count 0), e la ricerca per `brands_tags=nintendo` (51 prodotti) e'
    gia' usata da `fetch_barcodes.py` — nessun guadagno.

I NUMERI SI MISURANO, NON SI STIMANO. Ogni codice letto cade in UNA classe, con la
definizione dichiarata in `classifica()`. Poche richieste, cortesi: 1 s di pausa.

I TEST NON TOCCANO LA RETE: gli estrattori sono funzioni PURE `(html) -> [righe]` e il test
le prova su una pagina vera salvata in `tests/fixtures/ricognizione/`.

USO:
    ricognizione_ean.py --prova                 # misura su un campione, non scrive nulla
    ricognizione_ean.py --prova --campione 40   # campione piu' grande
    ricognizione_ean.py --console               # segue i link e conta i DAVVERO Switch
    ricognizione_ean.py --controllo             # il caso di riferimento (Zelda TotK IT)
"""
import argparse
import collections
import html as _html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
from normalize import a_ean13, ean13_valido, normalizza_titolo            # noqa: E402
from join import chiave_piattaforma, chiave_titolo_base                    # noqa: E402

UA = "switch-price-checker/1.0 (uso personale)"
PAUSA = 1.0        # secondi fra due richieste: non e' un crawl di massa

# Prefisso della scatola NINTENDO EUROPEA. `0045496 5…` e' quella americana: non la si
# conta come italiana (la scatola comprata in Italia e' la EU).
PREFISSO_NINTENDO_EU = "00454964"

# Il caso di riferimento: l'EAN della scatola IT di Zelda TotK, che DEVE tornare.
EAN_CONTROLLO = "0045496478759"

# Le console che SONO la scatola che cerchiamo (`sw2` e' la Switch 2: stessa famiglia).
CONSOLE_SWITCH = ("switch", "sw2")
# Le console che NON lo sono: uno slug cosi' nell'URL del prodotto = l'EAN e' di un'altra
# piattaforma, e agganciarlo al gioco Switch sarebbe il falso positivo cross-piattaforma.
CONSOLE_ALTRE = ("ps4", "ps5", "ps3", "ps2", "psp", "psv", "xbx", "xbsx", "x360", "xone",
                 "wii", "wiiu", "ddni", "gba", "nds", "3ds", "gc", "n64", "snes", "nes",
                 "pc", "mac")

# La categoria che NON e' un gioco (amiibo, guide, statuine): senza questo filtro il titolo
# "The Legend of Zelda: Tears of the Kingdom" restituisce anche gli amiibo
# (`0045496381240`), che hanno lo STESSO prefisso Nintendo ma NON sono la scatola del gioco.
CATEGORIE_UNILIBRO_GIOCO = ("videogame",)

# La console dallo slug dell'URL del prodotto: `/videogame/<console>/<slug>/<EAN>`. Nella
# pagina di RICERCA lo slug NON c'e' (`/videogame/<EAN>`): la console resta ignota, ed e'
# proprio la ragione del falso positivo cross-piattaforma (vedi il docstring).
_CONSOLE_HREF = re.compile(r"/videogame/([a-z0-9_]+)/", re.I)


# ------------------------------------------------------------------ estrattori
# Funzioni PURE: prendono l'HTML (una pagina salvata o quella di rete) e restituiscono righe
# `{"ean", "titolo", "categoria", "href", "console"}`. Un EAN malformato si SCARTA (cifra di
# controllo), come fa `estrai_rola` in `fetch_barcodes.py`.

def console_da_href(href):
    """La console dallo slug del prodotto, o None se l'URL non la porta.

    `/videogame/switch/zelda/0045…` -> 'switch';  `/videogame/0045…` -> None (ricerca per
    titolo: l'URL corto NON dice la console, ed e' la trappola di questa ricognizione).
    """
    m = _CONSOLE_HREF.search(href or "")
    return m.group(1).lower() if m else None


def _console_da_titolo(titolo):
    """Il suffisso di console nel titolo di feltrinelli, o None: «… - SWITCH» -> 'switch'.

    La piattaforma NON e' un campo separato su Feltrinelli: sta nel TITOLO, quando c'e' (le
    guide, i dischi, i vinili non ne hanno). «Tactics Ogre Reborn - PS4» agganciato al gioco
    Switch sarebbe il falso positivo cross-piattaforma.

    Il suffisso puo' avere il trattino o no («Neon White PS5», «Kitaria Fables Switch»):
    cercare solo `- SWITCH` perdeva meta' dei casi, ed e' un errore che gonfia i recuperabili
    in silenzio (misurato: 4 su 7 «recuperabili» di Feltrinelli erano altre console).
    """
    m = re.search(r"(?:[-–]\s*)?\b(SWITCH\s*2|SWITCH|PS[45]|PS3|XBOX\s*ONE|XBOX\s*SERIES"
                  r"|XBOX)\s*$", titolo, re.I)
    if not m:
        return None
    v = re.sub(r"\s+", "", m.group(1).lower())
    return "switch" if v in ("switch", "switch2") else v


def estrai_unilibro(pagina):
    """Righe da giochi.unilibro.it (ricerca o catalogo).

    Il blocco e' `div.product-default`: dentro ci sono `<div class="category-list">…</div>`
    e poi `<h3 class="product-title …"><a href="…/videogame/<EAN>">TITOLO</a>`. Si lega la
    categoria al titolo DENTRO lo stesso blocco: un `findall` dei soli EAN pescherebbe anche
    gli amiibo, che il titolo condivide col gioco.
    """
    out = []
    for m in re.finditer(
            r'<div class="category-list">\s*([^<]*?)\s*</div>'
            r'.*?<h3 class="product-title[^"]*">\s*'
            r'<a href="([^"]*?/videogame/(\d{13}))"[^>]*>([^<]*)</a>',
            pagina, re.S):
        cat, href, ean_raw, titolo = m.group(1), m.group(2), m.group(3), m.group(4)
        ean = a_ean13(ean_raw)
        if not ean:
            continue
        out.append({"ean": ean, "categoria": cat.strip().lower(), "href": href,
                    "console": console_da_href(href),
                    "titolo": _html.unescape(re.sub(r"\s+", " ", titolo)).strip()})
    return out


def estrai_feltrinelli(pagina):
    """Righe da lafeltrinelli.it.

    Ogni scheda ha `<a id="plpProductTitle_N" … data-ean="<EAN>" … href="…" class="cc-title">
    TITOLO</a>`. `data-ean` e' la fonte piu' diretta: non serve ricavarlo dal path.
    """
    out = []
    for m in re.finditer(
            r'data-ean="(\d{13})"[\s\S]{0,400}?'
            r'href="([^"]+)"\s*class="cc-title">([^<]*)</a>',
            pagina):
        ean_raw, href, titolo = m.group(1), m.group(2), m.group(3)
        ean = a_ean13(ean_raw)
        if not ean:
            continue
        titolo = _html.unescape(re.sub(r"\s+", " ", titolo)).strip()
        out.append({"ean": ean, "categoria": "", "href": href,
                    "console": _console_da_titolo(titolo), "titolo": titolo})
    return out


def estrai_soloperaffare(pagina):
    """Righe da soloperaffare.it.

    Il codice prodotto sta nel NOME (`… Kingdom It 0045496478759`) o in coda al path del link
    (`…/p/12-00005530-…-0045496478759`). Puo' essere a 12 cifre (UPC-A): si normalizza con
    `a_ean13`, che aggiunge lo '0' e RICALCOLA il checksum.

    Due trappole: i link di navigazione (`/catalogo-prodotti/…`) senza codice, e lo stesso
    prodotto ripetuto 3-4 volte (nome, immagine, carrello) — si deduplica per URL.
    """
    out, visti = [], set()
    for m in re.finditer(
            r'<a href="(https://www\.soloperaffare\.it/catalogo-prodotti/[^"]+)">'
            r'([^<]*)</a>',
            pagina):
        href, nome = _html.unescape(m.group(1)), _html.unescape(m.group(2))
        nome = re.sub(r"\s+", " ", nome).strip()
        if not nome or href in visti:
            continue
        cand = None
        for testo in (nome, href):
            c = re.search(r"(?<!\d)(\d{12,13})(?!\d)", testo)
            if c:
                cand = a_ean13(c.group(1))
                if cand:
                    break
        if not cand:
            continue
        visti.add(href)
        out.append({"ean": cand, "categoria": "", "href": href,
                    "console": "switch" if re.search(r"\bswitch\b", nome, re.I) else None,
                    "titolo": nome})
    return out


FONTI = collections.OrderedDict((
    ("unilibro", {
        "nome": "giochi.unilibro.it",
        "url": "https://giochi.unilibro.it/videogames/ff",
        "estrai": estrai_unilibro,
    }),
    ("feltrinelli", {
        "nome": "lafeltrinelli.it",
        "url": "https://www.lafeltrinelli.it/search",
        "estrai": estrai_feltrinelli,
    }),
    ("soloperaffare", {
        "nome": "soloperaffare.it",
        "url": "https://www.soloperaffare.it/index.php",
        "estrai": estrai_soloperaffare,
    }),
))


# ------------------------------------------------------------------ rete

def _get(url, post=None, timeout=30, finale=False):
    """Una richiesta con UA dichiarato. `finale=True` ritorna (testo, url_finale)."""
    headers = {"User-Agent": UA, "Accept-Language": "it-IT,it;q=0.9"}
    req = urllib.request.Request(url, headers=headers)
    if post is not None:
        req.data = urllib.parse.urlencode(post).encode()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        testo = r.read().decode("utf-8", errors="replace")
        return (testo, r.geturl()) if finale else testo


def interroga(fonte, titolo):
    """Il documento di ricerca di `fonte` per `titolo`. Ritorna (html, errore)."""
    f = FONTI[fonte]
    try:
        if fonte == "unilibro":
            # La ricerca e' un POST: `?query=` in GET non e' gestita dal sito e restituisce
            # la home (verificato: 0 risultati su qualunque titolo).
            return _get(f["url"], post={"search": titolo}), None
        if fonte == "feltrinelli":
            return _get(f["url"] + "?query=" + urllib.parse.quote(titolo)), None
        return _get(f["url"] + "?route=product/search&search=" + urllib.parse.quote(titolo)), None
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}"
    except Exception as e:                                       # noqa: BLE001
        return None, type(e).__name__


def console_del_prodotto(ean):
    """Segue il link `/videogame/<EAN>` e legge la console dall'URL finale.

    Una richiesta per EAN: e' il passo che la pagina di ricerca NON da'. Ritorna la console
    ('switch', 'ps4', …), '?' se la pagina non la espone, 'errore:<tipo>' se fallisce.
    """
    try:
        _testo, finale = _get("https://giochi.unilibro.it/videogame/" + ean, finale=True)
    except Exception as e:                                       # noqa: BLE001
        return "errore:" + type(e).__name__
    return console_da_href(finale) or "?"


# ------------------------------------------------------------------ misura

def _indice_catalogo(giochi):
    """Tre indici per riconoscere un prodotto di fonte in catalogo (le stesse chiavi di
    `join`: titolo esatto, piattaforma, articolo in coda). NON si toccano le parole di
    edizione (P3): fonderebbe due prodotti distinti."""
    per_titolo = collections.defaultdict(list)
    for g in giochi:
        per_titolo[g["titolo_norm"]].append(g)
    per_plat, per_articolo = (collections.defaultdict(list) for _ in range(2))
    for k, v in per_titolo.items():
        per_plat[chiave_piattaforma(k)].extend(v)
        per_articolo[chiave_titolo_base(k)].extend(v)
    return per_titolo, per_plat, per_articolo


def _candidati(indici, titolo):
    """TUTTI i candidati in catalogo per un titolo di fonte (per titolo, piattaforma,
    articolo in coda). Ritorna la lista del primo indice che ne trova: serve a distinguere
    «nessun candidato» da «piu' di un candidato» (l'ambiguita' si SEGNALA, non si fonde)."""
    per_titolo, per_plat, per_articolo = indici
    n = normalizza_titolo(titolo)
    if not n:
        return []
    return (per_titolo.get(n) or per_plat.get(chiave_piattaforma(n))
            or per_articolo.get(chiave_titolo_base(n)) or [])


def _trova(indici, titolo):
    """Il candidato UNICO in catalogo per un titolo di fonte, o None se zero o ambiguo.

    L'ambiguita' si scarta: due candidati sono due prodotti, e agganciare l'EAN al primo
    sarebbe la fusione gia' pagata (17 coppie corto/lungo).
    """
    cand = _candidati(indici, titolo)
    return cand[0] if cand and len({c["uid"] for c in cand}) == 1 else None


def e_nintendo_eu(ean):
    return isinstance(ean, str) and ean.startswith(PREFISSO_NINTENDO_EU) and ean13_valido(ean)


def classifica(giochi, fonte, righe_per_titolo):
    """I numeri di UNA fonte, con la definizione di ciascuno.

    DUE DOMANDE, DUE COLONNE. La domanda e' «l'EAN della scatola venduta in Italia»: una
    scatola Nintendo porta `0045496 4…`, ma un gioco di terze parti (Microids, NIS, PQube —
    la maggioranza del catalogo) porta l'EAN del SUO editore, che non ha quel prefisso.
    Contare solo `00454964…` misurerebbe la meta' Nintendo del buco e ignorerebbe l'altra:
    quindi si contano gli EAN di QUALSIASI produttore, e il sottoinsieme Nintendo EU si
    riporta a parte.

    SI CONTA PER EAN DISTINTO, NON PER RIGA. Una fonte ripete lo stesso prodotto piu' volte
    (soloperaffare: lo stesso EAN in 4 link). Contare le righe gonfierebbe il numero di 3-4
    volte e lo renderebbe non confrontabile fra fonti. Un EAN e' UN esito; se UNA delle sue
    righe aggancia un gioco in catalogo, l'EAN e' recuperabile.

    Ogni EAN valido letto cade in UNA classe:
      ean_nintendo_eu_letti        EAN `00454964…` DISTINTI letti (il sottoinsieme Nintendo
                                   della scatola europea — la cifra citata dal contesto);
      nuovi_per_il_catalogo        EAN DISTINTI letti che NON sono in nessun barcode del
                                   catalogo, di QUALSIASI produttore (il guadagno possibile);
      gioco_esiste_ed_e_senza_ean  quanti, fra i NUOVI, corrispondono a UN gioco in catalogo
                                   senza quel codice: i RECUPERABILI;
      gioco_non_esiste             quanti, fra i NUOVI, non corrispondono ad alcun gioco;
      ambigui                      quanti, fra i NUOVI, hanno PIU' di un candidato in catalogo
                                   (due prodotti: si scarta, non si fonde);
      console_altra                quanti, fra i NUOVI, la cui riga dichiara una console NON
                                   Switch (il falso positivo cross-piattaforma): NON sono
                                   recuperabili e si contano a parte.

    `righe_per_titolo` e' {titolo_interrogato: (righe, gioco)}. Un EAN malformato non entra:
    gli estrattori lo hanno gia' scartato col checksum.
    """
    indici = _indice_catalogo(giochi)
    gia_in_catalogo = {e for g in giochi for e in g["barcode"]}
    per_ean = collections.defaultdict(list)                    # ean -> righe che l'hanno
    for _titolo, (righe, _g) in righe_per_titolo.items():
        for r in righe:
            if ean13_valido(r["ean"]):
                per_ean[r["ean"]].append(r)
    letti = set(per_ean)
    ean_eu = {e for e in letti if e_nintendo_eu(e)}
    nuovi = {e for e in letti if e not in gia_in_catalogo}
    recuperabili, non_esiste, ambigui, eu_recuperabili, console_altra = 0, 0, 0, 0, 0
    for ean in nuovi:
        esiti = set()
        for r in per_ean[ean]:
            if r.get("console") in CONSOLE_ALTRE:
                esiti.add("console_altra")
                continue
            g = _trova(indici, r["titolo"])
            if g is not None:
                esiti.add("recuperabile" if ean not in g["barcode"] else "gia_presente")
            else:
                esiti.add("ambiguo" if _candidati(indici, r["titolo"]) else "assente")
        # l'esito MIGLIORE dell'EAN: se UNA riga aggancia un gioco, l'EAN e' recuperabile
        if "recuperabile" in esiti:
            recuperabili += 1
            if e_nintendo_eu(ean):
                eu_recuperabili += 1
        elif "ambiguo" in esiti:
            ambigui += 1
        elif "assente" in esiti:
            non_esiste += 1
        elif "console_altra" in esiti:
            console_altra += 1
    return {"fonte": FONTI[fonte]["nome"], "ean_nintendo_eu_letti": len(ean_eu),
            "nuovi_per_il_catalogo": len(nuovi),
            "gioco_esiste_ed_e_senza_ean": recuperabili,
            "gioco_non_esiste": non_esiste, "ambigui": ambigui,
            "console_altra": console_altra,
            "recuperabili_nintendo_eu": eu_recuperabili,
            "titoli_interrogati": len(righe_per_titolo)}


# ------------------------------------------------------------------ campione

def campione_titoli(giochi, quanti):
    """I titoli da interrogare: chi NON ha un EAN Nintendo EU, scelti in modo DETERMINISTICO.

    PERCHE' NON A CASO. Un campione casuale non e' riproducibile e il numero del run non si
    puo' rimisurare.

    ATTENZIONE ALLA SCELTA. Ordinare solo per `uid` pesca in blocco i titoli nati dal dump
    nintendo (`nsw1:A…`), che sono in gran parte Nintendo: misurerebbe solo la meta'
    Nintendo del buco. Si alterna un gioco Nintendo e uno di terze parti, entrambi con un
    listino (probabile catena retail, quindi scatola in negozio).
    """
    senza = [g for g in giochi
             if g["piattaforma"] == "nsw1"
             and not any(e_nintendo_eu(e) for e in g["barcode"])]
    con_listino = [g for g in senza if g.get("ancora")]
    nintendo = sorted([g for g in con_listino
                       if (g.get("publisher") or "").lower() == "nintendo"],
                      key=lambda g: g["uid"])
    altri = sorted([g for g in con_listino
                    if (g.get("publisher") or "").lower() != "nintendo"],
                   key=lambda g: g["uid"])
    scelti = []
    for i in range(max(len(nintendo), len(altri))):
        if i < len(nintendo):
            scelti.append(nintendo[i])
        if i < len(altri):
            scelti.append(altri[i])
        if len(scelti) >= quanti:
            break
    if len(scelti) < quanti:                       # se i listini finiscono, si completa
        visti = {g["uid"] for g in scelti}
        extra = sorted([g for g in senza if g["uid"] not in visti], key=lambda g: g["uid"])
        scelti += extra[:quanti - len(scelti)]
    return scelti[:quanti]


# ------------------------------------------------------------------ main

def _leggi_giochi():
    for nome in ("catalogo.json", os.path.join("canonico", "giochi.json")):
        p = os.path.join(BASE, "data", nome)
        if os.path.exists(p):
            d = json.load(open(p, encoding="utf-8"))
            giochi = d["righe"] if isinstance(d, dict) else d
            # Il CANONICO chiama la chiave `uid`, il PAYLOAD esportato la chiama `id`: lo
            # script deve girare su entrambi (il payload e' quello che si ha su un clone
            # fresco, il canonico e' la fonte). Si normalizza qui, una volta sola.
            for g in giochi:
                if not g.get("uid") and g.get("id"):
                    g["uid"] = g["id"]
                g.setdefault("barcode", [])
                g.setdefault("piattaforma", "nsw1")
            return giochi, nome
    raise SystemExit("nessun catalogo: serve data/catalogo.json o data/canonico/giochi.json")


def prova(quanti):
    giochi, nome = _leggi_giochi()
    campione = campione_titoli(giochi, quanti)
    nint = sum(1 for g in campione if (g.get("publisher") or "").lower() == "nintendo")
    print(f"catalogo: {nome} · {len(giochi)} giochi · campione: {len(campione)} titoli nsw1 "
          f"senza EAN Nintendo EU ({nint} Nintendo, {len(campione)-nint} terze parti)")
    esiti = []
    for fonte in FONTI:
        righe_per_titolo = {}
        errori = collections.Counter()
        for g in campione:
            h, err = interroga(fonte, g["titolo"])
            if err:
                errori[err] += 1
            else:
                righe_per_titolo[g["titolo"]] = (FONTI[fonte]["estrai"](h), g)
            time.sleep(PAUSA)
        n = classifica(giochi, fonte, righe_per_titolo)
        n["errori"] = dict(errori)
        esiti.append(n)
        print(f"  {n['fonte']:22} letti {n['ean_nintendo_eu_letti']:3} · "
              f"nuovi {n['nuovi_per_il_catalogo']:4} · "
              f"recuperabili {n['gioco_esiste_ed_e_senza_ean']:3} · "
              f"console-altra {n['console_altra']:3} · "
              f"non in catalogo {n['gioco_non_esiste']:4} · "
              f"ambigui {n['ambigui']:2} · errori {dict(errori) or 'nessuno'}")
    # I TOTALI si RILEGGONO dagli esiti stampati: cosi' la tabella e il report non possono
    # divergere.
    totale = {k: sum(e[k] for e in esiti)
              for k in ("ean_nintendo_eu_letti", "nuovi_per_il_catalogo",
                        "gioco_esiste_ed_e_senza_ean", "console_altra", "gioco_non_esiste")}
    print(f"  TOTALE su {len(campione)} titoli x {len(FONTI)} fonti: {totale}")
    print("PROVA: nessun file scritto.")
    return esiti


def console(quanti):
    """Segue il link di ogni NUOVO EAN di unilibro e conta i DAVVERO Switch.

    E' il passo che decide il verdetto: la ricerca per titolo restituisce anche PS4/PS5/Xbox,
    e senza questa verifica i «recuperabili» sono gonfiati.
    """
    giochi, nome = _leggi_giochi()
    campione = campione_titoli(giochi, quanti)
    righe_per_titolo = {}
    errori = collections.Counter()
    for g in campione:
        h, err = interroga("unilibro", g["titolo"])
        if err:
            errori[err] += 1
        else:
            righe_per_titolo[g["titolo"]] = (estrai_unilibro(h), g)
        time.sleep(PAUSA)
    n = classifica(giochi, "unilibro", righe_per_titolo)
    per_ean = collections.defaultdict(list)
    for _t, (righe, _g) in righe_per_titolo.items():
        for r in righe:
            if ean13_valido(r["ean"]):
                per_ean[r["ean"]].append(r)
    gia = {e for g in giochi for e in g["barcode"]}
    nuovi = sorted(e for e in per_ean if e not in gia)
    conteggio = collections.Counter()
    davvero_switch = []
    for ean in nuovi:
        c = console_del_prodotto(ean)
        conteggio[c] += 1
        if c in CONSOLE_SWITCH:
            davvero_switch.append(ean)
        time.sleep(PAUSA)
    print(f"campione: {len(campione)} titoli · nuovi EAN da unilibro: {len(nuovi)} "
          f"(recuperabili per titolo: {n['gioco_esiste_ed_e_senza_ean']}) · "
          f"errori: {dict(errori) or 'nessuno'}")
    print(f"  console verificate (1 richiesta per EAN): {dict(conteggio)}")
    print(f"  DAVVERO Switch: {len(davvero_switch)}")
    for ean in davvero_switch:
        print(f"     {ean}")
    print("CONSOLE: nessun file scritto.")
    return 0


def controllo():
    """Il caso di riferimento: Zelda TotK IT `0045496478759` deve tornare su OGNI fonte.

    Se non torna, e' il fallimento piu' informativo: l'estrattore non legge l'EAN che
    l'utente ha in mano.
    """
    titolo = "The Legend of Zelda: Tears of the Kingdom"
    print(f"controllo: {titolo} -> atteso {EAN_CONTROLLO}")
    for fonte in FONTI:
        h, err = interroga(fonte, titolo)
        if err:
            print(f"  {FONTI[fonte]['nome']:22} ERRORE {err}")
        else:
            trovati = {r["ean"] for r in FONTI[fonte]["estrai"](h)}
            e = "TROVATO" if EAN_CONTROLLO in trovati else "NON TROVATO"
            print(f"  {FONTI[fonte]['nome']:22} {e} · Nintendo EU letti: "
                  f"{sorted(x for x in trovati if e_nintendo_eu(x))}")
        time.sleep(PAUSA)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Ricognizione: quale fonte, dato un titolo, da' l'EAN della scatola?")
    ap.add_argument("--prova", action="store_true",
                    help="misura e stampa su un campione, non scrive nulla")
    ap.add_argument("--campione", type=int, default=20,
                    help="quanti titoli interrogare per fonte (default 20)")
    ap.add_argument("--console", action="store_true",
                    help="segue i link dei recuperabili e conta i DAVVERO Switch")
    ap.add_argument("--controllo", action="store_true",
                    help="prova il caso di riferimento (Zelda TotK IT)")
    a = ap.parse_args(argv)
    if a.controllo:
        return controllo()
    if a.console:
        return console(a.campione)
    if a.prova:
        prova(a.campione)
        return 0
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())

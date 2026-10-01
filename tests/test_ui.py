"""Test sull'interfaccia e sullo storico.

Il CSS e la marcatura sono sorgenti come gli altri: un blocco CSS senza selettore
e' CSS morto (il browser lo ignora in silenzio), un id mancante uccide l'app a
runtime. Lo storico e' locale: nessuna rete, mai.
"""
import json
import os
import re
import subprocess
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _css():
    return open(os.path.join(BASE, "app", "style.css"), encoding="utf-8").read()


def _tpl():
    return open(os.path.join(BASE, "app", "template.html"), encoding="utf-8").read()


def _js():
    return open(os.path.join(BASE, "app", "app.js"), encoding="utf-8").read()

def _corpo(js, nome):
    """Il corpo di una funzione, dalla sua riga fino alla funzione successiva.
    Una finestra a lunghezza fissa si rompe appena il codice cresce: il test
    fallisce perche' non trova piu' la stringa, non perche' il codice e' sbagliato."""
    i = js.index("function " + nome)
    m = re.search(r"\nfunction ", js[i + 1:])
    return js[i:i + 1 + m.start()] if m else js[i:]



class TestCssValido(unittest.TestCase):
    def test_nessun_blocco_orfano(self):
        """Ogni '}' deve chiudere un blocco aperto da '{'. Un '}' in piu' e' una
        regola che ha perso il selettore: il browser la ignora e la grafica resta
        grezza senza che nessun test se ne accorga."""
        c = re.sub(r"/\*.*?\*/", "", _css(), flags=re.S)
        profondita, riga = 0, 1
        for ch in c:
            if ch == "\n":
                riga += 1
            elif ch == "{":
                profondita += 1
            elif ch == "}":
                profondita -= 1
                self.assertGreaterEqual(
                    profondita, 0,
                    f"app/style.css:{riga}: '}}' senza blocco aperto (selettore mancante)")
        self.assertEqual(profondita, 0, "app/style.css termina con un blocco non chiuso")

    def test_graffe_bilanciate(self):
        c = _css()
        self.assertEqual(c.count("{"), c.count("}"), "graffe sbilanciate in style.css")

    def test_selettori_essenziali_presenti(self):
        """Senza questi, input e pulsanti restano senza stile: era il difetto
        dei due blocchi orfani in cima al file.

        `.eroe` e `.giudizio` sono USCITI da questo elenco nel task C1: erano le
        regole del vecchio blocco del verdetto prescrittivo, rimosso da app.js, e
        non avevano piu' un emettitore. Ora a stilizzare la scheda ci pensano
        `.scheda`, `.intestazione`, `.confronto-riga` e i gruppi dei riferimenti.
        """
        c = _css()
        for sel in ("#q", "#prezzo", "#azioni", ".scheda", ".intestazione",
                    ".confronto-riga", ".riferimenti", ".storico"):
            self.assertIn(sel, c, f"style.css deve stilizzare {sel}")


class TestContrattoDom(unittest.TestCase):
    """app.js interroga il documento con getElementById: perdere un id = errore
    su null a runtime. Gli id statici stanno nel template; quelli della scheda
    sono generati da renderRisultato()."""

    ID_TEMPLATE = ["q", "btn-scanner", "btn-foto", "file-foto", "risultato",
                   "lista", "sottotitolo", "storico", "dlg-scan", "video",
                   "stato-scan", "btn-chiudi-scan", "dlg-foto", "canvas-foto",
                   "btn-leggi-foto", "btn-annulla-foto", "dati"]

    ID_GENERATI = ["prezzo", "esito-prezzo"]

    def test_id_nel_template(self):
        t = _tpl()
        for i in self.ID_TEMPLATE:
            self.assertIn(f'id="{i}"', t, f"template.html: manca id={i} (app.js lo cerca)")

    def test_id_nella_scheda_generata(self):
        js = _js()
        for i in self.ID_GENERATI:
            self.assertIn(f'id="{i}"', js, f"app.js: manca id={i} nel markup della scheda")

    def test_prezzo_non_piu_nel_template(self):
        """Il campo prezzo sta dentro la scheda, non in cima: cosi' la tastiera
        non copre i pulsanti di scansione."""
        self.assertNotIn('id="prezzo"', _tpl())

    def test_nessun_accesso_diretto_al_campo_prezzo(self):
        """#prezzo e' generato a ogni render della scheda: cercarlo con
        getElementById all'avvio darebbe un TypeError (null.value) al primo clic
        sulla lista o al primo codice scansionato, e l'app morirebbe. L'unico
        accesso legittimo e' la delega di evento su #risultato."""
        js = _js()
        self.assertNotIn('getElementById("prezzo")', js)
        self.assertIn('e.target.id !== "prezzo"', js)

    def test_prezzo_corrente_legge_lo_stato_non_il_dom(self):
        """Lo stato del prezzo sopravvive al ridisegno: il DOM no.

        Questo test asseriva il MECCANISMO del difetto: `let prezzoDigitato` come
        variabile soltanto globale. Era vero e produceva un numero falso — il prezzo
        digitato per una cartuccia veniva riportato sulla successiva (misurato:
        45 su Minecraft, poi «-66% su listino 131,67 €» su Super Mario 3D All-Stars).
        Lo stato sopravvive al ridisegno, ma e' LEGATO al gioco a cui appartiene."""
        js = _js()
        self.assertIn("let prezzoDigitato", js)
        self.assertIn("prezzoDi", js,
                      "il prezzo non e' legato a un gioco: cola sulla cartuccia successiva")
        self.assertRegex(js, r"function prezzoCorrente\(\)\s*\{[^}]*return prezzoDigitato;")
        # e la scheda deve azzerarlo quando il gioco cambia
        # l'identita' e' `id`: `titolo_norm` non distingue due edizioni dello stesso gioco
        self.assertRegex(js, r"prezzoDi === g\.id")


class TestNessunaRisorsaEsterna(unittest.TestCase):
    """In negozio il segnale e' scarso: nessuna CDN, mai."""
    def test_niente_url_esterni(self):
        t = _tpl()
        for m in re.findall(r'(?:src|href)="(https?://[^"]+)"', t):
            self.fail(f"template.html carica una risorsa esterna: {m}")
        self.assertNotIn("cdn.", _css())


class TestServiceWorker(unittest.TestCase):
    def test_asset_elencati_esistono(self):
        sw = open(os.path.join(BASE, "app", "sw.js"), encoding="utf-8").read()
        nomi = re.findall(r'"\./([^"]+)"', sw)
        self.assertTrue(nomi, "sw.js non elenca nessun asset")
        for n in nomi:
            if n == "./":          # la radice non e' un file
                continue
            self.assertTrue(os.path.exists(os.path.join(BASE, "app", n)),
                            f"sw.js elenca {n}: file assente -> precache incompleto")


class TestStorico(unittest.TestCase):
    """Lo storico delle cartucce viste: locale, limitato, resistente ai browser
    che vietano localStorage su file://."""

    def test_usa_localstorage(self):
        js = _js()
        self.assertIn("localStorage", js)

    def test_chiave_versionata(self):
        """Una chiave con versione evita di leggere formati vecchi dopo un cambio."""
        self.assertRegex(_js(), r'CHIAVE_STORICO\s*=\s*"switch-prezzi:storico:v\d+"')

    def test_accesso_protetto(self):
        """Safari puo' vietare localStorage: senza try/catch l'app morirebbe."""
        js = _js()
        self.assertIn("memoriaDisponibile", js)
        self.assertIn("catch", js)

    def test_storico_limitato(self):
        js = _js()
        self.assertRegex(js, r"MAX_STORICO\s*=\s*\d+")
        self.assertIn("slice(0, MAX_STORICO)", js)

    def test_storico_deduplica_per_gioco(self):
        """La stessa cartuccia vista due volte non deve comparire due volte."""
        self.assertIn("filter((x) => x.id !== g.id)", _js())

    def test_storico_non_va_in_rete(self):
        """Lo storico e' dato personale di acquisto: non esce dal telefono."""
        js = _js()
        self.assertNotIn("fetch(", js)
        self.assertNotIn("XMLHttpRequest", js)
        self.assertNotIn("navigator.sendBeacon", js)

    def test_sezione_storico_nel_template(self):
        self.assertIn('id="storico"', _tpl())


class TestNessunVerdettoPrescrittivo(unittest.TestCase):
    """Il blocco che mostrava l'etichetta corta («SOVRA-PREZZATO», «AFFARE», «IN
    LINEA») e' stato rimosso: quelle parole dicono all'utente cosa pensare. L'esito
    del confronto e' un NUMERO (lo scarto percentuale firmato) piu' una forma
    (▲ ▼ ●), non un giudizio. Questo test impedisce che le etichette rientrino."""

    def test_nessuna_etichetta_di_giudizio_in_app_js(self):
        js = _js()
        for etichetta in ("SOVRA-PREZZATO", "AFFARE", "IN LINEA"):
            self.assertNotIn(etichetta, js,
                             f"'{etichetta}' e' tono prescrittivo: vietato in qualunque stringa")

    def test_il_confronto_porta_una_forma(self):
        """L'esito deve leggersi senza distinguere i colori: una forma per verso."""
        js = _js()
        for forma in ("\u25b2", "\u25bc", "\u25cf"):
            self.assertIn(forma, js, f"manca la forma {forma!r}")


class TestOrdineDellaScheda(unittest.TestCase):
    """Ordine deciso nella revisione UI/UX: prima si sa QUALE gioco e', poi si
    legge il verdetto. E i riferimenti di prezzo precedono il campo di confronto."""

    def test_titolo_prima_del_verdetto(self):
        js = _js()
        intest = js.index('class="intestazione')
        esito = js.index('id="esito-prezzo"')
        self.assertLess(intest, esito, "il nome del gioco deve precedere il verdetto")

    def test_riferimenti_prima_del_campo_confronto(self):
        js = _js()
        rif = js.index("riferimenti")
        campo = js.index('id="prezzo"')
        self.assertLess(rif, campo, "i riferimenti di prezzo precedono il campo confronto")


class TestChiudiScheda(unittest.TestCase):
    """La scheda deve potersi chiudere: senza, i risultati di ricerca restano
    nascosti sotto di essa e sono irraggiungibili. Misurato in negozio: cercando
    «minecraft» la lista finiva a 985px con uno schermo alto 844px, e nella scheda
    non c'era alcun pulsante."""

    @classmethod
    def setUpClass(cls):
        cls.js = _js()

    def test_la_scheda_ha_un_pulsante_per_tornare_ai_risultati(self):
        i = self.js.index("function renderRisultato")
        corpo = self.js[i:i + 3000]
        self.assertIn('id="chiudi-scheda"', corpo,
                      "manca il pulsante che chiude la scheda")

    def test_il_pulsante_mostra_quanti_risultati_ci_sono(self):
        i = self.js.index("function renderRisultato")
        corpo = self.js[i:i + 3000]
        self.assertIn("Risultati", corpo,
                      "il pulsante deve dire quanti risultati si stanno nascondendo")

    def test_il_pulsante_richiama_mostraLista(self):
        """Il pulsante di chiusura deve ripristinare la lista con la query corrente.

        Si guarda il punto in cui il gestore viene AGGANCIATO (`box.querySelector`),
        non la prima occorrenza della stringa nel file: quella sta nel template e la
        distanza dal gestore dipende da quanto codice c'e' in mezzo, quindi il test
        diventava rosso per dei commenti aggiunti invece che per un difetto."""
        i = self.js.index('box.querySelector("#chiudi-scheda")')
        intorno = self.js[i:i + 400]
        self.assertIn("chiudiScheda", intorno,
                      "il pulsante non e' agganciato al gestore di chiusura")


class TestListaConPrezzi(unittest.TestCase):
    """La lista dei risultati deve mostrare un prezzo per riga: e' uno strumento
    di confronto fra edizioni, non un elenco di titoli. Oggi cercando «minecraft»
    escono 8 righe senza un euro, e per confrontare le edizioni bisogna aprirle
    tutte."""

    @classmethod
    def setUpClass(cls):
        cls.js = _js()

    def test_mostraLista_emette_un_prezzo(self):
        """Ogni cifra passa da `importo()`, che rende un EUR o un importo estero con
        l'equivalente in euro e il cambio accanto. `eur()` direbbe «40,00 €» anche per
        una sterlina: il test guarda il punto in cui la cifra viene resa."""
        corpo = _corpo(self.js, "mostraLista")
        self.assertIn("importo(", corpo,
                      "la lista dei risultati non mostra alcun prezzo")

    def test_il_prezzo_della_lista_dichiara_la_fonte(self):
        corpo = _corpo(self.js, "mostraLista")
        self.assertIn("fonte", corpo,
                      "ogni numero mostrato deve avere la sua fonte accanto")

    def test_la_cifra_della_lista_e_il_listino_non_il_ritiro(self):
        """LA CIFRA NON E' IL MINIMO FRA I RIFERIMENTI.

        Il riferimento piu' basso e' «Acquisto contanti»: quello che il negozio
        PAGA a chi vende la cartuccia, non quello che si paga per comprarla.
        Usarlo come cifra faceva leggere 11,00 € per Minecraft invece di 29,90 €,
        cioe' il contrario del prezzo di negozio. La cifra e' l'ancora (il listino)."""
        corpo = _corpo(self.js, "mostraLista")
        self.assertIn("g.ancora", corpo,
                      "la cifra della lista deve essere il listino (g.ancora)")
        self.assertNotIn("r[r.length - 1]", corpo,
                         "la cifra non deve essere l'ultimo riferimento (il piu' basso: e' un prezzo di ritiro)")

    def test_le_fonti_tecniche_hanno_una_etichetta_leggibile(self):
        """`deku_deals`, `cex_it`, `vinted_switch_deals` non devono mai comparire
        in chiaro: la mappa li traduce."""
        for k, v in (("deku_deals", "eShop Nintendo"), ("cex_it", "CeX Italia"),
                     ("vinted_switch_deals", "Vinted")):
            i = self.js.index("const ETICHETTE_FONTE")
            corpo = self.js[i:i + 400]
            self.assertIn(k, corpo, f"manca la fonte {k} nella mappa")
            self.assertIn(v, corpo, f"{k} deve leggersi '{v}'")
        self.assertIn("function fonteLeggibile", self.js)

    def test_i_risultati_sono_ordinati_per_rilevanza(self):
        """Prima chi COMINCIA con la parola cercata, poi chi la contiene: senza
        questo, «zelda» mette «Cadence of Hyrule ... Zelda» prima di «The Legend
        of Zelda»."""
        i = self.js.index("function cercaTitolo")
        corpo = self.js[i:i + 700]
        self.assertIn("startsWith", corpo,
                      "cercaTitolo non ordina per rilevanza (chi inizia prima)")

    def test_il_troncamento_e_dichiarato(self):
        """Il tetto di 60 resta, ma non deve essere silenzioso: si dice «60 di N»."""
        self.assertIn("function contaRisultati", self.js,
                      "serve il conteggio vero, senza il tetto a 60")
        i = self.js.index("function mostraLista")
        # Fino alla funzione successiva, non un numero fisso di caratteri: la
        # guardia per la ricerca corta (task A3) ha allungato il corpo, e una
        # finestra fissa taglierebbe la coda della funzione.
        j = self.js.index("\nfunction ", i + 1)
        corpo = self.js[i:j]
        self.assertIn("contaRisultati", corpo,
                      "la lista deve dichiarare quanti risultati sta troncando")


class TestRicercaCorta(unittest.TestCase):
    """Digitando un carattere la lista si svuotava in silenzio: mentre si digita
    in fretta sembra un guasto. Sotto i 2 caratteri la lista resta quella di prima."""

    def test_un_solo_carattere_non_svuota_la_lista(self):
        js = _js()
        i = js.index("function mostraLista")
        corpo = js[i:i + 900]
        self.assertIn("length < 2", corpo,
                      "la lista deve restare invariata sotto i 2 caratteri, non svuotarsi")
        self.assertIn("return", corpo)


class TestDateUniche(unittest.TestCase):
    """Un solo formato di data in tutta l'app, e l'intestazione non deve
    contraddire le date che mostra.

    Misurato: i pannelli laterali mostravano l'ISO grezzo `2026-09-22` mentre la
    tabella principale mostrava `22/09/2026`, e l'intestazione diceva «prezzi del
    22/09/2026» prendendo il massimo fra i SOLI listini mentre le righe CeX erano
    del 30/09: otto giorni piu' recenti. `dataLettura()` esisteva ed era codice
    morto: mai chiamata."""

    @classmethod
    def setUpClass(cls):
        cls.js = _js()

    def test_il_pannello_dettagli_usa_dataLettura(self):
        for nome in ("bloccoListini", "bloccoStatistiche"):
            corpo = _corpo(self.js, nome)
            self.assertNotIn("${l.data_lettura}", corpo,
                             f"{nome}: mostra la data ISO grezza invece di dataLettura()")
            self.assertNotIn("${x.data_lettura}", corpo,
                             f"{nome}: mostra la data ISO grezza invece di dataLettura()")
            self.assertIn("dataLettura(", corpo,
                          f"{nome}: deve passare da dataLettura(), non dall'ISO grezzo")

    def test_l_intestazione_considera_tutte_le_date(self):
        """L'header non deve prendere solo i listini: serve una funzione che
        raccolga TUTTE le date di lettura del catalogo."""
        self.assertIn("function dateGlobali", self.js)

    def test_dateGlobali_legge_listini_e_statistiche(self):
        corpo = _corpo(self.js, "dateGlobali")
        self.assertIn("l.data_lettura", corpo, "dateGlobali deve leggere i listini")
        self.assertIn("s.data_lettura", corpo,
                      "dateGlobali deve leggere anche le statistiche (le righe CeX "
                      "sono piu' recenti dei listini)")

    def test_l_intestazione_usa_dateGlobali(self):
        # La finestra va presa INTORNO alla riga che scrive il sottotitolo: la
        # data globale si calcola prima di `const dataPrezzi`, non dentro.
        i = self.js.index('document.getElementById("sottotitolo")')
        intorno = self.js[max(0, i - 800):i + 200]
        self.assertIn("dateGlobali()", intorno,
                      "l'intestazione deve usare dateGlobali(), non i soli listini")

    def test_una_sola_forma_con_piu_date(self):
        """Con piu' di una data non si puo' dire «prezzi del …»: quella data
        sarebbe falsa per meta' delle righe mostrate."""
        i = self.js.index('document.getElementById("sottotitolo")')
        intorno = self.js[max(0, i - 800):i + 200]
        self.assertIn("date più recenti", intorno)


class TestStoricoLeggibile(unittest.TestCase):
    """Due difetti misurati sullo storico: 2 voci su 12 mostravano «non disponibile»
    come prezzo (una parola lunga dove serve un numero), e il pallino
    verde/giallo/rosso era SENZA legenda, con `display: none` sul testo dell'esito:
    restava solo il colore, indistinguibile sotto la luce di un negozio (e verde/rosso
    e' la coppia peggiore per la deuteranopia).

    L'esito mostra lo SCARTO PERCENTUALE FIRMATO (un dato), non «sovrapprezzato» /
    «affare» (parole prescrittive), e una FORMA (▲ ▼ ●) che non dipende dal colore."""

    @classmethod
    def setUpClass(cls):
        cls.js = _js()

    def test_lo_storico_salva_il_prezzo_digitato(self):
        corpo = _corpo(self.js, "registraStorico")
        self.assertIn("prezzo:", corpo,
                      "lo storico deve salvare il prezzo digitato, non solo l'ancora")

    def test_lo_storico_non_usa_piu_il_verdetto(self):
        """`verdetto()` era l'ultima produttrice di tono prescrittivo («SOVRA-PREZZATO»,
        «AFFARE»): senza chiamanti va ELIMINATA, non lasciata come codice morto."""
        self.assertNotIn("function verdetto", self.js,
                         "verdetto() e' rimasta senza chiamanti: va eliminata")
        self.assertNotIn("ETICHETTA_ESITO", self.js,
                         "la mappa delle etichette prescrittive non serve piu'")
        corpo = _corpo(self.js, "registraStorico")
        self.assertNotIn("verdetto(", corpo)

    def test_lo_storico_salva_lo_scarto_percentuale_firmato(self):
        corpo = _corpo(self.js, "registraStorico")
        self.assertIn("scarto", corpo,
                      "l'esito dello storico e' un dato: lo scarto percentuale, non un giudizio")

    def test_nessun_testo_prescrittivo_nello_storico(self):
        """Eliminato `verdetto()` (task B6) l'ultima produttrice di tono prescrittivo
        non esiste piu': nessuna etichetta di giudizio nel codice, e il solo `eur(null)`
        — che stampa una parola dove serve un numero — e' confinato fuori dallo storico.
        Il test cerca il TESTO visibile, non una parola in un commento."""
        for etichetta in ("SOVRA-PREZZATO", "AFFARE", "IN LINEA"):
            self.assertNotIn(etichetta, self.js,
                             f"'{etichetta}' e' tono prescrittivo: vietato in qualunque stringa")
        # `eur(null)` continua a produrre l'etichetta della parola mancante (riga della
        # definizione) e il messaggio della fotocamera la usa per il proprio caso: sono
        # le DUE occorrenze legittime, e restano fuori dalla cella del prezzo dello
        # storico. Se il conto cambia, qualcuno l'ha rimessa dove serve un numero.
        corpo = _corpo(self.js, "renderStorico")
        self.assertNotIn("non disponibile", corpo,
                         "lo storico non deve scrivere una parola dove serve un prezzo")
        self.assertIn('cifra == null ? "" : eur(cifra)', corpo,
                      "senza cifra la cella del prezzo resta vuota")
        self.assertEqual(self.js.count("non disponibile"), 2,
                         "l'etichetta della parola mancante deve restare confinata a "
                         "eur() e al messaggio della fotocamera")

    def test_l_esito_ha_una_forma_oltre_al_colore(self):
        corpo = _corpo(self.js, "renderStorico")
        for forma in ("\u25b2", "\u25bc", "\u25cf"):
            self.assertIn(forma, corpo, f"manca la forma {forma!r}: l'esito sarebbe solo colore")
        self.assertIn('"+"', corpo, "lo scarto positivo deve portare il segno +")
        self.assertIn('"\\u2212"', corpo, "lo scarto negativo deve portare il meno tipografico")
        self.assertIn("pari", corpo, "lo scarto nullo e' «pari», non un colore")

    def test_l_esito_mostra_il_riferimento(self):
        """Lo scarto percentuale senza il suo metro non significa niente: la voce
        nomina il riferimento usato (listino, o il riferimento piu' alto ripiegato)."""
        corpo = _corpo(self.js, "renderStorico")
        self.assertIn("rif", corpo, "l'esito deve nominare il riferimento del confronto")

    def test_la_data_dello_storico_e_in_formato_italiano(self):
        """`quando` nasce ISO (2026-09-30) perche' cosi' si ordina da solo: ma a schermo
        quella era la terza data in un formato diverso dalle altre due. Trovato dalla
        prova nel browser, non dai test: passa SEMPRE da dataBreve()."""
        corpo = _corpo(self.js, "renderStorico")
        self.assertIn("dataBreve(x.quando)", corpo,
                      "la data della voce deve passare da dataBreve, non restare ISO")
        self.assertNotIn("${x.quando}", corpo,
                         "la data ISO grezza non deve finire nel testo visibile")


class TestNessunTonoPrescrittivoNelSorgente(unittest.TestCase):
    """Il vincolo dell'utente vale anche nei COMMENTI del sorgente: una parola di
    giudizio in un commento e' la via piu' facile perche' rientri, e il progetto e'
    gia' inciampato una volta su questo. Una parola vietata si cita come «un'etichetta
    di giudizio», senza nominarla.

    Il controllo e' LETTERALE su app/app.js: commenti inclusi, minuscole comprese.
    """

    VIETATE = ("non pagare", "non spendere", "conviene", "affare", "attenzione", "meglio",
               "evita", "sovrapprezzato", "non sappiamo", "sei in linea", "buon prezzo",
               "ottimo", "consiglio", "n/d")

    def test_nessuna_parola_vietata_in_app_js(self):
        js = _js().lower()
        trovate = [v for v in self.VIETATE if v in js]
        self.assertEqual(trovate, [],
                         f"etichette di giudizio nel sorgente (anche nei commenti): {trovate}")


class TestEvidenziaDifferenza(unittest.TestCase):
    """Cercando «minecraft» si legge «Minecraft Dungeons Hero Edition», «…Ultimate
    Edition», «…Deluxe Edition»: il prefisso «Minecraft Dungeons» si ripete per 4
    righe e LA PAROLA CHE CAMBIA E' IN FONDO. La classe `.t-attr` era gia' nel CSS
    con il commento «evidenzia la parte che distingue», ma il JS non la emetteva mai.

    `prefissoComune` calcola il piu' lungo inizio condiviso, tagliato all'ultimo
    spazio (per non spezzare una parola); il suffisso va nel `<span class="t-attr">`.
    """

    @classmethod
    def setUpClass(cls):
        cls.js = _js()

    def test_esiste_prefissoComune(self):
        self.assertIn("function prefissoComune", self.js)

    def test_mostraLista_emette_t_attr(self):
        corpo = _corpo(self.js, "mostraLista")
        self.assertIn("t-attr", corpo,
                      "la parte che distingue deve avere un peso visivo diverso")
        self.assertIn("prefissoComune", corpo, "mostraLista deve usare prefissoComune")
        # Il prefisso NON va evidenziato quando e' tutto il titolo: il confronto
        # con la lunghezza evita uno <span> vuoto su una riga senza suffisso.
        self.assertIn("comune.length", corpo,
                      "manca la guardia: un titolo senza suffisso non va avvolto")

    def test_il_prefisso_comune_e_tagliato_su_un_confine_di_parola(self):
        """Il valore si calcola eseguendo la funzione vera, non leggendo il sorgente.

        Il prefisso e' la parte che `titolo` condivide con ALMENO UN altro risultato:
        quello che resta in coda e' il suffisso che distingue. Il taglio cade sempre
        su un confine di parola: spezzare «Dungeons» in «Dungeon»+«s» farebbe sembrare
        il titolo scritto male.
        """
        fn = re.search(r"function prefissoComune[\s\S]*?\n\}", self.js)
        self.assertIsNotNone(fn, "manca il corpo di prefissoComune")
        script = fn.group(0) + """
console.log(JSON.stringify({
  tre: prefissoComune(["Minecraft Dungeons Hero Edition",
                       "Minecraft Dungeons Ultimate Edition",
                       "Minecraft Dungeons Deluxe Edition"], "Minecraft Dungeons Hero Edition"),
  uno: prefissoComune(["Minecraft"], "Minecraft"),
  nessuno: prefissoComune(["Minecraft", "Zelda"], "Minecraft"),
  parola_intera: prefissoComune(["Minecraft Dungeons X", "Minecraft Dungeoneer"], "Minecraft Dungeoneer"),
  caso_reale: prefissoComune(["Minecraft", "Minecraft Dungeons", "Minecraft Legends"], "Minecraft Legends"),
  stesso: prefissoComune(["Minecraft", "Minecraft Dungeons"], "Minecraft"),
  marchio: prefissoComune(["Minecraft: Story Mode - Season Two",
                           "Minecraft: Story Mode - The Complete Adventure"],
                          "Minecraft: Story Mode - Season Two")
}));
"""
        r = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, "node ha fallito: " + r.stderr)
        d = json.loads(r.stdout.strip())
        self.assertEqual(d["tre"], "Minecraft Dungeons ",
                         "«Hero Edition» / «Ultimate Edition» devono restare evidenziati")
        self.assertEqual(d["uno"], "", "con un solo risultato non c'e' nulla da evidenziare")
        self.assertEqual(d["nessuno"], "", "senza iniziale comune il titolo resta intero")
        self.assertEqual(d["parola_intera"], "Minecraft ",
                         "il taglio deve cadere su un confine di parola, non in mezzo alla parola")
        self.assertEqual(d["caso_reale"], "Minecraft ",
                         "nel caso reale di «minecraft» il suffisso e' «Dungeons»/«Legends»")
        self.assertEqual(d["stesso"], "Minecraft",
                         "se il prefisso e' tutto il titolo, mostraLista non lo avvolge")
        self.assertEqual(d["marchio"], "Minecraft: Story Mode - ",
                         "i titoli col marchio si distinguono dal capitolo, non dal nome")


if __name__ == "__main__":
    unittest.main()

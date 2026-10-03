"""Test sull'interfaccia e sullo storico.

Il CSS e la marcatura sono sorgenti come gli altri: un blocco CSS senza selettore
e' CSS morto (il browser lo ignora in silenzio), un id mancante uccide l'app a
runtime. Lo storico e' locale: nessuna rete, mai.
"""
import json
import os
import sys
import re
import subprocess
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _css():
    return open(os.path.join(BASE, "app", "style.css"), encoding="utf-8").read()


from comuni import (PAROLE_VIETATE_NEL_SORGENTE, FRASI_VIETATE_NEL_TESTO,
                    js as _js_raw, css as _css_raw, tpl as _tpl, corpo as _corpo_raw,
                    blocco as _blocco, senza_commenti as _senza_commenti_raw)


# I nomi storici del file restano, ma ora puntano a un'unica implementazione.
def _js():
    return _js_raw()


def _css():
    return _css_raw()


def _corpo(js, nome):
    return _corpo_raw(js, nome)


def _senza_commenti(js):
    return _senza_commenti_raw(js)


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

        `.eroe` e `.giudizio` sono USCITI nel task C1 (verdetto prescrittivo rimosso).
        `#prezzo` e `.confronto-riga` sono USCITI con DEC-1 della revisione manuale:
        il confronto col prezzo in mano e' stato rimosso per decisione dell'utente.
        Restano a stilizzare la scheda `.scheda`, `.intestazione` e i riferimenti.
        """
        c = _css()
        for sel in ("#q", "#azioni", ".scheda", ".intestazione",
                    ".riferimenti", ".storico"):
            self.assertIn(sel, c, f"style.css deve stilizzare {sel}")


class TestContrattoDom(unittest.TestCase):
    """app.js interroga il documento con getElementById: perdere un id = errore
    su null a runtime. Gli id statici stanno nel template; quelli della scheda
    sono generati da renderRisultato()."""

    ID_TEMPLATE = ["q", "btn-scanner", "btn-foto", "file-foto", "risultato",
                   "lista", "sottotitolo", "storico", "dlg-scan", "video",
                   "stato-scan", "btn-chiudi-scan", "dlg-foto", "canvas-foto",
                   "btn-leggi-foto", "btn-annulla-foto", "dati"]

    # Nessun id generato: `prezzo` e `esito-prezzo` sono scomparsi con il confronto.
    ID_GENERATI = []

    def test_id_nel_template(self):
        t = _tpl()
        for i in self.ID_TEMPLATE:
            self.assertIn(f'id="{i}"', t, f"template.html: manca id={i} (app.js lo cerca)")

    def test_id_nella_scheda_generata(self):
        js = _js()
        for i in self.ID_GENERATI:
            self.assertIn(f'id="{i}"', js, f"app.js: manca id={i} nel markup della scheda")
        # e gli id del confronto rimosso NON devono ricomparire
        for i in ("prezzo", "esito-prezzo"):
            self.assertNotIn(f'id="{i}"', js, f"il confronto e' stato rimosso: id={i} e' ricomparso")

    def test_prezzo_non_piu_nel_template(self):
        """Il campo prezzo non esiste piu' da nessuna parte (rimosso con DEC-1):
        era nella scheda per non far coprire i pulsanti dalla tastiera."""
        self.assertNotIn('id="prezzo"', _tpl())
        self.assertNotIn('id="prezzo"', _js())

    def test_nessun_accesso_diretto_al_campo_prezzo(self):
        """Il campo prezzo non esiste piu': nessun accesso, ne' con getElementById
        ne' con la delega di evento che lo aggiornava mentre si digitava."""
        js = _js()
        self.assertNotIn('getElementById("prezzo")', js)
        self.assertNotIn('e.target.id !== "prezzo"', js)

    def test_lo_stato_del_prezzo_digitato_non_esiste(self):
        """`prezzoDigitato`, `prezzoDi` e `prezzoCorrente()` sono scomparsi con DEC-1.

        Erano lo stato legato al gioco che impediva al prezzo di una cartuccia di
        colare sulla successiva (misurato: 45 su Minecraft, poi «-66% su listino
        131,67 €» su Super Mario 3D All-Stars). Senza il confronto quel meccanismo
        non serve; se il confronto torna con la NOTA, va reintrodotto con l'identita' `id`,
        non con `titolo_norm` (due edizioni dello stesso gioco lo condividono)."""
        js = _js()
        for frammento in ("let prezzoDigitato", "let prezzoDi", "function prezzoCorrente"):
            self.assertNotIn(frammento, js, f"{frammento!r} doveva sparire con il confronto")
        self.assertIn("NOTA", js, "il commento deve dichiarare che il confronto tornera' con la nota")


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
        """PERDITA DICHIARATA (DEC-1): le forme ▲ ▼ ● appartenevano al confronto
        rimosso e non esistono piu'. Il test le VETA, cosi' non rientrano da sole."""
        js = _js()
        for forma in ("\u25b2", "\u25bc", "\u25cf"):
            self.assertNotIn(forma, js, f"la forma {forma!r} apparteneva al confronto rimosso")


class TestOrdineDellaScheda(unittest.TestCase):
    """L'ORDINE DELLA SCHEDA, nella forma consolidata con l'utente:
    intestazione (col badge di regione quando non e' europea) -> PREZZO -> Caratteristiche
    (che contengono «Etichetta» e «Uscite regionali») -> Fonti e date.

    Cosa e' cambiato e perche': la banda fissa «La scatola» stava FRA il titolo e il
    prezzo (104px + 18px di margine) e il prezzo finiva 9px sotto la piega a 390px
    (misurato: riepilogo a 853px su 844). Spostandola dentro le Caratteristiche il
    prezzo risale di 122px e sta sopra la piega con 113px di margine. Il prezzo resta
    l'unica fascia NON richiusa: e' il motivo per cui l'app esiste.

    SI GUARDA IL CODICE SENZA COMMENTI, e solo il corpo di `renderRisultato`: i
    commenti DEVONO poter nominare i frammenti per spiegarli, e cercarli sul file
    intero pescherebbe la definizione della funzione invece del punto in cui e'
    chiamata — un test che morde il commento o la definizione sbagliata non prova
    nulla.
    """

    @classmethod
    def setUpClass(cls):
        js = _js()
        i = js.index("function renderRisultato")
        j = js.index("\nfunction ", i + 1)
        cls.render = _senza_commenti(js[i:j])

    def test_titolo_prima_dei_riferimenti(self):
        intest = self.render.index('class="intestazione')
        rif = self.render.index('class="riferimenti"')
        self.assertLess(intest, rif, "il nome del gioco deve precedere i riferimenti di prezzo")

    def test_il_prezzo_precede_le_caratteristiche(self):
        """Il prezzo e' il PRIMO fatto dopo il titolo: le caratteristiche (e con esse
        l'etichetta e le uscite regionali) vengono DOPO. Senza questo ordine il blocco
        ricomposto tornerebbe davanti al numero."""
        rif = self.render.index('class="riferimenti"')
        car = self.render.index("bloccoCaratteristiche(g)")
        self.assertLess(rif, car, "le caratteristiche non devono precedere il prezzo")

    def test_le_caratteristiche_precedono_le_fonti(self):
        """«Fonti e date» e' l'audit trail del numero letto per primo: sta in fondo,
        dove l'app l'ha sempre messo."""
        car = self.render.index("bloccoCaratteristiche(g)")
        fonti = self.render.index("Fonti e date (")
        self.assertLess(car, fonti, "le caratteristiche devono stare sopra «Fonti e date»")

    def test_il_prezzo_non_e_dentro_un_dettaglio(self):
        """Il vincolo che la ricomposizione non poteva rompere: i numeri che si leggono
        in negozio non stanno dietro un tocco. Nel render, `bloccoRiepilogo` compare
        PRIMA del primo `<details>`: il prezzo e' l'unica fascia sempre visibile."""
        self.assertLess(self.render.index("bloccoRiepilogo(g)"), self.render.index("<details"),
                        "il riepilogo e' finito dopo un <details>: sarebbe dietro un tocco")

    def test_il_confronto_non_ha_piu_un_posto_nella_scheda(self):
        """Il campo stava FRA l'intestazione e i riferimenti. Ora quel posto non esiste:
        se qualcuno lo reinserisse senza la nota, questo test cade."""
        for frammento in ('class="confronta"', 'id="esito-prezzo"', 'id="prezzo"'):
            self.assertNotIn(frammento, self.render,
                             f"il campo del confronto e' stato rimosso: {frammento!r}")


class TestChiudiScheda(unittest.TestCase):
    """La scheda deve potersi chiudere: senza, i risultati di ricerca restano
    nascosti sotto di essa e sono irraggiungibili. Misurato in negozio: cercando
    «minecraft» la lista finiva a 985px con uno schermo alto 844px, e nella scheda
    non c'era alcun pulsante."""

    @classmethod
    def setUpClass(cls):
        cls.js = _js()

    def test_la_scheda_ha_un_pulsante_per_tornare_ai_risultati(self):
        corpo = _corpo(self.js, "renderRisultato")
        self.assertIn('id="chiudi-scheda"', corpo,
                      "manca il pulsante che chiude la scheda")

    def test_il_pulsante_mostra_quanti_risultati_ci_sono(self):
        corpo = _corpo(self.js, "renderRisultato")
        self.assertIn("Risultati", corpo,
                      "il pulsante deve dire quanti risultati si stanno nascondendo")

    def test_il_pulsante_richiama_mostraLista(self):
        """Il pulsante di chiusura deve ripristinare la lista con la query corrente.

        Si guarda il punto in cui il gestore viene AGGANCIATO (`box.querySelector`),
        non la prima occorrenza della stringa nel file: quella sta nel template e la
        distanza dal gestore dipende da quanto codice c'e' in mezzo, quindi il test
        diventava rosso per dei commenti aggiunti invece che per un difetto."""
        blocco = _blocco(self.js, 'box.querySelector("#chiudi-scheda")', istruzioni=2)
        self.assertIn("chiudiScheda", blocco,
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

    def test_la_cifra_della_lista_e_il_listino_FISICO(self):
        """LA CIFRA E' SOLO UN LISTINO FISICO (decisione dell'utente).

        Tre ripieghi vietati, ognuno con la sua misura:
        - il MINIMO fra i riferimenti: il piu' basso e' «Acquisto contanti», cioe'
          quello che il negozio PAGA a chi vende. Faceva leggere 11,00 € per Minecraft
          invece di 29,90 €, il contrario del prezzo di negozio;
        - una STATISTICA di negozio: non e' il prezzo di listino, e in testa inganna
          (DARQ mostrava 31,90 € «Minimo in offerta» per un gioco dal listino 24,99);
        - un listino DIGITALE: e' il prezzo dell'eShop su un gioco di cartuccia, e in
          testa a una lista di prodotti fisici fa credere che il gioco sia digitale.
        Misurato prima della correzione: 359 giochi mostravano in testa qualcosa che
        non e' il prezzo della scatola (348 statistiche + 11 listini digitali).
        """
        corpo = _corpo(self.js, "mostraLista")
        self.assertIn('"listino_fisico"', corpo,
                      "la cifra della lista deve venire dal listino FISICO")
        self.assertNotIn("r[r.length - 1]", corpo,
                         "la cifra non deve essere l'ultimo riferimento (il piu' basso: e' un prezzo di ritiro)")
        self.assertNotIn("g.ancora", corpo,
                         "la cifra non deve passare dall'ancora: l'ancora e' una media, "
                         "e con essa il controllo del tipo non e' piu' locale")
        self.assertIn("vuota", corpo, "senza listino fisico la riga deve mostrare «\u2014»")

    def test_la_coda_della_lista_dice_la_NATURA_non_la_fonte(self):
        """DEC-3. La coda della riga porta la natura del numero («Listino cartuccia»),
        non il nome dello strumento che l'ha raccolto. Prima mostrava «eShop Nintendo»
        su un prezzo di CARTUCCIA, e l'utente concludeva di vedere il prezzo digitale:
        la stessa fonte alimenta anche una statistica di negozio, quindi il suo nome
        non puo' dire cosa sia il numero."""
        corpo = _corpo(self.js, "mostraLista")
        self.assertIn("natura", corpo, "la coda deve portare la natura del numero")
        self.assertNotIn("fonteLeggibile", corpo,
                         "la coda non deve mostrare il nome della fonte: e' la parola che ha ingannato")


    def test_le_fonti_tecniche_hanno_una_etichetta_leggibile(self):
        """`deku_deals`, `cex_it`, `vinted_switch_deals` non devono mai comparire
        in chiaro: la mappa li traduce."""
        for k, v in (("deku_deals", "Deku Deals"), ("cex_it", "CeX Italia"),
                     ("vinted_switch_deals", "Vinted")):
            corpo = _blocco(self.js, "const ETICHETTE_FONTE")
            self.assertIn(k, corpo, f"manca la fonte {k} nella mappa")
            self.assertIn(v, corpo, f"{k} deve leggersi '{v}'")
        self.assertIn("function fonteLeggibile", self.js)

    def test_i_risultati_sono_ordinati_per_rilevanza(self):
        """Prima chi COMINCIA con la parola cercata, poi chi la contiene: senza
        questo, «zelda» mette «Cadence of Hyrule ... Zelda» prima di «The Legend
        of Zelda»."""
        corpo = _corpo(self.js, "cercaTitolo")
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

    def test_eshop_nintendo_non_e_piu_una_stringa_di_codice(self):
        """DEC-3 con la verifica che conta: «eShop Nintendo» non deve esistere come
        STRINGA che l'app puo' mostrare.

        Si guardano le stringhe, non i commenti: il commento in `ETICHETTE_FONTE`
        DEVE poter nominare il difetto per spiegarne la causa (era falso due volte),
        e cancellarlo renderebbe il rimedio indistinguibile da un refuso corretto.
        Il criterio «grep -c = 0» sul file intero sarebbe quindi rosso su un lavoro
        giusto: qui si tolgono i commenti prima di contare.
        """
        codice = _senza_commenti(self.js)
        self.assertEqual(codice.count("eShop Nintendo"), 0,
                         "«eShop Nintendo» e' tornata come stringa mostrabile")
        # e la parola «eShop» resta SOLO dove il numero e' davvero digitale:
        # in app.js l'etichetta del digitale e' «Listino digitale» (la riga di scheda),
        # mentre «listino eShop (edizione digitale)» e' un'etichetta dei DATI, generata
        # da `esporta.py`: in app.js compare solo dentro un commento, e infatti questa
        # asserzione gira sul codice senza commenti.
        self.assertIn("Listino digitale", codice,
                      "l'etichetta del listino DIGITALE e' corretta e deve restare")

    def test_la_coda_della_lista_non_mostra_il_nome_della_fonte(self):
        """La stessa fonte (`deku_deals`) alimenta il listino E una statistica di
        negozio: il suo nome non puo' dire cosa sia il numero. In lista va la natura."""
        corpo = _senza_commenti(_corpo(self.js, "mostraLista"))
        self.assertIn("Listino cartuccia", corpo)
        self.assertNotIn("Deku Deals", corpo,
                         "in lista va la natura, non il nome della fonte")



class TestRicercaCorta(unittest.TestCase):
    """Digitando un carattere la lista si svuotava in silenzio: mentre si digita
    in fretta sembra un guasto. Sotto i 2 caratteri la lista resta quella di prima."""

    def test_un_solo_carattere_non_svuota_la_lista(self):
        js = _js()
        corpo = _corpo(js, "mostraLista")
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

    def test_lo_storico_non_salva_piu_il_prezzo_digitato(self):
        """PERDITA DICHIARATA (DEC-1): la voce non porta piu' `prezzo` ne' `scarto`.
        Misurato prima della rimozione: su 12 voci simulate il prezzo digitato
        passava da 12 a 0 e lo scarto da 10 a 0. La voce resta un elenco di cartucce
        viste con la cifra di riferimento."""
        corpo = _corpo(self.js, "registraStorico")
        self.assertNotIn("prezzo:", corpo, "il prezzo digitato e' stato rimosso")
        self.assertNotIn("scarto:", corpo, "il campo scarto e' stato rimosso")
        self.assertIn("ancora:", corpo, "la cifra di riferimento resta nella voce")

    def test_lo_storico_non_usa_piu_il_verdetto(self):
        """`verdetto()` era l'ultima produttrice di tono prescrittivo («SOVRA-PREZZATO»,
        «AFFARE»): senza chiamanti va ELIMINATA, non lasciata come codice morto."""
        self.assertNotIn("function verdetto", self.js,
                         "verdetto() e' rimasta senza chiamanti: va eliminata")
        self.assertNotIn("ETICHETTA_ESITO", self.js,
                         "la mappa delle etichette prescrittive non serve piu'")
        corpo = _corpo(self.js, "registraStorico")
        self.assertNotIn("verdetto(", corpo)

    def test_lo_storico_non_ha_piu_un_esito(self):
        """La funzione `esitoStorico()` e la mappa `ESITO_FORMA` sono scomparse: la
        voce non calcola alcun verso. Se rientrano senza il confronto, il test cade."""
        self.assertNotIn("function esitoStorico", self.js)
        self.assertNotIn("ESITO_FORMA", self.js)

    def test_nessun_testo_prescrittivo_nello_storico(self):
        """Eliminato `verdetto()` (task B6) l'ultima produttrice di tono prescrittivo
        non esiste piu': nessuna etichetta di giudizio nel codice, e il solo `eur(null)`
        — che stampa una parola dove serve un numero — e' confinato fuori dallo storico.
        Il test cerca il TESTO visibile, non una parola in un commento."""
        for etichetta in ("SOVRA-PREZZATO", "AFFARE", "IN LINEA"):
            self.assertNotIn(etichetta, self.js,
                             f"'{etichetta}' e' tono prescrittivo: vietato in qualunque stringa")
        # `eur(null)` ora rende il SEGNO NEUTRO (il trattino lungo, come ovunque nell'app)
        # invece della parola bandita: una parola non deve stare in una cella che contiene
        # una cifra, nemmeno se il percorso e' raro. Resta UNA sola occorrenza nel CODICE,
        # il messaggio della fotocamera, dove e' un fatto sull'app e non un prezzo mancante.
        # Il conteggio si fa SENZA COMMENTI: il commento che documenta questa correzione
        # nomina la parola, e contando sul file intero farebbe fallire il test del difetto.
        corpo = _corpo(self.js, "renderStorico")
        self.assertNotIn("non disponibile", corpo,
                         "lo storico non deve scrivere una parola dove serve un prezzo")
        self.assertIn('cifra == null ? "" : eur(cifra)', corpo,
                      "senza cifra la cella del prezzo resta vuota")
        codice = _senza_commenti(self.js)
        self.assertEqual(codice.count("non disponibile"), 1,
                         "la parola bandita deve restare SOLO nel messaggio della fotocamera: "
                         "in una cella di prezzo va il segno neutro, non una parola")
        # e la definizione di eur() non deve tornare a produrre una parola
        eur_def = self.js[self.js.index("function eur("):self.js.index("function eur(") + 140]
        self.assertNotIn("non disponibile", eur_def,
                         "eur(null) deve rendere il segno neutro, non una parola")

    def test_la_cella_prezzo_e_una_cifra_o_vuota(self):
        """Resta la regola che proteggeva la cella: una CIFRA o niente — mai una parola
        dove serve un numero. La cifra e' ora solo la di riferimento (l'ancora)."""
        corpo = _corpo(self.js, "renderStorico")
        self.assertNotIn("non disponibile", corpo,
                         "lo storico non deve scrivere una parola dove serve un prezzo")
        self.assertIn('cifra == null ? "" : eur(cifra)', corpo,
                      "senza cifra la cella del prezzo resta vuota")

    def test_lo_storico_non_mostra_piu_uno_scarto(self):
        """La legenda «scarto % su listino · ▲ sopra · ▼ sotto · ● uguale» e la colonna
        dell'esito sono scomparse con il confronto."""
        corpo = _corpo(self.js, "renderStorico")
        self.assertNotIn("legenda-esito", corpo)
        self.assertNotIn("rispetto", corpo)
        self.assertNotIn("scarto", corpo)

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

    VIETATE = PAROLE_VIETATE_NEL_SORGENTE

    def test_il_vocabolario_vietato_non_ha_copie_locali(self):
        """Le liste delle parole vietate vivono in UN SOLO posto, con nomi che dicono lo SCOPE.

        PRIMA: la lista era in 3 file e i contenuti erano DIVERSI — `fino a` in uno, `n/d`
        in un altro, `non ` e `sovrap` (prefissi, non parole) in un terzo. Non era una
        regola applicata tre volte: erano TRE regole diverse che sembravano la stessa, e
        chi le avesse «allineate» ne avrebbe rotta una senza sapere quale.
        Questa guardia impedisce che rinascano copie locali: chi riscrive una tupla di
        parole in un file di test invece di importarla, se ne accorge subito.
        """
        import glob
        qui = os.path.dirname(os.path.abspath(__file__))
        # Questo file e' escluso: i marker sono scritti nel corpo della guardia stessa,
        # e cercarli qui dentro farebbe fallire il controllo su se stesso (e' lo stesso
        # scherzo del commento che fa scattare il proprio controllo).
        for f in sorted(glob.glob(os.path.join(qui, "test_*.py"))):
            if os.path.basename(f) == os.path.basename(__file__):
                continue
            src = open(f, encoding="utf-8").read()
            for marker in ("VIETATE = (", "vietate = (", "BANDITE = ("):
                self.assertNotIn(marker, src,
                                 f"{os.path.basename(f)} definisce una lista locale: "
                                 f"importa da comuni.py")
        # le due liste NON devono coincidere: hanno scope diversi, ed e' il punto
        self.assertNotEqual(set(FRASI_VIETATE_NEL_TESTO), set(PAROLE_VIETATE_NEL_SORGENTE),
                            "le due liste hanno lo stesso contenuto: lo scope si e' perso")
        self.assertIn("fino a", FRASI_VIETATE_NEL_TESTO,
                      "«fino a» e' una FRASE: vale nel testo visibile")
        self.assertNotIn("fino a", PAROLE_VIETATE_NEL_SORGENTE,
                         "«fino a» in un commento italiano e' innocua: non va nel sorgente")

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

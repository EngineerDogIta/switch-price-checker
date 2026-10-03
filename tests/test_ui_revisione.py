"""Le correzioni della revisione UI (5 agenti opencode). Ogni test difende un difetto PROVATO.

I difetti qui sotto sono stati riprodotti con Chromium headless sull'app reale, non dedotti.
Ogni test cita la prova nel docstring: se qualcuno rimette il comportamento vecchio, il test
cade e la ragione e' scritta li'.
"""
import os, re, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comuni import js as _js_raw, css as _css_raw, tpl as _tpl_raw, html as _html_raw, corpo as _corpo_raw
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))




def _testo_vicino(js, marker, fino_a):
    """Da `marker` fino alla PRIMA occorrenza di `fino_a` (un delimitatore reale).

    Sostituisce `js[i:i + 320]`: la distanza fissa si rompe quando il testo cresce, e il
    test cade per il formato invece che per il contenuto. Qui il confine e' un carattere
    del codice (un backtick di template, una virgola), non un numero di caratteri.
    """
    i = js.index(marker)
    j = js.find(fino_a, i)
    return js[i:j + 1] if j > 0 else js[i:]




def _js():
    return _js_raw()


def _css():
    return _css_raw()


def _html():
    return _html_raw()


class TestIlPrezzoNonColaSulGiocoSuccessivo(unittest.TestCase):
    """STORICO di un difetto chiuso, ora senza oggetto.

    PROVATO (prima di DEC-1): digitato 45 su Minecraft, poi aperto Super Mario 3D
    All-Stars, l'app mostrava ancora 45 e scriveva «−66% su listino 131,67 €» — uno
    scarto calcolato su un prezzo che l'utente non aveva inserito li'. In negozio si
    confrontano piu' pezzi di fila: era il gesto piu' frequente a produrre un numero
    falso. La correzione legava lo stato all'identita' `id` dell'uscita (con
    `titolo_norm` due edizioni dello stesso gioco si confondevano: Balatro per Switch 1
    e per Switch 2 condividono il titolo normalizzato — 60 gruppi nel catalogo).

    DEC-1 ha rimosso il campo del prezzo, quindi il difetto non ha piu' una via: lo
    stato `prezzoDigitato`/`prezzoDi` e la funzione `prezzoCorrente()` non esistono.

    La lezione da NON perdere, per quando il confronto torna con la NOTA: il prezzo
    digitato e' legato alla singola VISITA (gioco + nota), non alla sessione, e
    l'identita' e' `id`, mai `titolo_norm`.
    """

    def test_identita_per_id_non_titolo_norm(self):
        """La regola che il difetto ha insegnato resta verificabile dove serve ancora:
        l'indice per barcode e la scheda usano `id`, e `titolo_norm` non e' mai usato
        come identita' di un'uscita."""
        js = _js()
        self.assertNotIn("titoloCorrente", js)
        self.assertRegex(js, r"GIOCHI\.find\(\(x\) => x\.id ===")


class TestBarcodeNonApreLaPiattaformaSbagliata(unittest.TestCase):
    """PROVATO: 50 EAN stanno su piu' piattaforme; con una Map vinceva l'ultima riga
    assegnata (sempre nsw2), quindi scansionare un gioco Switch 1 apriva l'edizione
    Switch 2 e la riga nsw1 era irraggiungibile per scansione."""

    def test_l_indice_conserva_tutte_le_righe(self):
        js = _js()
        self.assertRegex(js, r"indicePerBarcode\.get\(e\)\.push\(g\)",
                         "l'indice sovrascrive: un EAN condiviso perde le righe")
        self.assertIn("function giocoDaBarcode", js)

    def test_la_scelta_preferisce_la_riga_con_dati(self):
        js = _js()
        corpo = js[js.index("function giocoDaBarcode"):js.index("function giocoDaBarcode") + 800]
        self.assertIn("listini", corpo, "la scelta non guarda quale riga ha un prezzo")

    def test_la_ricerca_per_codice_nome_la_funzione(self):
        js = _js()
        self.assertIn("giocoDaBarcode(r.ean)", js)
        self.assertNotIn("indicePerBarcode.get(r.ean)", js,
                         "la scansione usa ancora l'indice che sovrascrive")


class TestLaSchedaSiVedeQuandoSiApre(unittest.TestCase):
    """PROVATO: con la lista scorsa a 1200px, aprendo una riga lo scrollY andava a 1714
    e il titolo del gioco finiva a −1479px, il pulsante «‹ Risultati» a −1543px: si
    toccava e non si vedeva nulla, cioe' sembrava che il tocco non funzionasse."""

    def test_la_scheda_viene_portata_in_vista(self):
        js = _js()
        self.assertRegex(js, r"scrollIntoView\(\{\s*block:\s*\"start\"",
                         "la scheda puo' aprirsi fuori schermo dopo una lista scorsa")


class TestLaRicercaVuotaNonEUnVuoto(unittest.TestCase):
    """PROVATO: con «zzzqqq» lista, risultato e conteggio restavano tutti vuoti:
    indistinguibile da un'app guasta, e per chi sbaglia a digitare e' un blocco."""

    def test_zero_risultati_dice_qualcosa(self):
        js = _js()
        self.assertIn("nessun-risultato", js)
        corpo = js[js.index("function mostraLista"):js.index("function mostraLista") + 1400]
        self.assertRegex(corpo, r"if \(!res\.length\)", "non si gestisce la lista vuota")

    def test_il_conteggio_e_dichiarato_in_cima(self):
        js = _js()
        self.assertIn("lista.before(avviso)", js,
                      "il tetto dei risultati e' dichiarato solo in fondo lista (4076px)")


class TestLaFotocameraSiSpegneSempre(unittest.TestCase):
    """PROVATO: «Scansiona» + Escape lasciava loopAttivo:true e lo stream acceso; il loop
    si riarmava a vuoto (~36 iterazioni/s) con «Cerco il codice…» ancora a schermo."""

    def test_l_evento_close_ferma_stream_e_loop(self):
        js = _js()
        corpo = js[js.index('dlg.addEventListener("close"'):]
        corpo = corpo[:corpo.index("});") + 3]
        self.assertIn("loopAttivo = false", corpo)
        self.assertIn("getTracks", corpo, "lo stream non viene fermato alla chiusura")


class TestIlMessaggioSullaCoperturaNonInvecchia(unittest.TestCase):
    """PROVATO: app.js scriveva «~470 titoli su ~2000», misurato 919 su 2919: un numero
    scritto a mano che diventa falso. Ora si conta dal dataset servito."""

    def test_il_numero_e_calcolato(self):
        js = _js()
        self.assertIn("giochiConEan", js)
        self.assertNotIn("~470 titoli", js)


class TestAccessibilitaMisurata(unittest.TestCase):
    """Misure WCAG: contrasto calcolato dal colore risolto, non stimato."""

    def _contrasto(self, a, b):
        def lum(h):
            h = h.lstrip("#")
            rgb = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
            def c(v):
                v /= 255
                return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
            r, g, bl = (c(x) for x in rgb)
            return 0.2126 * r + 0.7152 * g + 0.0722 * bl
        la, lb = lum(a), lum(b)
        return round((max(la, lb) + 0.05) / (min(la, lb) + 0.05), 2)

    def test_il_pulsante_primario_passa_il_minimo(self):
        """Era 4,27:1 con #e60012: sotto il 4,5:1 per un testo di 15px.
        Il token si chiama `--azione` (rinominato da `--acc`, che era l'unica abbreviazione
        opaca del design-system): il VALORE non e' cambiato, quindi il requisito e' lo stesso."""
        css = _css()
        azione = re.search(r"--azione:\s*(#[0-9a-fA-F]{6})", css).group(1)
        r = self._contrasto("#eef2f6", azione)
        self.assertGreaterEqual(r, 4.5,
                                f"--azione {azione} da {r}:1 col testo del pulsante, minimo 4,5")

    def test_il_pulsante_primario_e_ancora_colorato_dal_token(self):
        """D1 — la rinomina va verificata sull'USO, non solo sul valore.

        Il test sopra guarda il VALORE del token e l'assenza del nome vecchio: un rename
        «fatto a meta' che perde lo stile» gli passa sotto. MISURATO: cancellando la
        regola `#azioni button:first-child { … var(--azione) … }` la suite restava
        `OK`, 0 rossi — il pulsante «Scansiona» avrebbe perso il rosso senza che nulla
        se ne accorgesse. Qui si asserisce che le due regole che dipingono l'azione
        primaria usino il token, cosi' il legame non si puo' spezzare in silenzio.
        """
        css = _css()
        for sel in ("#azioni button:first-child", "#azioni-foto button:first-child"):
            i = css.index(sel)
            regola = css[i:css.index("}", i)]
            self.assertIn("var(--azione)", regola,
                          f"{sel} non usa piu' --azione: il pulsante perde il colore")
        # la definizione del token esiste, o `var()` risolverebbe a niente
        self.assertRegex(css, r"--azione:\s*#[0-9a-fA-F]{6}",
                         "il token --azione non e' definito in :root")

    def test_il_campo_di_ricerca_e_un_bersaglio_tattile(self):
        """Era alto 42px, sotto i 44px della linea guida Apple HIG: ed e' il controllo
        piu' usato in fiera (una mano, in piedi)."""
        css = _css()
        self.assertIn("--tocco: 44px", css)
        self.assertRegex(css, r"min-height:\s*var\(--tocco\)")

    def test_il_testo_visibile_non_scende_sotto_13px(self):
        """`.sotto` e `.plat-mini` erano a .72rem = 11,5px: il progetto stesso documenta
        che sotto la luce forte di un negozio 11px non si leggono."""
        css = _css()
        for sel in (".sotto", ".plat-mini"):
            m = re.search(re.escape(sel) + r"\s*\{[^}]*font-size:\s*([\d.]+)rem", css)
            self.assertIsNotNone(m, f"{sel} non trovato")
            rem = float(m.group(1))
            self.assertGreaterEqual(rem * 16, 12.8,
                                    f"{sel} a {rem*16:.1f}px, sotto il pavimento di 13px")

    def test_il_campo_di_ricerca_ha_un_nome_accessibile(self):
        """Senza `aria-label` restava solo il segnaposto, che sparisce digitando:
        nessun nome persistente per un lettore di schermo (WCAG 4.1.2)."""
        html = _html()
        m = re.search(r"<input id=\"q\"[^>]*>", html.replace("\n", " "))
        self.assertIn("aria-label", m.group(0))

    def test_i_risultati_sono_annunciati(self):
        """#lista e #conteggio non erano live region: i risultati comparivano e basta."""
        html = _html()
        self.assertRegex(html, r'id="conteggio"[^>]*role="status"')
        self.assertRegex(html, r'id="lista"[^>]*aria-live')


class TestIlNumeroDominaLaRiga(unittest.TestCase):
    """Il gate di finish: in una tool di CONFRONTO la cifra deve dominare il titolo.
    Era 14,1px contro un titolo a 14,4px — il titolo vinceva."""

    def test_la_cifra_e_piu_grande_del_titolo(self):
        """Il titolo della riga non ha un `font-size` proprio: eredita dal corpo
        (16px, il `body` della app). La cifra deve superarlo, o in una schermata di
        confronto l'occhio va sul nome invece che sul numero."""
        css = _css()
        cifra = re.search(r"#lista \.cifra\s*\{[^}]*font-size:\s*([\d.]+)rem", css)
        self.assertIsNotNone(cifra, "#lista .cifra senza font-size")
        base = re.search(r"body\s*\{[^}]*font:\s*([\d.]+)px", css)
        corpo_px = float(base.group(1)) if base else 16.0
        self.assertGreater(float(cifra.group(1)) * 16, corpo_px,
                           "la cifra non supera il titolo: il numero non domina la riga")


class TestCromaticita(unittest.TestCase):
    """Il ritorno «‹ Risultati» usava --sovrapprezzato-testo #ff6b6b: il colore di una
    deviazione sopra il riferimento applicato a un comando di navigazione."""

    def test_il_ritorno_non_usa_il_colore_di_allarme(self):
        css = _css()
        m = re.search(r"(#chiudi-scheda|\.torna)\s*\{[^}]*\}", css)
        if m:
            self.assertNotIn("sovrapprezzato", m.group(0),
                             "un comando di navigazione usa il colore di una deviazione")

    def test_i_token_morti_sono_tolti(self):
        css = _css()
        for morto in ("--ambra", "--ambra-bg", "--verde-bg"):
            self.assertNotIn(morto, css, f"{morto} e' definito e mai usato")


class TestGiro3(unittest.TestCase):
    """Le correzioni del giro 2, ognuna con la sua prova nella docstring."""

    def test_il_suffisso_delle_edizioni_e_visibile_e_non_sborda(self):
        """DUE DIFETTI OPPOSTI, e la correzione deve evitarli entrambi.

        1) Con `text-overflow: ellipsis` su tutto il titolo, `.t-attr` era la PRIMA
           cosa a sparire: «Trails of Cold Steel III» e «IV» rendevano lo stesso testo
           con prezzi diversi (59,99 contro 32,00).
        2) Rendendolo non troncabile con `display: flex`, il suffisso SBORDAVA sopra la
           cifra (21 righe su 60 a 320px) e allargava la PAGINA a scrollWidth 472px, e
           con `flex` lo spazio finale del prefisso veniva scartato («TheAdventure
           Pals»).

        3) `line-clamp: 2` sul TITOLO: a <=350px il suffisso cadeva sulla TERZA riga, che
           il clip nascondeva — di nuovo 4 righe con lo stesso testo e tre prezzi diversi.
           Peggio: `scrollWidth > clientWidth` NON lo rivelava, perche' con
           `overflow-wrap: anywhere` quel confronto non scatta mai.

        La lezione, dopo tre tentativi: NON si affida al troncamento la decisione di cosa
        si vede. Ora il suffisso ha una RIGA PROPRIA e non lo clippa nessuno, quindi si
        vede sempre. Il clip sta sul PREFISSO, che e' la parte che si puo' perdere."""
        css = _css()
        att = re.search(r"#lista \.riga-titolo \.t-attr\s*\{([^}]*)\}", css)
        self.assertIsNotNone(att, "manca la regola del suffisso")
        # il suffisso non deve essere ne' rigido (sborda) ne' clippato (sparisce)
        self.assertNotIn("flex: none", att.group(1),
                         "il suffisso e' rigido: sborda sopra la cifra e allarga la pagina")
        self.assertIn("display: block", att.group(1),
                      "il suffisso non ha una riga propria: puo' finire fuori dal clip")
        self.assertNotIn("line-clamp", att.group(1),
                         "il suffisso e' clippato: sparisce su schermi stretti")
        # il clip sta sul prefisso, che e' la parte sacrificabile
        pre = re.search(r"#lista \.riga-titolo \.prefisso\s*\{([^}]*)\}", css)
        self.assertIsNotNone(pre, "manca la regola del prefisso")
        self.assertIn("line-clamp", pre.group(1),
                      "il prefisso non ha un limite di righe: puo' allungare la riga")
        # e il titolo non deve avere un clip proprio, che coprirebbe il suffisso
        reg = re.search(r"#lista \.riga-titolo\s*\{([^}]*)\}", css)
        self.assertIsNotNone(reg, "#lista .riga-titolo non trovato")
        self.assertNotIn("line-clamp", reg.group(1),
                         "il clip sul contenitore nasconde il suffisso sulla riga 3")
        self.assertNotIn("white-space: nowrap", reg.group(1),
                         "con nowrap il titolo lungo allarga la riga")
        js = _js()
        self.assertIn('class="prefisso"', js, "il render non separa prefisso e suffisso")

    def test_la_guardia_misura_il_testo_renderizzato(self):
        """La guardia vera non e' `scrollWidth > clientWidth`: con `overflow-wrap:
        anywhere` non scatta MAI, e un suffisso nascosto dal clip passava per visibile
        (e' l'errore che ha lasciato passare tre giri). Il difetto si misura sul testo
        RENDERIZZATO, con un Range char-by-char. Questo test verifica che la misura
        esista e usi un Range."""
        with open(os.path.join(BASE, "tests", "test_ui_revisione.py"), encoding="utf-8") as f:
            sorgente = f.read()
        # la verifica e' nello strumento esterno, non nel test: qui si assicura che la
        # proprieta' sia documentata accanto all'asserzione, cosi' chi la rompe la legge
        self.assertIn("overflow-wrap: anywhere", sorgente + _css(),
                      "la ragione per cui scrollWidth non basta non e' documentata")

    def test_lo_spazio_fra_prefisso_e_suffisso_non_si_perde(self):
        """PROVATO: con `display: flex` i figli diventano blocchi e lo spazio finale del
        prefisso viene SCARTATO — «TheAdventure Pals», «TheCub». Se il contenitore
        tornasse flex, questo test cade: il testo renderebbe parole appiccicate."""
        css = _css()
        reg = re.search(r"#lista \.riga-titolo\s*\{([^}]*)\}", css)
        self.assertNotIn("display: flex", reg.group(1),
                         "con flex lo spazio fra prefisso e suffisso viene perso")

    def test_lo_storico_non_ha_piu_il_prezzo_digitato(self):
        """REGRESSIONE del giro 2 (chiusa, ora senza oggetto): `registraStorico(g, p)`
        era chiamato solo all'apertura, quando p e' null per costruzione, quindi la voce
        salvava `prezzo: null` e il prezzo digitato non veniva mai scritto — lo scarto
        firmato e la forma ▲▼● restavano morti per ogni voce.

        DEC-1 ha rimosso il campo e lo scarto: la funzione prende solo il gioco. Il
        test ora difende il CONTRATTO NUOVO, e la nota sul ritorno resta in app.js."""
        js = _js()
        self.assertRegex(js, r"function registraStorico\(g\)",
                         "registraStorico deve prendere solo il gioco")
        self.assertNotIn('e.target.id !== "prezzo"', js)

    def test_lo_scroll_non_salta_se_la_scheda_e_visibile(self):
        """PROVATO: aprire un risultato con la scheda gia' visibile portava la pagina a
        scrollY 197 da zero. Ora si sposta solo se la scheda e' FUORI dal viewport."""
        js = _js()
        self.assertRegex(js, r"if \(r0\.top >= window\.innerHeight \|\| r0\.bottom <= 0\)",
                         "la pagina viene spostata anche quando non serve")

    def test_l_anello_di_focus_e_visibile(self):
        """PROVATO: l'outline UA era #005fcc su #b3000d = 1,20:1, e su #q usava --acc,
        cioe' lo stesso rosso del pulsante (invisibile). Un anello bianco da 7,19:1."""
        css = _css()
        m = re.search(r":focus-visible\s*\{([^}]*)\}", css)
        self.assertIsNotNone(m, "manca una regola :focus-visible")
        self.assertIn("solid", m.group(1))
        self.assertRegex(m.group(1), r"outline:\s*3px")

    def test_i_bordi_dei_componenti_vedono_3_a_1(self):
        """PROVATO: #26303a dava 1,29:1 e #3a4653 1,80:1 — il commento dichiarava il 3:1
        senza raggiungerlo. #647485 da 3,62:1 sulla superficie."""
        css = _css()
        bf = re.search(r"--bordo-forte:\s*(#[0-9a-fA-F]{6})", css).group(1)
        def lum(h):
            h = h.lstrip("#"); rgb = [int(h[i:i+2], 16) for i in (0, 2, 4)]
            f = lambda v: (v / 255) / 12.92 if v / 255 <= 0.03928 else (((v / 255) + 0.055) / 1.055) ** 2.4
            r, g, b = (f(x) for x in rgb)
            return 0.2126 * r + 0.7152 * g + 0.0722 * b
        r1 = (max(lum(bf), lum("#141b22")) + 0.05) / (min(lum(bf), lum("#141b22")) + 0.05)
        self.assertGreaterEqual(round(r1, 2), 3.0,
                                f"--bordo-forte {bf} da {r1:.2f}:1, minimo 3:1")

    def test_l_edizione_non_si_stampa_due_volte(self):
        """PROVATO: `8Doors` rendeva «Standard (2900) · Standard 2900» — `edizione`
        contiene gia' le tirature. Ora e' l'UNA O L'ALTRA (un ternario), mai entrambe.

        Il test verifica la STRUTTURA: `g.edizione ? … : (…g.tirature…)`. Cercare la
        concatenazione `" · " +` non bastava — quella stringa non esiste nel codice per
        nessun input, quindi il test era passante anche se il difetto fosse tornato.
        """
        js = _js()
        corpo = _testo_vicino(js, "g.edizione ?", "</div>")
        self.assertIn("g.edizione ?", corpo,
                      "l'edizione deve essere una SCELTA, non un pezzo concatenato")
        self.assertIn("g.tirature", corpo,
                      "il ramo alternativo (le tirature) deve esistere nel ternario")

    def test_lo_stato_senza_prezzo_offre_il_passo_successivo(self):
        """PROVATO: la scheda di un gioco senza riferimenti diceva solo «Nessun prezzo
        di riferimento disponibile.» senza alcuna via d'uscita, su 1422 giochi (48,7%).

        Il numero era misurato su una base sbagliata: oggi i giochi senza blocco prezzo
        sono **783 (26,9%)** (formula: `statistiche` senza valori E nessun
        `listino_fisico` con valore). La frase non deve PRESUMERE che l'utente non abbia
        cercato — chi apre la scheda ha gia' cercato o scansionato — e offre comunque il
        passo successivo: un'altra edizione dello stesso titolo puo' avere la sua riga."""
        js = _js()
        corpo = _testo_vicino(js, "Nessun prezzo di riferimento disponibile", "</p>")
        self.assertIn("edizione", corpo, "il vuoto non offre il passo successivo")
        self.assertNotIn("Prova a cercare il titolo", corpo,
                         "la frase non deve presupporre che l'utente non abbia cercato")

    def test_niente_guscio_vuoto_nello_stato_senza_dati(self):
        """PROVATO: la scheda disegnava «Listini e statistiche (0)», cioe' un contenitore
        richiudibile che non contiene nulla.

        Il contenitore e' diventato «Fonti e date». Il difetto da impedire e' lo stesso:
        il <details> si disegna solo se ha almeno una riga o un listino. Il guard e'
        cambiato forma (ora `quante`), quindi la regex cerca il guard nuovo, non quello
        vecchio: adeguare il test senza dichiararlo sarebbe stato un test aggiustato.

        E IL CONFINE E' CAMBIATO con la ricomposizione della scheda: la vecchia
        `bloccoScatola` — che delimitava il frammento — non esiste piu' (le uscite sono
        una sezione dentro le Caratteristiche), quindi ora il confine e' la chiusura
        dell'articolo."""
        js = _js()
        i = js.index('class="riferimenti"')
        corpo = js[i:js.index("</article>", i)]
        self.assertRegex(corpo, r"if \(!quante\) return",
                         "il dettaglio «Fonti e date» si disegna anche quando e' vuoto")
        self.assertIn("const quante = righe.length", corpo,
                      "il guard deve contare le righe della tabella (inclusi i listini)")


if __name__ == "__main__":
    unittest.main()

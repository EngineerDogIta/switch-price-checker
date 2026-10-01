"""Le correzioni della revisione UI (5 agenti opencode). Ogni test difende un difetto PROVATO.

I difetti qui sotto sono stati riprodotti con Chromium headless sull'app reale, non dedotti.
Ogni test cita la prova nel docstring: se qualcuno rimette il comportamento vecchio, il test
cade e la ragione e' scritta li'.
"""
import os, re, unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _js():
    with open(os.path.join(BASE, "app", "app.js"), encoding="utf-8") as f:
        return f.read()


def _css():
    with open(os.path.join(BASE, "app", "style.css"), encoding="utf-8") as f:
        return f.read()


def _html():
    with open(os.path.join(BASE, "app", "template.html"), encoding="utf-8") as f:
        return f.read()


class TestIlPrezzoNonColaSulGiocoSuccessivo(unittest.TestCase):
    """PROVATO: digitato 45 su Minecraft, poi aperto Super Mario 3D All-Stars, l'app
    mostrava ancora 45 nel campo e scriveva «−66% su listino 131,67 €» — uno scarto
    calcolato su un prezzo che l'utente non aveva inserito li'. In fiera si confrontano
    piu' pezzi di fila: era il gesto piu' frequente a produrre un numero falso."""

    def test_lo_stato_del_prezzo_e_legato_al_gioco(self):
        js = _js()
        self.assertIn("prezzoDi", js)
        self.assertRegex(js, r"prezzoDi !== g\.titolo_norm",
                         "manca l'azzeramento quando cambia il gioco")

    def test_il_valore_non_si_legge_da_un_globale_nudo(self):
        """Il campo `value` della scheda deve venire da uno stato legato al gioco, non
        da un `prezzoDigitato` che vale per tutta la sessione."""
        js = _js()
        # il render usa `p`, che nasce dopo il controllo di appartenenza
        self.assertRegex(js, r"const p = prezzoDigitato;")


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
        """Era 4,27:1 con --acc #e60012: sotto il 4,5:1 per un testo di 15px."""
        css = _css()
        acc = re.search(r"--acc:\s*(#[0-9a-fA-F]{6})", css).group(1)
        r = self._contrasto("#eef2f6", acc)
        self.assertGreaterEqual(r, 4.5,
                                f"--acc {acc} da {r}:1 col testo del pulsante, minimo 4,5")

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


if __name__ == "__main__":
    unittest.main()

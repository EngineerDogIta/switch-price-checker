"""Test sull'interfaccia e sullo storico.

Il CSS e la marcatura sono sorgenti come gli altri: un blocco CSS senza selettore
e' CSS morto (il browser lo ignora in silenzio), un id mancante uccide l'app a
runtime. Lo storico e' locale: nessuna rete, mai.
"""
import os
import re
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _css():
    return open(os.path.join(BASE, "app", "style.css"), encoding="utf-8").read()


def _tpl():
    return open(os.path.join(BASE, "app", "template.html"), encoding="utf-8").read()


def _js():
    return open(os.path.join(BASE, "app", "app.js"), encoding="utf-8").read()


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
        dei due blocchi orfani in cima al file."""
        c = _css()
        for sel in ("#q", "#prezzo", "#azioni", ".scheda", ".eroe", ".giudizio", ".storico"):
            self.assertIn(sel, c, f"style.css deve stilizzare {sel}")


class TestContrattoDom(unittest.TestCase):
    """app.js cerca questi id con getElementById: se il template ne perde uno,
    l'app muore a runtime con un errore su null."""

    ID = ["q", "prezzo", "btn-scanner", "btn-foto", "file-foto", "risultato",
          "lista", "sottotitolo", "storico", "dlg-scan", "video", "stato-scan",
          "btn-chiudi-scan", "dlg-foto", "canvas-foto", "btn-leggi-foto",
          "btn-annulla-foto", "dati"]

    def test_tutti_gli_id_presenti(self):
        t = _tpl()
        for i in self.ID:
            self.assertIn(f'id="{i}"', t, f"template.html: manca id={i} (app.js lo cerca)")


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


class TestBozzaAApplicata(unittest.TestCase):
    """La bozza A e' 'verdetto-first': il giudizio precede titolo e listini."""

    def test_verdetto_ha_la_forma_breve(self):
        """Il blocco grande mostra l'etichetta corta (SOVRA-PREZZATO), non la frase."""
        self.assertIn("breve:", _js())
        for etichetta in ("SOVRA-PREZZATO", "AFFARE", "IN LINEA"):
            self.assertIn(etichetta, _js())

    def test_ordine_nella_scheda(self):
        """La bozza A e' verdetto-first: nel markup generato, il blocco del
        verdetto compare prima dell'intestazione col titolo."""
        js = _js()
        # la marcatura e' interpolata: class="eroe ${v.codice}" e class="intestazione${...}"
        eroe = js.index('class="eroe ')
        intest = js.index('class="intestazione')
        self.assertLess(eroe, intest,
                        "il blocco del verdetto deve precedere il titolo nel markup")


if __name__ == "__main__":
    unittest.main()

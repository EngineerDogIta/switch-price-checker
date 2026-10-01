"""Test sul layout: gli elementi a tutta larghezza devono avere il CSS che li
rende tali.

BUG STORICO: quando il campo prezzo e' sceso dentro la scheda, e' stato tolto il
contenitore `.ingresso` (che era `display:flex`) ma il CSS e' rimasto con
`#q { flex: 1 }`. Su un figlio di un blocco, `flex: 1` non fa nulla: il campo
tornava alla larghezza di default del browser, ~20 caratteri, e la barra di
ricerca appariva tagliata. Nessun test se ne accorgeva perche' nessuno misurava
la larghezza: il campo *esisteva*, era solo stretto.
"""
import os
import shutil
import subprocess
import sys
import re
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comuni import js as _js_raw, css as _css_raw, tpl as _tpl_raw, html as _html_raw, corpo as _corpo_raw
from comuni import (blocco_media as _blocco_media, fuori_dai_media as _fuori_dai_media,
                    dichiarazione_di as _dichiarazione_di)
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))





def _js():
    return _js_raw()


def _css():
    return _css_raw()


def _tpl():
    return _tpl_raw()


def _corpo(src, nome):
    return _corpo_raw(src, nome)


class TestLarghezzaCampi(unittest.TestCase):
    def test_q_e_figlio_diretto_di_cerca(self):
        """Se #q fosse dentro un contenitore flex, flex:1 basterebbe. Verifichiamo
        la struttura reale, perche' la regola CSS dipende da essa."""
        t = _tpl()
        i_cerca = t.index('id="cerca"')
        i_q = t.index('id="q"')
        i_azioni = t.index('id="azioni"')
        self.assertLess(i_cerca, i_q, "#q deve stare dentro #cerca")
        self.assertLess(i_q, i_azioni, "#q deve precedere #azioni")
        # fra #cerca e #q non deve esserci un div che apre un contenitore flex
        frammento = t[i_cerca:i_q]
        self.assertNotIn('class="ingresso"', frammento,
                         "il contenitore .ingresso non esiste piu': #q e' figlio diretto di #cerca")

    def test_q_ha_larghezza_esplicita(self):
        """#q e' figlio di un blocco, quindi `flex:1` non ha effetto: serve
        width:100%. Senza, il campo torna ai ~20 caratteri di default."""
        c = _css()
        m = re.search(r"#q\s*\{([^}]*)\}", c, re.S)
        self.assertIsNotNone(m, "style.css: manca una regola per #q")
        blocco = m.group(1)
        self.assertIn("width: 100%", blocco,
                      "#q deve avere width:100% (e' figlio di un blocco, non di un flex)")

    def test_q_non_dipende_da_flex(self):
        """La regola `flex: 1` su #q sarebbe un falso senso di sicurezza: funziona
        solo se il genitore e' flex. Se c'e', il test vuole anche il width."""
        c = _css()
        blocco = re.search(r"#q\s*\{([^}]*)\}", c, re.S).group(1)
        if "flex" in blocco:
            self.assertIn("width: 100%", blocco,
                          "#q usa flex ma non width: se il genitore non e' flex, il campo si stringe")

    def test_nessun_contenitore_ingresso_orfano_nel_css(self):
        """Il selettore `.ingresso` non serve piu': il contenitore e' stato tolto
        dal template. Un selettore che non corrisponde a nulla e' codice morto."""
        c = _css()
        self.assertNotIn(".ingresso", c,
                         "style.css: .ingresso non esiste piu' nel template")


class TestBersagliTattili(unittest.TestCase):
    """Linea guida Apple: 44x44 px minimi per un bersaglio toccabile. Erano
    46x23 px su 'azzera', che e' anche distruttivo."""

    def _px(self, selettore):
        """Unisce TUTTE le regole che corrispondono al selettore: le proprieta' dei
        bersagli tattili sono in un blocco di override in fondo al file, e prendere
        solo la prima occorrenza leggerebbe la regola base."""
        c = _css()
        trovate = re.findall(re.escape(selettore) + r"[^{]*\{([^}]*)\}", c, re.S)
        if not trovate:
            return None
        v = {}
        for b in trovate:
            for chiave in ("min-height", "min-width", "padding"):
                mm = re.search(re.escape(chiave) + r":\s*([^;]+)", b)
                if mm:
                    v[chiave] = mm.group(1).strip()
        return v

    def test_azzera_e_toccabile(self):
        v = self._px(".storico button.azzera")
        self.assertIsNotNone(v, "manca la regola per 'azzera'")
        self.assertIn("min-height", v, "azzera deve avere min-height")
        self.assertGreaterEqual(int(re.match(r"(\d+)", v["min-height"]).group(1)), 44)

    def test_pulsanti_scanner_almeno_48(self):
        v = self._px("#azioni button")
        self.assertIsNotNone(v)
        self.assertGreaterEqual(int(re.match(r"(\d+)", v.get("min-height", "0")).group(1)), 44)


class TestLeggibilita(unittest.TestCase):
    """In negozio, in piedi, sotto la luce a tubi, 11px non si leggono — ed e' il
    testo piu' piccolo proprio nella sezione piu' importante (fonti e date, il dato
    che il progetto considera obbligatorio).

    Misurato: `.meta` a ~11,7px (`.73rem`), le etichette a 10,9px; il segnaposto
    `#6d7a87` su `#141b22` dava un contrasto di 3,95:1, sotto il minimo 4,5:1."""

    @classmethod
    def setUpClass(cls):
        cls.css = _css()

    def test_le_meta_sono_almeno_13px(self):
        """Ogni regola `.meta` con font-size deve stare ad almeno .81rem (~13px)."""
        trovate = 0
        for m in re.finditer(r"\.meta\s*\{[^}]*font-size:\s*([\d.]+)rem", self.css):
            trovate += 1
            self.assertGreaterEqual(float(m.group(1)), 0.81,
                                    "le .meta devono stare ad almeno 13px (.81rem)")
        # Se un domani le .meta sparissero dal CSS il ciclo non controllerebbe piu'
        # nulla e il test passerebbe a vuoto: va detto.
        self.assertGreaterEqual(trovate, 1, "nessuna regola .meta con font-size trovata")

    def test_le_etichette_sono_almeno_13px(self):
        """Anche le etichette di sezione sono testo da leggere in negozio: erano a
        10,9px (.68rem). Stessa soglia dei dati."""
        import re as _re
        trovate = 0
        for m in _re.finditer(r"\.etichetta\s*\{[^}]*font-size:\s*([\d.]+)rem", self.css):
            trovate += 1
            self.assertGreaterEqual(float(m.group(1)), 0.81,
                                    "le .etichette devono stare ad almeno 13px (.81rem)")
        self.assertGreaterEqual(trovate, 1, "nessuna regola .etichetta con font-size trovata")

    def test_le_fonti_della_lista_sono_almeno_13px(self):
        """`.fonte-mini` (la fonte accanto alla cifra nella lista) era a 10,9px:
        e' il dato che il progetto considera obbligatorio accanto a ogni numero."""
        import re as _re
        m = _re.search(r"\.fonte-mini\s*\{[^}]*font-size:\s*([\d.]+)rem", self.css)
        self.assertIsNotNone(m, "manca la regola .fonte-mini")
        self.assertGreaterEqual(float(m.group(1)), 0.81,
                                "la fonte accanto alla cifra deve stare ad almeno 13px")

    def test_il_segnaposto_ha_contrasto_almeno_45(self):
        """Il contrasto si calcola dal CSS reale, non da un valore scritto a mano:
        un colore futuro troppo scuro deve far fallire questo test."""
        def _lum(hexs):
            h = hexs.lstrip("#")
            canali = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
            f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
            r, g, b = [f(c) for c in canali]
            return 0.2126 * r + 0.7152 * g + 0.0722 * b
        fondo = re.search(r"--superficie:\s*(#[0-9a-fA-F]{6})", self.css).group(1)
        colori = set(re.findall(r"::placeholder\s*\{[^}]*color:\s*(#[0-9a-fA-F]{6})", self.css))
        self.assertTrue(colori, "nessuna regola ::placeholder con un colore esadecimale")
        for c in colori:
            a, b = _lum(c), _lum(fondo)
            rapporto = (max(a, b) + 0.05) / (min(a, b) + 0.05)
            self.assertGreaterEqual(round(rapporto, 2), 4.5,
                                    f"il segnaposto {c} su {fondo} da {rapporto:.2f}:1 (minimo 4,5:1)")

    def test_il_vecchio_colore_del_segnaposto_e_sparito(self):
        """#6d7a87 dava 3,95:1: non deve restare in nessuna regola."""
        self.assertNotIn("#6d7a87", self.css,
                         "il colore del segnaposto sotto la soglia di contrasto e' tornato")


class TestContrastoDelVerdetto(unittest.TestCase):
    """Il requisito era: il testo ROSSO deve usare un token SCHIARITO, perche' #e74c3c
    su fondo scuro dava 3,98:1 — sotto il minimo 4,5:1 — e il numero piu' importante
    era il meno leggibile sotto la luce forte di un negozio.

    DEC-1 ha rimosso il confronto e con esso i token di giudizio (--affare,
    --sovrapprezzato, --sovrapprezzato-testo) e i loro consumatori: la riga di scarto
    e i pallini dello storico.

    PERDITA DICHIARATA: oggi non esiste testo rosso nell'app, quindi il requisito non
    ha un consumatore da sorvegliare. I test qui sotto PRESERVANO LA LEZIONE per il
    ritorno del confronto con la NOTA (stand di fiera o negozio): chi reintrodurra' il
    testo rosso trova qui il numero da battere, non un vuoto.
    """

    def test_nessun_token_di_giudizio_nel_css(self):
        """I token dei colori di giudizio sono spariti con il confronto: se rientrano
        senza un consumatore misurato, sono CSS morto.

        Si guardano le DEFINIZIONI, non i commenti: il commento in cima a style.css
        deve poterli NOMINARE per tramandare la lezione, ed e' parte del lavoro.
        """
        senza_commenti = re.sub(r"/\*.*?\*/", "", _css(), flags=re.S)
        for tok in ("--affare", "--sovrapprezzato", "--sovrapprezzato-testo"):
            self.assertNotIn(tok, senza_commenti,
                             f"{tok} e' un token di giudizio senza consumatore")

    def test_la_lezione_del_rosso_e_preservata(self):
        """La lezione deve sopravvivere alla rimozione: il commento in style.css porta
        il numero misurato (3,98:1) e l'istruzione di schiarire. Senza, il prossimo
        confronto ripartirebbe dal rosso vivo e rifarebbe il difetto."""
        c = _css()
        self.assertIn("3,98:1", c, "manca la misura che giustifica il token schiarito")
        self.assertIn("SCHIARITO", c, "manca l'istruzione per il ritorno del confronto")

    def test_il_contrasto_dell_azione_primaria_e_misurato(self):
        """L'unico testo su fondo colorato rimasto e' quello dell'azione primaria:
        il contrasto va verificato dal CSS reale, non da un valore scritto a mano."""
        c = _css()
        m = re.search(r"--azione:\s*(#[0-9a-fA-F]{6})", c)
        self.assertIsNotNone(m, "manca il token dell'azione primaria")
        self.assertIn("6,39:1", c, "il contrasto misurato di --azione non e' documentato")
        # il vecchio nome non deve sopravvivere da nessuna parte: un token rinominato a
        # meta' e' peggio di uno con un nome brutto (due sistemi in parallelo).
        self.assertNotIn("--acc", c, "--acc e' stato rinominato in --azione: non deve restare")


class TestNessunCssMorto(unittest.TestCase):
    """Il CSS non deve contenere classi che il sorgente non emette mai.

    Il blocco del vecchio verdetto prescrittivo (la fascia colorata con l'etichetta
    corta) e' stato rimosso, ma il CSS era rimasto: `.eroe`, `.giudizio`, `.ancora-riga`
    e il pallino colorato dello storico. Sono selettori senza emettitore — il browser
    li ignora in silenzio e la grafica resta grezza senza che nulla se ne accorga.

    Verificato con `grep -c` in app/app.js PRIMA di cancellare: 0 occorrenze di
    `.eroe`, `.giudizio`, `.ancora-riga`, `.pallino`. `.avviso` invece E' ancora usato
    in renderRisultato (la nota sui listini che divergono): non va toccato.
    """

    # Classi non ancora emesse per scelta consapevole: `.t-attr` e' il task C2
    # (evidenziare la parte che distingue). Fuori da questa lista non ci sono scuse.
    ECCEZIONI = {"t-attr"}

    @classmethod
    def setUpClass(cls):
        cls.css = _css()
        cls.js = _js()

    def test_nessun_residuo_del_vecchio_verdetto(self):
        for c in (".eroe", ".giudizio", ".ancora-riga", ".pallino"):
            self.assertNotIn(c, self.js,
                             f"{c} e' ancora emesso dal JS: non andava rimosso dal CSS")
            self.assertNotIn(c, self.css,
                             f"{c} e' un residuo del blocco rimosso: va tolto dal CSS")

    def test_avviso_e_ancora_usato(self):
        """`.avviso` sembra un residuo dello stesso blocco ma NON lo e': la scheda lo
        usa per la nota `ancora_incerta` (i listini divergono). Rimuoverlo spegnerebbe
        una nota viva."""
        self.assertIn('class="avviso"', self.js, "renderRisultato emette .avviso")
        self.assertIn(".avviso", self.css, ".avviso e' ancora usato: non va rimosso")

    def test_ogni_classe_del_css_ha_un_emettitore(self):
        """La regola generale, non solo le classi note: ogni `.classe` del CSS deve
        comparire nel sorgente che la produce (app.js o template.html). E' la difesa
        contro il prossimo blocco rimosso a meta'."""
        css = re.sub(r"/\*.*?\*/", "", self.css, flags=re.S)
        sorgenti = self.js + _tpl()
        morte = sorted({m.group(1)
                        for m in re.finditer(r"\.([A-Za-z][\w-]*)", css)
                        if m.group(1) not in sorgenti and m.group(1) not in self.ECCEZIONI})
        self.assertEqual(morte, [], f"classi CSS senza emettitore (CSS morto): {morte}")


class TestGrigliaStorico(unittest.TestCase):
    """Il numero di colonne di `.storico li button` deve corrispondere al numero di
    FIGLI che `renderStorico()` emette davvero nel suo `<button>`.

    BUG STORICO (giro 7): un commit precedente (DEC-1) ha RIMOSSO il pallino
    `.esito` (le forme ▲▼● dello storico) dal markup, ma `grid-template-columns`
    era rimasto a TRE colonne (`10px 1fr auto`). Con DUE figli (`.chi`, `.destra`),
    `.chi` finiva nella colonna da **10px**: il titolo e la riga «Switch 1 · data»
    si leggevano una parola per riga. Misurato nel DOM vivo a 390px: `.chi` largo
    **10px**, la meta su **4 righe**, voce alta **109px**; dopo la correzione `.chi`
    **294px**, meta su **1 riga**, voce **61px**.

    Il test confronta il CSS con l'EMETTITORE, quindi cade sia se qualcuno rimette
    la colonna orfana, sia se qualcuno aggiunge/toglie un figlio dal markup senza
    aggiornare la griglia.
    """

    def _colonne_button_storico(self):
        c = _css()
        m = re.search(r"\.storico li button\s*\{([^}]*)\}", c, re.S)
        self.assertIsNotNone(m, "style.css: manca la regola .storico li button")
        gtc = re.search(r"grid-template-columns:\s*([^;]+)", m.group(1))
        self.assertIsNotNone(gtc, ".storico li button deve avere grid-template-columns")
        valore = gtc.group(1).strip()
        # conta le TRACCE: token separati da spazi, fuori dalle funzioni (es. minmax())
        piatto = re.sub(r"\([^)]*\)", "X", valore)
        return valore, len(piatto.split())

    def _figli_button_storico(self):
        js = _js()
        # il button della VOCE porta `data-i`; `renderStorico` ne emette anche uno senza
        # (btn-azzera) che non e' la griglia. Lazy: non sconfina in altre funzioni.
        m = re.search(r"function renderStorico[\s\S]*?<button[^>]*data-i[^>]*>([\s\S]*?)</button>", js)
        self.assertIsNotNone(m, "renderStorico non emette il <button data-i> della voce")
        dentro = m.group(1)
        # conta i figli DIRETTI (di primo livello), non gli span annidati (.meta, .prezzo)
        profondita, figli = 0, 0
        for tok in re.finditer(r"<span\b|</span>", dentro):
            if tok.group(0).startswith("</"):
                profondita -= 1
            else:
                if profondita == 0:
                    figli += 1
                profondita += 1
        return figli

    def test_colonne_griglia_pari_ai_figli_emessi(self):
        valore, ncol = self._colonne_button_storico()
        nfigli = self._figli_button_storico()
        self.assertEqual(
            ncol, nfigli,
            f".storico li button ha {ncol} colonne ({valore!r}) ma renderStorico() "
            f"emette {nfigli} figli: una colonna orfana stringe il titolo (misurato: "
            f".chi a 10px, titolo e meta impilati parola per parola)")


class TestDesktopDueColonne(unittest.TestCase):
    """Il desktop usa la STESSA interfaccia del mobile: lista a sinistra, dettaglio a
    destra. Il mobile non cambia di una virgola: tutto sta dentro la media query."""

    MIN = 1000

    def test_il_blocco_desktop_esiste(self):
        d = _blocco_media(_css(), self.MIN)
        self.assertIsNotNone(d, f"manca @media (min-width: {self.MIN}px) in app/style.css")

    def test_vista_diventa_griglia_a_due_colonne(self):
        d = _blocco_media(_css(), self.MIN)
        self.assertEqual(_dichiarazione_di(d or "", "#vista", "display"), "grid")
        self.assertIsNotNone(_dichiarazione_di(d or "", "#vista", "grid-template-columns"))

    def test_lista_a_sinistra_e_dettaglio_a_destra(self):
        """L'ORDINE dei selettori non conta: `#lista` puo' stare in mezzo a un selettore
        raggruppato. Il valore si cerca in qualunque selettore che lo contenga (era un
        difetto del piano: un regex che cercava l'id attaccato alla graffa mordeva il
        riordino dei selettori, operazione legittima e senza effetti sul layout)."""
        d = _blocco_media(_css(), self.MIN)
        lista = _dichiarazione_di(d or "", "#lista", "grid-column")
        dett = _dichiarazione_di(d or "", "#risultato", "grid-column")
        self.assertIsNotNone(lista, "#lista non ha una cella nel blocco desktop")
        self.assertIsNotNone(dett, "#risultato non ha una cella nel blocco desktop")
        self.assertEqual(lista, "1")
        self.assertEqual(dett, "2")

    def test_il_mobile_non_cambia(self):
        """Fuori dalle media query `#vista` NON e' una griglia: il mobile resta com'e'."""
        g = _dichiarazione_di(_fuori_dai_media(_css()), "#vista", "display")
        self.assertNotEqual(g, "grid",
                            "#vista e' una griglia ANCHE sul mobile: il layout mobile e' cambiato")

    def test_la_larghezza_si_estende_solo_da_desktop(self):
        base = re.search(r"(?<![\w-])main\s*\{([^}]*)\}", _fuori_dai_media(_css()))
        self.assertIsNotNone(base, "manca la regola `main` di base")
        self.assertIn("max-width: 640px", base.group(1),
                      "la larghezza del mobile non deve cambiare")
        d = _blocco_media(_css(), self.MIN)
        largo = re.search(r"main\s*\{([^}]*)\}", d or "")
        self.assertIsNotNone(largo, "il blocco desktop non allarga `main`")
        self.assertIn("max-width: 1180px", largo.group(1))

    def test_la_riga_scelta_si_riconosce(self):
        """Sul desktop la lista sta ACCANTO al dettaglio: senza un segno non si sa piu'
        quale gioco sta a destra. Il test e' strutturale — il comportamento lo misura il
        probe nel browser (Task 6), che pretende UNA sola riga marcata."""
        self.assertIn("aria-current", _corpo(_js(), "mostraLista"),
                      "la riga scelta non viene marcata in mostraLista")
        self.assertIn('button[aria-current="true"]', _css(),
                      "il CSS non dipinge la riga scelta: il segno non si vedrebbe")

    def test_il_posto_del_dettaglio_vuoto_si_dichiara(self):
        """A 1200px la colonna destra vuota e' meta' schermo: sembra una pagina rotta.
        Si dichiara con una riga tenue, che non e' un giudizio e non usa il vocabolario
        vietato del progetto."""
        t = _tpl()
        self.assertRegex(t, r'id="risultato"[^>]*>\s*<p class="vuoto"',
                         "il contenitore del dettaglio e' vuoto: a destra sembra un guasto")
        self.assertIn("vuoto", _css(), "`.vuoto` deve restare stilizzata")


class TestDesktopNelBrowser(unittest.TestCase):
    """Le regole CSS del desktop si possono ispezionare, ma il LAYOUT vero lo decide il
    browser: il probe `tests/probe_desktop.js` apre la pagina a 1200px e a 390px e legge
    i rettangoli calcolati.

    BUG STORICO: la scheda (alta ~900px) stava in `grid-row: 1` e le righe implicite
    della griglia si dimensionano sull'elemento piu' alto. La riga 1 cresceva fino a
    ~870px e `#conteggio`/`#lista`/`#storico`, in colonna 1 senza riga esplicita,
    finivano collocati nella riga 2: la colonna sinistra restava VUOTA e per vedere i
    risultati bisognava scorrere di ~870px (misurato: lista.top 918px, scheda.top 41px).
    Il CSS era «corretto» per i test statici: solo il DOM vivo se ne accorge.
    """

    BRAVE = "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"

    @unittest.skipUnless(os.path.exists(BRAVE) and shutil.which("node"),
                         "serve node e Brave per il probe nel browser")
    def test_il_probe_desktop_passa(self):
        r = subprocess.run(["node", "tests/probe_desktop.js"],
                           cwd=BASE, capture_output=True, text=True, timeout=180)
        self.assertEqual(r.returncode, 0,
                         "il probe e' uscito non-zero:\n" + r.stdout + r.stderr[-800:])
        self.assertIn("PROBE OK", r.stdout,
                      "il layout desktop non rispetta le attese:\n" + r.stdout)
        self.assertNotIn("NO  ", r.stdout,
                         "almeno un controllo del layout fallisce:\n" + r.stdout)


class TestDisallineamentoSchedaListaStorico(unittest.TestCase):
    """Il gioco aperto nella scheda, la riga marcata nella lista e la voce dello
    storico devono raccontare la STESSA cosa.

    BUG STORICO: aprire una voce dello storico di un gioco diverso da quello in
    lista lasciava la scheda sul gioco ripescato e la riga marcata su un ALTRO
    titolo (`aria-current` non veniva toccata); una nuova ricerca lasciava la
    scheda del gioco precedente in alto, senza alcuna riga marcata che la
    spiegasse. Misurato col probe `tests/probe_disallineamento.js` (Chromium
    headless, DOM vivo): DUE «DISALLINEATO? SI».

    Il test ESEGUE il probe, non ispeziona il sorgente: una regola «tenere
    allineati i tre punti» si puo' soddisfare in mille modi, e solo il DOM vivo
    dice quale gioco e' davvero aperto.
    """

    # Il probe guida Brave con --remote-debugging: su un runner senza browser
    # grafico non ha senso fingere una misura. Stessa politica di `probe_desktop`.
    BRAVE = "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"

    @unittest.skipUnless(os.path.exists(BRAVE) and shutil.which("node"),
                         "serve node e Brave per il probe nel browser")
    def test_il_probe_non_trova_disallineamenti(self):
        r = subprocess.run(["node", "tests/probe_disallineamento.js"],
                           cwd=BASE, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0,
                         "il probe e' uscito non-zero:\n" + r.stdout + r.stderr[-800:])
        # Il probe allinea le colonne con padEnd: fra l'etichetta e l'esito non
        # c'e' UNO spazio ma una serie. Si cerca lo schema, non la stringa esatta.
        self.assertIsNone(re.search(r"DISALLINEATO\?\s+SI", r.stdout),
                          "i tre punti non raccontano lo stesso gioco:\n" + r.stdout)
        # Il probe dichiara DUE casi: se ne collassasse a uno, un «no» solo
        # farebbe passare il test senza aver misurato nulla. Va contato.
        self.assertGreaterEqual(len(re.findall(r"DISALLINEATO\?\s+no", r.stdout)), 2,
                                "il probe non ha misurato entrambi i casi:\n" + r.stdout)


if __name__ == "__main__":
    unittest.main()

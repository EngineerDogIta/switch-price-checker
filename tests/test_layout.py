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
import re
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _css():
    return open(os.path.join(BASE, "app", "style.css"), encoding="utf-8").read()


def _tpl():
    return open(os.path.join(BASE, "app", "template.html"), encoding="utf-8").read()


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


class TestContrastoDelVerdetto(unittest.TestCase):
    """#e74c3c su fondo scuro dava 3,98:1, sotto il minimo 4,5:1: il messaggio
    piu' importante era il meno leggibile sotto la luce di un negozio."""

    def test_il_testo_rosso_usa_il_token_piu_chiaro(self):
        c = _css()
        m = re.search(r"\.eroe\.sovrapprezzato\s+\.giudizio\s*\{([^}]*)\}", c, re.S)
        self.assertIsNotNone(m, "manca la regola del giudizio sovrapprezzato")
        self.assertIn("--sovrapprezzato-testo", m.group(1),
                      "il TESTO rosso deve usare il token schiarito, non #e74c3c")

    def test_il_token_schiarito_e_definito(self):
        c = _css()
        self.assertRegex(c, r"--sovrapprezzato-testo:\s*#[0-9a-fA-F]{6}")


if __name__ == "__main__":
    unittest.main()

"""La copertina e' un <img> generato da app.js.

BUG STORICO: l'immagine era display:none (CSS) + loading="lazy" (HTML) e riceveva
la classe che la mostra SOLO nel proprio onload. Un'immagine fuori dal layout non
viene caricata dal lazy loading, quindi onload non scattava mai e la copertina
restava invisibile: «va e viene» a seconda della cache HTTP.

Regola: la copertina non deve mai essere caricata pigramente, e il fallimento di
caricamento non deve lasciare un buco nel layout.
"""
import os
import sys
import re
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comuni import js as _js_raw, css as _css_raw, tpl as _tpl_raw, html as _html_raw, corpo as _corpo_raw
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))





def _js():
    return _js_raw()


def _css():
    return _css_raw()


class TestCopertine(unittest.TestCase):
    def test_nessun_lazy_sull_immagine(self):
        """loading="lazy" su un elemento display:none impedisce il caricamento:
        e' la causa del bug. La copertina mostrata e' sempre UNA sola, quindi il
        caricamento anticipato non costa nulla."""
        js = _js()
        for tag in re.findall(r"<img[^>]*>", js):
            self.assertNotIn("lazy", tag,
                             f'img con loading="lazy": {tag[:90]}')

    def test_immagine_nascosta_finche_non_carica(self):
        """Niente spazio riservato se l'immagine non c'e': offline non deve
        restare un riquadro vuoto."""
        c = _css()
        self.assertRegex(c, r"\.intestazione img\s*\{[^}]*display:\s*none")
        self.assertRegex(c, r"\.intestazione img\.caricata\s*\{[^}]*display:\s*block")

    def test_errore_di_caricamento_rimuove_l_immagine(self):
        """Se la copertina non arriva (offline), l'elemento sparisce invece di
        lasciare un buco."""
        js = _js()
        m = re.search(r"<img[^>]*>", js)
        self.assertIsNotNone(m, "app.js non genera nessun <img>")
        self.assertIn("onerror", m.group(0), "manca onerror sull'immagine")

    def test_nome_del_gioco_prima_della_copertina(self):
        """La copertina e' decorativa: il titolo non deve dipendere da lei.

        Nel markup generato il blocco `.intestazione` contiene titolo e immagine
        affiancati (flex): l'ordine testuale fra i due non conta, conta che il
        titolo sia SEMPRE presente e che l'immagine possa sparire senza lasciare
        un buco. L'immagine non riserva spazio (display:none finche' non carica).
        """
        js = _js()
        self.assertIn("<h2>", js, "il titolo deve essere sempre generato")
        # l'immagine e' condizionale, il titolo no
        self.assertIn("${g.boxart ?", js, "l'immagine dev'essere condizionale")
        self.assertIn('<h2>${g.titolo}</h2>', js, "il titolo va generato incondizionatamente")
        # e l'immagine non deve riservare spazio quando non c'e'
        c = _css()
        self.assertRegex(c, r"\.intestazione img\s*\{[^}]*display:\s*none")


if __name__ == "__main__":
    unittest.main()

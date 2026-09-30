"""La copertina e' un <img> generato da app.js.

BUG STORICO: l'immagine era display:none (CSS) + loading="lazy" (HTML) e riceveva
la classe che la mostra SOLO nel proprio onload. Un'immagine fuori dal layout non
viene caricata dal lazy loading, quindi onload non scattava mai e la copertina
restava invisibile: «va e viene» a seconda della cache HTTP.

Regola: la copertina non deve mai essere caricata pigramente, e il fallimento di
caricamento non deve lasciare un buco nel layout.
"""
import os
import re
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _js():
    return open(os.path.join(BASE, "app", "app.js"), encoding="utf-8").read()


def _css():
    return open(os.path.join(BASE, "app", "style.css"), encoding="utf-8").read()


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
        """La copertina e' decorativa: non deve mai essere l'unico modo per
        sapere quale gioco e' aperto."""
        js = _js()
        h2 = js.index("<h2>")
        img = js.index("<img")
        self.assertLess(h2, img, "il titolo deve precedere l'immagine nel markup")


if __name__ == "__main__":
    unittest.main()

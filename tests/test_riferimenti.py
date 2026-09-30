# tests/test_riferimenti.py
"""Riferimenti di prezzo: una tabella di numeri con fonte e data, e NIENTE ALTRO.

Perche' questa funzione sostituisce prezzoOnesto(): quella produceva frasi come
«Non pagare piu' di» e «a questo prezzo sei in linea, non e' un affare». Sono
prescrizioni e commenti, non dati, e l'utente li ha rifiutati esplicitamente.

La funzione e' PURA: si estrae da app/app.js fra due marcatori e si esegue con Node.
"""
import json
import os
import re
import subprocess
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INIZIO = "=== riferimentiPrezzo: inizio"
FINE = "=== riferimentiPrezzo: fine ==="

# Parole che rivelano un tono prescrittivo o un giudizio. Nessuna deve comparire
# in alcun testo prodotto dalla funzione.
VIETATE = ("non pagare", "non spendere", "conviene", "affare", "attenzione", "meglio",
           "evita", "sovrapprezzato", "fino a", "non sappiamo",
           "sei in linea", "buon prezzo", "ottimo", "consiglio")


def _funzione():
    """Estrae il corpo fra i due marcatori.

    ATTENZIONE al formato: in app/app.js il marcatori sono dentro un commento CSS,
    quindi sono `/* === riferimentiPrezzo: inizio (testato da ...) === */`.
    Qui si cerca la SOTTOSTRINGA senza `/*` ne' `*/`, cosi' il confronto non
    dipende da come e' scritto il commento. Un test che cerca il marcatore intero
    con la punteggiatura sbagliata fallisce con un errore fuorviante.
    """
    js = open(os.path.join(BASE, "app", "app.js"), encoding="utf-8").read()
    if INIZIO not in js or FINE not in js:
        raise AssertionError("app/app.js: mancano i marcatori di riferimentiPrezzo")
    corpo = js.split(INIZIO, 1)[1]
    corpo = corpo.split("*/", 1)[1] if "*/" in corpo else corpo   # togli la coda del commento
    return corpo.split(FINE, 1)[0].rsplit("/*", 1)[0]


def _node(codice):
    r = subprocess.run(["node", "-e", codice], capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        raise AssertionError("node ha fallito:\n" + r.stderr)
    return r.stdout.strip()


def _righe(g):
    """Esegue riferimentiPrezzo su un gioco finto e restituisce le righe."""
    fn = _funzione()
    script = fn + """
const g = %s;
console.log(JSON.stringify(riferimentiPrezzo(g)));
""" % json.dumps(g)
    return json.loads(_node(script))


GIOCO = {
    "ancora": 59.99, "ancora_n_listini": 2, "ancora_incerta": False,
    "listini": [{"tipo": "listino_fisico", "valore": 59.99, "fonte": "deku_deals",
                 "data_lettura": "2026-09-22", "etichetta": "listino cartuccia"}],
    "statistiche": [
        {"tipo": "minimo_negozio_oggi", "valore": 19.86, "n": 2, "fonte": "deku_deals",
         "data_lettura": "2026-09-22", "etichetta": "minimo in negozio oggi (2 offerte)"},
        {"tipo": "usato_negozio", "valore": 30.0, "n": 6, "fonte": "cex_it",
         "data_lettura": "2026-09-30", "etichetta": "Vendita usato"},
        {"tipo": "acquisto_contanti", "valore": 15.0, "n": 6, "fonte": "cex_it",
         "data_lettura": "2026-09-30", "etichetta": "Acquisto contanti"},
        {"tipo": "permuta", "valore": 20.0, "n": 6, "fonte": "cex_it",
         "data_lettura": "2026-09-30", "etichetta": "Permuta"},
    ],
}


class TestRiferimentiBase(unittest.TestCase):
    def test_restituisce_una_riga_per_riferimento(self):
        righe = _righe(GIOCO)
        etichette = [r["etichetta"] for r in righe]
        self.assertIn("Listino", etichette)
        self.assertIn("Minimo in offerta", etichette)
        self.assertIn("Vendita usato", etichette)
        self.assertIn("Acquisto contanti", etichette)
        self.assertIn("Permuta", etichette)

    def test_ordine_stabile_e_prevedibile(self):
        """Dal prezzo piu' alto al piu' basso, cosi' la lettura e' sempre la stessa
        e il confronto fra due giochi e' immediato."""
        righe = _righe(GIOCO)
        valori = [r["valore"] for r in righe]
        self.assertEqual(valori, sorted(valori, reverse=True))

    def test_ogni_riga_ha_valore_fonte_data(self):
        """Regola P5: mai un numero senza provenienza."""
        for r in _righe(GIOCO):
            self.assertIn("valore", r)
            self.assertIsNotNone(r["valore"])
            self.assertTrue(r["fonte"], f"riga senza fonte: {r}")
            self.assertTrue(r["data"], f"riga senza data: {r}")

    def test_salta_i_riferimenti_assenti(self):
        g = dict(GIOCO)
        g["statistiche"] = [s for s in GIOCO["statistiche"] if s["tipo"] != "permuta"]
        g["ancora"] = None
        g["listini"] = []
        etichette = [r["etichetta"] for r in _righe(g)]
        self.assertNotIn("Permuta", etichette)
        self.assertNotIn("Listino", etichette)
        self.assertIn("Minimo in offerta", etichette)


class TestControlloDelTono(unittest.TestCase):
    """Il requisito esplicito: nessun messaggio superfluo, nessuna frase che
    distragga. Questo test e' la difesa contro una regressione di tono."""

    def test_nessuna_frase_prescrittiva(self):
        testi = []
        for r in _righe(GIOCO):
            testi.append(r["etichetta"])
            for k in ("frase", "nota", "consiglio"):
                if r.get(k):
                    testi.append(r[k])
        for t in testi:
            bassa = t.lower()
            for v in VIETATE:
                self.assertNotIn(v, bassa, f"testo con tono inappropriato: {t!r}")

    def test_le_etichette_sono_sostantivi(self):
        """Un'etichetta senza tono e' un soggetto: non inizia con un verbo
        all'imperativo e non finisce con '!'."""
        for r in _righe(GIOCO):
            e = r["etichetta"]
            self.assertFalse(e.endswith("!"), f"etichetta esclamativa: {e!r}")
            self.assertTrue(e[0].isupper(), f"etichetta non capitalizzata: {e!r}")


class TestVerdettoNeutro(unittest.TestCase):
    """Il verdetto sul prezzo digitato resta, perche' e' il confronto che l'utente
    chiede, ma diventa un NUMERO con il suo riferimento, non un giudizio."""

    def setUp(self):
        js = open(os.path.join(BASE, "app", "app.js"), encoding="utf-8").read()
        self.js = js

    def test_confronto_restituisce_solo_numeri(self):
        fn = re.search(r"/\* === confrontoPrezzo: inizio ===.*?/\* === confrontoPrezzo: fine === \*/",
                       self.js, re.S)
        self.assertIsNotNone(fn, "manca confrontoPrezzo fra i marcatori")
        script = fn.group(0) + """
console.log(JSON.stringify([
  confrontoPrezzo(40, 59.99), confrontoPrezzo(75, 59.99), confrontoPrezzo(60, 59.99)
]));
"""
        dati = json.loads(_node(script))
        for d in dati:
            self.assertIn("scarto_percento", d)
            self.assertIn("scarto_euro", d)
            # nessuna parola di giudizio
            testo = json.dumps(d).lower()
            for v in ("affare", "sovrapprezzato", "in linea", "ottimo", "evita"):
                self.assertNotIn(v, testo)


if __name__ == "__main__":
    unittest.main()

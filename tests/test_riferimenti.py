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


def _riga(js, marker):
    """Da `marker` fino alla virgola che chiude la voce (una riga di un oggetto).

    Sostituisce `js[i:i + 60]`: una distanza fissa dalla chiave si rompe quando la voce
    si allunga o la mappa si riordina, e il test cade per il formato invece che per il
    contenuto.
    """
    i = js.index(marker)
    j = js.find(",", i)
    return js[i:j + 1] if j > 0 else js[i:]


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


def _js():
    return open(os.path.join(BASE, "app", "app.js"), encoding="utf-8").read()


def _corpo(js, nome):
    """Il corpo di una funzione, dalla sua riga fino alla funzione successiva.
    Una finestra a lunghezza fissa si rompe appena il codice cresce: il test
    fallirebbe perche' non trova piu' la stringa, non perche' il codice e' sbagliato.
    (Stesso helper di tests/test_ui.py, dove e' nato per questo motivo.)"""
    i = js.index("function " + nome)
    m = re.search(r"\nfunction ", js[i + 1:])
    return js[i:i + 1 + m.start()] if m else js[i:]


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
        # Etichette aggiornate al vocabolario neutro (task B3): con un listino fisico
        # la riga e' «Listino cartuccia», e i due prezzi di ritiro dicono «Ritiro».
        # «Vendita usato» -> «Usato in negozio»: «acquisito/venduto» dal punto di
        # vista del negozio si leggeva come il prezzo che PAGA l'utente.
        self.assertIn("Listino cartuccia", etichette)
        self.assertIn("Minimo in offerta", etichette)
        self.assertIn("Usato in negozio", etichette)
        self.assertIn("Ritiro in contanti", etichette)
        self.assertIn("Ritiro in permuta", etichette)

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
        self.assertNotIn("Ritiro in permuta", etichette)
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


class TestConfrontoRimosso(unittest.TestCase):
    """Il confronto col prezzo che si ha in mano e' stato RIMOSSO per decisione
    dell'utente (DEC-1 della revisione manuale). Questi test DICHIARANO LA PERDITA
    invece di mascherarla: se qualcuno reintroducesse il campo senza la nota, il test
    lo intercetta.

    La perdita, misurata prima della rimozione: senza il campo, su 12 voci di storico
    simulate il prezzo digitato passava da 12 a 0, lo scarto da 10 a 0, la forma ▲▼●
    era persa su 12/12 e `bloccoConfronto` restituiva 0 caratteri invece di 297.

    Tornera' in una forma DIVERSA: un prezzo associato a una NOTA (lo stand di una
    fiera, il nome di un negozio), perche' l'app deve valere per i NEGOZI FISICI come
    per le fiere — non solo per le fiere.

    Cio' che questi test PROTEGGONO ora: il campo non torna per sbaglio, e il
    vocabolario neutro resta tale anche in sua assenza."""

    @classmethod
    def setUpClass(cls):
        cls.js = _js()

    def test_il_campo_del_confronto_non_esiste(self):
        for frammento in ('id="prezzo"', "Hai un prezzo in mano", "esito-prezzo"):
            self.assertNotIn(frammento, self.js,
                             f"il campo del confronto e' stato rimosso: {frammento!r} e' ricomparso")

    def test_le_funzioni_del_confronto_non_esistono(self):
        for fn in ("function bloccoConfronto", "function confrontoPrezzo",
                   "function esitoStorico", "function prezzoCorrente",
                   "const ESITO_FORMA", "let prezzoDigitato", "let prezzoDi",
                   "let giocoCorrente"):
            self.assertNotIn(fn, self.js, f"{fn!r} doveva sparire con il confronto")

    def test_il_css_del_confronto_non_esiste(self):
        css = open(os.path.join(BASE, "app", "style.css"), encoding="utf-8").read()
        for sel in ("#prezzo", ".confronta", ".confronto-riga", ".legenda-esito"):
            self.assertNotIn(sel, css, f"il CSS del confronto rimosso: {sel!r} e' ricomparso")

    def test_nessun_giudizio_nel_sorgente(self):
        """Il vocabolario di giudizio non deve entrare dalla porta che si e' aperta."""
        basso = self.js.lower()
        for v in ("affare", "sovrapprezzato", "ottimo", "evita", "consiglio"):
            self.assertNotIn(v, basso, f"vocabolario di giudizio in app.js: {v!r}")

    def test_lo_storico_dichiara_la_perdita_nel_sorgente(self):
        """Il commento che spiega la rimozione e' parte del lavoro: senza, fra sei mesi
        il campo sembra perso per errore e qualcuno lo reintroduce come era."""
        self.assertIn("RIMOSSO", self.js, "manca la dichiarazione della rimozione")
        self.assertIn("NOTA", self.js, "manca la nota sul ritorno del confronto")


class TestDirezioneDelPrezzo(unittest.TestCase):
    """Chi chiede il prezzo e chi lo paga devono distinguersi senza spiegazioni.
    «Acquisto contanti 11,00 €» nella stessa colonna di «Listino 29,90 €» si legge
    come il prezzo che PAGHI: e' il contrario, sono 11 € che il negozio da' a te."""

    @classmethod
    def setUpClass(cls):
        cls.js = _js()

    def test_il_ritiro_e_nominato_come_tale(self):
        for k in ("acquisto_contanti", "permuta"):
            riga = _riga(self.js, k + ":")
            self.assertIn("Ritiro", riga,
                          f"'{k}' deve dire che e' un prezzo di RITIRO (il negozio paga)")

    def test_le_etichette_usano_il_vocabolario_neutro(self):
        attesi = {
            "usato_negozio": "Usato in negozio",
            "usato_mediano": "Usato fra privati",
        }
        for k, v in attesi.items():
            self.assertIn(v, _riga(self.js, k + ":"), f"'{k}' deve chiamarsi '{v}'")

    def test_ogni_riga_dichiara_la_direzione(self):
        """Il raggruppamento in due gruppi ha bisogno del campo, non di un elenco
        di tipi ripetuto nel rendering."""
        corpo = _corpo(self.js, "riferimentiPrezzo")
        self.assertIn("r.ritiro", corpo,
                      "ogni riga deve dire se e' un prezzo chiesto o di ritiro")

    def test_la_riga_del_listino_nomina_la_cartuccia(self):
        corpo = _corpo(self.js, "riferimentiPrezzo")
        self.assertIn("Listino cartuccia", corpo,
                      "con un listino fisico la riga e' quella della cartuccia")
        self.assertIn("tipo === \"listino_fisico\"", corpo,
                      "il campo si chiama 'tipo', non 'fisico'")

    def test_la_tabella_ha_i_due_gruppi(self):
        """Il gruppo e' la seconda meta' della correzione: la parola «Ritiro» da'
        la direzione dentro la riga, il titolo la da' all'insieme."""
        corpo = _corpo(self.js, "renderRisultato")
        for g in ("Chiesti in negozio", "Ritiro dal negozio"):
            self.assertIn(g, corpo, f"manca il gruppo {g!r}")


class TestAccorpaMinimo(unittest.TestCase):
    """Su 695 giochi su 1144 la statistica `minimo_negozio_oggi` e' IDENTICA al listino
    fisico: la stessa informazione detta due volte (Minecraft: «Listino cartuccia
    29,90 €» e «Minimo in offerta 29,90 €»). Sui 434 in cui differisce, la differenza
    e' il dato interessante (1-2-Switch 49,99 -> 37,90 = -24%).

    Regola dell'utente: accorpare il piu' possibile cio' che non serve, lasciando un
    modo per leggere i dettagli. Soglia: sotto il 2% di distanza si fonde in una riga
    sola (il minimo viaggia in coda alla riga del listino); sopra resta riga autonoma.
    """

    def _righe_g(self, listino, minimo, n=3):
        g = {
            "ancora": listino,
            "listini": [{"tipo": "listino_fisico", "valore": listino, "fonte": "deku_deals",
                         "data_lettura": "2026-09-22", "etichetta": "listino cartuccia"}],
            "statistiche": [{"tipo": "minimo_negozio_oggi", "valore": minimo, "n": n,
                             "fonte": "deku_deals", "data_lettura": "2026-09-22",
                             "etichetta": "minimo in negozio oggi"}],
        }
        return _righe(g)

    def test_esiste_la_soglia_di_accorpamento(self):
        js = _js()
        self.assertIn("SOGLIA_ACCORPAMENTO", js,
                      "serve la soglia del 2% sotto la quale minimo e listino si fondono")
        self.assertIn("0.02", _corpo(js, "riferimentiPrezzo"),
                      "la soglia deve vivere dentro riferimentiPrezzo")

    def test_minimo_uguale_al_listino_produce_una_riga_sola(self):
        righe = self._righe_g(29.90, 29.90)
        self.assertEqual(len(righe), 1, f"due righe per lo stesso numero: {righe}")
        self.assertEqual(righe[0]["etichetta"], "Listino cartuccia")
        # Il minimo non sparisce: viaggia in coda alla riga del listino, cosi' resta
        # leggibile senza occupare una riga uguale.
        self.assertEqual(righe[0]["minimo"], 29.90)
        self.assertEqual(righe[0]["n"], 3)

    def test_minimo_a_meno_24_percento_resta_riga_autonoma(self):
        # 1-2-Switch: listino 49,99 / minimo 37,90 = -24%
        righe = self._righe_g(49.99, 37.90)
        self.assertEqual(len(righe), 2,
                         "sopra il 2% la differenza e' il dato interessante: riga autonoma")
        self.assertIn("Minimo in offerta", [r["etichetta"] for r in righe])

    def test_la_soglia_e_stretta(self):
        """«Meno del 2%»: esattamente al 2% (50,00 / 49,00) le righe restano due;
        appena sotto (50,00 / 49,01) si accorpa."""
        self.assertEqual(len(self._righe_g(50.0, 49.0)), 2)
        self.assertEqual(len(self._righe_g(50.0, 49.01)), 1)


if __name__ == "__main__":
    unittest.main()

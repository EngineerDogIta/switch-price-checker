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


class TestConfrontoSempreVivo(unittest.TestCase):
    """Il confronto deve usare l'ancora o, se manca, il miglior riferimento
    disponibile; e non deve mai cancellare il segno dello scarto.

    Il difetto misurato: su 1771 giochi su 2911 (61%) il campo accetta il numero e
    non succede nulla — indistinguibile da un'app rotta. E con 20,00 € su listino
    29,90 € si legge «9,95 € sul listino» invece di «−9,95 €»."""

    @classmethod
    def setUpClass(cls):
        cls.js = _js()

    def test_non_usa_piu_math_abs_sullo_scarto(self):
        corpo = _corpo(self.js, "bloccoConfronto")
        self.assertNotIn("Math.abs(c.scarto_euro)", corpo,
                         "il segno meno dello scarto in euro viene cancellato")

    def test_ripiega_su_un_riferimento_quando_manca_il_listino(self):
        corpo = _corpo(self.js, "bloccoConfronto")
        self.assertIn("riferimentiPrezzo", corpo,
                      "senza listino il confronto deve usare un altro riferimento")

    def test_nomina_il_riferimento_usato(self):
        corpo = _corpo(self.js, "bloccoConfronto")
        self.assertIn("fonteLeggibile", corpo,
                      "il confronto deve dire CONTRO COSA sta confrontando")

    def test_lo_scarto_percento_ha_il_segno_meno_unicode(self):
        """Il meno tipografico e' U+2212: un trattino ASCII, in una riga di soli
        numeri, si legge come un separatore."""
        corpo = _corpo(self.js, "bloccoConfronto")
        self.assertIn('"\\u2212"', corpo,
                      "il segno negativo deve essere il meno tipografico, non assente")

    def test_lo_scarto_in_euro_ha_lo_stesso_segno_della_percentuale(self):
        """Due convenzioni opposte nella stessa riga farebbero leggere il numero
        al contrario: il segno si calcola UNA volta sola e la magnitudine in euro
        si ricava dallo stesso valore firmato.

        Nota: il piano indicava il frammento `${segno}${eur(Math.abs(c.scarto_euro))}`,
        che contraddice il test sopra (vieta proprio `Math.abs(c.scarto_euro)`).
        Il requisito vero e' che la magnitudine venga dal valore FIRMATO."""
        corpo = _corpo(self.js, "bloccoConfronto")
        self.assertIn("const scartoEuro = ", corpo,
                      "la magnitudine in euro deve derivare dallo scarto firmato")
        self.assertIn("c.scarto_euro < 0 ? -c.scarto_euro : c.scarto_euro", corpo,
                      "il segno in euro e quello in percentuale devono venire dallo stesso dato")
        self.assertIn("${segno}${eur(scartoEuro)}", corpo,
                      "il segno precede la cifra in euro, come per la percentuale")

    def test_un_riferimento_inutile_non_disegna_nulla(self):
        """Senza alcun riferimento il blocco e' vuoto: e' la decisione D3, e il
        campo non viene disegnato da renderRisultato. Mai un «N/D»."""
        corpo = _corpo(self.js, "bloccoConfronto")
        self.assertIn('return ""', corpo)


class TestConfrontoSenzaRipetizioni(unittest.TestCase):
    """Con Minecraft a 30,00 € su listino 29,90 € la scheda diceva «uguale al
    riferimento» + «+0,10 € sul listino di 29,90 €» + il numero grande: tre volte
    lo stesso fatto. Nel caso «pari» la riga dello scarto in euro non si mostra."""

    @classmethod
    def setUpClass(cls):
        cls.js = _js()

    def test_il_caso_pari_non_ripete_lo_scarto_in_euro(self):
        corpo = _corpo(self.js, "bloccoConfronto")
        self.assertIn('c.scarto_percento === 0 ? "" :', corpo,
                      "nel caso 'pari' lo scarto in euro non va ripetuto")


class TestDirezioneDelPrezzo(unittest.TestCase):
    """Chi chiede il prezzo e chi lo paga devono distinguersi senza spiegazioni.
    «Acquisto contanti 11,00 €» nella stessa colonna di «Listino 29,90 €» si legge
    come il prezzo che PAGHI: e' il contrario, sono 11 € che il negozio da' a te."""

    @classmethod
    def setUpClass(cls):
        cls.js = _js()

    def test_il_ritiro_e_nominato_come_tale(self):
        for k in ("acquisto_contanti", "permuta"):
            i = self.js.index(k + ":")
            riga = self.js[i:i + 60]
            self.assertIn("Ritiro", riga,
                          f"'{k}' deve dire che e' un prezzo di RITIRO (il negozio paga)")

    def test_le_etichette_usano_il_vocabolario_neutro(self):
        attesi = {
            "usato_negozio": "Usato in negozio",
            "usato_mediano": "Usato fra privati",
        }
        for k, v in attesi.items():
            i = self.js.index(k + ":")
            self.assertIn(v, self.js[i:i + 80], f"'{k}' deve chiamarsi '{v}'")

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

# tests/test_cifra_di_testa.py
"""DEC-2 — la cifra di testa della lista e' SOLO un listino fisico.

Questo test ESEGUE `mostraLista` con Node su un finto DOM, invece di ispezionare il
sorgente: una regola «non mostrare X in testa» si puo' soddisfare in mille modi, e
solo l'esecuzione dice QUALE numero finisce a schermo.

Il difetto che chiude, misurato sul catalogo servito prima della correzione:

    cifra di testa = listino fisico       1138
    cifra di testa = «—»                  1422
    cifra di testa = STATISTICA            348   <- non e' il prezzo della scatola
    cifra di testa = listino DIGITALE       11   <- e' il prezzo dell'eShop

359 giochi mostravano in testa qualcosa che non e' il prezzo della cartuccia.
"""
import json
import os
import sys
import re
import subprocess
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comuni import js as _js_raw, css as _css_raw, tpl as _tpl_raw, html as _html_raw, corpo as _corpo_raw
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))



def _corpo(js, nome):
    i = js.index("function " + nome)
    m = re.search(r"\nfunction ", js[i + 1:])
    return js[i:i + 1 + m.start()] if m else js[i:]


# Un gioco per ciascun caso. I listini/statistiche sono copiati dalla forma REALE
# del payload (verificata su data/catalogo.json), non inventata.
CASI = [
    ("solo fisico", {
        "id": "x1", "titolo": "Con cartuccia", "piattaforma": "nsw1",
        "listini": [{"tipo": "listino_fisico", "valore": 29.90, "valuta": "EUR",
                     "fonte": "deku_deals", "etichetta": "listino cartuccia"}]}),
    ("fisico + digitale", {
        "id": "x2", "titolo": "Entrambe le edizioni", "piattaforma": "nsw1",
        "listini": [
            {"tipo": "listino_digitale", "valore": 29.99, "valuta": "EUR",
             "fonte": "deku_deals", "etichetta": "listino eShop (edizione digitale)"},
            {"tipo": "listino_fisico", "valore": 29.90, "valuta": "EUR",
             "fonte": "deku_deals", "etichetta": "listino cartuccia"}]}),
    # gli 11 giochi che mostravano una statistica in testa
    ("solo digitale + statistiche", {
        "id": "x3", "titolo": "DARQ", "piattaforma": "nsw1",
        "listini": [{"tipo": "listino_digitale", "valore": 24.99, "valuta": "EUR",
                     "fonte": "deku_deals", "etichetta": "listino eShop (edizione digitale)"}],
        "statistiche": [
            {"tipo": "minimo_negozio_oggi", "valore": 31.90, "valuta": "EUR",
             "fonte": "deku_deals", "n": 2, "etichetta": "minimo in negozio oggi (2 offerte)"}]}),
    # i 348 giochi con sola statistica di negozio e nessun listino
    ("solo statistiche", {
        "id": "x4", "titolo": "1971 Project Helios", "piattaforma": "nsw1",
        "listini": [],
        "statistiche": [
            {"tipo": "usato_negozio", "valore": 12.00, "valuta": "EUR", "fonte": "cex_it"},
            {"tipo": "acquisto_contanti", "valore": 6.00, "valuta": "EUR", "fonte": "cex_it"}]}),
    ("niente", {"id": "x5", "titolo": "Solo censimento", "piattaforma": "nsw1",
                "listini": [], "statistiche": []}),
]


def _definizioni_coda(js):
    """Le costanti e le funzioni che la CODA usa, oltre a `importo`.

    L'estrazione prende una FINESTRA del sorgente (`const fisico` -> la coda). Una
    finestra e' fragile: appena la coda chiama qualcosa definito fuori, lo script Node
    muore con `ReferenceError`. E' successo con F5, che ha aggiunto
    `minimoAcquistabile(g)`: il test di DEC-2 e' diventato rosso su un lavoro corretto.
    Qui si estraggono le dipendenze vere, cosi' la finestra resta valida quando il
    codice cresce — invece di inseguire ogni volta la riga che manca.
    """
    fuori = []
    i = js.index("const TIPI_ACQUISTO")
    fuori.append(js[i:js.index(";", i) + 1])
    i = js.index("const ETICHETTE_MINIMO")
    fuori.append(js[i:js.index("};", i) + 2])
    fuori.append(_corpo(js, "minimoAcquistabile"))
    return fuori


def _cifre():
    """Esegue la coda della lista con Node e restituisce {titolo: testo della coda}."""
    js = _js()
    # `mostraLista` dipende da molto (DOM, indici, ricerca). Si estrae la sola parte
    # che decide la CIFRA e la coda: e' quella che DEC-2 governa.
    # Stub minimi: si prova il RAMO che sceglie la cifra, non il formato della valuta.
    pezzi = ['function eur(v) { return (Math.round(v * 100) / 100).toFixed(2).replace(".", ",") + " \u20ac"; }',
             'function importo(x) { const v = x && x.valore != null ? x.valore : x; return eur(v); }']
    pezzi += _definizioni_coda(js)
    i = js.index("    const fisico = ")
    j = js.index('      : `<span class="cifra vuota">', i)
    j = js.index("`;", j) + 2
    pezzi.append("function codaDi(g) {" + js[i:j] + " return coda; }")
    script = (
        "const GIOCHI = []; const CAMBI = {};\n"
        + "\n".join(pezzi)
        + "\nconst casi = JSON.parse(process.argv[1]);\n"
        + "console.log(JSON.stringify(casi.map(([n, g]) => [n, codaDi(g)])));"
    )
    r = subprocess.run(["node", "-e", script, json.dumps(CASI)], capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        raise AssertionError("node: " + r.stderr[-600:])
    return dict(json.loads(r.stdout))



def _js():
    return _js_raw()


class TestCifraDiTestaSoloFisica(unittest.TestCase):
    """ESEGUITO, non ispezionato: si guarda la coda che il codice davvero produce."""

    @classmethod
    def setUpClass(cls):
        cls.cifre = _cifre()

    def test_con_listino_fisico_si_mostra_quello(self):
        c = self.cifre["solo fisico"]
        self.assertIn("29,90", c)
        self.assertNotIn("29,99", c)

    def test_con_entrambi_si_mostra_il_FISICO_non_il_digitale(self):
        """E' il caso di Minecraft: 29,90 fisico contro 29,99 digitale."""
        c = self.cifre["fisico + digitale"]
        self.assertIn("29,90", c, "deve mostrare il listino della cartuccia")
        self.assertNotIn("29,99", c, "il prezzo dell'eShop non deve salire in testa")

    def test_solo_digitale_piu_statistica_non_mostra_nessuno_dei_due(self):
        """Il caso DARQ: prima mostrava 31,90 («Minimo in offerta»), che non e' il
        listino di quel gioco (24,99 edizione digitale, nessun listino fisico)."""
        c = self.cifre["solo digitale + statistiche"]
        self.assertNotIn("31,90", c, "una statistica non e' la cifra di testa")
        self.assertNotIn("24,99", c, "un listino digitale non e' la cifra di testa")
        self.assertIn("\u2014", c, "senza listino fisico la cifra e' «—»")

    def test_solo_statistiche_non_sale_in_testa(self):
        c = self.cifre["solo statistiche"]
        self.assertNotIn("12,00", c, "una statistica di negozio non e' la cifra di testa")
        self.assertNotIn("6,00", c, "men che meno un prezzo di RITIRO")
        self.assertIn("\u2014", c)

    def test_senza_nulla_mostra_il_trattino(self):
        self.assertIn("\u2014", self.cifre["niente"])

    def test_la_coda_dice_la_natura_non_la_fonte(self):
        """DEC-3: «Listino cartuccia», mai «eShop Nintendo» o «Deku Deals»."""
        c = self.cifre["solo fisico"]
        self.assertIn("Listino cartuccia", c)
        self.assertNotIn("eShop", c, "la parola che ha ingannato l'utente")
        self.assertNotIn("Deku", c, "in lista va la NATURA, non il nome della fonte")

    def test_la_conta_dei_tre_ripieghi_vietati(self):
        """Il conteggio sul SORGENTE, come controprova della prova eseguita: la
        funzione non deve contenere le tre strade vietate."""
        corpo = _js()[_js().index("function mostraLista"):]
        corpo = corpo[:corpo.index("\nfunction ")]
        for vietato, perche in (("g.ancora", "l'ancora e' una media"),
                                ("riferimentiPrezzo(g)", "una statistica"),
                                ("riepilogoPrezzi(g)", "un'aggregazione di statistiche"),
                                ("fonteLeggibile", "il nome della fonte")):
            self.assertNotIn(vietato, corpo, f"la cifra di testa ripiega su {perche}")


class TestMutazione(unittest.TestCase):
    """Il rimedio deve MORIRE se lo si rimuove: si sostituisce il filtro con le
    vecchie strade e si pretende che i test sopra diventino rossi.

    Un test che non hai visto fallire e' indistinguibile da un test che non esiste.
    """

    @classmethod
    def setUpClass(cls):
        cls.js = _js()

    def _con_mutazione(self, vecchio, nuovo):
        """Riesegue _cifre() su una copia di app.js con una riga sostituita."""
        import tempfile, shutil
        d = tempfile.mkdtemp(suffix="-mut")
        shutil.copytree(os.path.join(BASE, "app"), os.path.join(d, "app"))
        p = os.path.join(d, "app", "app.js")
        with open(p, encoding="utf-8") as f:
            s = f.read()
        assert s.count(vecchio) == 1, f"il frammento da mutare non e' unico: {vecchio[:50]!r}"
        with open(p, "w", encoding="utf-8") as f:
            f.write(s.replace(vecchio, nuovo))
        with open(p, encoding="utf-8") as f:
            js = f.read()
        pezzi = ['function eur(v) { return (Math.round(v * 100) / 100).toFixed(2).replace(".", ",") + " \u20ac"; }',
                 'function importo(x) { const v = x && x.valore != null ? x.valore : x; return eur(v); }']
        pezzi += _definizioni_coda(js)
        i = js.index("    const fisico = ")
        j = js.index("`;", js.index('      : `<span class="cifra vuota">', i)) + 2
        pezzi.append("function codaDi(g) {" + js[i:j] + " return coda; }")
        script = ("\n".join(pezzi)
                  + "\nconst casi = JSON.parse(process.argv[1]);"
                  + "\nconsole.log(JSON.stringify(casi.map(([n, g]) => [n, codaDi(g)])));")
        r = subprocess.run(["node", "-e", script, json.dumps(CASI)], capture_output=True, text=True, timeout=30)
        shutil.rmtree(d, ignore_errors=True)
        if r.returncode != 0:
            raise AssertionError("mutazione non eseguibile: " + r.stderr[-400:])
        return dict(json.loads(r.stdout))

    def test_togliere_il_filtro_fisico_fa_rientrare_il_digitale(self):
        """Se la cifra tornasse a pescare `list.find(...) || list[0]` (come era), il
        digitale risalirebbe in testa: il test deve vederlo."""
        c = self._con_mutazione(
            '(g.listini || []).find((l) => l.tipo === "listino_fisico")',
            '((g.listini || [])[0])')
        # nel caso «fisico + digitale» il primo listino E' il digitale (29,99)
        self.assertIn("29,99", c["fisico + digitale"],
                      "la mutazione non e' stata rilevata: il test non prova nulla")

    def test_togliere_la_natura_fa_rientrare_la_fonte(self):
        """Se la coda tornasse a mostrare la fonte, deve ricomparire «eShop Nintendo»."""
        c = self._con_mutazione(
            '          natura: "Listino cartuccia" }',
            '          fonte: "Deku Deals", natura: "Deku Deals" }')
        self.assertIn("Deku", c["solo fisico"],
                      "la mutazione non e' stata rilevata: il test non prova nulla")

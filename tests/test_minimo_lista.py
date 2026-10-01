# tests/test_minimo_lista.py
"""F5 — il minimo di riferimento in coda alla riga di lista.

LA RICHIESTA DELL'UTENTE, verbatim: «Un prezzo di riferimento minimo, affiancare alla
destra della scritta minecraft sarebbe utile per avere un prezzo minimo di riferimento».

E' la SECONDA cifra, non la prima: la cifra di testa resta il listino fisico (DEC-2), e
l'ordine delle due e' quello che l'utente ha chiesto — il prezzo della cartuccia nuova,
poi il minimo per averla.

IL MINIMO E' CALCOLATO SUI SOLI PREZZI D'ACQUISTO. Fra le statistiche ci sono `permuta`
e `acquisto_contanti`, che sono cio' che il negozio PAGA a chi vende: il minimo su tutte
sarebbe un prezzo di RITIRO in **752 giochi su 1497 (50%)** — per Minecraft 11,00 €
invece di 22,00 (-63% sul listino). Un numero che non e' un prezzo di vendita non puo'
stare dove il lettore cerca quanto costa.

L'ETICHETTA NON MENTE SULLA STATISTICA: `usato_mediano` e' una MEDIANA, non un minimo, e
si scrive «usato». Ed e' CORTA perche' la riga e' stretta: in lista la colonna destra e'
100px, e quattro righe di testo la facevano alta 69px, schiacciando il titolo a 135px
(misurato a 320px: voce da 65 a 99px, poi 86px dopo l'accorciamento). La distinzione fra
«in negozio» e «fra privati» resta nella SCHEDA, dove c'e' spazio.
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


def _minimo(statistiche):
    """Esegue `minimoAcquistabile` con Node: prova il codice vero, non una copia."""
    js = _js()
    pezzi = [_corpo(js, "minimoAcquistabile")]
    i = js.index("const TIPI_ACQUISTO")
    j = js.index("\n", js.index("};", js.index("const ETICHETTE_MINIMO")))
    pezzi.insert(0, js[i:j])
    script = ("\n".join(pezzi)
              + "\nconst s = JSON.parse(process.argv[1]);"
              + "\nconsole.log(JSON.stringify(minimoAcquistabile({statistiche: s})));")
    r = subprocess.run(["node", "-e", script, json.dumps(statistiche)],
                       capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        raise AssertionError("node: " + r.stderr[-500:])
    return json.loads(r.stdout)


def _stat(tipo, valore, n=1):
    return {"tipo": tipo, "valore": valore, "valuta": "EUR", "n": n,
            "fonte": "cex_it", "data_lettura": "2026-09-30"}



def _js():
    return _js_raw()


class TestMinimoAcquistabile(unittest.TestCase):
    """ESEGUITO con Node: una regola sul contenuto di un numero va provata sul numero
    che il codice restituisce, non sulla riga che lo calcola."""

    def test_esclude_i_prezzi_di_ritiro(self):
        """Con permuta e acquisto_contanti piu' bassi, il minimo NON li sceglie.
        E' il caso reale di Minecraft: 11,00 di ritiro contro 22,00 di usato."""
        m = _minimo([_stat("acquisto_contanti", 11.00), _stat("minimo_negozio_oggi", 29.90),
                     _stat("permuta", 14.00), _stat("usato_mediano", 15.00),
                     _stat("usato_negozio", 22.00)])
        self.assertEqual(m["valore"], 15.00,
                         "il minimo deve escludere permuta e acquisto contanti")
        self.assertIn(m["tipo"], ("minimo_negozio_oggi", "usato_negozio", "usato_mediano"))

    def test_sceglie_il_piu_basso_fra_gli_acquistabili(self):
        m = _minimo([_stat("minimo_negozio_oggi", 29.90), _stat("usato_negozio", 22.00),
                     _stat("usato_mediano", 15.00)])
        self.assertEqual(m["valore"], 15.00)
        self.assertEqual(m["tipo"], "usato_mediano")

    def test_la_mediana_si_chiama_usato_non_minimo(self):
        """`usato_mediano` e' una MEDIANA: chiamarla «minimo» sarebbe un dato falso."""
        m = _minimo([_stat("usato_mediano", 15.00)])
        self.assertEqual(m["etichetta"], "usato")
        self.assertNotIn("minimo", m["etichetta"].lower())
        self.assertNotIn("median", m["etichetta"].lower())

    def test_le_etichette_sono_corte_perche_la_riga_e_stretta(self):
        """Misurato a 320px: la colonna destra e' 100px. «usato in negozio» (16 char)
        andava a capo e faceva crescere la voce. Le etichette in lista stanno entro 8
        caratteri, o la lista dimezza le voci visibili per schermo."""
        js = _js()
        i = js.index("const ETICHETTE_MINIMO")
        mappa = js[i:js.index("};", i)]
        for et in re.findall(r':\s*"([^"]+)"', mappa):
            self.assertLessEqual(len(et), 8,
                                 f"etichetta troppo lunga per la lista: {et!r}")

    def test_senza_prezzi_acquistabili_non_restituisce_nulla(self):
        """Solo ritiri: `null`, e la riga non mostra una seconda cifra.
        Mai un'etichetta vuota al posto di un numero."""
        self.assertIsNone(_minimo([_stat("acquisto_contanti", 6.00), _stat("permuta", 8.00)]))
        self.assertIsNone(_minimo([]))

    def test_valori_nulli_non_entrano_nel_confronto(self):
        """Una statistica senza valore non e' zero: non deve vincere il confronto."""
        m = _minimo([{"tipo": "usato_negozio", "valore": None, "valuta": "EUR"},
                     _stat("usato_mediano", 15.00)])
        self.assertEqual(m["valore"], 15.00)


class TestCodaDellaLista(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.js = _js()
        cls.corpo = _corpo(cls.js, "mostraLista")

    def test_la_seconda_cifra_non_si_mostra_quando_coincide(self):
        """Sotto il 2% la seconda cifra e' la stessa informazione ripetuta: l'utente ha
        chiesto di accorpare il piu' possibile. Misurato: 516 giochi accorpati."""
        self.assertRegex(self.corpo, r"0\.02\s*\*\s*listino\.valore",
                         "manca la soglia di accorpamento del 2%")

    def test_la_cifra_di_testa_resta_il_listino_fisico(self):
        """F5 aggiunge una cifra, non ne cambia una: la testa e' ancora il listino
        fisico (DEC-2) e il minimo viene DOPO."""
        i = self.corpo.index('"listino_fisico"')
        j = self.corpo.index("minimoAcquistabile")
        self.assertLess(i, j, "il listino fisico deve precedere il minimo")
        self.assertIn("codaMin", self.corpo, "il minimo va in coda, non al posto della testa")

    def test_senza_cifra_di_testa_il_minimo_non_si_mostra(self):
        """Con la testa a «—» il minimo sarebbe un numero senza il suo termine di
        confronto, e nella lista non c'e' spazio per nominarlo: non si mostra."""
        self.assertRegex(self.corpo, r"mostraMin\s*=\s*minAcq\s*&&\s*listino",
                         "il minimo deve richiedere una cifra di testa")

    def test_nessun_nowrap_sulla_seconda_cifra(self):
        """A 320px la riga e' piena: `nowrap` allarga la pagina ed e' il difetto gia'
        pagato tre volte sul suffisso delle edizioni."""
        css = open(os.path.join(BASE, "app", "style.css"), encoding="utf-8").read()
        m = re.search(r"#lista\s+\.minimo-mini\s*\{([^}]*)\}", css, re.S)
        self.assertIsNotNone(m, "manca la regola di .minimo-mini")
        self.assertNotIn("nowrap", m.group(1),
                         "la seconda cifra non deve imporre nowrap")
        self.assertIn("display: block", m.group(1),
                      "la seconda cifra va su riga propria, non in linea con la prima")


class TestContrattoDatiMinimo(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        p = os.path.join(BASE, "data", "catalogo.json")
        if not os.path.exists(p):
            raise unittest.SkipTest("data/catalogo.json assente: esegui la pipeline")
        with open(p, encoding="utf-8") as f:
            cls.cat = json.load(f)["righe"]

    def test_i_numeri_del_piano_restano_confermati(self):
        """I numeri del piano sono stati rimisurati DOPO DEC-2 e sono identici: la
        cifra di testa e' cambiata (solo listino fisico) ma il minimo acquistabile non
        dipende da lei. Si asserisce un PAVIMENTO: la copertura cresce con le fonti."""
        ACQ = ("minimo_negozio_oggi", "usato_negozio", "usato_mediano")
        con_min = [g for g in self.cat if any(s["tipo"] in ACQ for s in (g.get("statistiche") or []))]
        self.assertGreaterEqual(len(con_min), 1497, "giochi con un minimo acquistabile")

    def test_il_minimo_non_supera_mai_la_cifra_di_testa(self):
        """Se il «minimo» fosse piu' alto del listino, mostrarlo come minimo sarebbe
        fuorviante. Misurato: 0 casi su 1138 confrontabili — l'invariante regge."""
        ACQ = ("minimo_negozio_oggi", "usato_negozio", "usato_mediano")
        casi = []
        for g in self.cat:
            fis = next((l for l in g["listini"] if l["tipo"] == "listino_fisico"), None)
            cand = [s for s in (g.get("statistiche") or []) if s["tipo"] in ACQ]
            if not fis or not cand:
                continue
            if min(s["valore"] for s in cand) > fis["valore"]:
                casi.append((g["titolo"], fis["valore"], min(s["valore"] for s in cand)))
        self.assertEqual(casi[:3], [], f"{len(casi)} giochi con minimo sopra il listino")

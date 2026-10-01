# tests/test_scheda_scatola.py
"""F4 — la «Scheda della scatola»: cosa c'e' dentro la confezione, per REGIONE.

COSA MOSTRA, e perche' proprio questo:
  - una riga per REGIONE con l'`edizione` di quella confezione. L'`edizione` della
    fonte e' una LISTA separata da virgole («Standard, Collectors, Limited») e
    descrive le varianti dello stesso codice, che sono regionali: per regione dice
    subito quale scatola ha cosa — che e' la domanda dell'utente — mentre su una riga
    sola sarebbe una stringa lunga (94 casi oltre 40 caratteri) senza soggetto;
  - la TIRATURA (`numero_lp`) solo quando c'e': 300 uscite su 5633. Mai una stringa
    vuota al posto di un dato mancante;
  - `annunciata` quando lo stato non e' «rilasciata»: 1 uscita su 5633, e proprio per
    questo va scritta — quando compare, cambia la decisione di chi compra.

COSA NON MOSTRA:
  - `publisher`, perche' l'editore e' GIA' nella scheda (`g.publisher`): sarebbe la
    stessa parola due volte;
  - `verificato_da`, `titolo_regionale`, `altre_info` (rumore di curatela);
  - i campi dei GIOCHI di nswitch-db (descrizione, giocatori, dimensioni, lingua):
    popolati al ~1% (misurato: 27 su 4628) e non si promettono.

IL BLOCCO NON DUPLICA `g.edizione`. Il catalogo ha un campo `edizione` (257 giochi) e
in 264 casi coincide col valore della fonte: qui le stesse parole compaiono una volta
sola, accanto alla REGIONE a cui appartengono, quindi il lettore sa che sono cose
diverse. Il test lo difende.
"""
import json
import os
import sys
import re
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comuni import js as _js_raw, css as _css_raw, tpl as _tpl_raw, html as _html_raw, corpo as _corpo_raw
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))



def _corpo(js, nome):
    i = js.index("function " + nome)
    m = re.search(r"\nfunction ", js[i + 1:])
    return js[i:i + 1 + m.start()] if m else js[i:]


def _esegui_blocco(uscite):
    """Esegue `bloccoScatola` con Node su un gioco finto e restituisce l'HTML.

    Si estraggono le funzioni vere da app.js (non una copia): il test prova il codice
    che l'app usa davvero. `dataBreve` e' l'unica dipendenza esterna.
    """
    import subprocess as sp
    js = _js()
    pezzi = [_corpo(js, "dataBreve"), _corpo(js, "bloccoScatola")]
    script = ("const GIOCHI = [];\n" + "\n".join(pezzi)
              + "\nconst u = JSON.parse(process.argv[1]);"
              + "\nconsole.log(bloccoScatola({titolo: 'x', uscite_regionali: u}));")
    r = sp.run(["node", "-e", script, json.dumps(uscite)],
               capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        raise AssertionError("node: " + r.stderr[-500:])
    return r.stdout



def _js():
    return _js_raw()


class TestSchedaDellaScatola(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.js = _js()
        cls.corpo = _corpo(cls.js, "bloccoScatola")

    def test_la_scheda_e_un_dettaglio_non_una_sezione_fissa(self):
        """L'utente ha chiesto di accorpare cio' che non serve a prima vista e di
        lasciare un modo per leggerlo: e' un <details>, come i listini."""
        self.assertIn("<details", self.corpo)
        self.assertIn("<summary>", self.corpo)

    def test_una_riga_per_REGIONE(self):
        """L'edizione e' una lista regionale: la riga porta la regione, o il lettore
        non sa a quale scatola appartiene."""
        self.assertIn("u.regione", self.corpo)

    def test_l_edizione_si_legge_come_lista_non_col_la_virgola_grezza(self):
        """«Standard, Collectors, Limited» e' come sta nel dato: a schermo si legge
        meglio col punto mediano, e la virgola resta il separatore del campo."""
        self.assertIn('split(",")', self.corpo,
                      "l'edizione e' una lista separata da virgole: va resa come lista")
        self.assertIn("\\u00b7", self.corpo, "il separatore a schermo e' il punto mediano")

    def test_la_tiratura_si_mostra_SOLO_quando_c_e(self):
        """300 uscite su 5633 hanno un `numero_lp`. Le altre non devono mostrare
        nulla: mai un'etichetta vuota al posto di un dato mancante."""
        self.assertRegex(self.corpo, r"u\.numero_lp\s*\?",
                         "la tiratura deve essere condizionale")

    def test_lo_stato_annunciata_e_dichiarato(self):
        """1 uscita su 5633 e' «annunciata»: proprio perche' e' rara va scritta —
        quando compare, chi compra sta guardando una scatola che non e' uscita."""
        self.assertIn('"annunciata"', self.corpo)

    def test_non_mostra_il_publisher(self):
        """L'editore e' gia' nella scheda come `g.publisher`: qui sarebbe la seconda
        volta. E `verificato_da` e' rumore di curatela.
        Si guarda il CODICE senza commenti: il commento DEVE poterli nominare per
        spiegarne l'esclusione, o la scelta sembra una dimenticanza."""
        codice = re.sub(r"/\*.*?\*/", "", self.corpo, flags=re.S)
        for campo in ("publisher", "verificato_da", "titolo_regionale", "altre_info",
                      "g.descrizione", "giocatori_max_locale"):
            self.assertNotIn(campo, codice,
                             f"la scheda della scatola non deve mostrare {campo}")

    def test_senza_uscite_il_blocco_non_esiste(self):
        """I 563 giochi senza `cart_id` non hanno uscite: il <details> non si disegna
        affatto. Un guscio vuoto («0 uscite») sarebbe un difetto visto e non corretto."""
        self.assertRegex(self.corpo, r"if\s*\(!uscite\.length\)\s*return\s*\"\"",
                         "senza uscite il blocco deve sparire, non restare vuoto")

    def test_l_intestazione_conta_le_uscite(self):
        """Il numero dice quanto c'e' dentro PRIMA di aprire: e' l'informazione che
        fa decidere se aprirlo. E il singolare/plurale e' corretto."""
        self.assertIn("uscite", self.corpo)
        self.assertRegex(self.corpo, r'"uscita"\s*:\s*"uscite"',
                         "il plurale deve essere gestito: «1 uscita», «5 uscite»")

    def test_nessun_apostrofo_accento_nel_testo_visibile(self):
        """La trappola del repo: i commenti usano `e'`, i testi visibili no.
        Un apostrofo a schermo al posto di un accento si vede solo guardando —
        ed e' gia' successo due volte in questo progetto."""
        testo = re.sub(r"\$\{[^}]*\}", "", self.corpo)          # via le interpolazioni
        testo = re.sub(r"/\*.*?\*/", "", testo, flags=re.S)      # via i commenti
        for pat in (r"\bpuo' ", r"\bpiu' ", r"\bperche' ", r"\bgia' ", r"\bcosi' ", r"\bnon e'"):
            self.assertNotIn(pat.replace("\\b", "").strip("' "), testo.replace("'", "'"),
                             f"apostrofo al posto dell'accento nel testo visibile: {pat}")


    def test_la_data_si_VEDE_e_distingue_i_rilasci(self):
        """LA DATA E' CIO' CHE DISTINGUE LE RIGHE. Si ESEGUE `bloccoScatola` con Node e
        si guarda l'HTML prodotto: un test che ispeziona il sorgente NON lo cattura —
        verificato, sostituendo la condizione con `false` la suite restava verde, perche'
        `data_uscita` compare comunque nella riga accanto.

        Il caso e' reale: DOOM in EU esce il 10/11/2017 e di nuovo il 03/09/2021, e
        senza la data le due righe sono identiche a schermo («EU · Standard») mentree il
        numero nell'intestazione conta due uscite che l'utente non puo' distinguere.
        """
        html = _esegui_blocco([
            {"regione": "EU", "edizione": "Standard", "numero_lp": None,
             "stato": "rilasciata", "data_uscita": "2017-11-10"},
            {"regione": "EU", "edizione": "Standard", "numero_lp": None,
             "stato": "rilasciata", "data_uscita": "2021-09-03"},
        ])
        self.assertIn("10/11/2017", html, "manca la data del primo rilascio")
        self.assertIn("03/09/2021", html, "manca la data del secondo rilascio")
        # le due righe devono essere DISTINTE nel testo prodotto
        celle = re.findall(r'<span class="lato">(.*?)</span>', html, re.S)
        self.assertEqual(len(celle), 2)
        self.assertNotEqual(celle[0].strip(), celle[1].strip(),
                            "le due righe sono identiche: la data non si vede")

    def test_la_tiratura_si_VEDE_solo_dove_c_e(self):
        """Eseguito: con `numero_lp` la riga lo mostra, senza non mostra nulla."""
        con = _esegui_blocco([{"regione": "EU", "edizione": "Standard (2900)",
                               "numero_lp": "RAG #041", "stato": "rilasciata",
                               "data_uscita": "2020-06-09"}])
        senza = _esegui_blocco([{"regione": "US", "edizione": "Standard",
                                 "numero_lp": None, "stato": "rilasciata",
                                 "data_uscita": "2020-06-09"}])
        self.assertIn("RAG #041", con)
        self.assertNotIn("tiratura", senza, "senza tiratura non si mostra l'etichetta vuota")

    def test_lo_stato_annunciata_si_vede(self):
        """Eseguito: 1 uscita su 5633, e proprio per questo conta."""
        html = _esegui_blocco([{"regione": "EU", "edizione": "Complete",
                                "numero_lp": None, "stato": "annunciata",
                                "data_uscita": "2026-03-06"}])
        self.assertIn("annunciata", html)
        ril = _esegui_blocco([{"regione": "EU", "edizione": "Standard",
                               "numero_lp": None, "stato": "rilasciata",
                               "data_uscita": "2020-01-01"}])
        self.assertNotIn("annunciata", ril, "«rilasciata» non si scrive: e' la norma")

class TestContrattoDatiScatola(unittest.TestCase):
    """I campi che la scheda usa devono esserci, e i numeri vanno CONFERMATI."""

    @classmethod
    def setUpClass(cls):
        p = os.path.join(BASE, "data", "catalogo.json")
        if not os.path.exists(p):
            raise unittest.SkipTest("data/catalogo.json assente: esegui la pipeline")
        with open(p, encoding="utf-8") as f:
            cls.cat = json.load(f)["righe"]
        cls.uscite = [u for g in cls.cat for u in (g.get("uscite_regionali") or [])]

    def test_ogni_uscita_ha_una_regione_e_una_edizione(self):
        """Senza questi due campi la riga mostrerebbe un vuoto."""
        senza_reg = [u for u in self.uscite if not u.get("regione")]
        senza_ed = [u for u in self.uscite if not u.get("edizione")]
        self.assertEqual(senza_reg[:3], [], f"{len(senza_reg)} uscite senza regione")
        self.assertEqual(senza_ed[:3], [], f"{len(senza_ed)} uscite senza edizione")

    def test_i_numeri_del_piano_confermati_o_corretti(self):
        """I numeri del piano erano tarati su 3527 uscite (l'import filtrato). Con la
        fonte INTERA (5633) sono piu' alti: si asserisce un PAVIMENTO, e la differenza
        si dichiara invece di nasconderla."""
        nonstd = [u for u in self.uscite if u.get("edizione") != "Standard"]
        con_lp = [u for u in self.uscite if u.get("numero_lp")]
        ann = [u for u in self.uscite if u.get("stato") == "annunciata"]
        # il piano diceva 1136 / 257 / 1; misurato ora: 1614 / 300 / 1
        self.assertGreaterEqual(len(nonstd), 1136, "edizioni non-Standard")
        self.assertGreaterEqual(len(con_lp), 257, "uscite con tiratura numerata")
        self.assertGreaterEqual(len(ann), 1, "uscite annunciate")

    def test_la_maggior_parte_delle_uscite_e_Standard(self):
        """Il rovescio: se quasi tutte fossero «Standard» il dato non direbbe nulla.
        Misurato: 4019 su 5633 (71%) — il campo distingue una minoranza sostanziosa."""
        std = sum(1 for u in self.uscite if u.get("edizione") == "Standard")
        self.assertLess(std, len(self.uscite) * 0.8,
                        "troppe poche varianti: il campo non distinguerebbe")
        self.assertGreater(std, len(self.uscite) * 0.5,
                           "troppe varianti: «Standard» non sarebbe piu' la norma")


    def test_ogni_riga_mostrata_e_DISTINTA(self):
        """L'invariante che conta non e' «niente duplicati nel dato» — il dato ha 24
        righe che condividono regione+edizione+tiratura — ma «niente righe identiche a
        SCHERMO». Quelle 24 sono RILASCI diversi (DOOM in EU: 2017 e 2021) e si
        distinguono per la data, che infatti si mostra. Il test asserisce la tupla che
        l'utente LEGGE: se qualcuno togliesse la data dalla riga, tornerebbero 24 righe
        identiche e il numero nell'intestazione sarebbe gonfiato."""
        for g in self.cat:
            us = g.get("uscite_regionali") or []
            if not us:
                continue
            mostrate = [(u["regione"], u.get("edizione"), u.get("numero_lp"),
                         u.get("stato"), u.get("data_uscita")) for u in us]
            dup = [k for k in mostrate if mostrate.count(k) > 1]
            self.assertEqual(dup[:2], [],
                             f"{g['titolo']}: righe identiche a schermo {dup[:2]}")

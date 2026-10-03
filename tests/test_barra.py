# tests/test_barra.py
"""La scala dei riferimenti: asse zoomato su [minimo, massimo], etichette dinamiche.

Si ESEGUE il blocco `scalaPrezzi` con Node (il metodo di test_riepilogo.py), invece di
ispezionare il sorgente: una funzione che calcola posizioni si puo' sbagliare in mille
modi, e solo l'esecuzione dice dove cade un numero.

I test qui sotto tengono chiuse quattro porte che sono costate un difetto ciascuna:
  1. una misura mancante NON vale zero (era il caso TRIANGLE STRATEGY, con due
     etichette sovrapposte);
  2. la disposizione non dipende dal DOM (era 0 collisioni a 320px e 883 a 390px);
  3. l'etichetta ancorata usa il BORDO, non il centro (50px di scarto);
  4. due etichette sono in conflitto solo se stanno sulla STESSA riga.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comuni import js as _js_raw, css as _css_raw, corpo as _corpo_raw
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INIZIO = "=== scalaPrezzi: inizio"
FINE = "=== scalaPrezzi: fine ==="
BRAVE = "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"


def _js():
    return _js_raw()


def _blocco(js=None):
    src = js if js is not None else _js()
    if INIZIO not in src or FINE not in src:
        raise AssertionError("app/app.js: mancano i marcatori di scalaPrezzi")
    corpo = src.split(INIZIO, 1)[1]
    corpo = corpo.split("*/", 1)[1] if "*/" in corpo else corpo
    return corpo.split(FINE, 1)[0].rsplit("/*", 1)[0]


def _node(codice, entrata=None):
    r = subprocess.run(["node", "-e", codice], input=entrata,
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise AssertionError("node ha fallito:\n" + r.stderr[-800:])
    return r.stdout.strip()


def _motore():
    """Il blocco + DUE appoggi che in `app.js` esistono gia': `eur` (definita sopra, riga 213)
    e un misuratore FINTO deterministico (larghezza = caratteri x 7px). Cosi' i test della
    DISPOSIZIONE non dipendono da un browser. Senza il `eur` qui, il blocco estratto non gira
    da solo: e' il difetto che ha reso rossi 4 test alla prima esecuzione del piano."""
    return ("function eur(v) { return v == null ? \"\\u2014\""
            " : v.toFixed(2).replace(\".\", \",\") + \" \\u20ac\"; }\n"
            + _blocco() + '\nfunction MISURA_PROVA(t) { return String(t).length * 7; }\n')


def _scala(voci, soglia=5.0):
    script = (_blocco()
              + '\nconst v = JSON.parse(require("fs").readFileSync(0, "utf8"));'
              + "\nconsole.log(JSON.stringify(scalaZoom(v, %r)));" % soglia)
    return json.loads(_node(script, entrata=json.dumps(
        [{"etichetta": "v%d" % i, "valore": x[0], "valuta": x[1]} for i, x in enumerate(voci)])))


def _disponi(voci, barra=264, soglia=5.0):
    script = (_motore()
              + '\nconst v = JSON.parse(require("fs").readFileSync(0, "utf8"));'
              + "\nconst s = scalaZoom(v, %r);" % soglia
              + "\nif (!s) { console.log(\"null\"); } else {"
              + "\n  const pos = (x) => PAD_SCALA + (100 - 2 * PAD_SCALA)"
              + " * (x.valore - s.minimo) / (s.massimo - s.minimo);"
              + "\n  const vociPx = s.voci.map((x) => ({ nome: x.etichetta, valore: x.valore,"
              + " x: pos(x) / 100 * %d }));" % barra
              + "\n  const d = disponiEtichette(vociPx, %d, MISURA_PROVA);" % barra
              + "\n  console.log(JSON.stringify({ righe: d.righe,"
              + " gruppi: d.gruppi.map((g) => ({ testo: g.testo, anc: g.anc, riga: g.riga,"
              + " sx: Math.round(g.sx), dx: Math.round(g.dx), n: g.voci.length })) })); }")
    return json.loads(_node(script, entrata=json.dumps(
        [{"etichetta": x[0], "valore": x[1], "valuta": "EUR"} for x in voci])))


class TestMotore(unittest.TestCase):
    def test_le_tacche_cadono_su_passi_1_2_5_sotto_il_massimo(self):
        for massimo, passo in ((29.90, 10), (39.99, 10), (12, 5), (229.99, 100), (89.99, 50)):
            s = _scala([(5.0, "EUR"), (massimo, "EUR")])
            self.assertEqual(s["passo"], passo, "massimo %r" % massimo)
            self.assertEqual(s["massimo"], massimo, "il massimo e' l'estremo, non un arrotondato")
            self.assertLessEqual(s["tacche"][-1], massimo, "nessuna tacca sopra il massimo")

    def test_fuori_dalla_zona_le_tacche_non_esistono(self):
        """Col vecchio asse da zero, meta' barra era vuota a sinistra e le etichette si
        schiacciavano a destra: misurato, le sovrapposizioni scendono dall'88% al 5,9%
        con lo zoom. Qui si verifica che la geometria sia davvero la zona [min, max]."""
        s = _scala([(38.00, "EUR"), (40.08, "EUR"), (59.99, "EUR")])
        self.assertEqual((s["minimo"], s["massimo"]), (38.00, 59.99))

    def test_sotto_la_soglia_non_si_disegna(self):
        self.assertIsNone(_scala([(29.90, "EUR"), (32.00, "EUR")], soglia=5.0))
        self.assertIsNotNone(_scala([(29.90, "EUR"), (35.00, "EUR")], soglia=5.0))

    def test_lo_zoom_disonesco_non_si_disegna(self):
        """Uno zoom illimitato drammatizzerebbe 82 centesimi rendendoli una voragine: se
        il rapporto fra massimo e minimo e' sotto RAPPORTO_MIN_SCALA la scala non nasce."""
        self.assertIsNone(_scala([(10.00, "EUR"), (11.40, "EUR")]))


class TestDisposizione(unittest.TestCase):
    def test_le_etichette_vicine_si_fondono_e_il_valore_resta(self):
        """LA FUSIONE DINAMICA (idea dell'utente): dove due etichette si toccherebbero,
        una si riusa e si mostra «Minimo 38,00 · media 40,08 €». Nessun valore si perde."""
        d = _disponi([("Minimo", 38.00), ("media", 40.08), ("Listino", 59.99)])
        testi = [g["testo"] for g in d["gruppi"]]
        uniti = [t for t in testi if "·" in t]
        self.assertTrue(uniti, "le due vicine non si sono fuse: %r" % testi)
        self.assertIn("Minimo 38,00", uniti[0])
        self.assertIn("media 40,08", uniti[0])
        for atteso in ("38,00", "40,08", "59,99"):
            self.assertTrue(any(atteso in t for t in testi), "%s non e' rappresentato" % atteso)

    def test_una_fusione_non_supera_la_larghezza_della_barra(self):
        """TRE etichette unite fanno il 117% della barra (misurato): al massimo due. Un
        gruppo che non ci sta non si fonde, invece di sfondare il riquadro.
        I tre valori stanno DENTRO la guardia RAPPORTO_MIN_SCALA (20; 27,00 -> 1,35), o la
        scala non nascerebbe e il test non misurerebbe la fusione."""
        d = _disponi([("Minimo", 20.00), ("media", 24.00), ("Massimo", 27.00)])
        self.assertIsNotNone(d, "la scala deve nascere: la guardia di rapporto non si applica")
        for g in d["gruppi"]:
            self.assertLessEqual(len(g["testo"]) * 7, 264 - 2,
                                 "il gruppo «%s» supera la barra" % g["testo"])

    def test_l_etichetta_ancorata_usa_il_bordo_non_il_centro(self):
        """Il difetto trovato per ultimo: con `left` al CENTRO, l'etichetta ancorata a
        destra scivolava di mezza larghezza (~50px) e le sovrapposizioni ricomparivano
        solo alle larghezze dove l'ancoraggio scatta. Il bordo ancorato e' `dx`."""
        d = _disponi([("Minimo", 20.00), ("media", 25.20), ("Listino", 59.99)])
        dx = [g for g in d["gruppi"] if g["anc"] == "dx"]
        self.assertTrue(dx, "nessun gruppo ancorato a destra in questo caso")
        self.assertLessEqual(dx[0]["dx"], 264 - 1 + 1, "il bordo destro sborda")

    def test_due_gruppi_sulla_stessa_riga_non_si_intersecano(self):
        """Le righe si assegnano per INTERSEZIONE, non per vicinanza: confrontare i centri
        faceva salire su una riga in piu' etichette che non si toccavano."""
        d = _disponi([("Minimo", 20.00), ("media", 25.20), ("Listino", 59.99)])
        for r in range(d["righe"]):
            della = sorted([g for g in d["gruppi"] if g["riga"] == r], key=lambda g: g["sx"])
            for i in range(1, len(della)):
                self.assertLess(della[i - 1]["dx"], della[i]["sx"],
                                "due gruppi si intersecano sulla riga %d" % r)

    def test_mai_piu_di_due_voci_per_gruppo(self):
        """Valori DENTRO la guardia di rapporto: 27,00 / 20,00 = 1,35, sopra il minimo 1,15."""
        d = _disponi([("Minimo", 20.00), ("media", 24.00), ("Massimo", 27.00)])
        self.assertIsNotNone(d)
        for g in d["gruppi"]:
            self.assertLessEqual(g["n"], 2, "un gruppo con tre voci sfonda la barra")


class TestIntegrazioneNellaScheda(unittest.TestCase):
    def test_blocco_riepilogo_usa_la_scala_sulle_tre_celle(self):
        corpo = _corpo_raw(_js(), "bloccoRiepilogo")
        self.assertIn("barraPrezzi([", corpo)
        for etichetta in ('"Minimo"', '"media"'):
            self.assertIn(etichetta, corpo)
        self.assertIn('terza === "listino" ? "Listino" : "Massimo"', corpo)
        self.assertIn("SOGLIA_EUR", corpo)

    def test_le_celle_non_spariscono(self):
        """La scala si AGGIUNGE: le tre celle restano, o un numero vivrebbe solo dentro
        il grafico. La terza cella arriva dalla variabile `ultima`, quindi nella griglia
        si cercano i DUE letterali piu' `${ultima}`."""
        corpo = _corpo_raw(_js(), "bloccoRiepilogo")
        self.assertIn("riepilogo-celle", corpo)
        griglia = corpo.split('<ul class="prezzi riepilogo-celle">', 1)[1].split("</ul>", 1)[0]
        self.assertIn('cellaRiepilogo("Minimo"', griglia)
        self.assertIn('cellaRiepilogo("media"', griglia)
        self.assertIn("${ultima}", griglia)
        self.assertEqual(corpo.count("cellaRiepilogo("), 4,
                         "3 celle in griglia (2 letterali + `ultima`) + 1 nella variabile `ultima`")

    def test_i_conteggi_del_gate_sono_dichiarati(self):
        js = _js()
        self.assertEqual(js.count("const SOGLIA_EUR"), 1, "la costante resta una sola")
        self.assertEqual(js.count("SOGLIA_EUR"), 2,
                         "1 nella `const` + 1 nella scala: il gate deve dichiarare 2")
        for vietata in ("const SOGLIA_SCALA", "const PASSI_PREZZO", "const SOGLIA_ZOOM"):
            self.assertEqual(js.count(vietata), 0, "costante duplicata: %s" % vietata)
        self.assertEqual(js.count("const PASSI_SCALA"), 1, "la famiglia 1-2-5 esiste una volta")


class TestCssScala(unittest.TestCase):
    def test_la_scala_non_ha_gradiente_ne_colori_di_giudizio(self):
        c = _css_raw()
        self.assertNotIn("linear-gradient", c,
                         "il gradiente verde/giallo/rosso e' un giudizio travestito")
        for tok in ("--buono", "--caro", "--sovrapprezzato", "--affare"):
            self.assertNotIn(tok, re.sub(r"/\*.*?\*/", "", c, flags=re.S))

    def test_le_etichette_stanno_al_pavimento_di_13px(self):
        c = _css_raw()
        m = re.search(r"\.scala-eti\s*\{[^}]*font-size:\s*([\d.]+)rem", c)
        self.assertIsNotNone(m, "manca .scala-eti con font-size")
        self.assertGreaterEqual(float(m.group(1)) * 16, 12.8)

    def test_i_segni_usano_il_token_esistente(self):
        c = _css_raw()
        m = re.search(r"\.scala-segno\s*\{([^}]*)\}", c)
        self.assertIsNotNone(m)
        self.assertIn("var(--in-linea)", m.group(1))

    def test_l_ancoraggio_delle_etichette_e_dichiarato(self):
        c = _css_raw()
        for cls in (".scala-eti.sx", ".scala-eti.dx"):
            self.assertIn(cls, c, "manca %s: le etichette d'estremo sbordano" % cls)

    def test_gli_estremi_si_ancorano_per_classe_non_per_posizione(self):
        """`first-of-type`/`last-of-type` NON distinguono i figli quando hanno classi diverse
        ma lo stesso tipo di elemento: sugli estremi delle tacche non scattava mai, e il
        numero «59,99 €» usciva dal riquadro (trovato guardando lo screenshot dell'app vera,
        non dal probe — che ora lo controlla). L'ancoraggio si dichiara nel markup."""
        c = _css_raw()
        self.assertNotIn(".scala-estremo:first-of-type", c, "l'ancoraggio non usa first-of-type")
        self.assertNotIn(".scala-estremo:last-of-type", c, "l'ancoraggio non usa last-of-type")
        for cls in (".scala-estremo-sx", ".scala-estremo-dx"):
            self.assertIn(cls, c, "manca %s" % cls)
            # nel markup la classe compare SENZA il punto (`class="... scala-estremo-sx"`)
            self.assertIn(cls[1:], _js(), "manca %s nel markup emesso da barraPrezzi" % cls)

    def test_una_tacca_collidente_perde_il_numero_non_la_tacca(self):
        """Due tacche interne vicine stampavano i numeri uno sopra l'altro. La regola:
        chi collide perde il NUMERO (font-size 0 nell'elemento), non la tacca."""
        js = _js()
        self.assertIn("senza-numero", js, "manca la regola del numero collidente")
        c = _css_raw()
        m = re.search(r"\.scala-tacca\.senza-numero\s*\{([^}]*)\}", c)
        self.assertIsNotNone(m, "manca la regola CSS .scala-tacca.senza-numero")
        self.assertIn("font-size:0", m.group(1).replace(" ", ""))


class TestScalaNelBrowser(unittest.TestCase):
    """Le regole CSS si ispezionano, il layout lo decide il browser: il probe apre
    l'artefatto vero a 320/360/390px, misura i rettangoli calcolati e ripete la misura
    due volte. Senza Brave o senza Node il test SI SALTA (non e' un rosso da aggiustare)."""

    @unittest.skipUnless(os.path.exists(BRAVE) and shutil.which("node"),
                         "serve node e Brave per il probe nel browser")
    def test_il_probe_della_scala_passa(self):
        r = subprocess.run(["node", "tests/probe_barra.js"], cwd=BASE,
                           capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0,
                         "il probe e' uscito non-zero:\n" + r.stdout + r.stderr[-800:])
        self.assertIn("PROBE OK", r.stdout, r.stdout)
        self.assertNotIn("NO  ", r.stdout, "almeno un controllo fallisce:\n" + r.stdout)


if __name__ == "__main__":
    unittest.main()
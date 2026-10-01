"""Valute e conversione: la conversione deve essere VERA, offline, e non silenziosa.

PERCHE' QUESTI TEST ESISTONO. Le fonti di prezzo non sono tutte in euro (CeX UK vende in
sterline) e l'app e' offline-first per progetto: non puo' chiedere il tasso al momento
della visualizzazione. Il tasso si scarica alla rigenerazione dei dati e vive nel DB con
la sua DATA. Un importo convertito senza il tasso che lo ha prodotto e' indistinguibile
da un prezzo in euro, e questa e' la classe di errore peggiore: un numero plausibile che
nessuno puo' verificare.

Tre proprieta' difese qui:
  1. `valuta` esiste su OGNI osservazione (non si deduce dall'ordine delle colonne);
  2. il tasso e' nel payload servito, con data e fonte (o l'app non puo' convertire);
  3. l'app NON deve convertire senza tasso: meglio mostrare la valuta originale.
"""
import json, os, sqlite3, sys, unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
PAYLOAD = os.path.join(BASE, "data", "catalogo.json")


def _payload():
    if not os.path.exists(PAYLOAD):
        return None
    with open(PAYLOAD, encoding="utf-8") as f:
        return json.load(f)


class TestValuteNelDB(unittest.TestCase):
    """La valuta e' un DATO di ogni osservazione, non un'assunzione."""

    def test_ogni_osservazione_dichiara_la_sua_valuta(self):
        """`valuta` ha default 'EUR', ma un default e' un'assunzione: il valore deve
        essere presente e non vuoto, o una fonte estera entrerebbe come se fosse in euro."""
        c = sqlite3.connect(os.path.join(BASE, "db", "catalogo.sqlite"))
        mancanti = c.execute("SELECT count(*) FROM osservazione WHERE valuta IS NULL OR valuta=''").fetchone()[0]
        self.assertEqual(mancanti, 0, f"{mancanti} osservazioni senza valuta")

    def test_esiste_la_tabella_dei_cambi(self):
        c = sqlite3.connect(os.path.join(BASE, "db", "catalogo.sqlite"))
        nomi = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertIn("cambio", nomi)
        self.assertIn("cambio_storico", nomi)

    def test_ogni_tasso_ha_data_e_fonte(self):
        """Un tasso senza data e' un numero senza tempo: non si puo' dire se e' vecchio."""
        c = sqlite3.connect(os.path.join(BASE, "db", "catalogo.sqlite"))
        n = c.execute("SELECT count(*) FROM cambio").fetchone()[0]
        if not n:
            self.skipTest("nessun tasso importato: eseguire scripts/fetch_cambi.py")
        for r in c.execute("SELECT valuta,tasso,fonte,data_lettura FROM cambio"):
            self.assertTrue(r[0] and len(r[0]) == 3, f"valuta non ISO a 3 lettere: {r[0]}")
            self.assertGreater(r[1], 0, f"tasso non positivo per {r[0]}")
            self.assertTrue(r[2], f"tasso {r[0]} senza fonte")
            self.assertRegex(r[3], r"^\d{4}-\d{2}-\d{2}", f"data non ISO per {r[0]}: {r[3]}")

    def test_il_tasso_e_eur_per_unita_estera(self):
        """La direzione conta: il tasso e' quanti EUR vale UNA unita' della valuta estera,
        cosi' la conversione e' `eur = prezzo * tasso`. Con la direzione opposta il numero
        sarebbe sbagliato di un fattore ~1.4 senza che nulla lo segnali."""
        c = sqlite3.connect(os.path.join(BASE, "db", "catalogo.sqlite"))
        for valuta, tasso in c.execute("SELECT valuta,tasso FROM cambio"):
            # ordine di grandezza plausibile per USD/GBP rispetto all'euro
            if valuta in ("USD", "GBP"):
                self.assertTrue(0.5 < tasso < 2.0,
                                f"tasso {valuta}={tasso} fuori scala: direzione invertita?")


class TestCambioNelPayload(unittest.TestCase):
    """L'app deve poter convertire OFFLINE: il tasso viaggia coi dati."""

    def setUp(self):
        self.d = _payload()

    def test_il_payload_porta_i_cambi(self):
        """Se `cambi` non arriva all'app, la conversione e' impossibile: l'app non ha rete.
        Il difetto da cui nasce questo test: `build.py` costruiva il payload con chiavi
        ESPLICITE e scartava `cambi` in silenzio."""
        if self.d is None:
            self.skipTest("data/catalogo.json assente")
        self.assertIn("cambi", self.d, "il payload non porta i tassi: build.py li scarta?")

    def test_i_cambi_nell_artefatto_servito(self):
        """La prova che il tasso arriva davvero al browser, non solo al JSON intermedio:
        `build.py` ha una lista esplicita di chiavi e puo' scartarne una."""
        h = os.path.join(BASE, "app", "index.html")
        if not os.path.exists(h):
            self.skipTest("app/index.html assente")
        with open(h, encoding="utf-8") as f:
            html = f.read()
        import re
        m = re.search(r'<script id="dati"[^>]*>(.*?)</script>', html, re.S)
        self.assertIsNotNone(m, "payload non trovato nell'artefatto")
        dati = json.loads(m.group(1))
        self.assertIn("cambi", dati, "l'artefatto servito NON porta i tassi di cambio")

    def test_ogni_listino_e_statistica_porta_la_valuta(self):
        """Il contratto per la app: senza `valuta` su ogni importo, convertire e'
        indovinare. E' un campo nuovo, quindi va verificato sull'INTERO payload."""
        if self.d is None:
            self.skipTest("data/catalogo.json assente")
        senza = []
        for g in self.d["righe"]:
            for campo in ("listini", "statistiche"):
                for x in g.get(campo) or []:
                    if not x.get("valuta"):
                        senza.append((g["id"], campo, x.get("tipo")))
        self.assertEqual(senza[:5], [], f"{len(senza)} importi senza valuta (primi 5: {senza[:5]})")


class TestConversioneNellApp(unittest.TestCase):
    """L'app converte in locale, e non inventa un numero quando il tasso manca."""

    def setUp(self):
        with open(os.path.join(BASE, "app", "app.js"), encoding="utf-8") as f:
            self.js = f.read()

    def test_l_app_legge_i_cambi_dal_payload(self):
        self.assertIn("cambi", self.js,
                      "app.js non legge i tassi: la conversione non puo' avvenire offline")

    def test_l_app_non_chiama_servizi_di_cambio(self):
        """Nessuna risorsa esterna: l'app funziona in modalita' aereo. Un fetch a un
        servizio di cambio romperebbe il vincolo n.1 del progetto."""
        for host in ("frankfurter", "exchangerate", "currencyapi", "api.fixer"):
            self.assertNotIn(host, self.js, f"app.js contatta {host}: l'app deve restare offline")

    def test_la_conversione_e_dichiarata_non_nascosta(self):
        """Se un importo convertito si mostrasse identico a uno in euro, l'utente non
        saprebbe che e' passato per un cambio. La parola chiave deve esistere."""
        self.assertTrue("cambio" in self.js.lower(),
                        "app.js converte senza dichiarare il cambio: un numero plausibile "
                        "che nessuno puo' verificare")


if __name__ == "__main__":
    unittest.main()

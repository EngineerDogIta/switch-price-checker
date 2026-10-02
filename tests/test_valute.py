"""Valute e conversione: la conversione deve essere VERA, offline, e non silenziosa.

PERCHE' QUESTI TEST ESISTONO. Le fonti di prezzo non sono tutte in euro (CeX UK vende in
sterline) e l'app e' offline-first per progetto: non puo' chiedere il tasso al momento
della visualizzazione. Il tasso si scarica alla rigenerazione dei dati e vive nel canonico
(`data/canonico/riferimenti.json`) con la sua DATA. Un importo convertito senza il tasso
che lo ha prodotto e' indistinguibile da un prezzo in euro, e questa e' la classe di
errore peggiore: un numero plausibile che nessuno puo' verificare.

Tre proprieta' difese qui:
  1. `valuta` esiste su OGNI osservazione (non si deduce dall'ordine dei campi);
  2. il tasso e' nel payload servito, con data e fonte (o l'app non puo' convertire);
  3. l'app NON deve convertire senza tasso: meglio mostrare la valuta originale.
"""
import json, os, sys, unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
PAYLOAD = os.path.join(BASE, "data", "catalogo.json")
DOMINIO = os.path.join(BASE, "data", "canonico")


def _payload():
    if not os.path.exists(PAYLOAD):
        return None
    with open(PAYLOAD, encoding="utf-8") as f:
        return json.load(f)


def _riferimenti():
    p = os.path.join(DOMINIO, "riferimenti.json")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


@unittest.skipUnless(os.path.exists(os.path.join(DOMINIO, "riferimenti.json")),
                     "data/canonico/ assente (il canonico e' versionato)")
class TestValuteNelCanonico(unittest.TestCase):
    """La valuta e' un DATO di ogni osservazione, non un'assunzione."""

    def test_ogni_osservazione_dichiara_la_sua_valuta(self):
        """`valuta` ha default 'EUR', ma un default e' un'assunzione: il valore deve
        essere presente e non vuoto, o una fonte estera entrerebbe come se fosse in euro."""
        corr = json.load(open(os.path.join(DOMINIO, "prezzi", "prezzi_corrente.json"),
                              encoding="utf-8"))
        mancanti = sum(1 for oss in corr.values() for o in oss
                       if not (o.get("valuta") or "").strip())
        self.assertEqual(mancanti, 0, f"{mancanti} osservazioni senza valuta")

    def test_esistono_i_cambi_nel_canonico(self):
        """I tassi vivono in `riferimenti.json` (erano la tabella `cambio`)."""
        rif = _riferimenti()
        self.assertIn("cambio", rif, "riferimenti.json senza la sezione `cambio`")

    def test_ogni_tasso_ha_data_e_fonte(self):
        """Un tasso senza data e' un numero senza tempo: non si puo' dire se e' vecchio."""
        cambi = _riferimenti()["cambio"]
        if not cambi:
            self.skipTest("nessun tasso importato: eseguire scripts/fetch_cambi.py")
        for valuta, x in cambi.items():
            self.assertTrue(valuta and len(valuta) == 3, f"valuta non ISO a 3 lettere: {valuta}")
            self.assertGreater(x["tasso"], 0, f"tasso non positivo per {valuta}")
            self.assertTrue(x.get("fonte"), f"tasso {valuta} senza fonte")
            self.assertRegex(x["data_lettura"], r"^\d{4}-\d{2}-\d{2}",
                             f"data non ISO per {valuta}: {x['data_lettura']}")

    def test_il_tasso_e_eur_per_unita_estera(self):
        """La direzione conta: il tasso e' quanti EUR vale UNA unita' della valuta estera,
        cosi' la conversione e' `eur = prezzo * tasso`. Con la direzione opposta il numero
        sarebbe sbagliato di un fattore ~1.4 senza che nulla lo segnali."""
        for valuta, x in _riferimenti()["cambio"].items():
            # ordine di grandezza plausibile per USD/GBP rispetto all'euro
            if valuta in ("USD", "GBP"):
                self.assertTrue(0.5 < x["tasso"] < 2.0,
                                f"tasso {valuta}={x['tasso']} fuori scala: direzione invertita?")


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

    def test_la_nota_del_cambio_non_dice_del_letto_il(self):
        """IL DIFETTO: la nota del cambio usava `dataLettura()`, che rende «letto il
        30/09/2026» — la forma della data di LETTURA di un prezzo. Concatenata a «del»
        produceva «cambio 1,1701 del letto il 30/09/2026», un testo che non vuol dire
        nulla. Nessun test lo copriva perche' il percorso si attiva solo con un prezzo
        NON in euro, e i prezzi in GBP sono arrivati con CeX UK il 2026-10-02: il primo
        prezzo estero del catalogo ha rivelato il difetto (e anche un overflow a 502px).

        Qui si ESEGUE `importo()` in Node su un prezzo in GBP e si guarda l'HTML: un
        test che ispeziona il sorgente non morderebbe, perche' le due funzioni esistono
        entrambe e la differenza e' QUALE viene chiamata.
        """
        import json as _json
        import subprocess
        # `importo` usa `CAMBI` e `dataBreve`; `CAMBI` sta ACCANTO a `eur` (i tassi
        # vivono con la funzione che li applica), quindi si prende anche quel blocco.
        corpo = self._blocco("function importo")
        self.assertIn("dataBreve", corpo, "l'importo ha smesso di usare `dataBreve`: "
                      "e' la correzione del difetto, non un dettaglio")
        script = """
%s
function dataBreve(iso) {
  const p = String(iso || "").split("-");
  return p.length === 3 ? `${p[2]}/${p[1]}/${p[0]}` : String(iso || "");
}
%s
const CAMBI = %s;
function dataLettura(s) {
  const d = s && (s.data != null ? s.data : s.data_lettura);
  const p = String(d || "").split("-");
  return p.length === 3 ? `letto il ${p[2]}/${p[1]}/${p[0]}` : "";
}
console.log(importo({valore: 25.0, valuta: "GBP"}));
""" % ("function eur(v) { return v == null ? \"\\u2014\" : v.toFixed(2).replace(\".\", \",\") + \" \\u20ac\"; }",
       corpo,
       _json.dumps({"GBP": {"tasso": 1.170097, "data": "2026-09-30"}, "USD": {}}))
        r = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-400:])
        html = r.stdout.strip()
        self.assertIn("25,00 GBP", html, "l'importo estero non e' nella sua valuta")
        self.assertIn("cambio 1,1701 del 30/09/2026", html,
                      f"la nota del cambio non nomina la data del tasso: {html!r}")
        self.assertNotIn("letto il", html,
                         f"la nota del cambio usa la forma della data di LETTURA: {html!r}")

    def _blocco(self, inizio):
        """Il testo di una funzione top-level di `app.js`, per eseguirla in Node."""
        import re as _re
        m = _re.search(_re.escape(inizio) + r".*?\n\}", self.js, _re.S)
        if not m:
            self.fail(f"in app.js non trovo {inizio!r}")
        return m.group(0)


if __name__ == "__main__":
    unittest.main()

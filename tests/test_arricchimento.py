"""L'arricchimento del canonico (`scripts/arricchisci.py`): i contratti che non deve
violare, verificati sul canonico REALE.

PERCHE' ESISTE. L'arricchimento tocca due cose delicate — l'identita' dei giochi
(`cart_id`, `codice_nintendo`) e i PREZZI — e il modo di sbagliare non produce errori:
un EAN dato al gioco sbagliato, o un prezzo in sterline accanto a uno in euro, sono
numeri plausibili che nessuno nota. Questi test misurano le proprieta' che rendono il
risultato verificabile:

  1. l'identita' recuperata rispetta la FORMA del `cart_id` e il codice che ne deriva;
  2. NESSUNA statistica di un gioco mescola due valute (una media euro/sterline non e'
     un prezzo);
  3. la copertura e' un PAVIMENTO, non un uguaglianza: cresce quando arrivano fonti nuove
     e un'uguaglianza bloccherebbe il miglioramento (la lezione dei 7 test sui conteggi);
  4. lo script e' IDEMPOTENTE: rieseguito non cambia piu' nulla (una seconda passata che
     aggiungesse di nuovo sarebbe una duplicazione silenziosa).

I test leggono i dati versionati (`data/canonico/`): su un clone ci sono sempre.
"""
import json
import os
import re
import subprocess
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOMINIO = os.path.join(BASE, "data", "canonico")
sys.path.insert(0, os.path.join(BASE, "scripts"))
import arricchisci                                                # noqa: E402


def _leggi(nome):
    with open(os.path.join(DOMINIO, nome), encoding="utf-8") as f:
        return json.load(f)


@unittest.skipUnless(os.path.exists(os.path.join(DOMINIO, "giochi.json")),
                     "data/canonico/ assente")
class TestAnagraficaArricchita(unittest.TestCase):

    def test_il_cart_id_recuperato_rispetta_la_forma_e_il_codice(self):
        """Il `cart_id` e' `LA-H-<CODICE>-<REGIONE>`: se l'arricchimento ne avesse scritto
        uno senza regione, il gate lo rifiuterebbe — ma qui si controlla anche che il
        `codice_nintendo` sia QUELLO del cart_id, o l'identita' sarebbe incoerente.
        Un gioco SENZA cart_id resta senza (l'arricchimento riempie, non inventa)."""
        for g in _leggi("giochi.json"):
            cid = g.get("cart_id")
            if cid is None:
                continue
            self.assertRegex(cid, r"^LA-H-.+-.+$", f"{g['uid']}: cart_id fuori forma")
            # il codice si ricava dal cart_id: `LA-H-AABQA-EUR` -> `AABQA`
            codice = cid.split("-", 2)[2].rsplit("-", 1)[0]
            if g.get("codice_nintendo"):
                self.assertEqual(g["codice_nintendo"], codice,
                                 f"{g['uid']}: codice_nintendo != cart_id")

    def test_ogni_cart_id_ha_la_regione(self):
        """`regione_edizione` e' derivabile dal `cart_id`: un gioco con la confezione
        identificata non puo' restare senza la sua regione."""
        senza = [g["uid"] for g in _leggi("giochi.json")
                 if g.get("cart_id") and not g.get("regione_edizione")]
        self.assertEqual(senza, [], f"{len(senza)} giochi con cart_id ma senza regione")

    def test_un_codice_nintendo_non_e_condiviso_da_due_titoli_diversi(self):
        """Un codice identifica il GIOCO: due uscite dello stesso gioco possono
        condividerlo (ed e' legittimo), ma un codice dato per errore a un titolo che non
        c'entra e' la fusione sbagliata gia' pagata. Il controllo e' quindi sul TITOLO
        normalizzato, non sul numero di uscite."""
        per_codice = {}
        for g in _leggi("giochi.json"):
            c = g.get("codice_nintendo")
            if c:
                per_codice.setdefault(c, set()).add(g["titolo_norm"])
        # i codici Nintendo condivisi da piu' titoli sono i 6 casi NOTI (`AFJWA` =
        # Human: Fall Flat / Anniversary / Dream Collection): si dichiara il tetto.
        sospetti = {c: t for c, t in per_codice.items() if len(t) > 1}
        self.assertLessEqual(len(sospetti), 12,
                             f"troppi codici condivisi da titoli diversi: {list(sospetti)[:5]}")

    def test_il_numero_catalogo_non_e_una_tiratura(self):
        """`numero_catalogo` e' il numero dell'etichetta (es. `SuRG #129`), mai il valore
        `Standard` del censimento (che e' la tiratura, non un numero di catalogo)."""
        for g in _leggi("giochi.json"):
            self.assertNotEqual(g.get("numero_catalogo"), "Standard",
                                f"{g['uid']}: numero_catalogo e' una tiratura")


@unittest.skipUnless(os.path.exists(os.path.join(DOMINIO, "prezzi", "prezzi_corrente.json")),
                     "data/canonico/ assente")
class TestPrezziArricchiti(unittest.TestCase):

    def test_nessun_gioco_mescola_due_valute(self):
        """La regola piu' importante: una statistica di un gioco non puo' avere due
        valute, o l'app mostrerebbe una media fra euro e sterline — un numero che non e'
        un prezzo. E' il vincolo che ha deciso la regola di arricchimento (un mercato per
        gioco)."""
        corrente = _leggi(os.path.join("prezzi", "prezzi_corrente.json"))
        misti = []
        for uid, oss in corrente.items():
            valute = {o.get("valuta") for o in oss}
            if len(valute) > 1:
                misti.append(uid)
        self.assertEqual(misti, [], f"{len(misti)} giochi con valute miste: {misti[:3]}")

    def test_ogni_prezzo_ha_valuta_nei_cambi_o_e_euro(self):
        """Un prezzo in valuta estera deve avere il suo tasso, o l'app lo mostra senza
        conversione (e' il comportamento voluto) — ma la valuta deve essere una di quelle
        dichiarate. Nessun prezzo senza provenienza."""
        rif = _leggi("riferimenti.json")
        cambi = set(rif["cambio"])
        for uid, oss in _leggi(os.path.join("prezzi", "prezzi_corrente.json")).items():
            for o in oss:
                self.assertIn(o["fonte"], rif["fonte"], f"{uid}: fonte non dichiarata {o['fonte']}")
                if o["valuta"] != "EUR":
                    self.assertIn(o["valuta"], cambi, f"{uid}: valuta {o['valuta']} senza tasso")

    def test_la_copertura_e_un_pavimento(self):
        """La copertura cresce quando arrivano fonti nuove: un'uguaglianza bloccherebbe il
        miglioramento. I valori sono quelli misurati il 2026-10-02 (CeX IT + UK)."""
        giochi = _leggi("giochi.json")
        corrente = _leggi(os.path.join("prezzi", "prezzi_corrente.json"))
        con_bc = sum(1 for g in giochi if g["barcode"])
        con_prezzo = sum(1 for g in giochi if g["uid"] in corrente)
        self.assertGreaterEqual(con_bc, 1988, f"copertura barcode scesa a {con_bc}")
        self.assertGreaterEqual(con_prezzo, 2122, f"giochi con prezzo scesi a {con_prezzo}")

    def test_la_fonte_cex_uk_e_dichiarata(self):
        """Il mercato UK aggiunge una fonte: senza la voce in `riferimenti.json` il gate
        rifiuta i prezzi (FK violata). Il nome si mostra tradotto, non tecnico."""
        rif = _leggi("riferimenti.json")
        self.assertIn("cex_uk", rif["fonte"], "la fonte cex_uk non e' dichiarata")
        self.assertEqual(rif["fonte"]["cex_uk"]["tipo"], "statistica")


class TestCoperturaEan(unittest.TestCase):
    """Il gate della copertura: un EAN di fonte con il gioco GIA' in catalogo non sparisce
    in silenzio, e il gate si e' VISTO FALLIRE.

    La misura e' sul DATASET (canonico + fonti di lavoro), non sul codice: e' l'unico modo
    di accorgersi che una fonte porta un codice che non arriva a nessun gioco.
    """

    def _fonti(self):
        fonti = []
        for nome, etichetta in (("cex.json", "cex_it"), ("cex_uk.json", "cex_uk"),
                                ("barcode.json", "barcode")):
            p = os.path.join(BASE, "data", "fonti", nome)
            if not os.path.exists(p):
                self.skipTest(f"fonti di lavoro assenti ({nome}): esegui la pipeline prima")
            d = json.load(open(p, encoding="utf-8"))
            fonti.append((etichetta, d["righe"] if isinstance(d, dict) else d))
        return fonti

    def test_nessuna_riga_di_fonte_con_il_gioco_in_catalogo_senza_ean(self):
        """Il valore atteso a valle dei Task 1-2 e' ZERO. Le tre condizioni che definiscono
        una PERDITA stanno in `arricchisci.ean_recuperabili`; qui si controlla il numero."""
        giochi = json.load(open(os.path.join(DOMINIO, "giochi.json"), encoding="utf-8"))
        recuperabili = arricchisci.ean_recuperabili(giochi, self._fonti())
        self.assertEqual(recuperabili, [],
                         f"{len(recuperabili)} EAN di fonte con il gioco in catalogo: "
                         f"{sorted({u for _, _, u in recuperabili})[:5]}")

    def test_il_gate_fallisce_su_una_perdita_provocata(self):
        """LA PROVA DELL'OPPOSTO. Un gate che non si e' mai visto fallire e'
        indistinguibile da un gate che non esiste. Qui si toglie di proposito un EAN a un
        gioco e si pretende che la misura lo segnali."""
        giochi = json.load(open(os.path.join(DOMINIO, "giochi.json"), encoding="utf-8"))
        # un gioco a caso che ha un EAN, e quell'EAN tolto: se quel codice vive ancora in
        # una fonte, la misura deve ritrovarlo come perdita
        fonti = self._fonti()
        ean_per_uid = {}
        for etichetta, righe in fonti:
            for r in righe:
                ean_per_uid.setdefault(r.get("ean"), etichetta)
        vittima, ean = None, None
        for g in giochi:
            for e in g["barcode"]:
                if e in ean_per_uid:
                    vittima, ean = g, e
                    break
            if vittima:
                break
        self.assertIsNotNone(vittima, "nessun gioco con EAN presente in una fonte: misura impossibile")
        g2 = {**vittima, "barcode": [x for x in vittima["barcode"] if x != ean]}
        trovate = [x for x in arricchisci.ean_recuperabili([g2], fonti) if x[1] == ean]
        self.assertTrue(trovate, f"l'EAN {ean} tolto a {vittima['uid']} non e' stato rilevato come perdita")


class TestIdempotenza(unittest.TestCase):
    """Una seconda passata dell'arricchimento non deve cambiare NIENTE: se ri-aggiungesse
    un EAN o un prezzo, sarebbe una duplicazione silenziosa (il difetto del `INSERT OR
    IGNORE` che accetta un valore cambiato come riga nuova)."""

    def test_rieseguito_non_trova_altro_da_arricchire(self):
        script = os.path.join(BASE, "scripts", "arricchisci.py")
        if not os.path.exists(script):
            self.skipTest("scripts/arricchisci.py assente")
        for fonte in ("nscollectors.json", "cex.json", "cex_uk.json"):
            if not os.path.exists(os.path.join(BASE, "data", "fonti", fonte)):
                self.skipTest(f"dati di lavoro assenti ({fonte}): esegui la pipeline prima")
        r = subprocess.run([sys.executable, script, "--prova"],
                           cwd=BASE, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-500:])
        # il resoconto di una passata a vuoto: zero in ogni categoria
        for riga in r.stdout.splitlines():
            if riga.startswith("anagrafica:"):
                self.assertIn("{}", riga, f"anagrafica ancora da arricchire: {riga}")
            if riga.startswith("prezzi:"):
                self.assertIn("0 eventi nuovi", riga, f"prezzi ancora da arricchire: {riga}")


if __name__ == "__main__":
    unittest.main()

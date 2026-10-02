# tests/test_riepilogo.py
"""Riepilogo prezzi: due blocchi direzionali (acquisto / ritiro) al posto della
tabella per fonte. Una funzione PURA, eseguita con Node come `riferimentiPrezzo`.

PERCHE' IL LISTINO E' FUORI DALLA MEDIA. E' un prezzo di LANCIO (chiesto, non pagato
oggi) ed e' sempre >= del minimo d'acquisto (misurato: 0 casi sopra su 1138). Tenerlo
dentro gonfierebbe la media verso il listino. Decide il piano
`docs/plans/rivalutazione-ritiro-acquisto.md`.

PERCHE' `n` NON E' UN PESO. `n` misura cose diverse — offerte eShop (Deku), copie
retail (CeX), annunci privati (Vinted) — e vale 0 in 991 righe CeX: usarlo come peso
azzererebbe osservazioni valide. Resta solo confidenza nel dettaglio.
"""
import json
import os
import re
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comuni import js as _js_raw, FRASI_VIETATE_NEL_TESTO
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INIZIO = "=== riepilogoPrezzi: inizio"
FINE = "=== riepilogoPrezzi: fine ==="


def _js():
    return _js_raw()


def _blocco_const(js, marker):
    """Una costante: da `marker` al primo `};` (oggetto) o `;` (array/scalare)."""
    i = js.index(marker)
    if "= {" in js[i:i + 80]:
        j = js.index("};", i) + 2
    else:
        j = js.index(";", i) + 1
    return js[i:j]


def _funzione_riepilogo():
    """Il corpo fra i due marcatori: PESI_PREZZO + mediaPesata + riepilogoPrezzi."""
    js = _js()
    if INIZIO not in js or FINE not in js:
        raise AssertionError("app/app.js: mancano i marcatori di riepilogoPrezzi")
    corpo = js.split(INIZIO, 1)[1]
    corpo = corpo.split("*/", 1)[1] if "*/" in corpo else corpo
    return corpo.split(FINE, 1)[0].rsplit("/*", 1)[0]


def _node(codice, entrata=None):
    r = subprocess.run(["node", "-e", codice], input=entrata,
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise AssertionError("node ha fallito:\n" + r.stderr)
    return r.stdout.strip()


def _rie(g):
    """Esegue `riepilogoPrezzi` su un gioco finto e restituisce il risultato."""
    return _rie_molti([g])[0]


def _rie_molti(giochi):
    """Esegue `riepilogoPrezzi` su una lista di giochi con UNA sola chiamata Node.

    Una chiamata per gioco (2919 processi Node per il contratto dati) impiega minuti:
    qui si passa l'array intero e si mappa dentro Node, cosi' la suite resta veloce.
    """
    js = _js()
    pezzi = [
        _blocco_const(js, "const ETICHETTE_PREZZO"),
        _blocco_const(js, "const TIPI_RITIRO"),
        _blocco_const(js, "const TIPI_ACQUISTO"),
        _funzione_riepilogo(),
    ]
    script = ("\n".join(pezzi)
              + "\nconst gs = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
              + "\nconsole.log(JSON.stringify(gs.map(riepilogoPrezzi)));")
    return json.loads(_node(script, entrata=json.dumps(giochi)))


def _stat(tipo, valore, n=1, valuta="EUR", fonte="cex_it", data="2026-09-30"):
    return {"tipo": tipo, "valore": valore, "valuta": valuta, "n": n,
            "fonte": fonte, "data_lettura": data}


GIOCO = {
    "ancora": 29.90, "ancora_n_listini": 1, "ancora_incerta": False,
    "listini": [{"tipo": "listino_fisico", "valore": 29.90, "valuta": "EUR",
                 "fonte": "deku_deals", "data_lettura": "2026-09-22"}],
    "statistiche": [
        _stat("minimo_negozio_oggi", 29.90, n=3, fonte="deku_deals", data="2026-09-22"),
        _stat("usato_negozio", 22.00, n=8),
        _stat("usato_mediano", 15.00, n=16, fonte="vinted_switch_deals"),
        _stat("acquisto_contanti", 11.00, n=8),
        _stat("permuta", 14.00, n=8),
    ],
}


class TestMappatura(unittest.TestCase):
    def test_acquisto_usa_solo_i_tipi_di_acquisto(self):
        r = _rie(GIOCO)
        tipi = {f["tipo"] for f in r["acquisto"]["fonti"]}
        self.assertEqual(tipi, {"minimo_negozio_oggi", "usato_negozio", "usato_mediano"})
        self.assertNotIn("acquisto_contanti", tipi)
        self.assertNotIn("permuta", tipi)

    def test_ritiro_usa_solo_i_tipi_di_ritiro(self):
        r = _rie(GIOCO)
        tipi = {f["tipo"] for f in r["vendita"]["fonti"]}
        self.assertEqual(tipi, {"acquisto_contanti", "permuta"})

    def test_la_media_e_pesata_per_tipo(self):
        """Minecraft: usato 22,00 x1,5 + minimo 29,90 x1,0 + vinted 15,00 x1,0
        = 77,90 / 3,5 = 22,257... -> 22,26."""
        r = _rie(GIOCO)
        self.assertAlmostEqual(r["acquisto"]["media"], 22.26, places=2)

    def test_la_media_di_ritiro_pesa_il_contante(self):
        """Contanti 11,00 x1,5 + permuta 14,00 x1,0 = 30,50 / 2,5 = 12,20."""
        r = _rie(GIOCO)
        self.assertAlmostEqual(r["vendita"]["media"], 12.20, places=2)

    def test_minimo_e_massimo_sono_semplici(self):
        r = _rie(GIOCO)
        self.assertEqual(r["acquisto"]["minimo"], 15.00)
        self.assertEqual(r["vendita"]["minimo"], 11.00)
        self.assertEqual(r["vendita"]["massimo"], 14.00)


class TestListino(unittest.TestCase):
    def test_il_listino_e_una_cella_e_non_entra_nella_media(self):
        """La media d'acquisto con e senza listino e' la stessa: il listino non pesa."""
        senza = dict(GIOCO, listini=[])
        r1, r2 = _rie(GIOCO), _rie(senza)
        self.assertEqual(r1["acquisto"]["media"], r2["acquisto"]["media"])
        self.assertEqual(r1["acquisto"]["listino"], 29.90)

    def test_listino_digitale_non_diventa_listino(self):
        g = dict(GIOCO, listini=[{"tipo": "listino_digitale", "valore": 24.99,
                                  "valuta": "EUR", "fonte": "deku_deals",
                                  "data_lettura": "2026-09-22"}])
        r = _rie(g)
        self.assertIsNone(r["acquisto"]["listino"])
        self.assertIn(r["acquisto"]["media"], (22.26,))

    def test_solo_listino_senza_statistiche(self):
        g = dict(GIOCO, statistiche=[])
        r = _rie(g)
        self.assertFalse(r["acquisto"]["esiste"])
        self.assertIsNone(r["acquisto"]["media"])
        self.assertEqual(r["acquisto"]["listino"], 29.90)


class TestDedupEValute(unittest.TestCase):
    def test_valori_uguali_contano_una_volta(self):
        """Minimo 22,00 (w1,0) e usato 22,00 (w1,5) sono una informazione sola: fra i
        due pesi vince 1,5, quindi la media con Vinted 15,00 (w1,0) e'
        (22*1,5 + 15*1,0) / 2,5 = 19,20. SENZA dedup sarebbe
        (22*1,5 + 22*1,0 + 15*1,0) / 3,5 = 20,00: il test cade se il dedup sparisce."""
        g = dict(GIOCO, statistiche=[
            _stat("minimo_negozio_oggi", 22.00, fonte="deku_deals"),
            _stat("usato_negozio", 22.00),
            _stat("usato_mediano", 15.00, fonte="vinted_switch_deals"),
        ])
        r = _rie(g)
        self.assertAlmostEqual(r["acquisto"]["media"], 19.20, places=2)

    def test_valuta_mista_sopprime_la_media(self):
        g = dict(GIOCO, statistiche=[
            _stat("usato_negozio", 22.00, valuta="EUR"),
            _stat("minimo_negozio_oggi", 25.00, valuta="USD", fonte="deku_deals"),
        ])
        r = _rie(g)
        self.assertTrue(r["acquisto"]["valute_miste"])
        self.assertIsNone(r["acquisto"]["media"])
        self.assertIsNone(r["acquisto"]["minimo"],
                          "con valute miste min/max confrontano grandezze non omogenee")
        self.assertIsNone(r["acquisto"]["massimo"])

    def test_valuta_mista_e_per_blocco_non_globale(self):
        """Il mescolamento di valute e' una proprieta' del SINGOLO blocco: un ritiro in
        USD non deve azzerare la media d'acquisto, che resta in EUR."""
        g = dict(GIOCO, statistiche=[
            _stat("usato_negozio", 22.00, valuta="EUR"),
            _stat("minimo_negozio_oggi", 20.00, valuta="EUR", fonte="deku_deals"),
            _stat("acquisto_contanti", 11.00, valuta="USD"),
            _stat("permuta", 14.00, valuta="EUR"),
        ])
        r = _rie(g)
        self.assertFalse(r["acquisto"]["valute_miste"], "l'acquisto e' tutto EUR")
        self.assertAlmostEqual(r["acquisto"]["media"], 21.20, places=2)
        self.assertTrue(r["vendita"]["valute_miste"], "il ritiro mescola USD ed EUR")
        self.assertIsNone(r["vendita"]["media"])


class TestCoperturaEAssenza(unittest.TestCase):
    def test_fonte_singola_media_uguale_al_valore(self):
        g = dict(GIOCO, statistiche=[_stat("usato_negozio", 22.00)])
        r = _rie(g)
        self.assertEqual(r["acquisto"]["n_fonti"], 1)
        self.assertEqual(r["acquisto"]["media"], 22.00)

    def test_nessuna_fonte_non_esiste(self):
        r = _rie(dict(GIOCO, statistiche=[]))
        for b in ("acquisto", "vendita"):
            self.assertFalse(r[b]["esiste"])
            self.assertEqual(r[b]["n_fonti"], 0)
            self.assertIsNone(r[b]["minimo"])
            self.assertIsNone(r[b]["media"])

    def test_il_massimo_esiste_solo_per_il_ritiro(self):
        r = _rie(GIOCO)
        self.assertIsNone(r["acquisto"]["massimo"])
        self.assertIsNotNone(r["vendita"]["massimo"])

    def test_valore_nullo_non_entra(self):
        g = dict(GIOCO, statistiche=[_stat("usato_negozio", None),
                                     _stat("usato_mediano", 15.00)])
        r = _rie(g)
        self.assertEqual(r["acquisto"]["n_fonti"], 1)
        self.assertEqual(r["acquisto"]["media"], 15.00)

    def test_ogni_fonte_porta_fonte_data_e_n(self):
        """Regola del progetto: mai un numero senza provenienza. Vale in forma
        aggregata: ogni voce di `fonti[]` ha fonte, data e n."""
        for b in ("acquisto", "vendita"):
            for f in _rie(GIOCO)[b]["fonti"]:
                self.assertTrue(f["fonte"], f"voce senza fonte: {f}")
                self.assertTrue(f["data_lettura"], f"voce senza data: {f}")
                self.assertIn("n", f)


class TestTono(unittest.TestCase):
    def test_le_etichette_non_hanno_tono_prescrittivo(self):
        for b in ("acquisto", "vendita"):
            for f in _rie(GIOCO)[b]["fonti"]:
                bassa = f["etichetta"].lower()
                for v in FRASI_VIETATE_NEL_TESTO:
                    self.assertNotIn(v, bassa, f"tono inappropriato: {f['etichetta']!r}")


class TestMutazione(unittest.TestCase):
    """Il rimedio deve MORIRE se lo si rimuove: se il filtro dei tipi sparisse, i
    prezzi di ritiro entrerebbero nella media d'acquisto e il test lo deve vedere."""

    def _con_mutazione(self, vecchio, nuovo):
        js = _js()
        assert js.count(vecchio) == 1, f"frammento non unico: {vecchio[:60]!r}"
        mutato = js.replace(vecchio, nuovo)
        pezzi = [
            _blocco_const(mutato, "const ETICHETTE_PREZZO"),
            _blocco_const(mutato, "const TIPI_RITIRO"),
            _blocco_const(mutato, "const TIPI_ACQUISTO"),
            _funzione_riepilogo_su(mutato),
        ]
        script = ("\n".join(pezzi)
                  + "\nconst g = %s;" % json.dumps(GIOCO)
                  + "\nconsole.log(JSON.stringify(riepilogoPrezzi(g)));")
        return json.loads(_node(script))

    def test_senza_filtro_i_ritiri_entrano_nell_acquisto(self):
        r = self._con_mutazione(
            "if (TIPI_ACQUISTO.indexOf(s.tipo) >= 0) acq.push(s);",
            "if (s.tipo !== 'listino_fisico') acq.push(s);")
        tipi = {f["tipo"] for f in r["acquisto"]["fonti"]}
        self.assertIn("permuta", tipi,
                      "la mutazione non e' stata rilevata: il test non prova nulla")


def _funzione_riepilogo_su(js):
    corpo = js.split(INIZIO, 1)[1]
    corpo = corpo.split("*/", 1)[1] if "*/" in corpo else corpo
    return corpo.split(FINE, 1)[0].rsplit("/*", 1)[0]


class TestContrattoDati(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p = os.path.join(BASE, "data", "catalogo.json")
        if not os.path.exists(p):
            raise unittest.SkipTest("data/catalogo.json assente: esegui la pipeline")
        with open(p, encoding="utf-8") as f:
            cls.cat = json.load(f)["righe"]

    def test_copertura_almeno_1497_giochi_hanno_un_prezzo_di_acquisto(self):
        r = _rie_molti(self.cat)
        con_acq = sum(1 for x in r if x["acquisto"]["esiste"])
        self.assertGreaterEqual(con_acq, 1497, "giochi con un prezzo d'acquisto")

    def test_il_ritiro_e_sempre_una_coppia(self):
        """Contanti e permuta arrivano in coppia dalla stessa fonte: 0 o 2 fonti."""
        conteggi = {}
        for g in self.cat:
            n = sum(1 for s in (g.get("statistiche") or [])
                    if s["tipo"] in ("acquisto_contanti", "permuta") and s.get("valore") is not None)
            conteggi[n] = conteggi.get(n, 0) + 1
        self.assertEqual(conteggi.get(1, 0), 0, "un solo prezzo di ritiro su un gioco")

    def test_il_minimo_non_supera_il_listino(self):
        """Invariante gia' nota: il listino e' sempre >= del minimo d'acquisto.
        L'assert e' sull'INTERA lista (`casi`), non su `casi[:3]`: con uno slice il
        test resterebbe verde se a rompersi fosse un gioco oltre i primi tre.

        DAL 2026-10-02 (CeX UK) alcuni giochi hanno statistiche d'acquisto di DUE valute
        (EUR dall'IT e GBP dal Regno Unito): li' `minimo` e' `None` perche' la media
        mista non si calcola (`valute_miste`). Un `None` non e' «minimo sopra il
        listino»: si escludono quei giochi, ed e' il criterio dichiarato nel codice.
        """
        r = _rie_molti(self.cat)
        casi = [g["titolo"] for g, x in zip(self.cat, r)
                if x["acquisto"]["esiste"] and x["acquisto"]["listino"] is not None
                and x["acquisto"]["minimo"] is not None
                and x["acquisto"]["minimo"] > x["acquisto"]["listino"]]
        self.assertEqual(casi, [], f"{len(casi)} giochi con minimo sopra il listino: {casi[:3]}")
        # I blocchi misti sono un SEGNALE, non un guasto tollerato: la regola di
        # arricchimento sceglie il mercato EUR (cex_it) per ogni tipo e usa il Regno
        # Unito (GBP) solo per RIEMPIRE un buco, quindi un blocco con due valute non
        # deve esistere. Se comparisse, la regola di preferenza sarebbe saltata.
        misti = sum(1 for x in r if x["acquisto"]["valute_miste"] or x["vendita"]["valute_miste"])
        self.assertEqual(misti, 0, f"blocchi a valuta mista (la preferenza EUR e' saltata): {misti}")


if __name__ == "__main__":
    unittest.main()

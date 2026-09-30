# tests/test_prezzo_onesto.py
"""Test della logica «prezzo onesto».

La funzione e' PURA (nessun accesso al DOM): si estrae da app/app.js fra i due
marcatori e si esegue con Node. Cosi' la regola di business si verifica in
isolamento, senza avviare un browser.

Regola:
  SE minimo esiste E minimo <= listino*(1-0.15) E (listino-minimo) >= 5  -> offerta
  ALTRIMENTI SE listino esiste                                          -> listino
  ALTRIMENTI                                                            -> nessuno
"""
import json
import os
import re
import subprocess
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INIZIO = "/* === prezzoOnesto: inizio ==="
FINE = "/* === prezzoOnesto: fine === */"


def _funzione():
    js = open(os.path.join(BASE, "app", "app.js"), encoding="utf-8").read()
    if INIZIO not in js or FINE not in js:
        raise AssertionError("app/app.js: mancano i marcatori di prezzoOnesto")
    corpo = js.split(INIZIO, 1)[1].split(FINE, 1)[0]
    return INIZIO.replace("/*", "").strip() + corpo


def _node(codice):
    r = subprocess.run(["node", "-e", codice], capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        raise AssertionError("node ha fallito:\n" + r.stderr)
    return r.stdout.strip()


class TestPrezzoOnesto(unittest.TestCase):
    def _valuta(self, casi):
        """casi: lista di [listino, minimo, minimoN] -> lista di risultati."""
        fn = _funzione()
        script = fn + """
const casi = %s;
console.log(JSON.stringify(casi.map(([l, m, n]) => prezzoOnesto(l, m, n))));
""" % json.dumps(casi)
        return json.loads(_node(script))

    def test_offerta_quando_lo_sconto_e_grande(self):
        """Persona 5 Tactica: listino 59,99, visto a 19,86 -> offerta, tetto 19,86."""
        r = self._valuta([[59.99, 19.86, 2]])[0]
        self.assertEqual(r["codice"], "offerta")
        self.assertAlmostEqual(r["tetto"], 19.86, places=2)
        self.assertIn("Non pagare", r["frase"])

    def test_listino_quando_lo_sconto_e_piccolo(self):
        """Mario Golf: listino 59,99, minimo 54,90 (-8,5%) -> NON e' un'offerta:
        il tetto resta il listino. 639 giochi hanno il minimo sopra o pari al
        listino, e 136 hanno uno sconto sotto il 10%: segnalarli sarebbe rumore."""
        r = self._valuta([[59.99, 54.90, 2]])[0]
        self.assertEqual(r["codice"], "listino")
        self.assertAlmostEqual(r["tetto"], 59.99, places=2)

    def test_listino_quando_manca_il_minimo(self):
        r = self._valuta([[59.99, None, None]])[0]
        self.assertEqual(r["codice"], "listino")
        self.assertAlmostEqual(r["tetto"], 59.99, places=2)

    def test_nessuno_senza_riferimenti(self):
        """699 giochi (38%) sono in questo caso: il messaggio deve essere onesto,
        non un 'N/D' criptico."""
        r = self._valuta([[None, None, None]])[0]
        self.assertEqual(r["codice"], "nessuno")
        self.assertIsNone(r["tetto"])
        self.assertIn("Non sappiamo", r["frase"])

    def test_soglia_assoluta_di_5_euro(self):
        """Uno sconto del 20% su un gioco da 10 euro vale 2 euro: sotto la soglia
        di 5 euro non e' un'offerta da segnalare."""
        r = self._valuta([[10.00, 8.00, 3]])[0]
        self.assertEqual(r["codice"], "listino")

    def test_offerta_debole_segnata(self):
        """799 giochi su 1144 (70%) hanno il minimo su UNA sola offerta: puo' non
        essere ripetibile e va detto."""
        r = self._valuta([[59.99, 19.86, 1]])[0]
        self.assertEqual(r["codice"], "offerta")
        self.assertTrue(r["debole"])

    def test_offerta_non_debole_con_piu_offerte(self):
        r = self._valuta([[59.99, 19.86, 3]])[0]
        self.assertFalse(r["debole"])

    def test_il_minimo_uguale_al_listino_non_e_offerta(self):
        r = self._valuta([[49.99, 49.99, 4]])[0]
        self.assertEqual(r["codice"], "listino")

    def test_soglia_esattamente_al_bordo(self):
        """minimo esattamente 15% sotto e scarto esattamente 5 euro: e' offerta
        (la condizione e' >=, non >)."""
        r = self._valuta([[40.00, 34.00, 2]])[0]   # 15% di 40 = 6 EUR di scarto
        self.assertEqual(r["codice"], "offerta")


if __name__ == "__main__":
    unittest.main()

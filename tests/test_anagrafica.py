# tests/test_anagrafica.py
"""L'anagrafica del gioco: quello che il DB sa e la scheda non diceva.

PERCHE' ESISTE. Il DB conserva, per ogni gioco, informazioni che non arrivavano ne' al
payload ne' a schermo: la scheda Nintendo ufficiale (`url_nintendo`), come e' identificata
l'uscita (`stato_identita`, `identita_chiave`), da dove viene un prezzo importato da un
overlay (`extra_json.dato`) e il valore originale di un `cart_id` che non era un codice
(`extra_json.cart_id_grezzo`). Sono dati che il DB HA e che nessuno poteva leggere.

Le regole che questi test difendono:
  - L'ANAGRAFICA NON E' UN GIUDIZIO. Mostra fatti con la loro fonte e la loro natura; il
    vocabolario vietato (`tests/comuni.py`) vale anche qui.
  - UN DATO ASSENTE SI DICHIARA ASSENTE, non si inventa: `url_nintendo` manca su 832
    giochi su 3115 e li' la riga non compare.
  - `prova_fisico` NON entra nel payload (e' diagnostica: la sua esclusione e' verificata
    da `tests/test_importa.py::test_la_prova_non_finisce_nel_payload_della_app`).

Misurato il 2026-10-02 sul catalogo di 3115 giochi:
    url_nintendo      2283      stato_identita  3115 (confermata 2521, provvisoria 594)
    identita_chiave   3115      provenienza       196
    cart_id_grezzo      47
"""
import json
import os
import re
import sqlite3
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comuni import FRASI_VIETATE_NEL_TESTO, js as _js_raw  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOGO = os.path.join(BASE, "data", "catalogo.json")
DB = os.path.join(BASE, "db", "catalogo.sqlite")

# Le chiavi che l'anagrafica aggiunge al payload. `prova_fisico` NON e' in elenco di
# proposito: e' diagnostica del catalogo, non informazione per chi compra.
CHIAVI = ("url_nintendo", "stato_identita", "identita_chiave", "provenienza", "cart_id_grezzo")


def _righe():
    with open(CATALOGO, encoding="utf-8") as f:
        return json.load(f)["righe"]


@unittest.skipUnless(os.path.exists(CATALOGO), "data/catalogo.json assente (dato non versionato)")
class TestIlPayloadPortaLAnagrafica(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.righe = _righe()

    def test_ogni_gioco_porta_le_chiavi_dell_anagrafica(self):
        """Le chiavi ci sono su OGNI riga, anche quando il valore e' nullo: una chiave
        assente e una chiave vuota sono due cose diverse, e l'app deve poter distinguere
        «non lo so» da «il campo non esiste»."""
        for g in self.righe:
            for k in CHIAVI:
                self.assertIn(k, g, f"{g['id']}: manca la chiave '{k}'")

    def test_url_nintendo_popolato_dove_il_db_lo_ha(self):
        """2283 giochi hanno la scheda ufficiale. Se il numero cala, il merge con
        nintendo_eu.json ha smesso di funzionare (e' gia' successo con `cambi`)."""
        con_url = [g for g in self.righe if g["url_nintendo"]]
        self.assertGreaterEqual(len(con_url), 2283,
                                f"solo {len(con_url)} giochi con url_nintendo: il merge e' rotto")
        for g in con_url[:50]:
            self.assertTrue(g["url_nintendo"].startswith("https://"),
                            f"{g['id']}: url_nintendo non e' un URL: {g['url_nintendo']!r}")

    def test_l_identificazione_e_un_fatto_non_un_giudizio(self):
        """`stato_identita` e `identita_chiave` dicono DA COSA il gioco e' identificato.
        I valori sono gli enum dello schema, non frasi inventate dall'export."""
        stati, chiavi = set(), set()
        for g in self.righe:
            stati.add(g["stato_identita"])
            chiavi.add(g["identita_chiave"])
        self.assertEqual(stati, {"confermata", "provvisoria"})
        self.assertLessEqual(chiavi, {"codice", "codice+data", "ean", "provvisoria"})

    def test_la_provenienza_porta_lo_slug_per_risalire_alla_fonte(self):
        """Un prezzo importato da un overlay porta con se' lo `slug` della fonte: senza,
        il numero nel DB non e' verificabile. E' la regola P5 (mai un numero senza fonte)
        applicata al prezzo, non solo al nome della fonte."""
        con_prov = [g for g in self.righe if g["provenienza"]]
        self.assertGreaterEqual(len(con_prov), 190,
                                f"solo {len(con_prov)} giochi con provenienza")
        for g in con_prov:
            self.assertTrue(g["provenienza"].get("fonte"), g["id"])
            self.assertTrue(g["provenienza"].get("slug"), f"{g['id']}: provenienza senza slug")

    def test_il_cart_id_grezzo_e_conservato_dove_il_valore_non_era_un_codice(self):
        """47 righe hanno un `cart_id` che NON e' un codice singolo: 45 portano un NOME DI
        EDITORE («Selecta Play») e 2 portano DUE cart_id separati da « / ». Il valore
        originale vive in extra_json e ora e' leggibile: il dato era conservato e invisibile.
        Il controllo e' sul FORMATO INTERO (`LA-H-<CODICE>-<REGIONE>`), non sul prefisso:
        le due righe con due cart_id contengono `LA-H-` al loro interno e sono comunque
        valori grezzi."""
        con_grezzo = [g for g in self.righe if g["cart_id_grezzo"]]
        self.assertGreaterEqual(len(con_grezzo), 47,
                                f"solo {len(con_grezzo)} giochi con cart_id_grezzo")
        forma = re.compile(r"LA-H-[A-Z0-9]+-[A-Z0-9]+")
        for g in con_grezzo:
            self.assertIsNone(forma.fullmatch(str(g["cart_id_grezzo"])),
                              f"{g['id']}: 'cart_id_grezzo' e' un codice singolo valido, "
                              f"non un valore grezzo: {g['cart_id_grezzo']!r}")

    def test_la_prova_fisica_resta_fuori_dal_payload(self):
        """E' diagnostica del catalogo: dice su cosa si fonda la dichiarazione di uscita
        fisica, non serve a chi compra. La regola era gia' scritta e vale ancora."""
        con_prova = [g["id"] for g in self.righe if "prova_fisico" in g]
        self.assertEqual(con_prova, [], f"{len(con_prova)} righe portano 'prova_fisico'")


@unittest.skipUnless(os.path.exists(CATALOGO) and os.path.exists(DB),
                     "catalogo o DB assenti (dati non versionati)")
class TestIlPayloadNonInventaLAnagrafica(unittest.TestCase):
    """I valori del payload devono VENIRE dal DB, non essere ricalcolati a caso."""

    @classmethod
    def setUpClass(cls):
        cls.righe = {g["id"]: g for g in _righe()}
        cls.c = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
        cls.c.row_factory = sqlite3.Row

    @classmethod
    def tearDownClass(cls):
        cls.c.close()

    def test_l_identificazione_coincide_col_db(self):
        atteso = {r["uid"]: (r["stato_identita"], r["identita_chiave"]) for r in
                  self.c.execute("SELECT uid, stato_identita, identita_chiave FROM gioco")}
        for uid, (stato, chiave) in atteso.items():
            self.assertEqual(self.righe[uid]["stato_identita"], stato, uid)
            self.assertEqual(self.righe[uid]["identita_chiave"], chiave, uid)

    def test_la_provenienza_coincide_con_extra_json(self):
        for r in self.c.execute("SELECT uid, json_extract(extra_json,'$.dato') d FROM gioco"
                                " WHERE json_extract(extra_json,'$.dato') IS NOT NULL"):
            self.assertEqual(self.righe[r["uid"]]["provenienza"], json.loads(r["d"]), r["uid"])

    def test_il_cart_id_grezzo_coincide_con_extra_json(self):
        for r in self.c.execute("SELECT uid, json_extract(extra_json,'$.cart_id_grezzo') v"
                                " FROM gioco WHERE json_extract(extra_json,'$.cart_id_grezzo')"
                                " IS NOT NULL"):
            self.assertEqual(self.righe[r["uid"]]["cart_id_grezzo"], r["v"], r["uid"])


class TestLaSchedaMostraLAnagrafica(unittest.TestCase):
    """Il campo deve anche VEDERSI: un dato nel payload e non a schermo e' lavoro pagato
    due volte e nessun test lo vedrebbe (regola di AGENTS.md)."""

    @classmethod
    def setUpClass(cls):
        cls.js = _js_raw()

    @classmethod
    def tearDownClass(cls):
        pass

    def test_esiste_un_blocco_dell_anagrafica(self):
        self.assertIn("function bloccoAnagrafica", self.js,
                      "serve un blocco che renda l'anagrafica del gioco")

    def test_il_blocco_usa_i_campi_nuovi(self):
        i = self.js.index("function bloccoAnagrafica")
        m = re.search(r"\nfunction ", self.js[i + 1:])
        corpo = self.js[i:i + 1 + m.start()] if m else self.js[i:]
        for campo in ("url_nintendo", "stato_identita", "identita_chiave", "provenienza"):
            self.assertIn(campo, corpo, f"il blocco non legge '{campo}'")

    def test_la_scheda_chiama_il_blocco(self):
        self.assertIn("bloccoAnagrafica(g)", self.js,
                      "il blocco esiste ma la scheda non lo rende: non si vedrebbe")

    def test_l_url_e_un_collegamento_e_non_testo(self):
        """La scheda ufficiale e' un FATTO verificabile: si linka, non si cita come stringa."""
        i = self.js.index("function bloccoAnagrafica")
        m = re.search(r"\nfunction ", self.js[i + 1:])
        corpo = self.js[i:i + 1 + m.start()] if m else self.js[i:]
        self.assertIn("rel=\"noopener\"", corpo,
                      "un link esterno va aperto con rel=noopener")
        self.assertIn("<a ", corpo, "url_nintendo deve essere un collegamento")

    def test_il_blocco_non_emette_giudizi(self):
        """Il vocabolario vietato vale anche per l'anagrafica: dice cos'e' un dato, non se
        conviene."""
        i = self.js.index("function bloccoAnagrafica")
        m = re.search(r"\nfunction ", self.js[i + 1:])
        corpo = self.js[i:i + 1 + m.start()] if m else self.js[i:]
        basso = corpo.lower()
        for v in FRASI_VIETATE_NEL_TESTO:
            self.assertNotIn(v, basso, f"anagrafica con tono inappropriato: {v!r}")

    def test_un_dato_assente_non_diventa_una_riga_vuota(self):
        """`url_nintendo` manca su 832 giochi: li' la riga NON compare. Una riga con un
        trattino e' peggio di nessuna riga, perche' sembra un dato."""
        i = self.js.index("function bloccoAnagrafica")
        m = re.search(r"\nfunction ", self.js[i + 1:])
        corpo = self.js[i:i + 1 + m.start()] if m else self.js[i:]
        self.assertRegex(corpo, r"if\s*\(\s*!?\s*g\.url_nintendo",
                         "il blocco deve saltare la riga quando url_nintendo manca")


if __name__ == "__main__":
    unittest.main()

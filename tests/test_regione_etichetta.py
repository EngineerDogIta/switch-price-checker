# tests/test_regione_etichetta.py
"""F3 — la regione dell'ETICHETTA: il badge in lista e la riga in scheda.

LA DOMANDA DELL'UTENTE, verbatim: «Di quale edizione si tratta questa cartuccia?
Europea? Italiana? Spagnola?»

LA RISPOSTA E' NEI DATI, e va detta con precisione:
  - il suffisso del `cart_id` e' la regione dell'ETICHETTA (dove e' stampata la
    confezione), non il paese di vendita;
  - `EUR` e' l'UNIONE EUROPEA, non l'Italia: `LA-H-XXXXX-EUR` copre l'UE **e
    l'Australia** (le uscite AUS hanno quasi sempre lo stesso cart_id delle EU);
  - le uscite di regione `IT` nella fonte sono **0**: non esiste una scatola
    «italiana» distinta da una «spagnola». Esiste quella europea.
Quindi l'app non scrive MAI una nazionalita': scrive la regione.

PERCHE' IL BADGE IN LISTA E' CONDIZIONALE. `EUR` e' il suffisso di 2346 giochi su
2356 (99,6%): un badge identico su ogni riga non distingue nulla, e in una lista che
si scorre in negozio e' rumore. Si mostra solo la regione che SORPRENDE (`USA`, 10
giochi). La regione europea non resta nascosta: e' in chiaro nella scheda.
"""
import os
import sys
import re
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comuni import js as _js_raw, css as _css_raw, tpl as _tpl_raw, html as _html_raw, corpo as _corpo_raw
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))



def _costante(js, marker):
    """Da `marker` fino al `;` che chiude l'istruzione.

    Una finestra a lunghezza fissa (`js[i:i + 700]`) si rompe quando la costante cresce:
    il test diventa rosso perche' non trova piu' la stringa, non perche' il codice e'
    sbagliato. Delimitare e' l'unica difesa che non invecchia.
    """
    i = js.index(marker)
    j = js.find(";", i)
    return js[i:j + 1] if j > 0 else js[i:]


def _corpo(js, nome):
    i = js.index("function " + nome)
    m = re.search(r"\nfunction ", js[i + 1:])
    return js[i:i + 1 + m.start()] if m else js[i:]



def _js():
    return _js_raw()


class TestRegioneDellEtichetta(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.js = _js()

    def test_la_mappa_copre_ENTRAMBI_i_vocabolari(self):
        """I due vocabolari sono diversi e vanno entrambi mappati:
        il SUFFISSO del cart_id (EUR/USA/JPN, tre lettere) e il CODICE di regione
        delle uscite (EU/US/JP/AUS, due o tre). Con una sola chiave il nome usciva
        sbagliato: misurato in browser, «Etichetta eur» (EUR non era mappato)."""
        mappa = _costante(self.js, "const REGIONI")
        for suffisso, nome in (("EUR", "Unione Europea"), ("USA", "Stati Uniti"),
                               ("JPN", "Giappone"), ("EU", "Unione Europea"),
                               ("US", "Stati Uniti"), ("AUS", "Australia")):
            self.assertIn(suffisso, mappa, f"manca il codice {suffisso} nella mappa")
        self.assertIn("Unione Europea", mappa,
                      "«Unione Europea» e' il nome che smentisce «italiana»")

    def test_EUR_si_legge_come_unione_europea_non_italia(self):
        """Il fraintendimento da prevenire e' esattamente questo."""
        nome = _corpo(self.js, "regioneNome")
        mappa = _costante(self.js, "const REGIONI")
        self.assertIn('"Unione Europea"', mappa)
        # e la parola «Italia» non e' il valore di EUR
        riga_eur = [l for l in mappa.splitlines() if l.strip().startswith("EUR:")]
        self.assertTrue(riga_eur and "Unione Europea" in riga_eur[0],
                        "EUR deve leggersi «Unione Europea»")

    def test_i_suffissi_numerati_si_leggono_come_la_base(self):
        """`EUR1`/`EUR2`/`EUR3` (35 giochi) sono varianti dello stesso dominio
        europeo: senza la normalizzazione il nome sarebbe la stringa grezza."""
        corpo = _corpo(self.js, "regioneNome")
        self.assertRegex(corpo, r"replace\(/\[0-9\]\+\$/",
                         "i suffissi numerati non vengono normalizzati")

    def test_la_lista_mostra_il_badge_solo_per_le_regioni_diverse(self):
        """Un badge su 2346 righe su 2356 non distingue: si mostra solo cio' che
        sorprende. Il test difende la CONDIZIONE, non il badge."""
        corpo = _corpo(self.js, "mostraLista")
        self.assertIn('startsWith("EUR")', corpo,
                      "il badge deve comparire solo quando la regione NON e' europea")
        self.assertIn("regione", corpo, "la lista deve parlare della regione")

    def test_la_scheda_dichiara_quando_il_codice_non_e_noto(self):
        """I 517 giochi senza `cart_id` non hanno il dato: si dichiara assente.
        Mai una riga vuota, mai una regione inventata (la fusione per titolo che
        questo repo ha gia' pagato).
        LA DICHIARAZIONE VIVE IN `bloccoEtichetta`: la banda fissa e' stata spostata
        dentro le Caratteristiche (decisione dell'utente), e il testo si e' mosso con
        lei. Il test segue il codice, non la posizione che aveva."""
        corpo = _corpo(self.js, "bloccoEtichetta")
        self.assertIn("non è noto", corpo,
                      "senza cart_id la scheda deve dire che il codice non è noto")
        self.assertNotIn("non e' noto", corpo,
                         "testo visibile: serve l'accento vero, non l'apostrofo dei commenti")

    def test_la_scheda_non_scrive_una_nazionalita(self):
        """«Italiana» e «spagnola» sarebbero una SECONDA incomprensione mentre si
        chiude la prima: le uscite IT nella fonte sono 0.
        Il controllo copre ENTRAMBI i posti dove la regione si nomina: l'intestazione
        (il badge che torna per le regioni non europee) e la sezione «Etichetta»."""
        for nome in ("renderRisultato", "bloccoEtichetta"):
            corpo = _corpo(self.js, nome).lower()
            for parola in ("italian", "spagnol", "tedesc", "frances"):
                self.assertNotIn(parola, corpo,
                                 f"{nome}: l'app non deve scrivere una nazionalita' ({parola})")


class TestContrattoDatiRegione(unittest.TestCase):
    """Il dato che l'app riceve: se l'export non lo emette, la scheda tace."""

    @classmethod
    def setUpClass(cls):
        import json
        p = os.path.join(BASE, "data", "catalogo.json")
        if not os.path.exists(p):
            raise unittest.SkipTest("data/catalogo.json assente: esegui la pipeline")
        with open(p, encoding="utf-8") as f:
            cls.cat = json.load(f)["righe"]

    def test_i_giochi_con_cart_id_hanno_la_regione(self):
        con = [g for g in self.cat if g.get("cart_id")]
        self.assertTrue(con, "nessun gioco con cart_id: la pipeline non ha esportato")
        senza_regione = [g["titolo"] for g in con if not g.get("regione_cartuccia")]
        self.assertEqual(senza_regione[:5], [],
                         f"{len(senza_regione)} giochi con cart_id ma senza regione")

    def test_i_giochi_senza_cart_id_dichiarano_NULL_e_lista_vuota(self):
        """Non si inventa la regione: `None` e `[]`, e la scheda lo dice."""
        for g in self.cat:
            if g.get("cart_id"):
                continue
            self.assertIsNone(g.get("regione_cartuccia"),
                              f"{g['titolo']}: regione inventata senza cart_id")
            self.assertEqual(g.get("uscite_regionali"), [],
                             f"{g['titolo']}: uscite inventate senza cart_id")

    def test_nessuna_regione_e_IT(self):
        """La prova che «italiana» sarebbe falso: zero uscite IT nella fonte."""
        it = [u for g in self.cat for u in (g.get("uscite_regionali") or [])
              if u["regione"] == "IT"]
        self.assertEqual(it, [], "esistono uscite IT: la conclusione va rivista")

    def test_ogni_uscita_porta_la_sua_provenienza(self):
        """Regola P5: mai un fatto senza la sua fonte e la sua data."""
        senza = [(g["titolo"], u) for g in self.cat
                 for u in (g.get("uscite_regionali") or [])
                 if not u.get("fonte") or not u.get("data_lettura")]
        self.assertEqual(senza[:3], [],
                         f"{len(senza)} uscite senza fonte o data_lettura")

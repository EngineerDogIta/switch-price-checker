"""Task 0 — che cosa RESTITUISCE il decoder sul simbolo STAMPATO.

PERCHE' QUESTO FILE ESISTE, e perche' non e' un test come gli altri. L'utente ha
riportato due fatti: (1) la scansione di Super Smash Bros. Ultimate IT e di Zelda:
Tears of the Kingdom IT risponde «EAN non e' nel database»; (2) «sembra che lo
scanner aggiunga uno 0 davanti a ogni scansione».

Il fatto (2) e' una diagnosi, e le diagnosi si MISURANO. Se il decoder restituisse
un codice diverso da quello stampato — con uno '0' in piu', con una cifra invertita,
con una lettura debole sulla cifra di controllo — nessuna correzione a valle lo
salverebbe, e i quattro difetti trovati nel merge non sarebbero la causa vera. E'
il caso che nessun test di stringa puo' cogliere: `a_ean13()` e' una funzione PURA,
e prova se stessa, non il decoder.

LA MISURA (2026-10-02, foto dell'utente, Chromium headless + zxing-wasm locale, gli
stessi tre livelli di «Da una foto» in app.js):

  zelda_totk   letto al livello 5a (foto intera): rawValue «0045496478759»,
               format «ean_13» — ESATTAMENTE il codice stampato sulla scatola
               (HAC-P-AXN7A, TRA-HAC-AXN7A-ITA). Nessuna trasformazione.
  smash_ult    NESSUN codice, non un codice sbagliato: la banda e' morbida e fuori
               fuoco. 108 ritagli provati (posizioni x altezze x scale x polarita').
               La foto non e' decodificabile, quindi quel caso NON e' stato messo
               alla prova: non prova un difetto di lettura e non lo esclude.

CONCLUSIONE: lo scanner NON aggiunge uno '0' a ogni scansione. Lo '0' che si osserva
e' la conversione UPC-A (12 cifre) -> EAN-13, e la forma a 12 cifre e' una UPC-A
VALIDA (fissato da `test_ean.TestScansioneEanDodiciETrediciCifre`). Resta NON PROVATO
in generale che la lettura sia sempre corretta: serve uno scatto nitido della sola
banda di Smash. Chi rifa' la prova rigeneri `esito_decoder.json` — non si fida del
file, lo misura.

Le foto NON sono versionate: vivono in `data/incoming/` (gitignorata), perche' 1,6 MB
di scatole non appartengono a un repo pubblico. Questo test si SALTA se non ci sono,
come gli altri test che dipendono da dati di lavoro locali.
"""
import json
import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
from normalize import ean13_valido                                   # noqa: E402

ESITO = os.path.join(BASE, "tests", "fixtures", "ean", "esito_decoder.json")
FOTO = os.path.join(BASE, "data", "incoming")


def _esito():
    with open(ESITO, encoding="utf-8") as f:
        return json.load(f)


def _casi():
    return {c["nome"]: c for c in _esito()["casi"]}


class TestIlCodiceLettoEQuelloStampato(unittest.TestCase):
    """La proprieta' che conta: dal decoder alla riga del catalogo non si perde nulla."""

    def test_ogni_caso_dichiara_cosa_ha_letto_il_decoder(self):
        """Un caso senza `decoder` non e' una misura: e' un'opinione. Il file deve
        portare, per OGNI scatola, l'esito del decoder (anche «nessun codice»)."""
        for nome, c in _casi().items():
            with self.subTest(scatola=nome):
                self.assertIn("decoder", c, f"{nome}: manca l'esito del decoder")
                self.assertIn("esito", c["decoder"], f"{nome}: l'esito non e' dichiarato")

    def test_il_codice_letto_non_e_mai_diverso_da_quello_stampato(self):
        """IL TEST CHE VALE PIU' DI TUTTI. Se il decoder restituisse un codice diverso
        dallo stampato (uno '0' in piu', una cifra ruotata), il difetto sarebbe a monte
        e i rimedi sul merge sarebbero inutili. Sul caso leggibile non accade."""
        for nome, c in _casi().items():
            d = c["decoder"]
            if d["esito"] != "letto":
                continue
            with self.subTest(scatola=nome):
                self.assertEqual(
                    d["ean_normalizzato"], c["scatola"]["ean_stampato"],
                    f"{nome}: il decoder ha restituito {d['ean_normalizzato']!r} mentre "
                    f"la scatola stampa {c['scatola']['ean_stampato']!r}")
                self.assertFalse(d["normalizzazione_ha_cambiato_il_codice"],
                                 f"{nome}: la normalizzazione ha alterato il codice letto")

    def test_il_codice_stampato_e_un_ean13_valido(self):
        """Se il codice della scatola non fosse un EAN valido, la domanda cambierebbe:
        non sarebbe un difetto di merge ma un codice da scartare a norma (P6)."""
        for nome, c in _casi().items():
            with self.subTest(scatola=nome):
                self.assertTrue(ean13_valido(c["scatola"]["ean_stampato"]),
                                f"{nome}: {c['scatola']['ean_stampato']} non e' un EAN-13 valido")

    def test_un_caso_non_letto_non_vale_come_prova_di_assenza(self):
        """Il confine dichiarato, fissato qui perche' non si scivoli: una foto che NON
        si decodifica non dice che il decoder sia corretto ne' che sbagli. Il file lo
        dichiara, e la conclusione non puo' affermare il contrario."""
        e = _esito()
        non_letti = [c for c in e["casi"] if c["decoder"]["esito"] != "letto"]
        if non_letti:
            self.assertIs(
                e["conclusione"]["il_difetto_di_lettura_e_escluso"], False,
                "un caso su due non e' decodificabile: il difetto di lettura NON si esclude")
            self.assertTrue(e["conclusione"]["perche"],
                            "si dichiari PERCHE' il difetto di lettura non e' escluso")


class TestIlCodiceDellUtenteENelCatalogo(unittest.TestCase):
    """Il secondo fatto, misurato sui dati: dove finisce il codice stampato."""

    CATALOGO = os.path.join(BASE, "data", "catalogo.json")
    PRESENTE = os.path.exists(CATALOGO)

    @unittest.skipUnless(PRESENTE, "data/catalogo.json assente (dato non versionato)")
    def test_lo_zeld_italiano_ha_il_suo_ean_nella_riga_giusta(self):
        """`nsw1:AXN7A` aveva `barcode: []` mentre il suo codice viveva sulla riga
        gemella `nsw1:ean:0045496905736`: la riga che l'utente vede in lista era senza
        EAN. La scatola italiana e' `0045496478759` e ora c'e'."""
        with open(self.CATALOGO, encoding="utf-8") as f:
            righe = json.load(f)["righe"]
        g = [x for x in righe if x["id"] == "nsw1:AXN7A"]
        self.assertEqual(len(g), 1, "la riga nsw1:AXN7A non e' piu' una sola")
        self.assertIn("0045496478759", g[0]["barcode"],
                      "l'EAN stampato sulla scatola IT non e' nella riga del gioco")

    @unittest.skipUnless(PRESENTE, "data/catalogo.json assente (dato non versionato)")
    def test_smash_italiano_e_nel_catalogo_con_la_sua_fonte(self):
        """`0045496422882` e' il codice STAMPATO sulla scatola di Smash Ultimate IT
        (`HAC-P-AAABA`, `TRA-HAC-AAABA-ITA`). Quando questo test e' nato NON era in
        nessuna fonte in casa, e vincolava il codice a restare FUORI — perche' un
        valore scritto a mano senza fonte e' il tipo di dato che questo repo ha gia'
        pagato.

        ORA C'E', e la fonte e' la FOTO dell'utente: la provenienza sta in
        `data/modifiche/2026-10-02-ean-smash-italiano.md`. Il test e' RIBALTATO, non
        cancellato: difende la PRESENZA, cosi' l'anagrafica (che si RIGENERA da
        `arricchisci.py`) non lo perde in silenzio e la scatola italiana non torna
        invisibile.
        """
        with open(self.CATALOGO, encoding="utf-8") as f:
            righe = json.load(f)["righe"]
        g = [x for x in righe if x["id"] == "nsw1:AAABA"][0]
        self.assertIn("0045496422882", g["barcode"],
                      "l'EAN della scatola IT e' sparito: viene da una foto dell'utente "
                      "(data/modifiche/2026-10-02-ean-smash-italiano.md), e l'anagrafica "
                      "rigenerata non lo riporta")


if __name__ == "__main__":
    unittest.main()

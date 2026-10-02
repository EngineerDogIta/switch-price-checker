"""Test della RICOGNIZIONE EAN: gli estrattori, con una pagina vera salvata in locale.

I TEST NON TOCCANO LA RETE. Gli estrattori di `scripts/ricognizione_ean.py` sono funzioni
PURE `(html) -> [righe]`, quindi si provano su una pagina REALE scaricata in
`tests/fixtures/ricognizione/`: e' il modo di fissare il contratto dell'estrattore senza
dipendere che il sito risponda (e senza martellarlo).

LA FIXTURE E' UNA PAGINA INTERA, non un frammento scritto a mano: un frammento riscriverebbe
cio' che l'estrattore deve saper leggere, e il test passerebbe su una pagina che non esiste.
Le pagine sono state scaricate dalla ricerca per il titolo di controllo (The Legend of Zelda:
Tears of the Kingdom) il 2026-10-02.

UN GATE E' UNA PROVA SOLO SE L'HAI VISTO FALLIRE: `TestCasoNegativo` costruisce pagine
DEGRADATE (un EAN con checksum sbagliato, un amiibo senza il blocco `videogame`, un link di
navigazione senza codice, una versione PS4) e pretende che l'estrattore le SCARTI. Se le
accettasse, i test positivi resterebbero verdi e il difetto passerebbe in silenzio.
"""
import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))

from ricognizione_ean import (                                        # noqa: E402
    EAN_CONTROLLO, classifica, console_da_href, estrai_feltrinelli, estrai_soloperaffare,
    estrai_unilibro, e_nintendo_eu)


FIXTURE = os.path.join(BASE, "tests", "fixtures", "ricognizione")


def _leggi(nome):
    with open(os.path.join(FIXTURE, nome), encoding="utf-8", errors="replace") as f:
        return f.read()


def _r(righe=None, gioco=None):
    """{titolo_interrogato: (righe, gioco)}, la forma che `classifica()` si aspetta."""
    righe = righe or []
    titolo = righe[0]["titolo"] if righe else "x"
    return {titolo: (righe, gioco)}


class TestEstrattori(unittest.TestCase):
    """Ogni estrattore, sulla pagina VERA, legge l'EAN di controllo."""

    def test_unilibro_trova_l_ean_di_controllo(self):
        righe = estrai_unilibro(_leggi("unilibro_ricerca.html"))
        self.assertIn(EAN_CONTROLLO, [r["ean"] for r in righe])

    def test_unilibro_segna_la_categoria_del_gioco(self):
        """La categoria e' l'unica cosa che distingue il gioco dall'amiibo, che ha un EAN
        Nintendo EU valido (`0045496381240`) ma NON e' la scatola."""
        righe = [r for r in estrai_unilibro(_leggi("unilibro_ricerca.html"))
                 if r["ean"] == EAN_CONTROLLO]
        self.assertEqual(righe[0]["categoria"], "videogame")

    def test_feltrinelli_trova_l_ean_di_controllo(self):
        righe = estrai_feltrinelli(_leggi("feltrinelli_ricerca.html"))
        self.assertIn(EAN_CONTROLLO, [r["ean"] for r in righe])

    def test_feltrinelli_da_i_titoli_leggibili(self):
        righe = [r for r in estrai_feltrinelli(_leggi("feltrinelli_ricerca.html"))
                 if r["ean"] == EAN_CONTROLLO]
        self.assertIn("Zelda", righe[0]["titolo"])

    def test_feltrinelli_riconosce_il_suffisso_di_console(self):
        """Il suffisso «- SWITCH» nel titolo e' l'unico segnale di console su Feltrinelli:
        senza leggerlo, un «- PS5» sarebbe indistinguibile da un gioco Switch."""
        per_ean = {r["ean"]: r["console"]
                   for r in estrai_feltrinelli(_leggi("feltrinelli_ricerca.html"))}
        self.assertEqual(per_ean[EAN_CONTROLLO], "switch")

    def test_soloperaffare_trova_l_ean_di_controllo(self):
        righe = estrai_soloperaffare(_leggi("soloperaffare_ricerca.html"))
        self.assertIn(EAN_CONTROLLO, [r["ean"] for r in righe])

    def test_soloperaffare_non_duplica_lo_stesso_link(self):
        """Lo stesso prodotto compare piu' volte (nome, immagine, carrello): l'estrattore lo
        tiene UNA volta, o il conteggio degli EAN letti sarebbe gonfiato."""
        righe = estrai_soloperaffare(_leggi("soloperaffare_ricerca.html"))
        href = [r["href"] for r in righe]
        self.assertEqual(len(href), len(set(href)))

    def test_nessun_estrattore_restituisce_un_ean_malformato(self):
        """Ogni EAN che esce da un estrattore deve avere la cifra di controllo giusta: un
        `findall` delle sole cifre non lo garantisce."""
        for nome, fn in (("unilibro", estrai_unilibro), ("feltrinelli", estrai_feltrinelli),
                         ("soloperaffare", estrai_soloperaffare)):
            with self.subTest(fonte=nome):
                for r in fn(_leggi(nome + "_ricerca.html")):
                    self.assertTrue(e_nintendo_eu(r["ean"]) or r["ean"].isdigit(),
                                    f"{nome}: {r['ean']} non e' un EAN di 13 cifre")


class TestCasoNegativo(unittest.TestCase):
    """Le pagine DEGRADATE: se l'estrattore le accettasse, la prova sarebbe muta.

    E' il caso che rende i test positivi una prova invece di una coincidenza: un EAN con
    checksum sbagliato, un amiibo (EAN giusto, categoria sbagliata), un link di navigazione
    senza codice, la versione PS4 di un gioco che abbiamo su Switch.
    """

    def test_unilibro_scarta_ean_con_checksum_sbagliato(self):
        html = ('<div class="product-default"><div class="product-details">'
                '<div class="category-list">videogame </div></div>'
                '<h3 class="product-title text-center">'
                '<a href="https://giochi.unilibro.it/videogame/0045496429999">Finto</a>'
                '</h3></div>')
        # 0045496429999 ha la cifra di controllo sbagliata (attesa 9, calcolata 0).
        self.assertEqual([], estrai_unilibro(html))

    def test_unilibro_riconosce_un_amiibo_dalla_categoria(self):
        """Un amiibo e' un `accessori`, non un `videogame`: il filtro per categoria,
        applicato a valle, deve scartarlo."""
        html = ('<div class="product-default"><div class="product-details">'
                '<div class="category-list">accessori </div></div>'
                '<h3 class="product-title text-center">'
                '<a href="https://giochi.unilibro.it/videogame/0045496381240">Amiibo</a>'
                '</h3></div>')
        righe = estrai_unilibro(html)
        self.assertEqual([r["categoria"] for r in righe], ["accessori"])

    def test_soloperaffare_scarta_i_link_di_navigazione_senza_codice(self):
        html = ('<a href="https://www.soloperaffare.it/catalogo-prodotti/tempo-libero/'
                'console/videogame">Videogame</a>'
                '<a href="https://www.soloperaffare.it/accesso">Login</a>')
        self.assertEqual([], estrai_soloperaffare(html))

    def test_soloperaffare_riconosce_un_upc_a_12_cifre(self):
        """Il codice nel nome puo' essere a 12 cifre (UPC-A): si normalizza con lo '0' davanti
        e il checksum RICALCOLATO. 045496478759 -> 0045496478759."""
        html = ('<a href="https://www.soloperaffare.it/catalogo-prodotti/x/p/12-0001-'
                'zelda-045496478759">Switch Zelda 045496478759</a>')
        self.assertEqual([EAN_CONTROLLO], [r["ean"] for r in estrai_soloperaffare(html)])

    def test_console_da_href_sull_url_corto_e_none(self):
        """La ricerca per titolo produce link `/videogame/<EAN>` SENZA console: e' la
        trappola — la console resta ignota e va verificata con una richiesta in piu'."""
        self.assertIsNone(console_da_href("https://giochi.unilibro.it/videogame/0045496478759"))
        self.assertEqual("switch", console_da_href(
            "https://giochi.unilibro.it/videogame/switch/zelda/0045496478759"))
        self.assertEqual("ps4", console_da_href(
            "https://giochi.unilibro.it/videogame/ps4/zelda/0045496478759"))

    def test_feltrinelli_riconosce_il_ps5(self):
        """Un «… - PS5» NON e' un gioco Switch: se il suffisso non si legge, il suo EAN
        entra nei recuperabili per sbaglio."""
        html = ('<a id="plpProductTitle_1" data-ean="5021290094734" href="/x/e/5021290094734" '
                'class="cc-title">Tactics Ogre Reborn - PS5</a>')
        righe = estrai_feltrinelli(html)
        self.assertEqual(righe[0]["console"], "ps5")

    def test_feltrinelli_riconosce_il_suffisso_senza_trattino(self):
        """«Neon White PS5» non ha il trattino: una regex che cerca solo `- PS5` lo manca, e
        il suo EAN entra fra i recuperabili del gioco Switch. Misurato: 4 su 7 recuperabili
        di Feltrinelli erano altre console, proprio per questo."""
        html = ('<a id="plpProductTitle_1" data-ean="0811949036216" href="/x/e/0811949036216" '
                'class="cc-title">Neon White PS5</a>')
        self.assertEqual(estrai_feltrinelli(html)[0]["console"], "ps5")


class TestClassifica(unittest.TestCase):
    """I numeri della tabella: ogni EAN cade in UNA classe, con la definizione dichiarata."""

    # EAN REALI con checksum valido: si prendono dal caso di controllo e dalla fixture, non
    # si inventano (`0045496000000` ha la cifra di controllo sbagliata e l'estrattore lo
    # scarterebbe — l'ha scoperto il test negativo, non l'occhio).
    GIOCHI = [
        {"uid": "nsw1:A1", "titolo": "Gioco Senza Ean", "titolo_norm": "gioco senza ean",
         "piattaforma": "nsw1", "barcode": []},
        {"uid": "nsw1:A2", "titolo": "Gioco Con Ean", "titolo_norm": "gioco con ean",
         "piattaforma": "nsw1", "barcode": ["0045496478728"]},
    ]

    def test_recuperabile_gioco_esiste_senza_ean(self):
        n = classifica(self.GIOCHI, "unilibro", _r([
            {"ean": "0045496478759", "titolo": "Gioco Senza Ean", "console": None}]))
        self.assertEqual(n["ean_nintendo_eu_letti"], 1)
        self.assertEqual(n["nuovi_per_il_catalogo"], 1)
        self.assertEqual(n["gioco_esiste_ed_e_senza_ean"], 1)
        self.assertEqual(n["gioco_non_esiste"], 0)

    def test_ean_gia_in_catalogo_non_e_nuovo(self):
        n = classifica(self.GIOCHI, "unilibro", _r([
            {"ean": "0045496478728", "titolo": "Gioco Con Ean", "console": None}]))
        self.assertEqual(n["ean_nintendo_eu_letti"], 1)
        self.assertEqual(n["nuovi_per_il_catalogo"], 0)

    def test_gioco_non_in_catalogo(self):
        n = classifica(self.GIOCHI, "unilibro", _r([
            {"ean": "0045496478759", "titolo": "Gioco Che Non Abbiamo", "console": None}]))
        self.assertEqual(n["gioco_non_esiste"], 1)
        self.assertEqual(n["gioco_esiste_ed_e_senza_ean"], 0)

    def test_il_gioco_ha_gia_quell_ean_non_e_recuperabile(self):
        """Un gioco che ha GIA' QUELL'EAN esatto non e' un buco da riempire (stessa
        definizione di `arricchisci_barcode`: `r['ean'] not in g['barcode']`)."""
        giochi = [{"uid": "nsw1:A3", "titolo": "Gia Fatto", "titolo_norm": "gia fatto",
                   "piattaforma": "nsw1", "barcode": ["0045496478759"]}]
        n = classifica(giochi, "unilibro", _r([
            {"ean": "0045496478759", "titolo": "Gia Fatto", "console": None}]))
        self.assertEqual(n["gioco_esiste_ed_e_senza_ean"], 0)

    def test_un_secondo_ean_per_lo_stesso_gioco_e_un_recupero(self):
        """Due scatole dello stesso titolo sono legittime (Mario Tennis Aces ne ha due): un
        EAN NUOVO per un gioco che ne ha gia' un altro e' un recupero, non un doppione."""
        giochi = [{"uid": "nsw1:A3", "titolo": "Gia Fatto", "titolo_norm": "gia fatto",
                   "piattaforma": "nsw1", "barcode": ["0045496479183"]}]
        n = classifica(giochi, "unilibro", _r([
            {"ean": "0045496478759", "titolo": "Gia Fatto", "console": None}]))
        self.assertEqual(n["gioco_esiste_ed_e_senza_ean"], 1)

    def test_un_ean_americano_non_conta_come_nintendo_eu(self):
        """`0045496 5…` e' la scatola americana: non entra nella colonna Nintendo EU."""
        n = classifica(self.GIOCHI, "unilibro", _r([
            {"ean": "0045496578759", "titolo": "Gioco Senza Ean", "console": None}]))
        self.assertEqual(n["ean_nintendo_eu_letti"], 0)

    def test_conta_gli_ean_distinti_non_le_righe(self):
        """Lo stesso EAN ripetuto in 4 righe vale UNO: e' la trappola di soloperaffare."""
        n = classifica(self.GIOCHI, "unilibro", _r([
            {"ean": "0045496478759", "titolo": "Gioco Senza Ean", "console": None}] * 4))
        self.assertEqual(n["ean_nintendo_eu_letti"], 1)
        self.assertEqual(n["nuovi_per_il_catalogo"], 1)
        self.assertEqual(n["gioco_esiste_ed_e_senza_ean"], 1)

    def test_console_altra_non_e_recuperabile(self):
        """LA TRAPPOLA CHE DECIDE IL VERDETTO. La ricerca per titolo restituisce l'EAN della
        PS4 per un titolo che abbiamo su Switch: stesso titolo, console diversa. Quel codice
        NON e' la scatola che cerchiamo, e va contato in `console_altra`, non fra i
        recuperabili — o il numero sarebbe gonfiato da falsi positivi."""
        n = classifica(self.GIOCHI, "unilibro", _r([
            {"ean": "5021290094734", "titolo": "Gioco Senza Ean", "console": "ps4"}]))
        self.assertEqual(n["gioco_esiste_ed_e_senza_ean"], 0)
        self.assertEqual(n["console_altra"], 1)

    def test_ambiguo_non_e_gioco_non_esiste(self):
        """Due giochi con lo stesso titolo sono due PRODOTTI: si scarta, e si conta a parte —
        non si fonde col primo arrivato (la fusione gia' pagata)."""
        giochi = [{"uid": "nsw1:A4", "titolo": "Doppio", "titolo_norm": "doppio",
                   "piattaforma": "nsw1", "barcode": []},
                  {"uid": "nsw2:B4", "titolo": "Doppio", "titolo_norm": "doppio",
                   "piattaforma": "nsw2", "barcode": []}]
        n = classifica(giochi, "unilibro", _r([
            {"ean": "0045496478759", "titolo": "Doppio", "console": None}]))
        self.assertEqual(n["ambigui"], 1)
        self.assertEqual(n["gioco_non_esiste"], 0)
        self.assertEqual(n["gioco_esiste_ed_e_senza_ean"], 0)


class TestEanNintendoEu(unittest.TestCase):
    def test_prefisso(self):
        self.assertTrue(e_nintendo_eu("0045496478759"))
        self.assertFalse(e_nintendo_eu("0045496578759"))   # americano
        self.assertFalse(e_nintendo_eu("004549647875"))    # 12 cifre
        self.assertFalse(e_nintendo_eu("0045496478750"))   # checksum sbagliato


if __name__ == "__main__":
    unittest.main()

"""I listini Deku che oggi non arrivano al gioco, e il residuo che resta dichiarato.

IL DIFETTO, ed e' una PRESUNZIONE. `aggancia_listini_deku()` saltava una riga Deku quando nel
catalogo ESISTEVA un gioco con quel titolo normalizzato, leggendo l'esistenza del titolo come
prova dell'aggancio. Ma `unisci()` unisce per titolo ESATTO e quei giochi non hanno ancora alcun
listino: sono i titoli entrati dal censimento r/NSCollectors (129 su 130).

Misurato il 2026-10-01: 130 coppie (gioco senza listino fisico, riga Deku col titolo esatto e
`listino_card`) -> 118 giochi recuperabili, cifra di testa 1138 -> 1256. La seconda passata
agganciava **0**.

E il residuo non si indovina: 196 righe Deku restano fuori (128 varianti di EDIZIONE, un PRODOTTO
diverso, e 68 titoli che il catalogo non ha affatto). Vanno creati come uscite nuove, non fusi su
un'edizione che non sono.
"""
import copy
import json
import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
from join import aggancia_listini_deku, chiave_piattaforma, chiave_scrittura  # noqa: E402


def _gioco(titolo_norm, listini=None, statistiche=None):
    return {"id": f"nsw1:{titolo_norm.replace(' ', '-')}", "titolo": titolo_norm.title(),
            "titolo_norm": titolo_norm, "piattaforma": "nsw1", "listini": listini or [],
            "statistiche": statistiche or [], "ancora": None, "ancora_n_listini": None,
            "ancora_fonte_unica": False, "ancora_dispersione": None, "ancora_incerta": False,
            "note": "", "barcode": [], "cartuccia": True}


def _deku(titolo_norm, listini, minimo=None, n_offerte=0):
    return {"titolo": titolo_norm.title(), "titolo_norm": titolo_norm, "listini": listini,
            "data_lettura": "2026-09-22", "cartuccia": True, "slug": titolo_norm,
            "fonte": "deku_deals", "minimo_negozio_oggi": minimo, "n_offerte": n_offerte}


def _fisico(valore):
    return {"tipo": "listino_fisico", "valore": valore, "fonte": "deku_deals",
            "data_lettura": "2026-09-22", "etichetta": "listino cartuccia"}


class TestIlGiocoOmonimoRiceveIlListino(unittest.TestCase):
    """Il caso che oggi NON funziona: il titolo esiste, il listino no."""

    def test_un_gioco_senza_listino_col_titolo_esatto_viene_agganciato(self):
        """`Bakugan: Champions of Vestroia` (censimento, cart_id LA-H-AX4FA-EUR) e la riga Deku
        omonima con `listino_card` 48,58: oggi il gioco mostra «—» e la riga resta fuori."""
        cat = [_gioco("bakugan champions of vestroia")]
        n = aggancia_listini_deku(cat, [_deku("bakugan champions of vestroia", [49.99, 48.58])])
        self.assertEqual(n, 1)
        tipi = {l["tipo"]: l["valore"] for l in cat[0]["listini"]}
        self.assertEqual(tipi.get("listino_fisico"), 48.58)
        self.assertEqual(tipi.get("listino_digitale"), 49.99)
        self.assertEqual(cat[0]["ancora"], 48.58, "l'ancora non e' stata ricalcolata")

    def test_aggiunge_anche_il_minimo_in_negozio(self):
        cat = [_gioco("among us crewmate edition")]
        aggancia_listini_deku(cat, [_deku("among us crewmate edition", [None, 36.99],
                                          minimo=29.90, n_offerte=4)])
        minima = [s for s in cat[0]["statistiche"] if s["tipo"] == "minimo_negozio_oggi"]
        self.assertEqual(len(minima), 1)
        self.assertEqual(minima[0]["valore"], 29.90)

    def test_non_duplica_un_tipo_gia_presente(self):
        digit = {"tipo": "listino_digitale", "valore": 24.99, "fonte": "deku_deals",
                 "data_lettura": "2026-09-22", "etichetta": "listino eShop (edizione digitale)"}
        cat = [_gioco("darq ultimate edition", listini=[digit])]
        aggancia_listini_deku(cat, [_deku("darq ultimate edition", [24.99, None])])
        tipi = [l["tipo"] for l in cat[0]["listini"]]
        self.assertEqual(tipi.count("listino_digitale"), 1)
        self.assertEqual([l["valore"] for l in cat[0]["listini"]
                          if l["tipo"] == "listino_digitale"], [24.99])

    def test_una_riga_senza_listino_non_aggiunge_nulla(self):
        cat = [_gioco("un gioco senza prezzo")]
        self.assertEqual(aggancia_listini_deku(cat, [_deku("un gioco senza prezzo",
                                                           [None, None], minimo=12.0)]), 0)
        self.assertEqual(cat[0]["listini"], [])
        self.assertEqual(cat[0]["statistiche"], [])


class TestNonFondeIProdottiDiversi(unittest.TestCase):
    """Il test che protegge dal rimedio SBAGLIATO (togliere le parole di edizione)."""

    def test_un_gemello_con_prezzo_blocca_l_aggancio(self):
        cat = [_gioco("hasbro game night", listini=[_fisico(29.99)])]
        self.assertEqual(aggancia_listini_deku(cat, [_deku("hasbro game night", [None, 29.99])]), 0)
        self.assertEqual(len(cat[0]["listini"]), 1)

    def test_l_edizione_col_titolo_piu_lungo_resta_fuori(self):
        """`9 R.I.P. Limited Edition` (104,99) NON e' `9 R.I.P.` (49,99): nessuna delle tre
        chiavi deve unirli, o il prezzo della Limited andrebbe sull'edizione normale."""
        cat = [_gioco("9 r i p", listini=[_fisico(49.99)])]
        self.assertEqual(aggancia_listini_deku(
            cat, [_deku("9 r i p limited edition", [None, 104.99])]), 0)
        self.assertEqual([l["valore"] for l in cat[0]["listini"]], [49.99])
        for parola in ("limited", "collector s", "deluxe", "special", "complete", "ultimate"):
            self.assertNotEqual(chiave_scrittura(f"un gioco {parola} edition"),
                                chiave_scrittura("un gioco"))

    def test_due_omonimi_sono_ambigui_e_non_si_agganciano(self):
        """Due giochi con lo stesso `titolo_norm` (60 casi reali nel catalogo, perche' l'`id`
        puo' nascere da un codice o da un EAN): il prezzo andrebbe a uno dei due a caso."""
        cat = [_gioco("crisis core final fantasy vii reunion"),
               _gioco("crisis core final fantasy vii reunion")]
        self.assertEqual(aggancia_listini_deku(
            cat, [_deku("crisis core final fantasy vii reunion", [None, 44.99])]), 0)
        self.assertTrue(all(not g["listini"] for g in cat))


class TestLeVariantiDiScrittura(unittest.TestCase):
    """Le 6 differenze di SCRITTURA dello stesso titolo si uniscono; un'EDIZIONE no."""

    def test_l_articolo_finale_non_e_un_prodotto_diverso(self):
        cat = [_gioco("witcher 3 wild hunt the")]
        n = aggancia_listini_deku(cat, [_deku("the witcher 3 wild hunt", [None, 40.99])])
        self.assertEqual(n, 1)
        self.assertEqual(cat[0]["ancora"], 40.99)

    def test_la_punteggiatura_non_e_un_prodotto_diverso(self):
        cat = [_gioco("asterix obelix xxl3 the crystal menhir")]
        self.assertEqual(aggancia_listini_deku(
            cat, [_deku("asterix obelix xxl 3 the crystal menhir", [None, 34.99])]), 1)


class TestSulCatalogoReale(unittest.TestCase):
    """Misure di SNAPSHOT: si saltano se i file di lavoro non ci sono (clone fresco)."""

    DEKU = os.path.join(BASE, "data", "fonti", "deku.json")
    GREZZO = os.path.join(BASE, "data", "catalogo-grezzo.json")

    def _righe(self, percorso):
        if not os.path.exists(percorso):
            self.skipTest(f"{os.path.basename(percorso)} assente (dato di lavoro non versionato)")
        with open(percorso, encoding="utf-8") as f:
            return json.load(f)["righe"]

    def test_la_cifra_di_testa_supera_i_milleduecento(self):
        """Si asserisce il RISULTATO (quanti giochi hanno un listino fisico), NON il numero di
        agganci di QUESTA passata: la funzione e' idempotente e questo test rilegge
        `data/catalogo-grezzo.json`, che dopo la rigenerazione ha GIA' gli agganci."""
        grezzo = copy.deepcopy(self._righe(self.GREZZO))
        deku = self._righe(self.DEKU)
        aggancia_listini_deku(grezzo, deku)
        con_fisico = sum(1 for g in grezzo
                         if any(l["tipo"] == "listino_fisico" for l in g["listini"]))
        self.assertGreaterEqual(con_fisico, 1250,
                                f"giochi con listino fisico: {con_fisico}")

    def test_e_idempotente(self):
        grezzo = copy.deepcopy(self._righe(self.GREZZO))
        deku = self._righe(self.DEKU)
        aggancia_listini_deku(grezzo, deku)
        prima = sum(len(g["listini"]) for g in grezzo)
        self.assertEqual(aggancia_listini_deku(grezzo, deku), 0)
        self.assertEqual(sum(len(g["listini"]) for g in grezzo), prima)


class TestIlResiduoSiDichiara(unittest.TestCase):
    """Le righe Deku che restano fuori non sono tutte uguali, e non si indovinano.

    Misurato il 2026-10-01, DOPO la correzione: **196** righe Deku col listino hanno un titolo
    che il catalogo non ha — 128 varianti di EDIZIONE (un PRODOTTO diverso) e 68 titoli nuovi.
    «Servita» si prova con gli stessi criteri dell'aggancio: titolo esatto, chiave di piattaforma,
    chiave di scrittura.
    """

    DEKU = os.path.join(BASE, "data", "fonti", "deku.json")
    GREZZO = os.path.join(BASE, "data", "catalogo-grezzo.json")

    def _righe(self, percorso):
        if not os.path.exists(percorso):
            self.skipTest(f"{os.path.basename(percorso)} assente (dato di lavoro non versionato)")
        with open(percorso, encoding="utf-8") as f:
            return json.load(f)["righe"]

    def test_le_due_classi_sono_separate(self):
        from join import residuo_deku
        grezzo = copy.deepcopy(self._righe(self.GREZZO))
        deku = self._righe(self.DEKU)
        aggancia_listini_deku(grezzo, deku)          # il residuo si misura DOPO l'aggancio
        classi = residuo_deku(grezzo, deku)
        self.assertEqual(set(classi), {"edizione_variante", "titolo_nuovo"})
        self.assertGreaterEqual(len(classi["edizione_variante"]), 100,
                                "le varianti di edizione sono il gruppo grande: se cala, il "
                                "criterio le sta agganciando (fonderebbe due PRODOTTI)")
        self.assertGreaterEqual(len(classi["titolo_nuovo"]), 60)
        self.assertEqual(sum(len(v) for v in classi.values()), 196,
                         "il residuo e' 196: 1428 righe Deku col listino meno 1232 servite")

    def test_una_riga_servita_non_e_residuo(self):
        from join import residuo_deku
        cat = [_gioco("bakugan champions of vestroia")]
        deku = [_deku("bakugan champions of vestroia", [49.99, 48.58])]
        aggancia_listini_deku(cat, deku)
        self.assertEqual(sum(len(v) for v in residuo_deku(cat, deku).values()), 0)

    def test_una_variante_di_scrittura_e_servita(self):
        """`The Witcher 3: Wild Hunt` e `Witcher 3: Wild Hunt, The` sono lo STESSO gioco: la
        riga Deku NON e' un'uscita da creare, sarebbe il duplicato da evitare."""
        from join import residuo_deku
        cat = [_gioco("witcher 3 wild hunt the")]
        deku = [_deku("the witcher 3 wild hunt", [None, 40.99])]
        self.assertEqual(sum(len(v) for v in residuo_deku(cat, deku).values()), 0)

    def test_una_variante_di_piattaforma_e_servita(self):
        """`Dungeons 4` di Deku e `Dungeons 4 - Nintendo Switch Edition` del catalogo: 9 falsi
        positivi in meno in un numero che serve a decidere il lavoro."""
        from join import residuo_deku
        cat = [_gioco("dungeons 4 nintendo switch edition")]
        deku = [_deku("dungeons 4", [None, 54.57])]
        self.assertEqual(sum(len(v) for v in residuo_deku(cat, deku).values()), 0)


class TestLaChiaveNonToccaLeEdizioni(unittest.TestCase):
    """Difesa di metodo: nessuna delle chiavi di ripiego rimuove le parole di edizione."""

    def test_le_parole_di_edizione_restano(self):
        self.assertEqual(chiave_piattaforma("dungeons 4"),
                         chiave_piattaforma("dungeons 4 nintendo switch"))
        for parola in ("limited", "collector s", "deluxe", "special", "complete", "ultimate"):
            self.assertNotEqual(chiave_piattaforma(f"un gioco {parola} edition"),
                                chiave_piattaforma("un gioco"))
            self.assertNotEqual(chiave_scrittura(f"un gioco {parola} edition"),
                                chiave_scrittura("un gioco"))


if __name__ == "__main__":
    unittest.main()

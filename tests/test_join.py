import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comuni import FRASI_VIETATE_NEL_TESTO
from join import unisci, aggancia_barcode
def _deku(**kw):
    base = {"slug": "foo", "titolo": "Foo", "titolo_norm": "foo", "listini": [49.99, 44.90],
            "cartuccia": True, "minimo_negozio_oggi": 34.99, "n_offerte": 6,
            "fonte": "deku_deals", "data_lettura": "2026-09-22"}
    base.update(kw)
    return base
class TestAgganciaBarcode(unittest.TestCase):
    def test_aggancia_per_titolo_e_piattaforma(self):
        giochi = [{"id": "nsw1:foo", "titolo": "Foo", "titolo_norm": "foo", "piattaforma": "nsw1", "barcode": []}]
        bc = [{"ean": "0045496597986", "titolo": "Foo", "titolo_norm": "foo", "piattaforma": "nsw1"}]
        self.assertEqual(aggancia_barcode(giochi, bc), 1)
        self.assertEqual(giochi[0]["barcode"], ["0045496597986"])
        self.assertEqual(bc[0]["esito"], "agganciato")
    def test_non_aggancia_la_piattaforma_sbagliata(self):
        giochi = [{"id": "nsw1:foo", "titolo": "Foo", "titolo_norm": "foo", "piattaforma": "nsw1", "barcode": []}]
        bc = [{"ean": "0045496597986", "titolo": "Foo", "titolo_norm": "foo", "piattaforma": "nsw2"}]
        self.assertEqual(aggancia_barcode(giochi, bc), 0)
        self.assertEqual(giochi[0]["barcode"], [])
        self.assertEqual(bc[0]["esito"], "orfano")
class TestUnisciBarcodeTuttiICandidati(unittest.TestCase):
    """Il merge dei barcode non perde piu' un EAN che l'utente ha in mano.

    Il caso reale: due scatole Italiane dello stesso titolo (Smash EU `0045496422882` e
    Smash UK `0045496422899`). Prima si prendeva UN solo EAN per titolo e la seconda
    perdeva in silenzio.
    """

    def test_unisci_barcode_tiene_tutti_gli_ean_del_titolo(self):
        from ingest import unisci_barcode
        gioco = {"titolo_norm": "foo", "barcode": []}
        per_titolo = {"foo": ["0045496422882", "0045496422899"]}
        barcode, aggiunti = unisci_barcode(gioco, per_titolo)
        self.assertEqual(aggiunti, 2)
        self.assertEqual(barcode, ["0045496422882", "0045496422899"])

    def test_unisci_barcode_non_duplica_un_ean_gia_presente(self):
        from ingest import unisci_barcode
        gioco = {"titolo_norm": "foo", "barcode": ["0045496422899"]}
        barcode, aggiunti = unisci_barcode(gioco, {"foo": ["0045496422899"]})
        self.assertEqual(aggiunti, 0)
        self.assertEqual(barcode, ["0045496422899"])

    def test_aggancia_barcode_raccoglie_tutti_i_candidati_del_titolo(self):
        """Due righe di fonte per lo STESSO gioco: due scatole, due EAN, entrambi agganciati.
        Prima `[:1]` ne teneva uno."""
        giochi = [{"id": "nsw1:foo", "titolo": "Foo", "titolo_norm": "foo",
                   "piattaforma": "nsw1", "barcode": []}]
        bc = [{"ean": "0045496422882", "titolo": "Foo", "titolo_norm": "foo", "piattaforma": "nsw1"},
              {"ean": "0045496422899", "titolo": "Foo", "titolo_norm": "foo", "piattaforma": "nsw1"}]
        self.assertEqual(aggancia_barcode(giochi, bc), 2)
        self.assertEqual(giochi[0]["barcode"], ["0045496422882", "0045496422899"])

    def test_aggancia_barcode_candidato_unico_ne_prende_uno_solo(self):
        """La modalita' `candidato_unico=True`: un EAN per gioco, mai due. E' il contratto di
        `arricchisci_barcode`, dove due EAN dello stesso titolo sono due scatole diverse e
        il gioco ne riceve UNA."""
        giochi = [{"id": "nsw1:foo", "titolo": "Foo", "titolo_norm": "foo",
                   "piattaforma": "nsw1", "barcode": []}]
        bc = [{"ean": "0045496422882", "titolo": "Foo", "titolo_norm": "foo", "piattaforma": "nsw1"},
              {"ean": "0045496422899", "titolo": "Foo", "titolo_norm": "foo", "piattaforma": "nsw1"}]
        self.assertEqual(aggancia_barcode(giochi, bc, candidato_unico=True), 1)
        self.assertEqual(len(giochi[0]["barcode"]), 1)


class TestChiaveTitoloBase(unittest.TestCase):
    """L'articolo in coda: le due scritture dello stesso titolo si incontrano.

    E' il caso dell'utente: `legend of zelda tears of the kingdom` (fonte) contro
    `legend of zelda tears of the kingdom the` (catalogo).
    """

    def test_l_articolo_in_coda_non_separa_le_due_scritture(self):
        from join import chiave_titolo_base
        self.assertEqual(chiave_titolo_base("legend of zelda tears of the kingdom the"),
                         chiave_titolo_base("legend of zelda tears of the kingdom"))

    def test_l_ordine_delle_parole_non_conta(self):
        from join import chiave_titolo_base
        self.assertEqual(chiave_titolo_base("the witcher 3 wild hunt"),
                         chiave_titolo_base("witcher 3 wild hunt the"))

    def test_le_parole_di_edizione_restano(self):
        """Il rimedio troppo aggressivo passa tutti gli altri test e sbaglia i prezzi:
        unire un'EDIZIONE al gioco base e' la fusione sbagliata gia' pagata due volte."""
        from join import chiave_titolo_base
        self.assertNotEqual(chiave_titolo_base("minecraft story mode complete adventure"),
                            chiave_titolo_base("minecraft"))
        self.assertNotEqual(chiave_titolo_base("9 r i p limited edition"),
                            chiave_titolo_base("9 r i p"))

    def test_un_titolo_di_una_sola_parola_non_sparisce(self):
        from join import chiave_titolo_base
        self.assertEqual(chiave_titolo_base("balatro"), "balatro")
        self.assertEqual(chiave_titolo_base("the"), "")


class TestUnisci(unittest.TestCase):
    def test_ogni_gioco_ha_la_stessa_forma_di_prezzo(self):
        """La regola delle rev. 2-3: ancora_tipo identico per TUTTI, sempre."""
        eu = [{"titolo": "Foo", "titolo_norm": "foo", "piattaforma": "nsw1", "cartuccia": True, "boxart": "b"}]
        us = [{"titolo": "Bar", "titolo_norm": "bar", "piattaforma": "nsw2", "cartuccia": False, "boxart": "b2"}]
        deku = [_deku(), _deku(slug="bar", titolo="Bar", titolo_norm="bar", listini=[59.99, None])]
        cat = unisci(eu, us, deku, [], [])
        self.assertTrue(cat)
        for g in cat:
            self.assertEqual(g["ancora_tipo"], "listino_medio")
            for sparito in ("rif", "rif_tipo", "edizione_rara"):
                self.assertNotIn(sparito, g)     # i campi della rev. 1 non esistono piu'
    def test_media_dai_listini_grezzi(self):
        # _deku() porta listini=[49.99, 44.90]: l'indice 0 e' il listino DIGITALE e
        # l'indice 1 quello FISICO (vedi _riga_listino in join.py). Da quando l'ancora
        # si calcola sui SOLI listini fisici, il valore e' 44.90, non la media 47.45.
        cat = unisci([{"titolo": "Foo", "titolo_norm": "foo", "piattaforma": "nsw1",
                       "cartuccia": True, "boxart": ""}], [], [_deku()], [], [])
        g = cat[0]
        self.assertEqual(g["ancora"], 44.90)
        self.assertEqual(g["ancora_n_listini"], 1)
        self.assertEqual(len(g["listini"]), 2)   # i listini restano entrambi nel dato
    def test_un_solo_listino_dichiarato(self):
        # Un solo listino FISICO (indice 1): l'ancora e' quello, dichiarato unico.
        cat = unisci([{"titolo": "Bar", "titolo_norm": "bar", "piattaforma": "nsw2",
                       "cartuccia": False, "boxart": ""}], [],
                     [_deku(slug="bar", titolo="Bar", titolo_norm="bar", listini=[None, 59.99])], [], [])
        g = cat[0]
        self.assertEqual(g["ancora"], 59.99)
        self.assertTrue(g["ancora_fonte_unica"])
    def test_gioco_senza_listino_resta_senza_ancora(self):
        cat = unisci([{"titolo": "Baz", "titolo_norm": "baz", "piattaforma": "nsw1",
                       "cartuccia": True, "boxart": ""}], [],
                     [_deku(slug="baz", titolo="Baz", titolo_norm="baz", listini=[None, None])], [], [])
        self.assertIsNone(cat[0]["ancora"])
        self.assertIsNone(cat[0]["ancora_n_listini"])
    def test_vinted_entra_come_statistica_mai_come_ancora(self):
        vinted = [{"titolo_norm": "foo", "tipo": "usato_mediano", "valore": 27.5, "n": 11,
                   "fonte": "vinted_switch_deals", "data_lettura": "2026-09-22",
                   "etichetta": "usato mediano su 11 annunci Vinted"}]
        cat = unisci([{"titolo": "Foo", "titolo_norm": "foo", "piattaforma": "nsw1",
                       "cartuccia": True, "boxart": ""}], [], [_deku()], [], vinted)
        g = cat[0]
        self.assertEqual([s["tipo"] for s in g["statistiche"]], ["minimo_negozio_oggi", "usato_mediano"])
        # L'usato NON ha spostato l'ancora. Il valore e' il solo listino fisico (44.90),
        # non la media col digitale (47.45): l'ancora e' la media dei listini FISICI.
        self.assertEqual(g["ancora"], 44.90)


class TestGate(unittest.TestCase):
    def _run(self, catalogo):
        import json as _j, os as _o, subprocess, tempfile
        with tempfile.TemporaryDirectory() as d:
            p = _o.path.join(d, "c.json")
            _j.dump(catalogo, open(p, "w", encoding="utf-8"))
            return subprocess.run([sys.executable, "scripts/verify.py", "--catalogo", p],
                                  capture_output=True, text=True)
    def _gioco(self, **kw):
        base = {"id": "nsw1:foo", "titolo": "Foo", "titolo_norm": "foo", "piattaforma": "nsw1",
                "cartuccia": True, "barcode": [], "ancora_tipo": "listino_medio",
                "listini": [{"tipo": "listino_fisico", "valore": 40.0, "fonte": "deku_deals",
                             "data_lettura": "2026-09-22", "etichetta": "listino cartuccia"}],
                "ancora": 40.0, "ancora_n_listini": 1, "ancora_fonte_unica": True,
                "ancora_dispersione": 0.0, "ancora_incerta": False, "statistiche": [], "note": ""}
        base.update(kw)
        return base
    def _catalogo(self, righe):
        return {"generato": "2026-09-30T18:00:00", "ancore": {"tolleranza": 0.15, "soglia_eur": 5.0},
                "righe": righe}
    def _base_abbondante(self):
        """600 giochi Switch 1 + 60 Switch 2: supera le soglie minime del gate (500 / 50).
        I primi due portano un EAN valido, altrimenti il gate fallisce giustamente sulla
        copertura barcode a 0%: un catalogo sano ha almeno un barcode. Il secondo e'
        EUROPERO (00454964...): senza, il gate fallisce sul merge CeX andato perso.
        Ogni gioco porta i tre prezzi di negozio CeX: il gate ora pretende >= 500
        giochi con 'usato_negozio', quindi un catalogo senza di essi non e' sano."""
        prezzi_cex = [
            {"tipo": "usato_negozio", "valore": 30.0, "n": 3, "fonte": "cex_it",
             "data_lettura": "2026-09-30", "etichetta": "Vendita usato"},
            {"tipo": "acquisto_contanti", "valore": 15.0, "n": 3, "fonte": "cex_it",
             "data_lettura": "2026-09-30", "etichetta": "Acquisto contanti"},
            {"tipo": "permuta", "valore": 20.0, "n": 3, "fonte": "cex_it",
             "data_lettura": "2026-09-30", "etichetta": "Permuta"},
        ]
        righe = [self._gioco(id=f"nsw1:g{i}", titolo_norm=f"g{i}", statistiche=list(prezzi_cex))
                 for i in range(600)]
        righe[0]["barcode"] = ["0045496597986"]
        righe[1]["barcode"] = ["0045496422004"]
        righe += [self._gioco(id=f"nsw2:g{i}", titolo_norm=f"g2{i}", piattaforma="nsw2",
                              statistiche=list(prezzi_cex),
                              barcode=["0045496597986"] if i == 0 else [])
                  for i in range(60)]
        return righe
    def test_gate_passa_su_un_catalogo_sano(self):
        r = self._run(self._catalogo(self._base_abbondante()))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
    def test_gate_fallisce_su_prezzo_senza_fonte(self):
        righe = [self._gioco(listini=[{"tipo": "listino_fisico", "valore": 40.0}])] + self._base_abbondante()
        r = self._run(self._catalogo(righe))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("fonte", r.stdout + r.stderr)
    def test_gate_fallisce_su_ancora_incoerente(self):
        """ancora dichiarata 99 ma i listini dicono 40: il verdetto non avrebbe base."""
        r = self._run(self._catalogo([self._gioco(ancora=99.0)] + self._base_abbondante()))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ancora", (r.stdout + r.stderr).lower())
    def test_gate_fallisce_su_ancora_tipo_diverso(self):
        """Un gioco giudicato con un metro diverso: e' esattamente cio' che le rev. 2-3 vietano."""
        r = self._run(self._catalogo([self._gioco(ancora_tipo="usato_medio")] + self._base_abbondante()))
        self.assertNotEqual(r.returncode, 0)
    def test_gate_fallisce_su_usato_con_pochi_comparabili(self):
        righe = [self._gioco(statistiche=[{"tipo": "usato_mediano", "valore": 20.0, "n": 2,
                                           "fonte": "vinted_switch_deals",
                                           "data_lettura": "2026-09-22",
                                           "etichetta": "usato mediano su 2 annunci"}]),
                 ] + self._base_abbondante()
        r = self._run(self._catalogo(righe))
        self.assertNotEqual(r.returncode, 0)
    def test_gate_fallisce_su_barcode_invalido(self):
        r = self._run(self._catalogo([self._gioco(barcode=["045496642999"])] + self._base_abbondante()))
        self.assertNotEqual(r.returncode, 0)
    def test_gate_fallisce_senza_barcode_europei(self):
        """Un catalogo coi soli codici americani e' la regressione silenziosa del merge
        CeX: le scatole italiane restano invisibili. Il gate deve rifiutarlo."""
        righe = self._base_abbondante()
        for g in righe:
            g["barcode"] = [e for e in g["barcode"] if not (e.startswith("0045496") and len(e) > 7 and e[7] in "24")]
        r = self._run(self._catalogo(righe))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("europeo", (r.stdout + r.stderr).lower())


if __name__ == "__main__":
    unittest.main()


class TestNoDuplicati(unittest.TestCase):
    """Un titolo che combacia con piu' righe di una fonte non deve produrre statistiche doppie."""

    def test_statistiche_senza_duplicati(self):
        eu = [{"titolo": "Foo", "titolo_norm": "foo", "piattaforma": "nsw1", "cartuccia": True, "boxart": ""}]
        # due righe Deku per lo STESSO titolo normalizzato (succede con le riedizioni)
        deku = [_deku(), _deku(slug="foo-2", minimo_negozio_oggi=29.9)]
        cat = unisci(eu, [], deku, [], [])
        g = cat[0]
        tipi = [s["tipo"] for s in g["statistiche"]]
        self.assertEqual(tipi.count("minimo_negozio_oggi"), 1,
                         f"minimo_negozio_oggi duplicato: {tipi}")


class TestStatisticheCeX(unittest.TestCase):
    """I tre prezzi CeX diventano voci di statistiche[] con fonte e data, come ogni
    altro numero del progetto (regola P5). NON vanno nel campo 'ancora': l'ancora e'
    il listino, e mescolarli renderebbe il confronto col prezzo digitato incoerente."""

    def test_crea_le_tre_statistiche(self):
        from ingest import statistiche_da_cex
        r = {"ean": "0045496422004", "prezzo_vendita": 30.0, "prezzo_contanti": 15.0,
             "prezzo_permuta": 20.0, "negozi": 6, "fonte": "cex_it", "data_lettura": "2026-09-30"}
        s = statistiche_da_cex(r)
        tipi = {x["tipo"]: x["valore"] for x in s}
        self.assertEqual(tipi.get("usato_negozio"), 30.0)
        self.assertEqual(tipi.get("acquisto_contanti"), 15.0)
        self.assertEqual(tipi.get("permuta"), 20.0)
        for x in s:
            self.assertEqual(x["fonte"], "cex_it")
            self.assertEqual(x["data_lettura"], "2026-09-30")
            self.assertTrue(x["etichetta"], "ogni numero ha la sua etichetta")

    def test_salta_i_prezzi_assenti(self):
        from ingest import statistiche_da_cex
        r = {"prezzo_vendita": 30.0, "prezzo_contanti": None, "prezzo_permuta": None,
             "negozi": 1, "fonte": "cex_it", "data_lettura": "2026-09-30"}
        s = statistiche_da_cex(r)
        self.assertEqual(len(s), 1)
        self.assertEqual(s[0]["tipo"], "usato_negozio")

    def test_non_duplica_una_statistica_gia_presente(self):
        """Se un gioco ha gia' un prezzo dell'usato da un'altra fonte, quello di CeX
        non lo sostituisce: si tiene la fonte piu' autorevole per tipo."""
        from ingest import aggiungi_statistiche_cex
        g = {"id": "nsw1:x", "statistiche": [
            {"tipo": "usato_negozio", "valore": 25.0, "fonte": "altra", "data_lettura": "2026-01-01",
             "etichetta": "Vendita usato"}]}
        r = {"prezzo_vendita": 30.0, "prezzo_contanti": 15.0, "prezzo_permuta": None,
             "negozi": 2, "fonte": "cex_it", "data_lettura": "2026-09-30"}
        aggiungi_statistiche_cex(g, r)
        tipi = [s["tipo"] for s in g["statistiche"]]
        self.assertEqual(tipi.count("usato_negozio"), 1, "non deve duplicare")
        self.assertEqual(g["statistiche"][0]["fonte"], "altra", "non deve sovrascrivere")
        self.assertIn("acquisto_contanti", tipi, "ma deve aggiungere i tipi mancanti")

    def test_etichette_senza_tono(self):
        """Le etichette sono DATI, non consigli: nessun imperativo, nessun aggettivo
        di giudizio. E' il requisito esplicito dell'utente."""
        from ingest import statistiche_da_cex
        r = {"prezzo_vendita": 30.0, "prezzo_contanti": 15.0, "prezzo_permuta": 20.0,
             "negozi": 1, "fonte": "cex_it", "data_lettura": "2026-09-30"}
        vietate = FRASI_VIETATE_NEL_TESTO
        for x in statistiche_da_cex(r):
            bassa = x["etichetta"].lower()
            for v in vietate:
                self.assertNotIn(v, bassa, f"etichetta con tono: {x['etichetta']!r}")


if __name__ == "__main__":
    unittest.main()

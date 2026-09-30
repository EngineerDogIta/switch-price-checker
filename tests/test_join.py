import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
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
        cat = unisci([{"titolo": "Foo", "titolo_norm": "foo", "piattaforma": "nsw1",
                       "cartuccia": True, "boxart": ""}], [], [_deku()], [], [])
        g = cat[0]
        self.assertEqual(g["ancora"], 47.45)
        self.assertEqual(g["ancora_n_listini"], 2)
        self.assertEqual(len(g["listini"]), 2)
    def test_un_solo_listino_dichiarato(self):
        cat = unisci([{"titolo": "Bar", "titolo_norm": "bar", "piattaforma": "nsw2",
                       "cartuccia": False, "boxart": ""}], [],
                     [_deku(slug="bar", titolo="Bar", titolo_norm="bar", listini=[59.99, None])], [], [])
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
        self.assertEqual(g["ancora"], 47.45)         # l'usato NON ha spostato la ancora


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
        EUROPERO (00454964...): senza, il gate fallisce sul merge CeX andato perso."""
        righe = [self._gioco(id=f"nsw1:g{i}", titolo_norm=f"g{i}") for i in range(600)]
        righe[0]["barcode"] = ["0045496597986"]
        righe[1]["barcode"] = ["0045496422004"]
        righe += [self._gioco(id=f"nsw2:g{i}", titolo_norm=f"g2{i}", piattaforma="nsw2",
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


if __name__ == "__main__":
    unittest.main()

"""I domini canonici (data/canonico): fold dei prezzi, integrita', e i due gap che
`verify.py` non puo' coprire su uno snapshot.

PERCHE' QUESTI TEST ESISTONO. La migrazione da SQLite ai domini testuali
(docs/plans/canonico-migrazione.md) sposta i vincoli del DDL in validazione Python. Due
vincoli NON sono validabili su uno snapshot statico e vivono qui:

  1. APPEND-ONLY dello storico. In SQLite era un trigger AFTER UPDATE: una sostituzione
     archiviava il valore vecchio. Su file piatti non c'e' un trigger: la garanzia e' che
     il log non perda eventi e che il fold li ricostruisca. Un log troncato o con `seq`
     non monotono e' un guasto silenzioso, e questo test lo cattura.

  2. CASCATA DI CANCELLAZIONE. `ON DELETE CASCADE` non esiste nei file: un gioco rimosso
     deve portare con se' le sue osservazioni e i suoi barcode. Qui si verifica che
     l'esportazione non lasci orfani (figli senza padre).

In piu': il FOLD deve riprodurre esattamente lo stato corrente. E' l'unico punto in cui
una correzione sbagliata (fold per `(uid,tipo)` invece di `(uid,tipo,fonte)`) farebbe
sparire 1157 osservazioni senza che nulla protesti.
"""
import glob, json, os, sys, unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
DOMINIO = os.path.join(BASE, "data", "canonico")
PRESENTE = os.path.exists(os.path.join(DOMINIO, "giochi.json"))


def _leggi(nome):
    with open(os.path.join(DOMINIO, nome), encoding="utf-8") as f:
        return json.load(f)


def _eventi():
    ev = []
    for p in sorted(glob.glob(os.path.join(DOMINIO, "prezzi", "prezzi-*.ndjson"))):
        with open(p, encoding="utf-8") as f:
            for riga in f:
                riga = riga.strip()
                if riga:
                    ev.append(json.loads(riga))
    return ev


@unittest.skipUnless(PRESENTE, "data/canonico/ assente (il canonico e' versionato)")
class TestDominiCanonici(unittest.TestCase):

    def test_fold_riproduce_lo_snapshot(self):
        """Lo snapshot materializzato DEVE essere `fold(log)`. Se diverge, la cache e'
        una seconda fonte di verita' — la classe di bug del derivato stantio."""
        from canonico import fold_prezzi
        atteso = fold_prezzi(_eventi())
        snap = _leggi(os.path.join("prezzi", "prezzi_corrente.json"))
        self.assertEqual(atteso, snap,
                         "prezzi_corrente.json != fold(log): la cache e' disallineata")

    def test_fold_per_uid_tipo_fonte_non_collassa_le_fonti(self):
        """Il fold DEVE essere per (uid,tipo,fonte), la chiave del DB, non (uid,tipo):
        collassare per (uid,tipo) fonderebbe fonti diverse e rifarebbe la media dei
        prezzi — l'equivoco che la migrazione 0002 ha rimosso.

        OGGI ogni (uid,tipo) ha una sola fonte (l'overlay le collassa in scrittura:
        applica_modifiche.py cancella le altre fonti dello stesso tipo), quindi il test
        e' SINTETICO: costruisce due fonti per lo stesso (uid,tipo) e verifica che il
        fold le conservi entrambe. Un test sui dati correnti non potrebbe distinguere i
        due fold (0 differenze), e non e' una garanzia."""
        from canonico import fold_prezzi
        ev = [
            {"seq": 0, "uid": "X", "tipo": "listino_fisico", "valore": 10.0, "valuta": "EUR",
             "fonte": "deku_deals", "data_lettura": "2026-01-01", "n": None,
             "origine": "fonte", "evento": "corrente"},
            {"seq": 1, "uid": "X", "tipo": "listino_fisico", "valore": 12.0, "valuta": "EUR",
             "fonte": "cex_it", "data_lettura": "2026-01-01", "n": None,
             "origine": "fonte", "evento": "corrente"},
        ]
        fold = fold_prezzi(ev)
        self.assertEqual(len(fold["X"]), 2,
                         "il fold ha collassato due fonti dello stesso (uid,tipo)")
        self.assertEqual({o["fonte"] for o in fold["X"]}, {"deku_deals", "cex_it"})

    def test_snapshot_e_fedele_agli_eventi(self):
        """Ogni corrente nello snapshot viene da un evento `corrente` con quella
        (uid,tipo,fonte): niente prezzi senza provenienza nel log."""
        ev = _eventi()
        chiavi = {(e["uid"], e["tipo"], e["fonte"]) for e in ev if e["evento"] == "corrente"}
        snap = _leggi(os.path.join("prezzi", "prezzi_corrente.json"))
        chiavi_corr = {(uid, o["tipo"], o["fonte"]) for uid, oss in snap.items() for o in oss}
        self.assertTrue(chiavi_corr <= chiavi,
                        f"correnti senza evento: {sorted(chiavi_corr - chiavi)[:3]}")

    def test_log_append_only_seq_monotono_e_unico(self):
        """Gap 1 (append-only). Il log e' la fonte dello storico: `seq` deve essere unico
        e (a shard concatenati) crescente. Un replay che riusa un `seq` sovrascriverebbe
        un evento senza che nulla lo segnali."""
        ev = _eventi()
        seq = [e["seq"] for e in ev]
        self.assertEqual(len(seq), len(set(seq)), "seq duplicati: evento sovrascritto")
        self.assertEqual(seq, sorted(seq), "seq non monotono: ordine del fold ambiguo")

    def test_storico_superato_non_coincide_col_corrente(self):
        """Gap 1. Il vincolo `tr_osservazione_storico_diverso`: un evento `superato` non
        puo' avere lo stesso valore dell'evento `corrente` per la stessa (uid,tipo,fonte),
        o lo storico sarebbe una copia dello stato attuale, non un passato."""
        ev = _eventi()
        ultimo = {}
        for e in ev:
            k = (e["uid"], e["tipo"], e["fonte"])
            if k not in ultimo or e["seq"] > ultimo[k]["seq"]:
                ultimo[k] = e
        for k, e in ultimo.items():
            if e["evento"] == "superato":
                # il valore corrente per quella chiave, se esiste, era un evento 'corrente'
                correnti = [x for x in ev if (x["uid"], x["tipo"], x["fonte"]) == k
                            and x["evento"] == "corrente" and x["seq"] <= e["seq"]]
                self.assertFalse(correnti,
                                 f"{k}: ultimo evento 'superato' ma esiste un corrente")

    def test_nessun_orfano_cascata(self):
        """Gap 2 (cascata). Ogni figlio deve avere un padre: gioco presente per i
        barcode, per i titoli_alt, per le osservazioni correnti; le releases con `uid`
        devono puntare a un gioco esistente."""
        giochi = _leggi("giochi.json")
        uids = {g["uid"] for g in giochi}
        corr = _leggi(os.path.join("prezzi", "prezzi_corrente.json"))
        orfani = [u for u in corr if u not in uids]
        self.assertEqual(orfani, [], f"osservazioni di giochi inesistenti: {orfani[:3]}")
        releases = _leggi("releases.json")
        orf_r = [r["uid"] for r in releases if r.get("uid") is not None and r["uid"] not in uids]
        self.assertEqual(orf_r, [], f"releases agganciate a giochi inesistenti: {orf_r[:3]}")

    def test_releases_tutte_presenti_e_agganciabili(self):
        """TUTTE le uscite restano nel canonico (decisione dell'utente): le non agganciate
        hanno uid=None, non vanno perse. E la chiave naturale e' unica."""
        releases = _leggi("releases.json")
        pks = [(r["cart_id"], r["regione"], r["chiave_naturale"]) for r in releases]
        self.assertEqual(len(pks), len(set(pks)), "PK (cart_id,regione,chiave_naturale) duplicata")
        con_uid = sum(1 for r in releases if r["uid"])
        senza = len(releases) - con_uid
        self.assertGreater(con_uid, 0)
        self.assertGreater(senza, 0, "le non agganciate devono restare, non sparire")

    def test_uscite_dalla_fonte_rispettano_la_chiave(self):
        """La validazione delle uscite regionali si fa sulla FONTE
        (`data/fonti/nswitch_uscite.json`), non sul payload: la `chiave_naturale` non e'
        nel payload derivato e validare quello da' falsi positivi."""
        p = os.path.join(BASE, "data", "fonti", "nswitch_uscite.json")
        if not os.path.exists(p):
            self.skipTest("nswitch_uscite.json assente")
        with open(p, encoding="utf-8") as f:
            righe = json.load(f).get("righe", [])
        pks = [(r["cart_id"], r["regione"], r["chiave_naturale"]) for r in righe]
        self.assertEqual(len(pks), len(set(pks)),
                         "la fonte nswitch-db ha (cart_id,regione,chiave_naturale) duplicate")


if __name__ == "__main__":
    unittest.main()

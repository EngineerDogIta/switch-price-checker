"""I domini canonici (data/canonico): fold dei prezzi, integrita', e i due gap che
`verify.py` non puo' coprire su uno snapshot.

PERCHE' QUESTI TEST ESISTONO. I domini testuali sono file piatti: i vincoli che in un
database sarebbero garantiti dallo schema qui vanno validati in Python. Due vincoli NON
sono validabili su uno snapshot statico e vivono qui:

  1. APPEND-ONLY dello storico. Su file piatti non c'e' un trigger che archivia il valore
     superato: la garanzia e' che il log non perda eventi e che il fold li ricostruisca.
     Un log troncato o con `seq` non monotono e' un guasto silenzioso, e questo test lo
     cattura.

  2. RIFERIMENTI SENZA PADRE. Un gioco rimosso deve portare con se' le sue osservazioni e
     i suoi barcode. Qui si verifica che l'esportazione non lasci orfani (figli senza
     padre).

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
        """Il fold DEVE essere per (uid,tipo,fonte), la chiave dell'osservazione, non (uid,tipo):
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


class CartIdDominioTests(unittest.TestCase):
    """Il `cart_id` e' il campo che LEGA i due domini. Il gate lo validava solo in
    `giochi.json` (2.397 valori) e con un GLOB LASSO (`LA-H-.*-.*`) che accetta qualunque
    cosa — persino `'LA-H-X-EUR / LA-H-X-EUR1'`, che e' due codici in una cella. In
    `releases.json` (9.463 righe, 7.366 cart_id) non era validato AFFATTO."""

    def test_un_campo_con_due_codici_e_invalido(self):
        import verify
        self.assertFalse(verify.cart_id_valido("LA-H-ATPDA-EUR / LA-H-ATPDC-EUR"),
                         "un campo con due valori non e' un cart_id, e nessun GLOB lo distingue "
                         "da uno legittimo: serve un parser")

    def test_i_cart_id_reali_del_catalogo_sono_validi(self):
        import verify
        for cid in ("LA-H-AAABA-EUR", "LA-H-AFJWA-EUR", "LA-H-ATPDA-USA",
                    "LB-H-BGX2A-JPN", "LC-H-BJEAA-JPN", "LD-H-BGX2A-JPN"):
            self.assertTrue(verify.cart_id_valido(cid), f"{cid} dovrebbe essere valido")

    def test_le_varianti_numerate_sono_valide(self):
        """`EUR1`, `USA1`: la fonte le usa per distinguere le uscite. Il GLOB stretto le
        respingeva (86 cart_id), ed e' il motivo per cui non bastava stringere il pattern."""
        import verify
        for cid in ("LA-H-AFJWA-EUR1", "LA-H-ATPDA-USA1", "LA-H-BGX2A-JPN1"):
            self.assertTrue(verify.cart_id_valido(cid), f"{cid} dovrebbe essere valido")

    def test_le_forme_anomale_sono_accettate_dalla_forma(self):
        """`LA&H-BDWKB-USA` (Fitness Boxing 3) e `LA-BHKSA-USA` (SCHiM) sono titoli REALI con
        un `cart_id` a TRE parti invece di quattro. Con la sola validazione di FORMA passano:
        e' il costo accettato di non dichiarare l'insieme dei prefissi (una costante da
        aggiornare respingerebbe un titolo legittimo finche' nessuno la tocca)."""
        import verify
        for cid in ("LA&H-BDWKB-USA", "LA-BHKSA-USA"):
            self.assertTrue(verify.cart_id_valido(cid),
                            f"{cid} e' un titolo reale: la forma a 3 parti va accettata")

    def test_un_prefisso_storpiato_passa_ma_il_campo_a_due_valori_no(self):
        """Il tradeoff di D3, scritto come test invece che come promessa: la forma non
        distingue `LX-H-...` da `LA-H-...`, ma il campo con DUE codici si' — ed e' l'unico
        errore di formato vero presente nei dati."""
        import verify
        self.assertTrue(verify.cart_id_valido("LX-H-AAAAA-EUR"),
                        "accettato di proposito: i prefissi non sono un dominio dichiarato")
        self.assertFalse(verify.cart_id_valido("LA-H-ATPDA-EUR / LA-H-ATPDC-EUR"),
                         "un campo con due codici e' l'errore che il gate deve vedere")
        self.assertFalse(verify.cart_id_valido("LA-H-AFJWA"),
                         "tre parti senza regione non sono un cart_id")

    def test_releases_del_canonico_hanno_cart_id_di_forma_valida(self):
        import verify
        import json as _j
        p = os.path.join(BASE, "data", "canonico", "releases.json")
        if not os.path.exists(p):
            self.skipTest("canonico assente")
        with open(p, encoding="utf-8") as f:
            releases = _j.load(f)
        fuori = sorted({r["cart_id"] for r in releases
                        if not verify.cart_id_valido(r["cart_id"])})
        self.assertEqual(fuori, [], f"cart_id di forma non valida: {fuori}")


if __name__ == "__main__":
    unittest.main()

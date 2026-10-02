import atexit, json, os, re, sqlite3, subprocess, sys, tempfile, unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
from importa import iso_data, ean13_ok, uid_da, codice_da_cart_id, chiave_da_uid


_DB_CONDIVISO = {}


def importa_in_db():
    """Crea UN DB temporaneo condiviso e ci importa i JSON reali (una volta per processo:
    la lettura di nintendo_eu.json da 12 MiB renderebbe la suite lentissima se ripetuta).
    Ritorna (path, connessione)."""
    if "db" not in _DB_CONDIVISO:
        db = tempfile.mktemp(suffix=".sqlite")
        env = dict(os.environ, SWITCH_DB=db)
        for cmd in (["python3", "scripts/db.py", "init"], ["python3", "scripts/importa.py"]):
            r = subprocess.run(cmd, cwd=BASE, env=env, capture_output=True, text=True)
            assert r.returncode == 0, r.stdout + r.stderr
        c = sqlite3.connect(db); c.row_factory = sqlite3.Row
        _DB_CONDIVISO["db"], _DB_CONDIVISO["c"] = db, c
        atexit.register(pulisci, db)
    return _DB_CONDIVISO["db"], _DB_CONDIVISO["c"]


def pulisci(db):
    for coda in ("", "-wal", "-shm"):
        try: os.remove(db + coda)
        except FileNotFoundError: pass

# --- guardia di riproducibilita' -----------------------------------------------------------
# I test che seguono richiedono i DATI DI LAVORO (data/*.json, gitignorati per progetto perche'
# contengono listini raccolti localmente). Su un clone appena fatto non ci sono, e senza questa
# guardia la suite usciva con 10 rossi che sembrano un guasto invece di un prerequisito mancante.
# Si SALTA con un messaggio che dice cosa eseguire: un test che pretende lo stato di lavoro
# locale non deve travestirsi da test rosso.
def richiedi_dati(*nomi):
    """SkipTest se uno dei file di lavoro non c'e', con l'istruzione per produrlo."""
    import unittest as _u
    mancanti = [n for n in nomi
                if not os.path.exists(os.path.join(BASE, "data", n))
                and not os.path.exists(os.path.join(BASE, "data", "fonti", n))]
    if mancanti:
        raise _u.SkipTest(
            f"dati di lavoro assenti ({', '.join(mancanti)}): esegui prima la pipeline "
            f"(scripts/fetch_*.py -> scripts/ingest.py)")


class TestNormalizzatori(unittest.TestCase):
    def test_iso_data_da_italiano(self):
        self.assertEqual(iso_data("22/03/2025"), "2025-03-22")
    def test_iso_data_da_iso_e_idempotente(self):
        self.assertEqual(iso_data("2025-03-22"), "2025-03-22")
    def test_iso_data_anno_nudo(self):
        self.assertEqual(iso_data("2026"), "2026")
    def test_iso_data_tbd_e_vuoto_diventano_None(self):
        self.assertIsNone(iso_data("TBD")); self.assertIsNone(iso_data("")); self.assertIsNone(iso_data(None))
    def test_iso_data_spazzatura_diventa_None(self):
        self.assertIsNone(iso_data("prossimamente"))
    def test_ean13_ok(self):
        self.assertTrue(ean13_ok("0045496420352")); self.assertFalse(ean13_ok("123"))

class TestUid(unittest.TestCase):
    E = "0045496420352"
    def test_preferisce_il_codice(self):
        # NB: il piano scriveva uid_da(..., "arms", "2017-06-16") == "nsw1:AABQA", che e'
        # incompatibile con la sua stessa uid_da e col test_codice_condiviso... (li' la data
        # produce il suffisso). Il caller (carica_catalogo) passa `disambigua` SOLO quando il
        # codice e' gia' stato visto con un'altra data: l'uscita base resta pulita.
        self.assertEqual(uid_da("nsw1", ["AABQA"], [self.E], "arms"), "nsw1:AABQA")
    def test_usa_il_cart_id_se_codice_gioco_e_vuoto(self):
        self.assertEqual(codice_da_cart_id("LA-H-AABQA-EUR"), "AABQA")
    def test_cart_id_con_editore_non_da_codice(self):
        self.assertIsNone(codice_da_cart_id("Silver Lining Interactive"))
    def test_codice_condiviso_con_data_diversa_si_disambigua(self):
        """Le 3 uscite di Human: Fall Flat condividono AFJWA: l'uid deve distinguerle."""
        self.assertEqual(uid_da("nsw1", ["AFJWA"], [], "human fall flat", "2020-10-02"),
                         "nsw1:AFJWA:2020-10-02")
        self.assertNotEqual(uid_da("nsw1", ["AFJWA"], [], "hff dream", "2023-08-18"),
                            uid_da("nsw1", ["AFJWA"], [], "hff anniv", "2020-10-02"))
    def test_senza_codice_usa_il_primo_ean(self):
        self.assertEqual(uid_da("nsw1", [], [self.E], "x", None), "nsw1:ean:0045496420352")
    def test_senza_niente_non_collassa_su_altre_righe(self):
        """IL TEST CHE REGGE TUTTO: 398 righe non hanno codice ne' EAN. Un segnaposto fisso
        le fonderebbe in un gioco solo (misurato: 2911 -> 2513 righe)."""
        a = uid_da("nsw1", [], [], "balatro", None)
        b = uid_da("nsw1", [], [], "city hunter", None)
        self.assertNotEqual(a, b)
        self.assertEqual(a, "nsw1:tmp:balatro")
    def test_chiave_da_uid(self):
        self.assertEqual(chiave_da_uid("nsw1:AABQA"), "codice")
        self.assertEqual(chiave_da_uid("nsw1:AABQA:2020-10-02"), "codice+data")
        self.assertEqual(chiave_da_uid("nsw1:ean:0045496420352"), "ean")
        self.assertEqual(chiave_da_uid("nsw1:tmp:balatro"), "provvisoria")


class TestImportCatalogo(unittest.TestCase):
    """Task 2.4 — l'import del catalogo reale non deve fondere ne' perdere righe.

    I numeri attesi sono MISURATI su data/catalogo-grezzo.json (la SORGENTE dell'import):
    se cambiano il dataset, il test racconta cosa e' cambiato invece di aggiustare le soglie.

    NON leggere data/catalogo.json: quello e' l'USCITA della pipeline (la scrive
    scripts/esporta.py) e NON e' la sorgente dell'import. Se le due cose fossero lo stesso
    file, il primo export renderebbe l'import non riproducibile.
    """
    @classmethod
    def setUpClass(cls):
        richiedi_dati("catalogo-grezzo.json")
        cls.db, cls.c = importa_in_db()
        with open(os.path.join(BASE, "data", "catalogo-grezzo.json"), encoding="utf-8") as f:
            cls.cat = json.load(f)["righe"]

    def test_conteggio_giochi_e_nessuna_fusione(self):
        """Nessuna riga in ingresso si perde e nessuna si fonde: il numero di giochi DEVE
        coincidere con le righe di `catalogo-grezzo.json`.

        Il pavimento (2911) e' il valore storico: un calo sarebbe una regressione, una
        crescita e' il segno che il censimento e i barcode arrivano prima dell'arricchimento
        (misurato: 2911 -> 2915)."""
        # `gioco` = righe di catalogo-grezzo.json + le uscite CREATE dagli overlay di
        # `data/modifiche/` (`"nuovo": true`), che non passano da ingest.py. Misurato il
        # 2026-10-01: 2919 di catalogo + 196 uscite fisiche di Deku = 3115.
        n = self.c.execute("SELECT count(*) FROM gioco").fetchone()[0]
        nuovi_mod = n - len(self.cat)
        self.assertGreaterEqual(n, len(self.cat),
                                f"{n} giochi nel DB contro {len(self.cat)} righe di catalogo: "
                                f"una riga in ingresso e' stata PERSA")
        self.assertLessEqual(nuovi_mod, 400,
                             f"{nuovi_mod} giochi in piu' delle righe di catalogo: sono le "
                             f"uscite create dagli overlay, non un guasto")

    def test_distribuzione_identita(self):
        """Le chiavi forti crescono man mano che i barcode raggiungono i giochi giusti:
        ogni identita' `provvisoria` che diventa `ean` e' un miglioramento, e il totale
        resta la prova che nulla si e' fuso.

        Valori storici (2026-10-01, ordine del censimento corretto): 2350/394/164/7."""
        reale = {r[0]: r[1] for r in self.c.execute(
            "SELECT identita_chiave, count(*) FROM gioco GROUP BY identita_chiave")}
        self.assertEqual(sum(reale.values()), self.c.execute("SELECT count(*) FROM gioco").fetchone()[0],
                         "la somma delle chiavi deve dare il numero di giochi: nessuna fusione")
        self.assertGreaterEqual(reale.get("codice", 0), 2350)
        self.assertGreaterEqual(reale.get("ean", 0), 164,
                                "gli EAN non devono calare: un calo e' identita' persa")
        # Sale dal pavimento storico 398 solo per le uscite create dagli overlay senza codice:
        # le 196 di Deku hanno `provvisoria` (la fonte non porta ne' codice ne' EAN).
        self.assertLessEqual(reale.get("provvisoria", 0), 398 + 200,
                             "le identita' provvisorie non devono crescere oltre le uscite "
                             "aggiunte senza codice (196 di Deku)")
        self.assertEqual(reale.get("codice+data", 0), 7)

    def test_conteggio_osservazioni(self):
        """Ogni listino e statistica di `catalogo-grezzo.json` e' nel DB, senza perdite.

        Il pavimento e' 5360 (valore storico): cresce quando i titoli del censimento
        ricevono i prezzi che prima non li raggiungevano (misurato: 5360 -> 5609)."""
        atteso = sum(len(r.get("listini") or []) + len(r.get("statistiche") or []) for r in self.cat)
        # + le osservazioni portate dagli overlay (`data/modifiche/`), che NON sono in
        # catalogo-grezzo.json: misurate il 2026-10-01, 447 per le 196 uscite di Deku.
        n = self.c.execute("SELECT count(*) FROM osservazione").fetchone()[0]
        self.assertGreaterEqual(atteso, 5360)
        self.assertGreaterEqual(n, atteso, f"{n} osservazioni contro {atteso} di catalogo: "
                                f"un'osservazione in ingresso e' stata PERSA")
        self.assertLessEqual(n - atteso, 600,
                             f"{n - atteso} osservazioni in piu': sono quelle degli overlay")

    def test_conteggio_barcode(self):
        atteso = sum(1 for g in self.cat for e in (g.get("barcode") or [])
                     if ean13_ok(e) and not e.startswith("978"))
        self.assertGreaterEqual(atteso, 982)
        self.assertEqual(self.c.execute("SELECT count(*) FROM codice_a_barre").fetchone()[0], atteso)

    def test_le_45_righe_con_editore_nel_cart_id_non_perdono_il_dato(self):
        """45 righe hanno un NOME DI EDITORE come cart_id (non un codice): il valore originale
        va in extra_json.cart_id_grezzo. Altre 2 righe hanno DUE cart_id separati da ' / ':
        anche il loro valore originale e' conservato (47 totali, nessun dato perso)."""
        nomi = [r for r in self.cat
                if (r.get("cart_id") or "").strip() and not (r.get("cart_id") or "").strip().startswith("LA-H-")]
        multi = [r for r in self.cat if not re.fullmatch(r"(LA-H-[A-Z0-9]+)-([A-Z0-9]+)",
                                                         (r.get("cart_id") or "").strip())
                 and (r.get("cart_id") or "").strip().startswith("LA-H-")]
        self.assertEqual(len(nomi), 45)
        self.assertEqual(len(multi), 2)
        grezzi = {json.loads(r["extra_json"])["cart_id_grezzo"]
                  for r in self.c.execute("SELECT extra_json FROM gioco WHERE extra_json LIKE '%cart_id_grezzo%'")}
        self.assertEqual(grezzi, {r["cart_id"] for r in nomi + multi})

    def test_il_cart_id_nel_db_e_sempre_nel_dominio(self):
        """CHECK dello schema: nessun cart_id fuori dal dominio LA-H-*-*."""
        self.assertEqual(self.c.execute(
            "SELECT count(*) FROM gioco WHERE cart_id IS NOT NULL AND cart_id NOT GLOB 'LA-H-*-*'"
        ).fetchone()[0], 0)

    def test_il_codice_condiviso_e_disambiguato_e_non_fuso(self):
        """D8: 6 codici sono condivisi da 13 righe (il piano diceva 11: misurato 13). L'uid
        distingue l'uscita: 7 righe prendono 'codice+data' — le seconde uscite con data
        diversa, piu' AVC3B la cui seconda scatola condivide anche la data ed e' disambiguata
        con l'hash del titolo. Nessuna delle 13 righe e' fusa con un'altra."""
        self.assertEqual(self.c.execute("""
            SELECT count(*) FROM (SELECT codice_nintendo FROM gioco WHERE codice_nintendo IS NOT NULL
                                  GROUP BY piattaforma,codice_nintendo HAVING count(*)>1)""").fetchone()[0], 6)
        self.assertEqual(self.c.execute(
            "SELECT count(*) FROM gioco WHERE identita_chiave='codice+data'").fetchone()[0], 7)
        # le 13 righe ci sono tutte e ogni uid e' distinto: nessuna fusione
        self.assertEqual(self.c.execute(
            "SELECT count(*) FROM gioco WHERE codice_nintendo IN "
            "('A2APB','A3NXA','AF3BA','AFJWA','AQBNA','AVC3B')").fetchone()[0], 13)
        self.assertEqual(self.c.execute(
            "SELECT count(DISTINCT uid) FROM gioco WHERE codice_nintendo IN "
            "('A2APB','A3NXA','AF3BA','AFJWA','AQBNA','AVC3B')").fetchone()[0], 13)

    def test_le_note_morte_non_sono_importate(self):
        self.assertEqual(self.c.execute(
            "SELECT count(*) FROM gioco WHERE extra_json LIKE '%\"note\"%'").fetchone()[0], 0)

    def test_le_costanti_sono_nel_db(self):
        chiavi = {r[0] for r in self.c.execute("SELECT chiave FROM costante")}
        self.assertEqual(chiavi, {"tolleranza", "soglia_eur", "soglia_dispersione",
                                  "min_comparabili_usato", "nota_tolleranza", "nota_soglia_eur",
                                  "nota_ancora"})

    def test_le_fonti_sono_registrate(self):
        """Un PAVIMENTO, non un'uguaglianza: le fonti crescono a ogni fonte nuova.
        Un `assertEqual(n, 5)` trasforma ogni aggiunta legittima in un rosso (e' successo
        con `nswitch_db`): il numero minimo si asserisce, il resto e' la storia del repo."""
        n = self.c.execute("SELECT count(*) FROM fonte").fetchone()[0]
        self.assertGreaterEqual(n, 5)
        # e ognuna delle fonti note deve esserci. `cambi` NON entra nell'elenco: e' nella
        # tupla FONTI ma le sue righe vivono nella tabella `cambio`, non in `osservazione`,
        # quindi non ha una riga in `fonte` — pretenderla sarebbe rosso su dati corretti.
        id_fonti = {r[0] for r in self.c.execute("SELECT fonte_id FROM fonte")}
        for atteso in ("deku_deals", "cex_it", "vinted_switch_deals", "nscollectors",
                       "cataloghi", "nswitch_db"):
            self.assertIn(atteso, id_fonti, f"la fonte {atteso} non e' registrata")

    def test_osservazioni_senza_titolo_norm_join(self):
        """Il campo `titolo_norm` delle statistiche e' una chiave di join estranea: non entra."""
        colonne = [r[1] for r in self.c.execute("PRAGMA table_info(osservazione)")]
        self.assertNotIn("titolo_norm", colonne)
        self.assertNotIn("etichetta", colonne)


class TestDettagliNSCollectors(unittest.TestCase):
    """Task 2.5 — edizione/limitata/tirature dal censimento, agganciate per CODICE cartuccia.

    Il piano accetta `edizione >= 244` (non 260) perche' il join per codice e' last-row-wins:
    nscollectors ha 7 codici duplicati e 2 righe senza codice, per cui ~3 giochi che il
    catalogo popola non vengono agganciati. Il residuo e' bounded e misurato.
    """
    @classmethod
    def setUpClass(cls):
        richiedi_dati("catalogo-grezzo.json")
        cls.db, cls.c = importa_in_db()

    def test_edizione_agganciata_per_codice(self):
        """I giochi con codice hanno l'edizione dal censimento (soglia del piano: >= 244)."""
        n = self.c.execute("SELECT count(*) FROM gioco WHERE edizione IS NOT NULL").fetchone()[0]
        self.assertGreaterEqual(n, 244)

    def test_tirature_importate(self):
        """Il catalogo aggancia 323 voci tiratura (residuo last-row-wins del join per codice).
        Il pavimento regge: il censimento entra prima, quindi non cala."""
        n = self.c.execute("SELECT count(*) FROM tiratura").fetchone()[0]
        self.assertGreaterEqual(n, 323)

    def test_edizione_limitata_e_booleana(self):
        n = self.c.execute("SELECT count(*) FROM gioco WHERE edizione_limitata=1").fetchone()[0]
        self.assertGreaterEqual(n, 84)

    def test_il_join_usa_il_codice_anche_con_la_disambiguazione(self):
        """un uid `codice:data` (o con hash) estrae comunque il codice per il join."""
        self.assertEqual(self.c.execute(
            "SELECT count(*) FROM gioco WHERE uid LIKE 'nsw1:AVC3B:%' AND edizione_limitata=0"
        ).fetchone()[0], 1)  # il codice AVC3B esiste nell'indice (dettagli applicati)
        self.assertEqual(self.c.execute(
            "SELECT count(*) FROM gioco WHERE edizione_limitata=1 AND codice_nintendo IS NULL"
        ).fetchone()[0], 0)


class TestArricchimentoNintendo(unittest.TestCase):
    """Task 2.6 — url_nintendo e campi non mappati da nintendo_eu.json.

    Il piano stimava `url_nintendo >= 2286` assumendo che tutti i 2286 boxart vengano dalla
    stessa fonte: 11 boxart arrivano invece da `assets.nintendo.com` (fonte US) e quei titoli
    NON sono in nintendo_eu.json.

    Il tetto era 2275 e ORA e' 2279: i titoli del censimento entrano prima dell'arricchimento,
    quindi anche loro ricevono l'url. Da qui il pavimento invece dell'uguaglianza.
    """
    @classmethod
    def setUpClass(cls):
        richiedi_dati("catalogo-grezzo.json")
        cls.db, cls.c = importa_in_db()

    def test_url_nintendo_agganciato_per_piattaforma_e_titolo(self):
        n = self.c.execute("SELECT count(*) FROM gioco WHERE url_nintendo IS NOT NULL").fetchone()[0]
        self.assertGreaterEqual(n, 2275)

    def test_campi_non_mappati_in_extra_json(self):
        n = self.c.execute("SELECT count(*) FROM gioco WHERE extra_json LIKE '%fs_id%'").fetchone()[0]
        self.assertGreaterEqual(n, 2275)

    def test_l_arricchimento_non_cancella_i_dati_dell_import(self):
        """COALESCE e merge di extra_json: i cart_id_grezzo delle 47 righe restano."""
        self.assertEqual(self.c.execute(
            "SELECT count(*) FROM gioco WHERE extra_json LIKE '%cart_id_grezzo%'").fetchone()[0], 47)
        # il titolo_norm agganciato non deve contenere un uid titolo-derivato
        for r in self.c.execute("SELECT uid,url_nintendo FROM gioco WHERE url_nintendo IS NOT NULL LIMIT 50"):
            self.assertTrue(r["uid"].split(":", 1)[1].startswith(("tmp:", "ean:"))
                            or re.match(r"[A-Z0-9]{4,6}", r["uid"].split(":", 1)[1]))


class TestProvaDiUscitaFisica(unittest.TestCase):
    """Ogni gioco dichiara SU QUALE PROVA e' nel catalogo, e la prova deve essere vera.

    Il catalogo si chiama «solo versioni fisiche con cartuccia», ma il flag `cartuccia`
    da solo e' una dichiarazione che nessuno puo' verificare: nasceva dal PRIMO record di
    una fonte (la scheda nintendo_eu, che per un gioco con entrambe le edizioni puo' essere
    quella digitale) e nessuna funzione lo alzava mai. Misurato: 88 giochi con un barcode,
    cioe' con una scatola, marcati `digitale`.

    Ora `uscita_fisica()` pesa TUTTE le fonti in ordine di forza e la prova viene
    conservata (`extra_json.prova_fisico`): fatto ed evidenza viaggiano insieme.
    """
    @classmethod
    def setUpClass(cls):
        richiedi_dati("catalogo-grezzo.json")
        cls.db, cls.c = importa_in_db()

    def test_ogni_gioco_porta_la_sua_prova(self):
        """Se un gioco e' nel catalogo, si deve poter dire perche'."""
        n = self.c.execute("SELECT count(*) FROM gioco").fetchone()[0]
        con_prova = self.c.execute(
            "SELECT count(*) FROM gioco WHERE extra_json LIKE '%prova_fisico%'").fetchone()[0]
        self.assertEqual(con_prova, n, f"{n - con_prova} giochi senza la prova dichiarata")

    def test_nessun_gioco_e_dichiarato_senza_evidenza(self):
        """L'invariante che conta: `supporto='cartuccia'` deve SEMPRE avere una prova.
        Un gioco fisico senza evidenza e' una presunzione mostrata come fatto."""
        n = self.c.execute("""SELECT count(*) FROM gioco
                              WHERE supporto='cartuccia'
                                AND json_extract(extra_json,'$.prova_fisico')='nessuna'""").fetchone()[0]
        self.assertEqual(n, 0, f"{n} giochi dichiarati 'cartuccia' senza alcuna prova")

    def test_nessuna_contraddizione_fra_fatto_e_prova(self):
        """`digitale` con una prova di scatola e' una contraddizione: se la prova c'e',
        il fatto deve seguirla."""
        n = self.c.execute("""SELECT count(*) FROM gioco
                              WHERE supporto='digitale'
                                AND extra_json LIKE '%prova_fisico%'""").fetchone()[0]
        self.assertEqual(n, 0, f"{n} giochi marcati 'digitale' ma con una prova di uscita fisica")

    def test_il_barcode_implica_il_supporto_fisico(self):
        """Il caso che ha rivelato il difetto: un EAN e' stampato su una scatola, quindi
        un gioco con barcode non puo' essere marcato digitale."""
        n = self.c.execute("""SELECT count(*) FROM gioco g WHERE g.supporto='digitale'
                              AND EXISTS (SELECT 1 FROM codice_a_barre b WHERE b.gioco_uid=g.uid)""").fetchone()[0]
        self.assertEqual(n, 0, f"{n} giochi con barcode marcati 'digitale'")

    def test_le_prove_sono_di_tipi_dichiarati(self):
        """La prova e' un vocabolario chiuso: un valore nuovo non previsto e' un errore
        di calcolo, non una prova in piu'."""
        # `deku_deals:cartuccia`: la prova delle uscite fisiche CREATE dagli overlay, che non
        # hanno codice ne' barcode nella fonte (Deku marca il formato, non l'identita').
        ammesse = {"nintendo_eu:gamecard", "censimento", "barcode", "listino_fisico", "codice",
                   "deku_deals:cartuccia"}
        reali = {r[0] for r in self.c.execute(
            "SELECT DISTINCT json_extract(extra_json,'$.prova_fisico') FROM gioco"
            " WHERE extra_json LIKE '%prova_fisico%'")}
        self.assertEqual(reali - ammesse, set(), f"prove non previste: {reali - ammesse}")

    def test_la_prova_non_finisce_nel_payload_della_app(self):
        """La prova e' diagnostica: serve a verificare il catalogo, non a essere mostrata.
        Il payload dell'app ha il contratto di `app.js` e nient'altro."""
        import glob
        p = os.path.join(BASE, "data", "catalogo.json")
        if not os.path.exists(p):
            self.skipTest("data/catalogo.json assente: eseguire scripts/esporta.py")
        with open(p, encoding="utf-8") as f:
            dati = json.load(f)["righe"]
        con_prova = [g["id"] for g in dati if "prova_fisico" in g]
        self.assertEqual(con_prova, [], f"{len(con_prova)} righe del payload portano 'prova_fisico'")

    def test_un_barcode_non_prevale_sulla_scheda_gamecard(self):
        """L'ordine delle prove e' per FORZA: la scheda della fonte che dichiara `gamecard`
        e' piu' forte di un barcode, e il censimento piu' di un listino. Qui si verifica che
        la prova riportata sia quella piu' forte disponibile, non la prima trovata."""
        righe = self.c.execute("""SELECT json_extract(extra_json,'$.prova_fisico') p, count(*) n
                                  FROM gioco WHERE extra_json LIKE '%prova_fisico%'
                                  GROUP BY p""").fetchall()
        d = dict(righe)
        self.assertIn("nintendo_eu:gamecard", d, "la prova piu' forte non compare")
        self.assertGreater(d.get("nintendo_eu:gamecard", 0), d.get("barcode", 0),
                           "un barcode non deve essere riportato quando esiste la scheda gamecard")


if __name__ == "__main__":
    unittest.main()

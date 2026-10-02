"""Il flusso PR controllato: overlay testuali -> DB validato e rigenerato.

Questi test coprono il pezzo che rende sicuro il flusso: la VALIDAZIONE (verifica_modifica),
l'APPLICAZIONE deterministica e idempotente (applica_modifiche) e l'impronta logica
(stato_db). Se l'applicazione non fosse idempotente, il workflow di rigenerazione
produrrebbe un DB diverso a ogni run; se la validazione non fermasse i campi fuori
schema, l'errore arriverebbe dal DB a import gia' avvenuto, con un messaggio oscuro.
"""
import json, os, shutil, sqlite3, subprocess, sys, tempfile, unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(BASE, "scripts")
sys.path.insert(0, SCRIPTS)

import applica_modifiche as app
import bump_cache
import da_issue
import stato_db
from verifica_modifica import (verifica_overlay, slug_file, elenca_file, COLONNE_GIOCO,
                               TIPI_OSSERVAZIONE)
from db import apri, chiudi
from normalize import ean13_valido

EAN_BUONO = "0045496420352"
EAN_978 = "9781234567897"   # checksum valido, prefisso libro


def _db_da_schema(path):
    """Costruisce un DB vuoto da db/schema.sql (stato risultante, con le fonti manuali)."""
    c = sqlite3.connect(path)
    with open(os.path.join(BASE, "db", "schema.sql"), encoding="utf-8") as f:
        c.executescript(f.read())
    c.commit()
    c.close()


def _semina(c, uid="nsw1:AACCA", titolo="1-2-Switch", cart="LA-H-AACCA-EUR"):
    # Le fonti di una fonte reale: su un DB da schema.sql non esistono (le crea
    # importa.py). Senza, la FK `osservazione.fonte` rifiuta la riga di prova.
    for fid, tipo in (("deku_deals", "listino"), ("cex_it", "statistica")):
        c.execute("INSERT OR IGNORE INTO fonte(fonte_id,nome,tipo) VALUES(?,?,?)", (fid, fid, tipo))
    c.execute("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,editore,cart_id,"
              "stato_identita,identita_chiave) VALUES(?,?,?,?,?,?,?,?)",
              (uid, "nsw1", titolo, titolo.lower(), "Nintendo", cart, "confermata", "codice"))
    c.execute("INSERT INTO osservazione(gioco_uid,tipo,valore,fonte,data_lettura)"
              " VALUES(?,?,?,?,?)", (uid, "listino_fisico", 39.99, "deku_deals", "2026-09-30"))
    c.commit()


def _overlay(uid="nsw1:AACCA", **mod):
    base = {"uid": uid, "motivo": "test", "modifiche": mod}
    return base


class TestValidazione(unittest.TestCase):
    def setUp(self):
        self.uid = {"nsw1:AACCA"}
        self.fonti = {"manuale", "manuale_prezzo", "deku_deals", "cex_it"}

    def valida(self, dati):
        return verifica_overlay(dati, self.uid, self.fonti)

    def test_overlay_valido_passa(self):
        p = self.valida(_overlay(osservazioni=[{
            "tipo": "listino_fisico", "valore": 29.99, "fonte": "manuale_prezzo",
            "data_lettura": "2026-10-01"}]))
        self.assertEqual(p, [], p)

    def test_manca_uid(self):
        self.assertTrue(self.valida({"motivo": "x", "modifiche": {"rimuovi": True}}))

    def test_manca_motivo(self):
        d = _overlay(barcode=[{"ean13": EAN_BUONO}]); d["motivo"] = ""
        p = self.valida(d)
        self.assertTrue(any("motivo" in m for m in p), p)

    def test_template_vuoto_non_e_una_modifica(self):
        p = self.valida(_overlay(gioco={}, osservazioni=[], barcode=[], rimuovi_barcode=[]))
        self.assertTrue(any("nessuna modifica concreta" in m for m in p), p)

    def test_gioco_con_soli_null_non_e_una_modifica(self):
        p = self.valida(_overlay(gioco={"editore": None, "cart_id": None}))
        self.assertTrue(any("nessuna modifica concreta" in m for m in p), p)

    def test_colonna_gioco_inesistente(self):
        p = self.valida(_overlay(gioco={"prezzo": 20}))
        self.assertTrue(any("non scrivibili" in m for m in p), p)

    def test_uid_non_nel_db_senza_nuovo(self):
        p = self.valida(_overlay(uid="nsw1:ZZZZZ", gioco={"editore": "X"}))
        self.assertTrue(any("non esiste nel DB" in m for m in p), p)

    def test_uid_esistente_dichiarato_nuovo_non_e_un_errore(self):
        """`nuovo: true` su un uid che esiste gia' e' VALIDO: significa «crea se manca».

        Era un errore, ed era il difetto che fermava il bot: `rigenera-db.yml` riapplica tutti
        gli overlay a ogni run, quindi ogni uscita creata la prima volta diventava «invalida»
        la seconda e `applica_modifiche.py` usciva 1. La regola e' cambiata (vedi
        `tests.test_modifiche::test_applicazione_idempotente_di_un_gioco_nuovo`), e questo test
        la difende: un `nuovo` su uid esistente si applica come aggiornamento, non si rifiuta."""
        d = _overlay(gioco={"piattaforma": "nsw1", "titolo": "Titolo", "editore": "X"})
        d["nuovo"] = True
        p = self.valida(d)
        self.assertEqual(p, [], f"un 'nuovo' su uid esistente non e' piu' un errore: {p}")

    def test_nuovo_richiede_piattaforma_e_titolo(self):
        d = {"uid": "nsw1:ZZZZZ", "nuovo": True, "motivo": "x",
             "modifiche": {"gioco": {"editore": "X"}}}
        p = verifica_overlay(d, self.uid, self.fonti)
        self.assertTrue(any("piattaforma" in m for m in p), p)

    def test_cart_id_fuori_dominio(self):
        p = self.valida(_overlay(gioco={"cart_id": "Silver Lining Interactive"}))
        self.assertTrue(any("cart_id" in m for m in p), p)

    def test_data_uscita_non_iso(self):
        p = self.valida(_overlay(gioco={"data_uscita": "22/03/2025"}))
        self.assertTrue(any("data_uscita" in m for m in p), p)

    def test_tipo_osservazione_fuori_enum(self):
        p = self.valida(_overlay(osservazioni=[{"tipo": "prezzo_magico", "valore": 1}]))
        self.assertTrue(any("fuori enum" in m for m in p), p)

    def test_usato_mediano_sotto_i_comparabili(self):
        p = self.valida(_overlay(osservazioni=[{
            "tipo": "usato_mediano", "valore": 20, "n": 2, "fonte": "manuale_prezzo"}]))
        self.assertTrue(any(">=" in m for m in p), p)

    def test_ean_senza_cifra_di_controllo(self):
        self.assertFalse(ean13_valido("0045496420353"))
        p = self.valida(_overlay(barcode=[{"ean13": "0045496420353"}]))
        self.assertTrue(any("non valido" in m for m in p), p)

    def test_ean_978_rifiutato(self):
        self.assertTrue(ean13_valido(EAN_978), "fixture non valida: il test non prova nulla")
        p = self.valida(_overlay(barcode=[{"ean13": EAN_978}]))
        self.assertTrue(any("978" in m for m in p), p)

    def test_fonte_non_registrata(self):
        p = self.valida(_overlay(osservazioni=[{
            "tipo": "listino_fisico", "valore": 10, "fonte": "inventata"}]))
        self.assertTrue(any("non registrata" in m for m in p), p)

    def test_osservazione_duplicata(self):
        p = self.valida(_overlay(osservazioni=[
            {"tipo": "listino_fisico", "valore": 10, "fonte": "manuale_prezzo"},
            {"tipo": "listino_fisico", "valore": 12, "fonte": "manuale_prezzo"}]))
        self.assertTrue(any("duplicato" in m for m in p), p)

    def test_valore_negativo(self):
        p = self.valida(_overlay(osservazioni=[{
            "tipo": "listino_fisico", "valore": -1, "fonte": "manuale_prezzo"}]))
        self.assertTrue(any("negativo" in m for m in p), p)


class TestSlug(unittest.TestCase):
    def test_niente_due_punti_nel_nome_file(self):
        s = slug_file("nsw1:tmp:1 2")
        self.assertNotIn(":", s)
        self.assertTrue(s.endswith(".json") is False)
        self.assertIn("--", s)

    def test_due_uid_diversi_non_collidono(self):
        self.assertNotEqual(slug_file("nsw1:AACCA"), slug_file("nsw1:tmp:aacca"))


class TestApplicazione(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(suffix="-mod")
        self.db = os.path.join(self.dir, "c.sqlite")
        self.mod = os.path.join(self.dir, "modifiche")
        os.makedirs(self.mod)
        _db_da_schema(self.db)
        c = apri(self.db)
        _semina(c)
        chiudi(c)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def scrivi(self, nome, dati):
        p = os.path.join(self.mod, nome)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(dati, f)
        return p

    def applica(self, percorso):
        c = apri(self.db)
        try:
            s = app.applica(c, self.mod, solo=[percorso])
            c.commit()
        finally:
            chiudi(c)
        return s

    def oss(self, uid="nsw1:AACCA", tipo="listino_fisico"):
        c = apri(self.db)
        try:
            r = c.execute("SELECT valore,fonte FROM osservazione WHERE gioco_uid=? AND tipo=?",
                          (uid, tipo)).fetchone()
            return (r["valore"], r["fonte"]) if r else None
        finally:
            chiudi(c)

    def test_osservazione_manuale_entra_e_sostituisce(self):
        p = self.scrivi("a.json", _overlay(osservazioni=[{
            "tipo": "listino_fisico", "valore": 29.99, "fonte": "manuale_prezzo",
            "data_lettura": "2026-10-01"}]))
        s = self.applica(p)
        self.assertEqual(s["osservazioni"], 1)
        self.assertEqual(self.oss(), (29.99, "manuale_prezzo"))

    def test_applicazione_idempotente_di_un_gioco_nuovo(self):
        """Un overlay `"nuovo": true` riapplicato non deve fallire.

        IL DIFETTO, e il suo costo. `verifica_overlay` rifiuta un uid dichiarato `nuovo` quando
        esiste gia' nel DB — giusto per una PR, ma il workflow `rigenera-db.yml` riapplica
        TUTTI gli overlay di `data/modifiche/` a ogni run, partendo dal DB del commit
        precedente. Il primo run crea il gioco, il secondo lo trova esistente e lo dichiara
        invalido: `applica_modifiche.py` esce 1, il bot non rigenera piu' nulla, e la catena si
        ferma in silenzio. Misurato: 196 uscite di Deku -> 196 overlay invalidi.
        """
        p = self.scrivi("nuovo.json", {
            "uid": "nsw1:ZZZZZ", "nuovo": True, "motivo": "uscita fisica assente dal catalogo",
            "modifiche": {"gioco": {"piattaforma": "nsw1", "titolo": "Titolo Nuovo",
                                    "supporto": "cartuccia", "prova_fisico": "deku_deals:cartuccia",
                                    "stato_identita": "provvisoria",
                                    "identita_chiave": "provvisoria", "edizione_limitata": 0},
                          "osservazioni": [{"tipo": "listino_fisico", "valore": 19.99,
                                            "fonte": "manuale_prezzo",
                                            "data_lettura": "2026-10-01"}],
                          "dato": {"fonte": "deku_deals", "slug": "titolo-nuovo"}}})
        s = self.applica(p)
        self.assertEqual(s["saltati"], [], f"prima applicazione rifiutata: {s['saltati']}")
        d1, _ = stato_db.impronta(self.db)
        s2 = self.applica(p)
        self.assertEqual(s2["saltati"], [], f"riapplicazione rifiutata: {s2['saltati']}")
        d2, _ = stato_db.impronta(self.db)
        self.assertEqual(d1, d2, "la riapplicazione ha cambiato il catalogo")
        c = apri(self.db)
        try:
            r = c.execute("SELECT uid, titolo, supporto FROM gioco WHERE uid='nsw1:ZZZZZ'").fetchone()
            self.assertIsNotNone(r, "il gioco nuovo non e' stato creato")
            self.assertEqual(r["titolo"], "Titolo Nuovo")
            self.assertEqual(
                c.execute("SELECT count(*) FROM osservazione WHERE gioco_uid='nsw1:ZZZZZ'")
                .fetchone()[0], 1, "la riapplicazione ha duplicato l'osservazione")
        finally:
            chiudi(c)

    def test_applicazione_idempotente(self):
        p = self.scrivi("a.json", _overlay(osservazioni=[{
            "tipo": "listino_fisico", "valore": 29.99, "fonte": "manuale_prezzo",
            "data_lettura": "2026-10-01"}]))
        self.applica(p)
        d1, _ = stato_db.impronta(self.db)
        self.applica(p)
        d2, _ = stato_db.impronta(self.db)
        self.assertEqual(d1, d2, "la seconda applicazione ha cambiato il catalogo")

    def test_aggiorna_editore(self):
        p = self.scrivi("a.json", _overlay(gioco={"editore": "Nintendo Europe"}))
        self.applica(p)
        c = apri(self.db)
        try:
            self.assertEqual(c.execute("SELECT editore FROM gioco WHERE uid='nsw1:AACCA'")
                             .fetchone()[0], "Nintendo Europe")
        finally:
            chiudi(c)

    def test_barcode_aggiunto_e_rimosso(self):
        p = self.scrivi("a.json", _overlay(barcode=[{"ean13": EAN_BUONO, "fonte": "manuale"}]))
        self.applica(p)
        c = apri(self.db)
        try:
            n = c.execute("SELECT count(*) FROM codice_a_barre WHERE gioco_uid='nsw1:AACCA'"
                          ).fetchone()[0]
        finally:
            chiudi(c)
        self.assertEqual(n, 1)
        p2 = self.scrivi("b.json", _overlay(rimuovi_barcode=[EAN_BUONO]))
        self.applica(p2)
        c = apri(self.db)
        try:
            n = c.execute("SELECT count(*) FROM codice_a_barre WHERE gioco_uid='nsw1:AACCA'"
                          ).fetchone()[0]
        finally:
            chiudi(c)
        self.assertEqual(n, 0)

    def test_rimozione_pulisce_le_uscite_regionali(self):
        c = apri(self.db)
        try:
            c.execute("INSERT INTO uscita_regionale(cart_id,regione,stato,supporto,"
                      "chiave_naturale,fonte) VALUES('LA-H-AACCA-EUR','EU','rilasciata',"
                      "'Cartuccia fisica','k1','manuale')")
            c.commit()
        finally:
            chiudi(c)
        p = self.scrivi("a.json", {"uid": "nsw1:AACCA", "motivo": "duplicato",
                                   "modifiche": {"rimuovi": True}})
        self.applica(p)
        c = apri(self.db)
        try:
            self.assertEqual(c.execute("SELECT count(*) FROM gioco").fetchone()[0], 0)
            self.assertEqual(c.execute("SELECT count(*) FROM uscita_regionale").fetchone()[0], 0,
                             "uscita_regionale orfana non ripulita")
        finally:
            chiudi(c)

    def test_overlay_invalido_salta_tutto(self):
        buono = self.scrivi("a.json", _overlay(gioco={"editore": "Nuovo"}))
        cattivo = self.scrivi("z.json", _overlay(gioco={"colonna_matta": "x"}))
        c = apri(self.db)
        try:
            s = app.applica(c, self.mod)
            c.rollback()
        finally:
            chiudi(c)
        self.assertEqual(len(s["saltati"]), 1)
        self.assertEqual(s["file"], 1)
        # rollback: il DB non e' cambiato
        self.assertEqual(self.oss(), (39.99, "deku_deals"))

    def test_crea_gioco_nuovo(self):
        p = self.scrivi("a.json", {"uid": "nsw1:ZZZZZ", "nuovo": True, "motivo": "titolo assente",
                                   "modifiche": {"gioco": {"piattaforma": "nsw1",
                                                           "titolo": "Titolo Nuovo"}}})
        self.applica(p)
        c = apri(self.db)
        try:
            r = c.execute("SELECT titolo,titolo_norm FROM gioco WHERE uid='nsw1:ZZZZZ'").fetchone()
        finally:
            chiudi(c)
        self.assertEqual(r["titolo"], "Titolo Nuovo")
        self.assertEqual(r["titolo_norm"], "titolo nuovo")

    def test_ordine_deterministico(self):
        self.scrivi("b.json", _overlay(uid="nsw1:AACCA", gioco={"editore": "Due"}))
        self.scrivi("a.json", _overlay(uid="nsw1:AACCA", gioco={"editore": "Uno"}))
        c = apri(self.db)
        try:
            app.applica(c, self.mod)
            c.commit()
        finally:
            chiudi(c)
        c = apri(self.db)
        try:
            # ordine per (uid, nome file) crescente: a.json poi b.json, e l'ultimo vince
            self.assertEqual(c.execute("SELECT editore FROM gioco WHERE uid='nsw1:AACCA'"
                                       ).fetchone()[0], "Due")
        finally:
            chiudi(c)


class TestCLI(unittest.TestCase):
    """La validazione da riga di comando deve uscire non-zero su un overlay invalido:
    e' il contratto che usera' il workflow valida-modifiche.yml."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(suffix="-cli")
        self.db = os.path.join(self.dir, "c.sqlite")
        _db_da_schema(self.db)
        c = apri(self.db)
        _semina(c)
        chiudi(c)
        self.file = os.path.join(self.dir, "x.json")
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump(_overlay(gioco={"prezzo": "x"}), f)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_cli_rifiuta_overlay_invalido(self):
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "verifica_modifica.py"),
                            "--db", self.db, self.file], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("GATE FAIL", r.stdout)

    def test_cli_ignora_template_e_schema_in_un_glob(self):
        """La CI usera' `verifica_modifica.py data/modifiche/*.json`: template e schema
        devono essere saltati, non fatti fallire (altrimenti il gate non passa mai)."""
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "verifica_modifica.py"),
                            os.path.join(BASE, "data", "modifiche", "_template.json"),
                            os.path.join(BASE, "data", "modifiche", "schema.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_cli_accetta_overlay_valido(self):
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump(_overlay(osservazioni=[{
                "tipo": "listino_fisico", "valore": 19.9, "fonte": "manuale_prezzo",
                "data_lettura": "2026-10-01"}]), f)
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "verifica_modifica.py"),
                            "--db", self.db, self.file], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("ok", r.stdout)


class TestTemplateElenco(unittest.TestCase):
    def test_il_template_e_lo_schema_non_sono_overlay(self):
        cartella = os.path.join(BASE, "data", "modifiche")
        elencati = {os.path.basename(p) for p in elenca_file(cartella)}
        self.assertNotIn("_template.json", elencati)
        self.assertNotIn("schema.json", elencati)

    def test_il_template_del_repo_e_invalido_finche_non_compilato(self):
        """Il template versionato serve a chi copia, non e' una modifica: se passasse la
        validazione, chi lo dimenticasse compilato produrrebbe un no-op silenzioso."""
        with open(os.path.join(BASE, "data", "modifiche", "_template.json"),
                  encoding="utf-8") as f:
            dati = json.load(f)
        self.assertTrue(verifica_overlay(dati), "il template vuoto non deve essere valido")


def _form(**kw):
    """Simula il corpo di una Issue Form compilata (markdown con `### <etichetta>`)."""
    campi = {"UID del gioco": "nsw1:AACCA", "Tipo di correzione": "listino_fisico",
             "Valore": "", "Comparabili (solo per usato mediano)": "",
             "Editore": "", "Data di uscita (AAAA-MM-GG)": "",
             "Cart ID (LA-H-...)": "", "Edizione": "",
             "Codice a barre (EAN-13)": "", "Origine del dato": "",
             "Data della lettura (AAAA-MM-GG)": "", "Motivo": "motivo di prova",
             "Conferma": "- [X] verificato"}
    campi.update(kw)
    return "\n".join(f"### {k}\n\n{v or '_No response_'}\n" for k, v in campi.items())


class TestDaIssue(unittest.TestCase):
    """La porta d'ingresso: una Issue Form compilata -> overlay valido.
    Protegge il primo anello del flusso, quello che l'utente vede."""

    def overlay(self, **kw):
        return da_issue.overlay_da(da_issue.risposte_logiche(_form(**kw)), issue=42)

    def test_parse_body_e_placeholder(self):
        r = da_issue.parse_body(_form(**{"Valore": "_No response_"}))
        self.assertEqual(r["UID del gioco"], "nsw1:AACCA")
        self.assertEqual(r["Valore"], "", "il placeholder di GitHub va trattato come vuoto")

    def test_prezzo_con_virgola(self):
        o = self._valido(Valore="29,99")
        self.assertEqual(o["modifiche"]["osservazioni"][0]["valore"], 29.99)
        self.assertEqual(o["modifiche"]["osservazioni"][0]["fonte"], "manuale_prezzo")
        self.assertEqual(o["issue"], 42)

    def test_origine_va_nel_motivo_non_nel_campo_fonte(self):
        o = self._valido(Valore="29,99", **{"Origine del dato": "Cartello CeX"})
        self.assertIn("Cartello CeX", o["motivo"])
        self.assertEqual(o["modifiche"]["osservazioni"][0]["fonte"], "manuale_prezzo")

    def test_dati_di_catalogo(self):
        o = self.overlay(**{"Tipo di correzione": "dati di catalogo", "Editore": "Nintendo",
                            "Data di uscita (AAAA-MM-GG)": "2017-03-03",
                            "Cart ID (LA-H-...)": "LA-H-AACCA-EUR"})
        self.assertEqual(o["modifiche"]["gioco"],
                         {"editore": "Nintendo", "data_uscita": "2017-03-03",
                          "cart_id": "LA-H-AACCA-EUR"})
        self.assertEqual(da_issue.verifica_overlay(o), [])

    def test_barcode(self):
        o = self.overlay(**{"Tipo di correzione": "codice a barre",
                            "Codice a barre (EAN-13)": "0045496420352"})
        self.assertEqual(o["modifiche"]["barcode"],
                         [{"ean13": "0045496420352", "fonte": "manuale"}])
        self.assertEqual(da_issue.verifica_overlay(o), [])

    def test_usato_mediano_con_comparabili(self):
        o = self.overlay(**{"Tipo di correzione": "usato_mediano", "Valore": "19,50",
                            "Comparabili (solo per usato mediano)": "5"})
        oss = o["modifiche"]["osservazioni"][0]
        self.assertEqual((oss["tipo"], oss["valore"], oss["n"]), ("usato_mediano", 19.5, 5))
        self.assertEqual(da_issue.verifica_overlay(o), [])

    def test_usato_mediano_sotto_3_e_invalido(self):
        o = self.overlay(**{"Tipo di correzione": "usato_mediano", "Valore": "19,50",
                            "Comparabili (solo per usato mediano)": "2"})
        self.assertTrue(da_issue.verifica_overlay(o))

    def test_rimuovi_gioco(self):
        o = self.overlay(**{"Tipo di correzione": "rimuovi gioco"})
        self.assertTrue(o["modifiche"]["rimuovi"])
        self.assertEqual(da_issue.verifica_overlay(o), [])

    def test_issue_vuota_non_produce_modifica(self):
        o = self.overlay(**{"Tipo di correzione": "dati di catalogo"})
        problemi = da_issue.verifica_overlay(o)
        self.assertTrue(any("nessuna modifica concreta" in m for m in problemi), problemi)

    def test_ean_non_valido_rifiutato(self):
        o = self.overlay(**{"Tipo di correzione": "codice a barre",
                            "Codice a barre (EAN-13)": "123"})
        self.assertTrue(da_issue.verifica_overlay(o))

    def test_uid_mancante_rifiutato(self):
        o = self.overlay(**{"UID del gioco": ""})
        self.assertTrue(any("uid" in m for m in da_issue.verifica_overlay(o)))

    def test_cli_da_body_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "issue.md")
            with open(p, "w", encoding="utf-8") as f:
                f.write(_form(Valore="12,50"))
            r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "da_issue.py"),
                                "--body-file", p, "--issue", "7"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            dati = json.loads(r.stdout)
            self.assertEqual(dati["uid"], "nsw1:AACCA")
            self.assertEqual(dati["issue"], 7)
            self.assertEqual(dati["modifiche"]["osservazioni"][0]["valore"], 12.5)

    def _valido(self, **kw):
        o = self.overlay(**kw)
        self.assertEqual(da_issue.verifica_overlay(o), [], "overlay di prova non valido")
        return o


class TestBumpCache(unittest.TestCase):
    """L'artefatto rigenerato deve invalidare la cache del service worker, o il
    telefono continua a servire la pagina vecchia e i dati nuovi non arrivano mai."""

    def test_incrementa_la_versione(self):
        testo = 'const CACHE = "switch-prezzi-v28";\n'
        nuovo, v = bump_cache.incrementa(testo)
        self.assertEqual(v, 29)
        self.assertIn('"switch-prezzi-v29"', nuovo)

    def test_senza_riga_cache_solleva(self):
        with self.assertRaises(ValueError):
            bump_cache.incrementa("const X = 1;\n")

    def test_sw_del_repo_ha_la_riga_cache(self):
        with open(os.path.join(BASE, "app", "sw.js"), encoding="utf-8") as f:
            self.assertIsNotNone(bump_cache.versione(f.read()))


class TestSchemaSqlAllineato(unittest.TestCase):
    def test_schema_ha_le_fonti_manuali_e_versione_6(self):
        db = tempfile.mktemp(suffix=".sqlite")
        try:
            _db_da_schema(db)
            c = sqlite3.connect(db)
            fonti = {r[0] for r in c.execute("SELECT fonte_id FROM fonte")}
            v = c.execute("PRAGMA user_version").fetchone()[0]
            c.close()
        finally:
            for coda in ("", "-wal", "-shm"):
                try: os.remove(db + coda)
                except FileNotFoundError: pass
        self.assertIn("manuale", fonti)
        self.assertIn("manuale_prezzo", fonti)
        self.assertEqual(v, 6)


if __name__ == "__main__":
    unittest.main()

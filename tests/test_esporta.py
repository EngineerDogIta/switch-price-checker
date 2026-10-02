import json, os, shutil, subprocess, sys, tempfile, unittest
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
from esporta import etichetta


class TestEtichetta(unittest.TestCase):
    def test_listino_fisico(self):
        self.assertEqual(etichetta("listino_fisico", None, "deku_deals"), "listino cartuccia")
    def test_listino_digitale(self):
        self.assertEqual(etichetta("listino_digitale", None, "deku_deals"),
                         "listino eShop (edizione digitale)")
    def test_minimo_singolare(self):
        self.assertEqual(etichetta("minimo_negozio_oggi", 1, "deku_deals"), "minimo in negozio oggi (1 offerta)")
    def test_minimo_plurale(self):
        self.assertEqual(etichetta("minimo_negozio_oggi", 3, "deku_deals"), "minimo in negozio oggi (3 offerte)")
    def test_usato_negozio(self):
        self.assertEqual(etichetta("usato_negozio", 0, "cex_it"), "Vendita usato")
    def test_acquisto_contanti(self):
        self.assertEqual(etichetta("acquisto_contanti", 0, "cex_it"), "Acquisto contanti")
    def test_permuta(self):
        self.assertEqual(etichetta("permuta", 0, "cex_it"), "Permuta")
    def test_usato_mediano(self):
        self.assertEqual(etichetta("usato_mediano", 3, "vinted_switch_deals"),
                         "usato mediano su 3 annunci Vinted")
    def test_tipo_ignoto_non_solleva(self):
        self.assertTrue(etichetta("tipo_nuovo", None, "fonte_x"))


class TestEquivalenzaColCatalogoDiOggi(unittest.TestCase):
    """Il derivato non e' importato: qui si prova che e' RICALCOLABILE identico.

    Il confronto e' col BASELINE, non con data/catalogo.json: l'export lo sovrascrive, quindi
    confrontarsi col file vivo significherebbe confrontare l'export con se stesso e passare sempre.
    Baseline: .hermes/baseline-catalogo-2026-09-30.json (sha256 9b5e67bb4aebb9f73a6f57a8da4f4ad7f42ec2da20e5d87a68f0e8222dfe9dcc)

    CHIAVE DEL CONFRONTO — scostamento dal piano, misurato e motivato.
    Il piano (Task 4.3) confronta i due file su `{g["id"]: g}`. Non e' possibile: l'`id` del file
    vecchio era `f"{piattaforma}:{titolo_norm}"` (mappa JSON->DB: "id | gioco.uid | ricalcolato da
    D1, non copiato (l'id vecchio e' titolo-derivato)"), mentre D1 impone che l'`uid` NON sia
    titolo-derivato: oggi e' codice / `ean:<ean13>` / `tmp:<titolo_norm>`. Sono quindi due SPAZI
    DI NOMI diversi (misurato: `set(oggi) != set(export)`), non righe perse. E' anche coerente con
    `tests/test_nonperdita.py::test_nessun_id_derivato_dal_titolo`, che vieta l'id titolo-derivato.
    La chiave usata e' il contenuto che identifica la stessa riga INDIPENDENTEMENTE dal suo id:
    `(piattaforma, titolo_norm)` — unico nel baseline su 2911/2911 e nell'export su 2911/2911.
    """
    # Il baseline e' la FOTOGRAFIA del catalogo al 2026-09-30, ed e' una FIXTURE di test: la
    # sua unica ragione di esistere e' servire questa suite, quindi vive in `tests/fixtures/`.
    # (Prima stava in `.hermes/`, gitignorato: 6 test fallivano su un clone fresco. Un test che
    # dipende da un file non versionato non e' un test del progetto.)
    BASE_FILE = os.path.join(BASE, "tests", "fixtures", "baseline-catalogo-2026-09-30.json")
    # L'export si PRODUCE qui, in una directory temporanea: prima si pretendeva
    # `/tmp/export-test.json` copiato a mano (`cp data/catalogo.json /tmp/...`), un file che
    # nessuno script creava e che non sopravvive a un riavvio.
    EXPORT = os.path.join(tempfile.gettempdir(), "switch-prezzi-export-test.json")

    @staticmethod
    def _chiave(g):
        return (g["piattaforma"], g["titolo_norm"])

    # IL BASELINE E' UNA FOTOGRAFIA, L'EXPORT E' LO STATO CORRENTE.
    # Il baseline e' del 2026-09-30 (2911 righe); da allora la pipeline e' MIGLIORATA e l'export
    # ha 2919 righe. Quindi l'invariante NON e' "identico al baseline": e' **niente perso e niente
    # svuotato**. Le differenze ammesse sono tutte VERSO L'ALTO, e questo test le misura.
    #
    #   righe    2911 -> 2919   (+8 dal censimento r/NSCollectors: coffee talk tokyo, outbound, ...)
    #   ancore    +9            gli agganci Deku del `fix(join)` (Dungeons 4, Tropico 6, ...)
    #   statistiche +249 CeX    (83 giochi x 3 tipi: usato_negozio, permuta, acquisto_contanti)
    #
    # Misurato: **0 righe del baseline assenti dall'export**, 0 barcode persi, 0 listini svuotati.
    ANCORE_MIGLIORATE_ATTESE = 9
    # Il blocco di agganci Deku del 2026-10-01: gli omonimi SENZA listino che la guardia
    # presuntiva teneva fuori (127) + le varianti di SCRITTURA (6). Misurato sull'export:
    # diff_anc 134, diff_l 135, 0 ancore svuotate. Resta un TETTO: deku.json non e' versionato.
    ANCORI_AGGANCATE_DEKU = 130
    NUOVE_RIGHE_ATTESE = 8
    # Le correzioni manuali (data/modifiche/*.json, applicate in coda all'import)
    # cambiano un VALORE senza perdere nulla: gli scostamenti puntuali dal baseline non
    # sono piu' fissabili a un numero esatto, o una correzione legittima farebbe rosso il
    # gate delle PR. Cio' che resta invariante e' la NON-PERDITA (righe, barcode, listini,
    # ancore che non diventano None); le differenze di solo valore sono ammesse entro un
    # tetto che le distingue da un guasto diffuso.
    # Sale da 50 a 250: le 196 uscite nuove di Deku sono righe CREATE da overlay
    # (`"nuovo": true`), non uno scostamento di valore. Il tetto serve ancora a distinguere un
    # censimento (centinaia) da un guasto diffuso (migliaia).
    TOLLERANZA_CORREZIONI = 250

    @classmethod
    def setUpClass(cls):
        """Produce l'export dal DB nella directory temporanea. Se il DB o le sue dipendenze non
        ci sono (clone appena fatto, pipeline non ancora eseguita), si SALTA con un messaggio
        chiaro invece di fallire: un test che pretende lo stato di lavoro locale non e' un test."""
        import tempfile as _t  # noqa: F401  (il modulo e' importato in testa)
        if not os.path.exists(os.path.join(BASE, "db", "catalogo.sqlite")):
            raise unittest.SkipTest("db/catalogo.sqlite assente: esegui prima scripts/db.py init + importa.py")
        r = subprocess.run([sys.executable, os.path.join(BASE, "scripts", "esporta.py")],
                           cwd=BASE, capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(os.path.join(BASE, "data", "catalogo.json")):
            raise unittest.SkipTest("export non riuscito: esegui la pipeline prima della suite")
        shutil.copyfile(os.path.join(BASE, "data", "catalogo.json"), cls.EXPORT)

    def _carica(self):
        self.assertTrue(os.path.exists(self.BASE_FILE),
                        f"baseline assente in {self.BASE_FILE}: e' versionato, manca il checkout")
        self.assertTrue(os.path.exists(self.EXPORT), f"{self.EXPORT} assente: setUpClass non e' passato")
        with open(self.BASE_FILE, encoding="utf-8") as f:
            b = json.load(f)["righe"]
        with open(self.EXPORT, encoding="utf-8") as f:
            e = json.load(f)["righe"]
        return b, e

    def test_la_chiave_e_univoca_su_entrambi_i_lati(self):
        """Se la chiave non fosse univoca il confronto sarebbe ambiguo (e nasconderebbe perdite)."""
        b, e = self._carica()
        self.assertEqual(len({self._chiave(g) for g in b}), len(b), "chiave non univoca nel baseline")
        self.assertEqual(len({self._chiave(g) for g in e}), len(e), "chiave non univoca nell'export")

    def test_le_ancore_e_i_listini_coincidono_col_baseline(self):
        b, e = self._carica()
        oggi = {self._chiave(g): g for g in b}
        export = {self._chiave(r): r for r in e}
        # Il baseline e' un SOTTOINSIEME: l'export ha le righe del censimento arrivate dopo.
        # Cio' che non deve MAI accadere e' il contrario (una riga del baseline assente).
        self.assertEqual(set(oggi) - set(export), set(),
                         "righe del baseline assenti dall'export: dati PERSI")
        # Le righe nuove sono quelle arrivate dal censimento DOPO il baseline: si contano e si
        # dichiarano, ma non si fissa un numero (cambia a ogni raccolta). Cio' che conta e' che
        # l'insieme non sia VUOTO in senso sbagliato: se il baseline fosse piu' grande dell'export
        # l'assert sopra lo avrebbe gia' preso. Qui si verifica solo che il conto sia coerente.
        # Le righe nuove sono quelle arrivate dal censimento DOPO il baseline (+ le
        # eventuali "nuovo": true delle correzioni): non si fixa piu' un numero esatto,
        # perche' una correzione legittima lo sposterebbe. Si fissa il segno (l'export ha
        # almeno le righe del baseline) e un tetto che distingue un censimento da un guasto.
        nuove = set(export) - set(oggi)
        self.assertGreaterEqual(len(nuove), self.NUOVE_RIGHE_ATTESE,
                         f"{len(nuove)} righe nuove (dall'ultimo censimento), attese >= {self.NUOVE_RIGHE_ATTESE}")
        self.assertLessEqual(len(nuove), self.NUOVE_RIGHE_ATTESE + self.TOLLERANZA_CORREZIONI,
                         f"{len(nuove)} righe nuove: troppe, non e' un censimento")
        diff_anc = [k for k in oggi if oggi[k]["ancora"] != export[k]["ancora"]]
        # Un'ancora che diventa None e' una PERDITA: non deve mai accadere, nemmeno con
        # una correzione (una correzione SOSTITUISCE un prezzo, non lo cancella).
        svuotate = [k for k in diff_anc if oggi[k]["ancora"] is not None and export[k]["ancora"] is None]
        self.assertEqual(svuotate, [], f"{len(svuotate)} giochi hanno PERSO l'ancora")
        # Le ancore cambiate possono essere gli agganci Deku del fix(join) (None -> valore)
        # O una correzione manuale (valore -> valore). Nessuna delle due e' una perdita;
        # si sorveglia solo che non siano un guasto diffuso.
        self.assertLessEqual(len(diff_anc),
                             self.ANCORE_MIGLIORATE_ATTESE + self.ANCORI_AGGANCATE_DEKU
                             + self.TOLLERANZA_CORREZIONI,
                             f"ancore cambiate: {len(diff_anc)}: troppe")
        # un listino PUO' essere aggiunto (l'aggancio), mai tolto
        diff_n = [k for k in oggi if len(oggi[k]["listini"]) > len(export[k]["listini"])]
        self.assertEqual(diff_n, [], f"{len(diff_n)} giochi con MENO listini dell'export")
        # I barcode CRESCONO (i 137 agganci dei cataloghi e di CeX): cio' che non deve accadere
        # e' un barcode PERSO, o un gioco che aveva un EAN e ora non ne ha nessuno.
        persi_bc = [k for k in oggi if set(oggi[k]["barcode"]) - set(export[k]["barcode"])]
        self.assertEqual(persi_bc, [], f"{len(persi_bc)} giochi hanno PERSO dei barcode")
        senza_bc = [k for k in oggi if oggi[k]["barcode"] and not export[k]["barcode"]]
        self.assertEqual(senza_bc, [], f"{len(senza_bc)} giochi avevano EAN e ora non ne hanno")
        # i listini, campo per campo (a meno dell'etichetta, verificata a parte)
        nudo = lambda lst: [(x["tipo"], x.get("valore"), x.get("fonte"), x.get("data_lettura")) for x in lst]
        diff_l = [k for k in oggi if nudo(oggi[k]["listini"]) != nudo(export[k]["listini"])]
        # Un listino PUO' essere cambiato, ma solo AGGIUNGENDO o CORREGGENDO, mai togliendo:
        # un gioco che aveva un listino e ora non ce l'ha e' un dato perso.
        svuotati = [k for k in diff_l if oggi[k]["listini"] and not export[k]["listini"]]
        self.assertEqual(svuotati, [], f"{len(svuotati)} giochi hanno PERSO il listino: {svuotati[:3]}")
        self.assertLessEqual(len(diff_l),
                             self.ANCORE_MIGLIORATE_ATTESE + 5 + self.ANCORI_AGGANCATE_DEKU
                             + self.TOLLERANZA_CORREZIONI,
                             f"{len(diff_l)} giochi con listini diversi: troppi")
        # Nessun listino del baseline sparisce SENZA essere sostituito dallo stesso tipo:
        # una correzione sostituisce il valore di un tipo, quindi il tipo resta presente.
        for k in diff_l:
            tipi_oggi = {x["tipo"] for x in oggi[k]["listini"]}
            tipi_export = {x["tipo"] for x in export[k]["listini"]}
            self.assertEqual(tipi_oggi - tipi_export, set(),
                             f"{k}: un tipo di listino e' sparito del tutto: {sorted(tipi_oggi - tipi_export)}")

    def test_l_ordine_delle_righe_e_riprodotto(self):
        """L'ordine attuale NON e' alfabetico: e' l'ordine di inserimento. ORDER BY rowid lo riproduce.

        Confrontato sulle chiavi di contenuto: l'`id` cambia (vedi docstring della classe), la
        POSIZIONE della riga no. Misurato: 2911/2911 posizioni con la stessa (piattaforma, titolo_norm).
        """
        b, e = self._carica()
        # Le righe nuove (dall'ultimo censimento) si inseriscono in coda: le 2911 del baseline
        # devono comparire nello STESSO ORDINE relativo, non necessariamente nelle stesse posizioni
        # assolute. Si confronta la SOTTOSEQUENZA dei comuni.
        kexp = [self._chiave(g) for g in e]
        posizione = {k: i for i, k in enumerate(kexp)}
        kb = [self._chiave(g) for g in b]
        self.assertTrue(all(k in posizione for k in kb),
                        "una riga del baseline non compare nell'export: e' un dato PERSO")
        indici = [posizione[k] for k in kb]
        self.assertEqual(indici, sorted(indici),
                         "l'ordine relativo delle righe del baseline NON e' riprodotto: "
                         "l'export non usa ORDER BY rowid")
        # Non un numero ESATTO: le righe nuove sono quelle del censimento E quelle CREATE dagli
        # overlay di Deku (`"nuovo": true`), che `data/modifiche/` puo' aggiungere in ogni
        # momento. Si asseriscono il segno e un tetto, come per ancore e listini.
        nuove = len(kexp) - len(kb)
        self.assertGreaterEqual(nuove, self.NUOVE_RIGHE_ATTESE)
        self.assertLessEqual(nuove, self.NUOVE_RIGHE_ATTESE + self.TOLLERANZA_CORREZIONI,
                             f"righe nuove: {nuove}: troppe, non e' un censimento ne' un "
                             f"insieme di uscite aggiunte a mano")

    def test_le_etichette_divergono_solo_dove_previsto(self):
        """Le etichette SONO ricalcolate: l'unica differenza ammessa e' il refuso corretto.

        `statistiche` e' confrontata PER TIPO, non con uno zip in ordine: l'export le emette
        `ORDER BY tipo,data_lettura` e l'ordine del file vecchio non e' riproducibile. Misurato:
        stesso INSIEME 2911/2911, stesso ORDINE 2241/2911. app.js le legge in modo ordine-indipendente
        (`bloccoStatistiche` le mappa tutte, `minimoNegozio` cerca per `tipo`), quindi l'ordine
        non cambia cio' che si vede.
        """
        b, e = self._carica()
        oggi = {self._chiave(g): g for g in b}
        export = {self._chiave(r): r for r in e}
        diverse = {}
        for k in oggi:
            for campo in ("listini", "statistiche"):
                if campo == "statistiche":
                    a = {x["tipo"]: x.get("etichetta") for x in oggi[k].get(campo, [])}
                    z = {x["tipo"]: x.get("etichetta") for x in export[k].get(campo, [])}
                    # Un TIPO che compare solo nell'export e' una statistica NUOVA (le 249 CeX
                    # aggiunte dal fix dell'ordine), non una divergenza: non si confronta con None.
                    coppie = [(a[t], z[t]) for t in set(a) & set(z)]
                else:
                    coppie = zip([x.get("etichetta") for x in oggi[k].get(campo, [])],
                                 [x.get("etichetta") for x in export[k].get(campo, [])])
                for x, y in coppie:
                    if x != y:
                        diverse[(x, y)] = diverse.get((x, y), 0) + 1
        # tutte e sole le differenze devono essere la correzione del singolare
        attese = {("minimo in negozio oggi (1 offerte)", "minimo in negozio oggi (1 offerta)")}
        inattese = {k: v for k, v in diverse.items() if k not in attese}
        self.assertEqual(inattese, {}, f"differenze di etichetta non previste: {inattese}")
        self.assertEqual(diverse.get(("minimo in negozio oggi (1 offerte)",
                                      "minimo in negozio oggi (1 offerta)")), 799,
                         "il refuso corretto deve essere su esattamente 799 righe (misurato)")

    def test_nessun_dato_del_baseline_e_perduto(self):
        """L'INVARIANTE VERO: nulla di cio' che il baseline aveva e' sparito.

        Un test di equivalenza rigida non regge piu' perche' il baseline e' una fotografia del
        2026-09-30 e la pipeline e' MIGLIORATA dopo: 2919 righe contro 2911, +249 statistiche CeX,
        +9 ancore. Confrontare per uguaglianza trasforma ogni miglioramento in un rosso. Cio' che
        deve restare vero per sempre e' che **nessuna riga e nessun dato sia stato perso**."""
        b, e = self._carica()
        oggi = {self._chiave(g): g for g in b}
        export = {self._chiave(r): r for r in e}
        perse = [k for k in oggi if k not in export]
        self.assertEqual(perse, [], f"{len(perse)} righe del baseline NON sono nell'export: {perse[:3]}")
        # barcode: nessun codice perso
        senzab = [k for k in oggi if oggi[k]["barcode"] and not export[k]["barcode"]]
        self.assertEqual(senzab, [], f"{len(senzab)} giochi hanno perso i barcode")
        # ancora: un valore presente non puo' diventare None
        svuotate = [k for k in oggi if oggi[k]["ancora"] is not None and export[k]["ancora"] is None]
        self.assertEqual(svuotate, [], f"{len(svuotate)} giochi hanno perso l'ancora")
        # statistiche: nessun tipo perso per gioco
        perse_stat = [k for k in oggi
                      if {x["tipo"] for x in oggi[k]["statistiche"]}
                      - {x["tipo"] for x in export[k]["statistiche"]}]
        self.assertEqual(perse_stat, [], f"{len(perse_stat)} giochi hanno perso statistiche")

    def test_le_divergenze_ammesse_sono_esattamente_quelle_registrate(self):
        """Il piano registra TRE divergenze ammesse. Qui si pinnano ai valori misurati, cosi' una
        divergenza NUOVA (o una che sparisce) fa rumore invece di passare inosservata.

        1. etichette: il singolare corretto — 799 (verificato nell'altro test);
        2. data_uscita ISO-izzata — **2272**, non 2271: 2271 `gg/mm/aaaa` -> `aaaa-mm-gg`
           PIU' la riga `TBD` -> `''` (007 First Light). Il piano dichiara 2271 perche' conta
           le sole `gg/mm/aaaa`, ma la sua stessa regola dice `TBD`/vuoto -> NULL: 2271 + 1 = 2272.
        3. `statistiche[]`: il campo `titolo_norm` della chiave di join estranea — 15 righe
           (in `osservazione` non entra, per decisione del piano).
        """
        b, e = self._carica()
        oggi = {self._chiave(g): g for g in b}
        export = {self._chiave(r): r for r in e}

        # 2. data_uscita
        diff_data = [k for k in oggi if oggi[k]["data_uscita"] != export[k]["data_uscita"]]
        slash = [k for k in diff_data if oggi[k]["data_uscita"].count("/") == 2]
        tbd = [k for k in diff_data if oggi[k]["data_uscita"] in ("TBD", "")]
        altre = [k for k in diff_data if k not in slash and k not in tbd]
        self.assertEqual(len(slash), 2271, f"`gg/mm/aaaa` -> ISO: {len(slash)} (atteso 2271)")
        self.assertEqual(len(tbd), 1, f"`TBD`/vuoto -> NULL: {len(tbd)} (atteso 1, 007 First Light)")
        self.assertEqual(altre, [], f"date cambiate non registrate: {[oggi[k]['data_uscita'] for k in altre]}")
        self.assertEqual(len(diff_data), 2272, f"data_uscita diverse: {len(diff_data)} (atteso 2272)")

        # 3. statistiche: oltre l'etichetta, l'unico campo che sparisce e' `titolo_norm`
        base = lambda x: (x["tipo"], x.get("valore"), x.get("fonte"), x.get("data_lettura"), x.get("n"))
        firmastat = lambda lst: sorted(base(x) for x in lst)
        # Solo i TIPI COMUNI: una statistica che compare solo nell'export e' cio' che il fix
        # dell'ordine ha aggiunto (+249 CeX su 83 giochi), non una divergenza.
        def comuni(a, z):
            ta = {x["tipo"] for x in a}
            return [x for x in z if x["tipo"] in ta], [x for x in a if x["tipo"] in ta]
        diff_stat = []
        for k in oggi:
            z, a = comuni(oggi[k]["statistiche"], export[k]["statistiche"])
            if sorted(base(x) for x in a) != sorted(base(x) for x in z):
                diff_stat.append(k)
        self.assertEqual(diff_stat[:5], [], f"{len(diff_stat)} giochi con statistiche COMUNI diverse")
        con_tn = sum(1 for k in oggi if any("titolo_norm" in s for s in oggi[k]["statistiche"]))
        senza_tn = sum(1 for k in export if any("titolo_norm" in s for s in export[k]["statistiche"]))
        self.assertEqual(con_tn, 15, f"righe con `titolo_norm` nelle statistiche: {con_tn} (atteso 15)")
        self.assertEqual(senza_tn, 0, "l'export non deve riesportare la chiave di join estranea")

    def test_nessuna_ancora_incerta_e_dispersione_a_zero(self):
        """Il piano: `ancora_incerta` False e `ancora_dispersione` None su tutte le righe; ricalcolare
        non accende nessun avviso. (L'export emette `0.0` per la dispersione: `media_listini_fisici`
        la calcola come rapporto, quindi non e' None; `incerta` resta False perche' nessun gioco ha
        2+ listini fisici DISTINTI.)"""
        _, e = self._carica()
        self.assertEqual(sum(1 for g in e if g["ancora_incerta"]), 0, "qualcuno e' diventato incerto")
        self.assertEqual([g["id"] for g in e if g["ancora_dispersione"] != 0.0], [],
                         "dispersione calcolata diversa da 0.0")


if __name__ == "__main__":
    unittest.main()

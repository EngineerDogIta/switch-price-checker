import json, os, sys, unittest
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
    BASE_FILE = os.path.join(BASE, ".hermes", "baseline-catalogo-2026-09-30.json")
    EXPORT = "/tmp/export-test.json"

    @staticmethod
    def _chiave(g):
        return (g["piattaforma"], g["titolo_norm"])

    def _carica(self):
        self.assertTrue(os.path.exists(self.BASE_FILE), "baseline assente: impossibile provare l'equivalenza")
        self.assertTrue(os.path.exists(self.EXPORT),
                        f"{self.EXPORT} assente: esporta prima e copialo li' (cp data/catalogo.json {self.EXPORT})")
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
        self.assertEqual(set(oggi), set(export), "insiemi di chiavi diversi: righe perse o inventate")
        diff_anc = [k for k in oggi if oggi[k]["ancora"] != export[k]["ancora"]]
        self.assertEqual(diff_anc, [], f"{len(diff_anc)} ancore diverse")
        diff_n = [k for k in oggi if len(oggi[k]["listini"]) != len(export[k]["listini"])]
        self.assertEqual(diff_n, [], f"{len(diff_n)} giochi con un numero diverso di listini")
        diff_bc = [k for k in oggi if sorted(oggi[k]["barcode"]) != sorted(export[k]["barcode"])]
        self.assertEqual(diff_bc, [], f"{len(diff_bc)} giochi con barcode diversi")
        # i listini, campo per campo (a meno dell'etichetta, verificata a parte)
        nudo = lambda lst: [(x["tipo"], x.get("valore"), x.get("fonte"), x.get("data_lettura")) for x in lst]
        diff_l = [k for k in oggi if nudo(oggi[k]["listini"]) != nudo(export[k]["listini"])]
        self.assertEqual(diff_l, [], f"{len(diff_l)} giochi con listini diversi")

    def test_l_ordine_delle_righe_e_riprodotto(self):
        """L'ordine attuale NON e' alfabetico: e' l'ordine di inserimento. ORDER BY rowid lo riproduce.

        Confrontato sulle chiavi di contenuto: l'`id` cambia (vedi docstring della classe), la
        POSIZIONE della riga no. Misurato: 2911/2911 posizioni con la stessa (piattaforma, titolo_norm).
        """
        b, e = self._carica()
        self.assertEqual([self._chiave(g) for g in b], [self._chiave(g) for g in e],
                         "ordine diverso: l'export non usa ORDER BY rowid")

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
                    coppie = [(a.get(t), z.get(t)) for t in set(a) | set(z)]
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
        diff_stat = [k for k in oggi if firmastat(oggi[k]["statistiche"]) != firmastat(export[k]["statistiche"])]
        self.assertEqual(diff_stat, [], f"{len(diff_stat)} giochi con statistiche diverse oltre l'etichetta")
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

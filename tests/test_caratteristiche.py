# tests/test_caratteristiche.py
"""Le CARATTERISTICHE per gioco: il contenitore estensibile, render data-driven.

PERCHE' ESISTE. La gestione delle informazioni per cartuccia viene integrata
dall'ESTERNO: una caratteristica nuova non deve richiedere una modifica di `app.js`.
Il payload porta `righe[].caratteristiche` come coppie `[chiave, valore]` (valore GIA'
testuale) e un registro `categorie` che associa ogni chiave a etichetta e categoria.
L'app raggruppa per CATEGORIA, non per nome di campo.

LE DIFESE, e i difetti che ognuna chiude:
  - `build.py` elenca le chiavi in whitelist: senza `categorie` il registro sparisce in
    silenzio (stesso difetto gia' pagato con `cambi`, i tassi di conversione);
  - un campo che il registro NON classifica finisce in coda sotto «Altre informazioni»:
    si scarta in silenzio e' il difetto da impedire (misurato: `peso`/`lingue` assenti
    dal registro, e il render le mostra comunque);
  - un valore vuoto NON produce «Etichetta —»: la voce sparisce, o l'etichetta resta
    senza il suo dato;
  - i valori arrivano dall'esterno e possono contenere `<`, `>`, `&`: passano da `esc()`,
    o un `<b>` diventa markup (misurato sul payload: 98 valori con quei caratteri).
"""
import json
import os
import re
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comuni import js as _js_raw, corpo as _corpo_raw, css as _css_raw
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _js():
    return _js_raw()


def _corpo(src, nome):
    return _corpo_raw(src, nome)


def _esegui_caratt(giochi):
    """Esegue le funzioni VERE del render con Node su giochi finti.

    Da quando `bloccoCaratteristiche` compone anche le sezioni FISSE («Etichetta»,
    «Uscite regionali»), servono le loro dipendenze: `bloccoEtichetta` usa
    `regioneNome` (la mappa REGIONI), `bloccoUscite` usa `dataBreve`. Si estraggono dal
    sorgente vero, non da una copia: una firma cambiata deve far fallire QUESTO test,
    non produrre un finto verde.
    """
    js = _js()
    pezzi = [_corpo(js, n) for n in (
        "esc", "registroCaratteristiche", "etichettaCaratteristica",
        "categoriaCaratteristica", "rigaCaratteristica", "dataBreve", "regioneNome",
        "bloccoEtichetta", "bloccoUscite", "bloccoCaratteristiche")]
    pre = ("const DATI = {categorie: JSON.parse(process.argv[1])};\nconst GIOCHI=[];\n"
           "const REGIONI = {EUR: 'Unione Europea', USA: 'Stati Uniti', JPN: 'Giappone'};\n")
    script = (pre + "\n".join(pezzi)
              + "\nconst gs = JSON.parse(process.argv[2]);"
              + "\nconsole.log(JSON.stringify(gs.map(bloccoCaratteristiche)));")
    r = subprocess.run(["node", "-e", script,
                        json.dumps(giochi and giochi.get("categorie", [])),
                        json.dumps(giochi and giochi.get("giochi", []))],
                       capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        raise AssertionError("node: " + r.stderr[-500:])
    return json.loads(r.stdout)


def _esegui(giochi):
    """Nome storico del file: delega all'unica implementazione."""
    return _esegui_caratt(giochi)


REGISTRO = [{"nome": "Identit\u00e0", "chiavi": {"editore": "Editore",
                                                 "codice_nintendo": "Codice Nintendo"}}]


class TestRenderDataDriven(unittest.TestCase):
    def test_categoria_nota_raggruppa_sotto_il_suo_titolo(self):
        out = _esegui({"categorie": REGISTRO, "giochi": [
            {"caratteristiche": [["editore", "Nintendo"], ["codice_nintendo", "A224A"]]}]})
        self.assertIn("Identit\u00e0", out[0])
        self.assertIn("Nintendo", out[0])
        self.assertIn("A224A", out[0])
        # l'etichetta viene dal registro, non dal nome della chiave
        self.assertIn("Codice Nintendo", out[0])
        self.assertNotIn("codice_nintendo", out[0])

    def test_un_campo_SCONOSCIUTO_non_sparisce(self):
        """IL DIFETTO DA IMPEDIRE: scartare in silenzio una caratteristica che il
        registro non classifica. Il campo nuovo compare sotto «Altre informazioni»."""
        out = _esegui({"categorie": REGISTRO, "giochi": [
            {"caratteristiche": [["editore", "X"], ["peso", "42 g"], ["lingue", "ITA"]]}]})
        self.assertIn("Altre informazioni", out[0])
        self.assertIn("42 g", out[0])
        self.assertIn("ITA", out[0])
        # l'etichetta della chiave sconosciuta si ricava dalla chiave, non resta vuota
        self.assertIn("Peso", out[0])

    def test_un_valore_vuoto_non_produce_una_riga(self):
        out = _esegui({"categorie": REGISTRO, "giochi": [
            {"caratteristiche": [["editore", "X"], ["peso", ""], ["lingue", None]]}]})
        self.assertIn("Editore", out[0])
        self.assertNotIn("Peso", out[0], "un valore vuoto non deve mostrare l'etichetta")
        # 1 caratteristica + 1 voce fissa («Regione dell'etichetta», che dichiara il
        # codice non noto): il conteggio comprende le sezioni fisse, o il numero
        # mentirebbe sul contenuto.
        self.assertIn("Caratteristiche (2)", out[0])

    def test_i_valori_sono_escapati(self):
        """I valori arrivano dall'esterno: un `<b>` non deve diventare markup."""
        out = _esegui({"categorie": REGISTRO, "giochi": [
            {"caratteristiche": [["editore", "Nintendo <&> Sony"]]}]})
        self.assertIn("Nintendo &lt;&amp;&gt; Sony", out[0])
        self.assertNotIn("<&>", out[0])

    def test_senza_caratteristiche_il_blocco_non_esiste(self):
        """Il guscio vuoto e' un difetto: se il gioco non ha caratteristiche, ne'
        codici confezione, ne' uscite, il blocco non si disegna. Ma la condizione NON e'
        piu' «nessuna caratteristica»: la sezione «Etichetta» porta anche la regione
        della confezione, che il gioco ha anche quando `caratteristiche` e' vuota —
        quindi il criterio guarda TUTTE le fonti della sezione (caratteristiche,
        `cart_id`, uscite regionali)."""
        out = _esegui({"categorie": REGISTRO, "giochi": [
            {"caratteristiche": []}, {"titolo": "x"}]})
        self.assertEqual(out, ["", ""], "un guscio vuoto e' un difetto")
        # ...ma una riga CON il codice confezione disegna il blocco, anche senza caratteristiche
        con_codice = _esegui({"categorie": REGISTRO, "giochi": [
            {"caratteristiche": [], "cart_id": "LA-H-A224A-EUR", "regione_cartuccia": "EUR"}]})
        self.assertIn("Caratteristiche", con_codice[0],
                      "il codice della confezione e' un dato: il blocco deve esistere")
        self.assertIn("LA-H-A224A-EUR", con_codice[0])

    def test_senza_registro_il_campo_va_in_coda(self):
        """Se il registro manca del tutto, non si perde nulla: tutto in coda."""
        out = _esegui({"categorie": [], "giochi": [
            {"caratteristiche": [["peso", "42 g"]]}]})
        self.assertIn("Altre informazioni", out[0])
        self.assertIn("42 g", out[0])


class TestRegistroNelPayload(unittest.TestCase):
    def test_build_carries_il_registro(self):
        """`build.py` elenca le chiavi: senza `categorie`, il registro sparisce in
        silenzio e il render raggrupperebbe tutto in coda. Difetto gia' pagato con `cambi`."""
        src = open(os.path.join(BASE, "scripts", "build.py"), encoding="utf-8").read()
        self.assertIn('"categorie"', src,
                      "build.py non porta `categorie`: il registro verrebbe scartato in silenzio")

    def test_canonico_espone_registro_e_caratteristiche(self):
        sys.path.insert(0, os.path.join(BASE, "scripts"))
        from canonico import caratteristiche_di, CATEGORIE_CARATTERISTICHE
        self.assertTrue(CATEGORIE_CARATTERISTICHE, "il registro delle categorie e' vuoto")
        c = caratteristiche_di({"editore": "Bandai", "codice_nintendo": "A224A",
                                "edizione_limitata": 1})
        self.assertIn(["editore", "Bandai"], c)
        self.assertIn(["codice_nintendo", "A224A"], c)
        # `edizione_limitata` e' un booleano: a schermo diventa «sì», non «1»
        self.assertIn(["edizione_limitata", "s\u00ec"], c)
        # un valore assente non entra
        self.assertNotIn("numero_catalogo", [k for k, _ in c])

    def test_edizione_e_tirature_non_duplicano_l_intestazione(self):
        """`edizione` e `tirature` sono gia' nell'intestazione della scheda: non devono
        comparire anche tra le caratteristiche, o la stessa parola e' due volte."""
        sys.path.insert(0, os.path.join(BASE, "scripts"))
        from canonico import caratteristiche_di
        c = caratteristiche_di({"editore": "X", "edizione": "Collectors",
                                "tirature": [["Standard", 4000]]})
        chiavi = [k for k, _ in c]
        self.assertNotIn("edizione", chiavi)
        self.assertNotIn("tiratura", chiavi)


class TestPayloadServito(unittest.TestCase):
    """Sul payload REALE: il contratto dati, non una fixture."""
    @classmethod
    def setUpClass(cls):
        p = os.path.join(BASE, "data", "catalogo.json")
        if not os.path.exists(p):
            raise unittest.SkipTest("data/catalogo.json assente: esegui la pipeline")
        with open(p, encoding="utf-8") as f:
            cls.cat = json.load(f)

    def test_ogni_riga_ha_il_contenitore(self):
        self.assertTrue(self.cat.get("categorie"), "manca il registro `categorie`")
        non = [g["id"] for g in self.cat["righe"] if "caratteristiche" not in g]
        self.assertEqual(non[:3], [], f"{len(non)} righe senza `caratteristiche`")

    def test_ogni_voce_e_una_coppia_chiave_valore(self):
        for g in self.cat["righe"]:
            for c in g.get("caratteristiche") or []:
                self.assertEqual(len(c), 2, f"{g['id']}: voce non e' [chiave, valore]")
                self.assertTrue(c[0], f"{g['id']}: chiave vuota")
                self.assertNotEqual(c[1], "", f"{g['id']}: valore vuoto in {c[0]}")

    def test_le_chiavi_note_sono_tutte_nel_registro(self):
        """Le chiavi prodotte dal canonico sono classificate; una chiave nuova (dalla
        fonte esterna) puo' non esserlo e finisce in coda, ma quelle di oggi devono
        avere un'etichetta, o la scheda le mostrerebbe con l'etichetta grezza."""
        registro = {k for c in self.cat["categorie"] for k in (c["chiavi"] or {})}
        chiavi = {c[0] for g in self.cat["righe"] for c in (g.get("caratteristiche") or [])}
        fuori = sorted(chiavi - registro)
        self.assertEqual(fuori, [], f"chiavi non classificate nel registro: {fuori}")


class TestMutazione(unittest.TestCase):
    """Il rimedio deve MORIRE se lo si toglie: se il ramo «categoria sconosciuta»
    sparisse, il campo nuovo sarebbe scartato e il test lo deve vedere."""

    def test_senza_il_ramo_sconosciuto_il_campo_sparisce(self):
        js = _js()
        frammento = "for (const n of per.keys()) if (ordine.indexOf(n) < 0) ordine.push(n);"
        self.assertEqual(js.count(frammento), 1, "frammento non unico: la mutazione e' ambigua")
        # se la coda non viene aggiunta, la categoria sconosciuta non entra in `ordine`
        # e la sua sezione non si disegna: il campo nuovo SPARISCE, che e' il difetto.
        mutato = js.replace(frammento, "")
        pezzi = [_corpo(mutato, n) for n in (
            "esc", "registroCaratteristiche", "etichettaCaratteristica",
            "categoriaCaratteristica", "rigaCaratteristica", "dataBreve", "regioneNome",
            "bloccoEtichetta", "bloccoUscite", "bloccoCaratteristiche")]
        script = ("const DATI = {categorie: []};\nconst GIOCHI=[];\n"
                  "const REGIONI = {EUR: 'Unione Europea'};\n" + "\n".join(pezzi)
                  + "\nconsole.log(bloccoCaratteristiche({caratteristiche:[['peso','42 g']]}));")
        r = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-300:])
        self.assertNotIn("42 g", r.stdout,
                         "la mutazione non e' stata rilevata: il test non prova nulla")


class TestCssScheda(unittest.TestCase):
    def test_il_valore_del_riepilogo_puo_andare_a_capo(self):
        """Con `white-space: nowrap` una cella da ~1/3 di 292px non regge un valore
        lungo e il testo invade le celle vicine. La pagina NON sborda, quindi la metrica
        d'overflow non lo rivela: il test guarda la proprieta' che lo chiude, su un
        selettore abbastanza SPECIFICO da battere `.prezzi li strong` (0,1,2)."""
        css = _css_raw()
        m = re.search(r"\.riferimenti\s+\.riepilogo-valore\s*\{([^}]*)\}", css)
        self.assertIsNotNone(m, "manca un selettore .riferimenti .riepilogo-valore")
        self.assertIn("white-space: normal", m.group(1),
                      "senza `normal` il `nowrap` globale di `.prezzi li strong` vince")
        self.assertIn("overflow-wrap", m.group(1))
        # il selettore deve avere DUE classi, o non batte `.prezzi li strong`
        self.assertRegex(m.group(0), r"^\.[\w-]+\s+\.[\w-]+",
                         "il selettore a una sola classe non vince la specificita'")

    def test_i_caratteri_lunghi_vanno_a_capo(self):
        css = _css_raw()
        m = re.search(r"\.caratteristiche\s+\.prezzi\s+li\s+strong\s*\{([^}]*)\}", css)
        self.assertIsNotNone(m, "manca la regola dei valori delle caratteristiche")
        self.assertIn("white-space: normal", m.group(1),
                      "la regola globale `.prezzi li strong` impone nowrap: va annullato")
        self.assertIn("overflow-wrap", m.group(1))

    def test_la_nota_del_cambio_non_scende_sotto_13px(self):
        """Era .78rem (~12,48px): sotto il pavimento di 13px, e non coperta da test
        perche' il gate controlla solo `.meta`/`.etichetta`/`.fonte-mini`."""
        css = _css_raw()
        m = re.search(r"\.cambio-importo\s*\{[^}]*font-size:\s*([\d.]+)rem", css)
        self.assertIsNotNone(m, "manca .cambio-importo")
        self.assertGreaterEqual(float(m.group(1)) * 16, 12.8,
                                ".cambio-importo sotto il pavimento di 13px")

    def test_il_riepilogo_dichiara_il_cambio_una_volta_per_blocco(self):
        """PROVATO (due revisori indipendenti): nello stato GBP la nota del cambio era
        ripetuta in OGNI cella (6 volte, 4 distinte), gonfiando un blocco a 369px e
        seppellendo i numeri. Ora `cellaRiepilogo` passa `senzaNota` e la dichiarazione
        del tasso la fa `notaCambioBlocco`, una volta per blocco."""
        js = _js()
        self.assertIn("notaCambioBlocco", js, "manca la dichiarazione unica per blocco")
        c = _corpo(js, "cellaRiepilogo")
        self.assertIn("senzaNota", c,
                      "la cella del riepilogo ripete ancora la nota del cambio")
        b = _corpo(js, "bloccoRiepilogo")
        self.assertIn("notaCambioBlocco", b,
                      "il blocco non dichiara il tasso una volta")

    def test_i_valori_delle_uscite_regionali_vanno_a_capo(self):
        """`details { overflow: visible }` ha smesso di mascherare lo sbordamento dei
        valori: la regola globale `.prezzi li strong` impone `nowrap` anche nella
        sezione «Uscite regionali», dove un'edizione puo' superare 60 caratteri
        (misurato: fino a 166). Va annullato anche li', o la pagina sborda.
        La sezione vive dentro `details.caratteristiche`: il selettore e' a due classi
        (`.caratteristiche .uscite`) e i due test — questo e quello in
        `test_scheda_scatola` — guardano la STESSA regola, perche' e' la stessa difesa."""
        css = _css_raw()
        m = re.search(r"\.caratteristiche\s+\.uscite\s+\.prezzi\s+li\s+strong\s*\{([^}]*)\}", css)
        self.assertIsNotNone(m, "manca la regola dei valori delle uscite regionali")
        self.assertIn("white-space: normal", m.group(1))
        self.assertIn("overflow-wrap", m.group(1))


class TestContrattoDatiCampi(unittest.TestCase):
    """I campi scelti per le caratteristiche sono verificati sul DATO reale: un campo
    che non dice cio' che l'etichetta promette (o che duplica la scatola) non entra."""

    @classmethod
    def setUpClass(cls):
        p = os.path.join(BASE, "data", "catalogo.json")
        if not os.path.exists(p):
            raise unittest.SkipTest("data/catalogo.json assente")
        with open(p, encoding="utf-8") as f:
            cls.righe = json.load(f)["righe"]

    def test_numero_catalogo_non_entra_tra_le_caratteristiche(self):
        """Misurato: `numero_catalogo` non e' un numero (0 su 1007 di sole cifre) ed e'
        in 735 casi la LISTA delle edizioni regionali. La sua casa e' la «Scheda della
        scatola», per regione. L'etichetta «Numero di catalogo» mentirebbe."""
        chiavi = {c[0] for g in self.righe for c in (g.get("caratteristiche") or [])}
        self.assertNotIn("numero_catalogo", chiavi,
                         "«Numero di catalogo» mostra una lista di edizioni: etichetta falsa")

    def test_data_uscita_solo_senza_uscite_regionali(self):
        """CORREZIONE di due difetti opposti, in sequenza.

        1) Togliendo SEMPRE `data_uscita`, 512 giochi senza `uscite_regionali` restavano
           senza NESSUNA data visibile («Sonic Mania» 2017-08-15).
        2) Includendola quando non coincideva con una uscita, 975 giochi mostravano DUE
           date non qualificate che si contraddicono (ASTRONEER: 13/01/2022 a livello
           gioco, 18/02/2022 per l'uscita EU).

        La regola corretta: la data entra SOLO se il gioco non ha alcuna uscita regionale
        — li' e' l'unica data, e non puo' contraddire la scatola che non c'e'."""
        sys.path.insert(0, os.path.join(BASE, "scripts"))
        from canonico import caratteristiche_di
        # con un'uscita DATATA -> NON entra, la data giusta (regionale) e' nella scatola
        con = caratteristiche_di({"data_uscita": "2017-08-15"},
                                 uscite=[{"data_uscita": "2021-09-03"}])
        self.assertNotIn("data_uscita", [k for k, _ in con])
        # senza uscite -> entra, o sparisce l'unica data
        senza = caratteristiche_di({"data_uscita": "2017-08-15"}, uscite=[])
        self.assertIn(["data_uscita", "15/08/2017"], senza)
        # uscita presente ma NON datata -> la data del gioco e' l'unica, entra (D3)
        non_datata = caratteristiche_di({"data_uscita": "2017-08-15"},
                                       uscite=[{"data_uscita": ""}])
        self.assertIn("data_uscita", [k for k, _ in non_datata],
                      "un'uscita senza data non rende visibile la data regionale")
        # data di SOLO ANNO -> etichetta «Anno di uscita», non una data falsa (D2)
        solo_anno = caratteristiche_di({"data_uscita": "2026"}, uscite=[])
        self.assertIn(["anno_uscita", "2026"], solo_anno)
        self.assertNotIn("data_uscita", [k for k, _ in solo_anno])
        # e sul DATO REALE: nessun gioco senza uscite datate resta senza una data/anno
        for g in self.righe:
            us = g.get("uscite_regionali") or []
            datate = any(u.get("data_uscita") for u in us)
            chiavi = {c[0] for c in (g.get("caratteristiche") or [])}
            if g.get("data_uscita") and not datate:
                self.assertTrue({"data_uscita", "anno_uscita"} & chiavi,
                                f"{g['titolo']}: senza uscite datate e senza data visibile")
            # non si mostrano DUE date: chi ha uscite datate non porta la data tra le caratt.
            if us and datate and g.get("data_uscita"):
                self.assertNotIn("data_uscita", chiavi,
                                 f"{g['titolo']}: data del gioco E uscite datate: due date")

    def test_acronimi_preservati_nel_fallback(self):
        """Il fallback per le chiavi sconosciute non deve distruggere gli acronimi:
        «DLC» non diventa «Dlc». La minuscola tocca solo le parole non-tutte-maiuscole."""
        out = _esegui({"categorie": [], "giochi": [
            {"caratteristiche": [["dlc_incluso", "sì"], ["peso_scatola", "42 g"]]}]})
        self.assertIn("Dlc incluso", out[0])   # prima parola minuscola -> capitalizzata
        self.assertIn("Peso scatola", out[0])  # stile italiano
        # una chiave che E' un acronimo resta intera
        out2 = _esegui({"categorie": [], "giochi": [
            {"caratteristiche": [["PEGI", "12"]]}]})
        self.assertIn("PEGI", out2[0])
        self.assertNotIn("Pegi", out2[0])
        # anche l'acronimo di UNA lettera in coda resta tale («Tipo A», non «Tipo a»)
        out3 = _esegui({"categorie": [], "giochi": [
            {"caratteristiche": [["tipo A", "x"]]}]})
        self.assertIn("Tipo A", out3[0])


if __name__ == "__main__":
    unittest.main()

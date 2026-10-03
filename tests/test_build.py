import hashlib, json, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# `build.py` vive in scripts/, non nella radice: senza questa riga l'import funziona
# solo se un ALTRO test ha gia' messo scripts/ nel sys.path. MISURATO: `unittest
# tests.test_build` da solo dava `ModuleNotFoundError: No module named 'build'`,
# mentre `unittest tests.test_build tests.test_importa` passava. Un test che
# dipende dall'ordine in cui lo si esegue non e' un test del file: e' un test della run.
sys.path.insert(0, os.path.join(BASE, "scripts"))
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class TestBuild(unittest.TestCase):
    def test_build_idempotente(self):
        """Due build di fila devono dare lo stesso sha256: una build che legge il proprio output diverge.
        Usa un catalogo minimo in una cartella temporanea, cosi' il test funziona anche su un clone
        fresco, dove data/catalogo.json non esiste (e' un dato rigenerabile, non versionato)."""
        with tempfile.TemporaryDirectory() as tmp:
            cat = {"generato": "2026-09-30T00:00:00", "ancore": {"tolleranza": 0.15, "soglia_eur": 5.0},
                   "righe": [{"id": "nsw1:prova", "titolo": "Prova", "titolo_norm": "prova",
                              "piattaforma": "nsw1", "cartuccia": True, "barcode": [],
                              "listini": [], "statistiche": [], "ancora": None,
                              "ancora_tipo": "listino_medio", "ancora_n_listini": None,
                              "ancora_fonte_unica": False, "ancora_dispersione": None,
                              "ancora_incerta": False, "note": ""}]}
            os.makedirs(os.path.join(tmp, "data"))
            os.makedirs(os.path.join(tmp, "app"))
            # build.py ricava la radice dalla propria posizione: serve la stessa struttura di cartelle
            os.makedirs(os.path.join(tmp, "scripts"))
            json.dump(cat, open(os.path.join(tmp, "data", "catalogo.json"), "w", encoding="utf-8"))
            shutil.copy(os.path.join(BASE, "app", "template.html"), os.path.join(tmp, "app"))
            shutil.copy(os.path.join(BASE, "scripts", "build.py"), os.path.join(tmp, "scripts"))
            # `build.py` ora importa `canonico.scrivi_atomico`: senza questa copia la
            # build nel sandbox morirebbe con ModuleNotFoundError.
            shutil.copy(os.path.join(BASE, "scripts", "canonico.py"), os.path.join(tmp, "scripts"))
            h = []
            for _ in range(2):
                r = subprocess.run([sys.executable, "scripts/build.py"],
                                   cwd=tmp, capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                h.append(hashlib.sha256(open(os.path.join(tmp, "app", "index.html"), "rb").read()).hexdigest())
            self.assertEqual(h[0], h[1], "build non idempotente: sta leggendo il proprio output")
    def test_template_intatto(self):
        t = open(os.path.join(BASE, "app", "template.html"), encoding="utf-8").read()
        self.assertIn("__DATI__", t)
    def test_sostituzione_fallisce_rumorosamente(self):
        from build import sostituisci_obbligatorio
        with self.assertRaises(SystemExit):
            sostituisci_obbligatorio("abc", "NON_PRESENTE", "x", "segnaposto di prova")
class TestVendorOffline(unittest.TestCase):
    """Punto C: il decoder deve essere locale. Senza il pin, in modalita' aereo non si scansiona."""
    def test_file_presenti_e_versione_giusta(self):
        base = os.path.join(BASE, "app", "vendor")
        js = open(os.path.join(base, "barcode-detector-polyfill.min.js"), encoding="utf-8").read()
        self.assertGreater(len(js), 20000)
        # 1.093.289 byte e' il wasm di zxing-wasm v3.1.3 (verificato 2026-09-30)
        self.assertGreater(os.path.getsize(os.path.join(base, "zxing_reader.wasm")), 1000000)
    def test_pin_del_percorso_locale(self):
        js = open(os.path.join(BASE, "app", "vendor", "barcode-detector-polyfill.min.js"),
                  encoding="utf-8").read()
        self.assertIn("switch-price-checker: wasm locale", js,
                      "manca il pin: il polyfill cercherebbe il wasm su una CDN (punto C)")
        self.assertIn("locateFile", js)
        self.assertIn("zxing_reader.wasm", js)
    def test_il_pin_precede_qualsiasi_uso(self):
        """Il pin deve stare in coda al bundle ma PRIMA che l'app lo usi: app.js carica dopo."""
        tpl = open(os.path.join(BASE, "app", "template.html"), encoding="utf-8").read()
        i_poly = tpl.index("barcode-detector-polyfill.min.js")
        i_app = tpl.index("app.js")
        self.assertLess(i_poly, i_app, "app.js deve caricarsi DOPO il polyfill")
class TestApp(unittest.TestCase):
    def test_app_js_non_usa_fetch(self):
        js = open(os.path.join(BASE, "app", "app.js"), encoding="utf-8").read()
        self.assertNotIn("fetch(", js)
        self.assertNotIn("XMLHttpRequest", js)
    def test_app_js_ha_le_viste_dichiarate(self):
        js = open(os.path.join(BASE, "app", "app.js"), encoding="utf-8").read()
        for nome in ("risolviCodice", "normalizzaScansione", "indicePerBarcode",
                     "indicePerTitolo", "renderRisultato", "avviaScanner", "scansionaDaImmagine",
                     "ritagliaEIngrandisci"):
            self.assertIn(nome, js, f"app.js deve definire {nome}")
    def test_sw_registra_solo_su_http(self):
        js = open(os.path.join(BASE, "app", "app.js"), encoding="utf-8").read()
        self.assertIn("serviceWorker", js)
        self.assertIn("location.protocol.startsWith", js)
    def test_manifest_valido(self):
        m = json.load(open(os.path.join(BASE, "app", "manifest.webmanifest"), encoding="utf-8"))
        for k in ("name", "short_name", "start_url", "display", "icons"):
            self.assertIn(k, m)
        self.assertEqual(m["display"], "standalone")


class TestTemplateEseguibileSuFile(unittest.TestCase):
    """Un modulo ES viene bloccato dal CORS su file://: l'app resterebbe MUTA
    aprendo index.html con doppio clic. app.js non usa import/export, quindi
    type=module e' inutile e dannoso."""

    def test_app_js_non_e_un_modulo(self):
        tpl = open(os.path.join(BASE, "app", "template.html"), encoding="utf-8").read()
        self.assertNotIn('src="app.js" type="module"', tpl)
        self.assertIn('<script src="app.js"></script>', tpl)

    def test_app_js_non_usa_import(self):
        import re as _re
        js = open(os.path.join(BASE, "app", "app.js"), encoding="utf-8").read()
        self.assertEqual(_re.findall(r"^\s*(?:import|export)\b", js, _re.M), [])


def _prepara_progetto(tmp):
    """Struttura minima di un progetto completo in `tmp`: catalogo, template e build.py
    (copiato tale e quale, cosi' il test misura il file VERO, non una sua riscrittura)."""
    cat = {"generato": "2026-09-30T00:00:00",
           "ancore": {"tolleranza": 0.15, "soglia_eur": 5.0},
           "righe": [{"id": "nsw1:prova", "titolo": "Prova", "titolo_norm": "prova",
                      "piattaforma": "nsw1", "cartuccia": True, "barcode": [],
                      "listini": [], "statistiche": [], "ancora": None,
                      "ancora_tipo": "listino_medio", "ancora_n_listini": None,
                      "ancora_fonte_unica": False, "ancora_dispersione": None,
                      "ancora_incerta": False, "note": ""}]}
    os.makedirs(os.path.join(tmp, "data"))
    os.makedirs(os.path.join(tmp, "app"))
    os.makedirs(os.path.join(tmp, "scripts"))
    json.dump(cat, open(os.path.join(tmp, "data", "catalogo.json"), "w", encoding="utf-8"))
    shutil.copy(os.path.join(BASE, "app", "template.html"), os.path.join(tmp, "app"))
    shutil.copy(os.path.join(BASE, "scripts", "canonico.py"), os.path.join(tmp, "scripts"))
    shutil.copy(os.path.join(BASE, "scripts", "build.py"), os.path.join(tmp, "scripts"))


def _importa_build(tmp):
    """Importa `build` e ne redirige i percorsi globali nella cartella temporanea.

    `build.py` rispecchia la radice dalla propria posizione (la repo vera, dove vive
    il file), quindi TEMPLATE/DEST/PAYLOAD sono costanti di modulo: se il test non le
    sovrascrive, `main()` scriverebbe l'artefatto VERO in `app/`. Qui si puntano a tmp,
    cosi' nessun test tocca l'albero di lavoro (regola 7)."""
    sys.modules.pop("build", None)
    import build
    build.BASE = tmp
    build.TEMPLATE = os.path.join(tmp, "app", "template.html")
    build.DEST = os.path.join(tmp, "app", "index.html")
    build.PAYLOAD = os.path.join(tmp, "data", "catalogo.json")
    return build


class BuildAtomicoTests(unittest.TestCase):
    """`build.py` scrive l'artefatto che `pages.yml` PUBBLICA, con una `write_text`
    non atomica: un crash a meta' lascia un `index.html` TRONCATO nel working tree.
    Il progetto ha gia' `canonico.scrivi_atomico` (tempfile + os.replace): si riusa.

    IL TEST MORDE SUL COMPORTAMENTO, NON SULLA STRINGA. Cercare `"os.replace"` nel
    sorgente passerebbe anche se una scrittura diretta restasse da qualche altra parte:
    qui si INIETTA un errore a meta' scrittura e si verifica che il file precedente
    resti INTATTO. Il difetto e' il file troncato, e il test lo osserva direttamente."""

    def test_build_usa_lo_scrittore_atomico(self):
        """Guardia statica: la scrittura diretta non deve ricomparire nel file."""
        src = open(os.path.join(BASE, "scripts", "build.py"), encoding="utf-8").read()
        self.assertNotIn('open(DEST, "w"', src,
                         "la scrittura non atomica e' tornata: un crash pubblica un HTML troncato")
        self.assertIn("scrivi_atomico", src)

    def test_nessuna_scrittura_diretta_nel_build(self):
        """ISPEZIONA TUTTE LE SCRITTURE di build.py (AST, non una sottostringa): nessuna
        chiamata che scriva su disco deve avere `DEST` come destinazione. Cercare solo
        `os.replace` passerebbe anche se una `open(DEST,"w")` restasse da qualche altra
        parte: qui si enumerano OGNI `open(...)` in modo di scrittura e OGNI `write_text`/
        `write_bytes` del modulo e si pretende che siano zero."""
        import ast
        src = open(os.path.join(BASE, "scripts", "build.py"), encoding="utf-8").read()
        MODI_SCRITTURA = {"w", "wb", "wt", "a", "ab", "at", "x", "xb", "xt", "w+", "r+"}
        offese = []
        for node in ast.walk(ast.parse(src)):
            if not isinstance(node, ast.Call):
                continue
            f = node.func
            # open(X, mode)
            if isinstance(f, ast.Name) and f.id == "open":
                modo = None
                if len(node.args) > 1 and isinstance(node.args[1], ast.Constant):
                    modo = node.args[1].value
                for kw in node.keywords:
                    if kw.arg == "mode" and isinstance(kw.value, ast.Constant):
                        modo = kw.value.value
                if modo in MODI_SCRITTURA:
                    offese.append(f"open(..., {modo!r}) alla riga {node.lineno}")
            # Path(...).write_text(...) / .write_bytes(...)
            if isinstance(f, ast.Attribute) and f.attr in ("write_text", "write_bytes"):
                offese.append(f"{f.attr}() alla riga {node.lineno}")
        self.assertEqual(offese, [],
                         "build.py scrive ancora direttamente (non atomico): " + "; ".join(offese))

    def test_crash_sul_rename_non_sostituisce_l_artefatto(self):
        """COMPORTAMENTO: si interrompe l'ULTIMO passo atomico (il rename) DOPO aver
        cambiato il catalogo, cosi' la seconda build produrrebbe byte DIVERSI. Con la
        scrittura atomica il rename non avviene e l'artefatto PRECEDENTE resta intatto;
        con una `open(DEST,"w")` diretta il file verrebbe invece sovrascritto dal nuovo
        contenuto (e, a meta', troncato) — il difetto che `pages.yml` pubblicherebbe."""
        with tempfile.TemporaryDirectory() as tmp:
            _prepara_progetto(tmp)
            build = _importa_build(tmp)
            build.main()
            dest = os.path.join(tmp, "app", "index.html")
            precedente = open(dest, "rb").read()
            self.assertGreater(len(precedente), 1000)

            # cambia il payload: la seconda build avra' contenuto diverso, distinguibile
            cat = json.load(open(os.path.join(tmp, "data", "catalogo.json"), encoding="utf-8"))
            cat["generato"] = "2027-01-01T00:00:00"
            json.dump(cat, open(os.path.join(tmp, "data", "catalogo.json"), "w", encoding="utf-8"))

            with mock.patch("os.replace", side_effect=OSError("crash sul rename")):
                with self.assertRaises(OSError):
                    build.main()

            self.assertEqual(open(dest, "rb").read(), precedente,
                             "un crash a meta' scrittura ha sostituito l'artefatto pubblicato")

    def test_nessun_residuo_temporaneo_dopo_la_build(self):
        """Non devono restare file `.tmp` accanto all'artefatto: `scrivi_atomico`
        li rimuove sempre (nel `finally`)."""
        with tempfile.TemporaryDirectory() as tmp:
            _prepara_progetto(tmp)
            build = _importa_build(tmp)
            build.main()
            residui = [n for n in os.listdir(os.path.join(tmp, "app")) if n.endswith(".tmp")]
            self.assertEqual(residui, [], f"residui temporanei non rimossi: {residui}")

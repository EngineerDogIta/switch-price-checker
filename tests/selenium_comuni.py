"""Aiuto per i test Selenium: un browser headless che guida l'app vera.

PERCHE' ESISTE QUESTO FILE. I test statici (test_ui.py, test_layout.py) leggono il
sorgente: dicono che una regola c'e', non che il browser la applica. I probe CDP
(probe_desktop.js, probe_disallineamento.js) misurano il DOM vivo ma sono scritti a
mano e verificano un caso solo. Questo modulo da' ai test Python la stessa capacita'
dei probe, con l'API di Selenium: aprire `index.html` da `file://`, digitare nel
campo (il listener VERO, non un valore scritto a mano), cliccare, e leggere il DOM
calcolato — stili, rettangoli, attributi.

DIPENDENZA OPZIONALE, come node+Brave per i probe. `selenium` non e' una dipendenza
del progetto (la pipeline e' sola libreria standard): i test si SALTANO con un
messaggio chiaro se il modulo o un browser non ci sono. La suite normale resta
verde su una macchina senza browser; sul runner CI c'e' Chrome e i test girano.

    python3 -m venv .venv
    .venv/bin/pip install -r requirements-dev.txt
    .venv/bin/python -m unittest tests.test_selenium -v

Il browser si sceglie da `SE_PREZZI_BROWSER`, poi Brave, poi i Chrome di sistema. Se
non ne trova nessuno, lascia decidere a Selenium Manager (che installa il driver e
usa il Chrome di sistema).
"""
import os
import time
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL_APP = "file://" + os.path.join(BASE, "app", "index.html")

# Il primo percorso che esiste vince. `SE_PREZZI_BROWSER` permette di puntare a un
# binario diverso senza toccare il codice.
_ESEGUIBILI = (
    os.environ.get("SE_PREZZI_BROWSER"),
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/google-chrome",
    "/usr/bin/google-chrome-stable",
    "/opt/google/chrome/chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/snap/bin/chromium",
)


def eseguibile_browser():
    """Il percorso del browser da usare, o None per lasciar decidere a Selenium."""
    for p in _ESEGUIBILI:
        if p and os.path.exists(p):
            return p
    return None


# L'import e' protetto: senza selenium il modulo si importa comunque (i nomi sono
# None) e `setUpModule` salta l'intero file. Se l'import fallisse qui, `unittest
# discover` andrebbe in errore invece di saltare, e la suite normale si romperebbe
# su una macchina senza selenium.
try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.common.exceptions import WebDriverException
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    SELENIUM_DISPONIBILE = True
    MOTIVO_SKIP = ""
except Exception as _e:  # pragma: no cover - dipende dall'ambiente
    webdriver = Options = WebDriverException = By = Keys = None
    WebDriverWait = EC = None
    SELENIUM_DISPONIBILE = False
    MOTIVO_SKIP = ("selenium non installato: python3 -m venv .venv && "
                   ".venv/bin/pip install -r requirements-dev.txt (%s)" % _e)


def motivo_di_skip():
    if not SELENIUM_DISPONIBILE:
        return MOTIVO_SKIP
    return None


def crea_driver():
    """Un Chrome/Chromium headless. Usato una volta per l'intero modulo di test."""
    opts = Options()
    exe = eseguibile_browser()
    if exe:
        opts.binary_location = exe
    for arg in ("--headless=new", "--no-first-run", "--disable-gpu",
                "--window-size=1200,900", "--disable-dev-shm-usage",
                # La pagina gira da `file://`: senza questo Chrome puo' dare un origin
                # opaco e `localStorage` solleva, spegnendo lo storico e i test che lo
                # usano. Con questa opzione `file://` ha storage stabile ovunque.
                "--allow-file-access-from-files"):
        opts.add_argument(arg)
    # Su un runner CI il sandbox di Chrome e' spesso l'unica cosa che impedisce
    # l'avvio: si disattiva solo quando l'ambiente lo chiede, non per default.
    if os.environ.get("SE_PREZZI_NO_SANDBOX"):
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-setuid-sandbox")
    return webdriver.Chrome(options=opts)


_DRIVER = None


def setUpModule():
    """Un solo browser per tutto il modulo: e' l'operazione piu' lenta."""
    global _DRIVER
    motivo = motivo_di_skip()
    if motivo:
        raise unittest.SkipTest(motivo)
    try:
        _DRIVER = crea_driver()
    except Exception as e:  # pragma: no cover - dipende dall'ambiente
        raise unittest.SkipTest("browser non avviabile: %s" % e)


def tearDownModule():
    global _DRIVER
    if _DRIVER is not None:
        try:
            _DRIVER.quit()
        finally:
            _DRIVER = None


class CasoBrowser(unittest.TestCase):
    """Base dei test nel browser: pagina fresca, storico azzerato, viewport scelto.

    Ogni test riparte da zero (`localStorage` svuotato e storico ridisegnato): senza,
    una voce scritta da un test precedente cambierebbe il DOM di quello dopo, ed e'
    la via piu' facile per un test che passa per il motivo sbagliato.

    Il viewport si imposta con CDP (`Emulation.setDeviceMetricsOverride`): la
    `set_window_size` su macOS non scende sotto ~500px, quindi a 390px la pagina
    resterebbe larga comunque e ogni misura sarebbe falsa.
    """

    LARGHEZZA = 1200
    ALTEZZA = 900

    def setUp(self):
        self.driver = _DRIVER
        if self.driver is None:  # pragma: no cover - setUpModule salta prima
            self.skipTest("driver non disponibile")
        try:
            self.driver.delete_all_cookies()
        except WebDriverException:
            pass
        self.driver.get(URL_APP)
        self.driver.execute_script("try { localStorage.clear(); } catch (e) {}")
        self.driver.execute_script("if (typeof renderStorico === 'function') renderStorico([])")
        self.viewport(self.LARGHEZZA, self.ALTEZZA)

    def viewport(self, larghezza, altezza):
        try:
            self.driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
                "width": int(larghezza), "height": int(altezza),
                "deviceScaleFactor": 1, "mobile": False,
            })
        except WebDriverException:  # pragma: no cover - solo browser non-Chromium
            self.driver.set_window_size(larghezza, altezza)
        self.ferma(0.15)

    # ------------------------------------------------------------ attese e letture
    @staticmethod
    def ferma(secondi=0.3):
        """L'app gira in modo sincrono, ma il layout ha bisogno di un frame."""
        time.sleep(secondi)

    def el(self, css):
        return self.driver.find_element(By.CSS_SELECTOR, css)

    def els(self, css):
        return self.driver.find_elements(By.CSS_SELECTOR, css)

    def ev(self, js):
        """Valuta JS e restituisce il valore. Il corpo e' avvolto in una funzione:
        senza, un `return` implicito di Selenium (iniettato da execute_script)
        cortocircuiterebbe le istruzioni multiple — e' il difetto che ha reso muto
        il primo tentativo di dispatch."""
        return self.driver.execute_script("return (function(){" + js + "})()")

    def leggi(self, css):
        """Il testo del primo elemento che corrisponde, o None. Il nome NON inizia
        per «test»: unittest colleziona ogni metodo che lo fa, e un `testo()` sarebbe
        finito nella suite come un test senza argomenti."""
        trovati = self.els(css)
        return trovati[0].text if trovati else None

    @staticmethod
    def pulito(s):
        """Spazi normalizzati: il suffisso delle edizioni e' un blocco, quindi il
        `.text` di un titolo porta un a capo che l'intestazione non ha."""
        return " ".join((s or "").split())

    def ha(self, css):
        return len(self.els(css)) > 0

    def conteggio(self, css):
        return len(self.els(css))

    # ------------------------------------------------------------ gesti dell'utente
    def cerca(self, testo):
        """Digita nel campo VERO: `send_keys` emette un `input` per carattere, quindi
        esercita il listener reale, non un valore scritto a mano dall'esterno."""
        q = self.driver.find_element(By.ID, "q")
        q.clear()
        self.driver.execute_script("arguments[0].dispatchEvent(new Event('input'))", q)
        if testo:
            q.send_keys(testo)
        self.ferma(0.3)

    def righe(self):
        return self.els("#lista button")

    def n_righe(self):
        return self.conteggio("#lista button")

    def apri_riga(self, indice=0):
        self.righe()[indice].click()
        self.ferma(0.3)

    def scheda_aperta(self):
        return self.ha("#chiudi-scheda")

    def marcate(self):
        return self.els('#lista button[aria-current="true"]')

    def con_memoria(self):
        return bool(self.ev("return (typeof CON_MEMORIA !== 'undefined') && CON_MEMORIA"))

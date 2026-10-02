"""Il contratto di aggiornamento: chi scrive i dati e chi li legge devono concordare.

PERCHE' QUESTO TEST ESISTE. La versione originale del piano spostava i fetcher in
`data/incoming/` mentre `importa.py` leggeva da `data/`: l'aggiornamento dei prezzi
sarebbe morto **in silenzio**, senza un errore, e il DB avrebbe continuato a servire
i prezzi vecchi. Il riordino in `data/fonti/` ha risolto il problema per una via
diversa (i fetcher scrivono dove `ingest.py` legge), ma **senza un test il contratto
non e' difeso**: basta che qualcuno sposti un file per reintrodurre il buco.

Questi test sono meccanici e in sola lettura: leggono i percorsi dal codice vero, non
da un elenco scritto a mano che invecchia. Il difetto che presidiano e' esattamente
quello del percorso sbagliato, che nessun altro test copre — il ciclo funziona, quindi
nessun conteggio se ne accorge.
"""
import os, re, sys, unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(BASE, "scripts")
sys.path.insert(0, SCRIPT)
FONTI = os.path.join(BASE, "data", "fonti")
NINTENDO_EU = os.path.join(BASE, "data", "nintendo_eu.json")


def _testo(nome):
    with open(os.path.join(SCRIPT, nome), encoding="utf-8") as f:
        return f.read()


def _percorsi_scritti(nome):
    """I file di dati che lo script scrive, in tutte le forme usate nel repo:

    - `open("data/fonti/x.json", "w")`            (stringa letterale)
    - `DEST = os.path.join(BASE,"data","fonti","x.json")`  (costante)
    - `out="data/fonti/x.json"`                   (parametro di default)
    """
    t = _testo(nome)
    fuori = set()
    for m in re.finditer(r"""open\(\s*["']([^"']+\.(?:json|xlsx))["']\s*,\s*["'][wa]""", t, re.S):
        fuori.add(m.group(1))
    for m in re.finditer(r"""(?:DEST|out|dest)\s*=\s*["']([^"']+\.(?:json|xlsx))["']""", t):
        fuori.add(m.group(1))
    # os.path.join(BASE, "data", "fonti", "x.json") — anche spezzato su piu' righe
    for m in re.finditer(r"""os\.path\.join\((.*?)\)""", t, re.S):
        pezzi = re.findall(r"""["']([^"']+)["']""", m.group(1))
        if pezzi and pezzi[-1].endswith((".json", ".xlsx")):
            fuori.add(os.path.join(*pezzi))
    return fuori


def _percorsi_letti(nome):
    t = _testo(nome)
    fuori = set()
    for m in re.finditer(r"""carica\(\s*["']([^"']+\.json)["']""", t):
        fuori.add(m.group(1))
    for m in re.finditer(r"""open\(\s*os\.path\.join\([^)]*?["']([^"']+\.json)["']""", t, re.S):
        fuori.add(m.group(1))
    return fuori


FETCHER = [f for f in sorted(os.listdir(SCRIPT))
           if (f.startswith("fetch_") or f == "leggi_nscollectors.py") and f.endswith(".py")]

# Sorgenti che NON sono prodotto di uno script: il foglio del censimento (scaricato a
# mano dalla community) e le soglie dell'utente. Se ne aggiungi uno, aggiungilo qui:
# e' l'unico posto in cui una "fonte senza scrittore" e' legittima.
SORGENTI_ESTERNE = {"ancore.json", "ns_collectors.xlsx"}


def _salta_senza_dati(*nomi):
    """I test che verificano che i file CITATI dai lettori esistano richiedono i dati di lavoro
    (gitignorati). Su un clone si salta: il contratto dei PERCORSI resta verificato dai test che
    leggono il sorgente, quelli che cercano i file hanno bisogno dei dati."""
    import unittest as _u
    mancanti = [n for n in nomi
                if not os.path.exists(os.path.join(BASE, "data", n))
                and not os.path.exists(os.path.join(BASE, "data", "fonti", n))]
    if mancanti:
        raise _u.SkipTest(f"dati di lavoro assenti ({', '.join(mancanti)}): esegui la pipeline prima")


class TestContrattoDiAggiornamento(unittest.TestCase):
    """Il percorso che un fetcher scrive deve essere quello che l'import legge."""

    def test_ogni_scrittore_scrive_in_una_cartella_letta_dall_import(self):
        """Se un fetcher scrivesse fuori da `data/`, il suo aggiornamento non entrerebbe
        mai nel DB: e' il difetto del piano originale, e non produce nessun errore."""
        colpevoli = []
        for f in FETCHER:
            for p in _percorsi_scritti(f):
                assoluto = os.path.normpath(os.path.join(BASE, p))
                if not assoluto.startswith(os.path.join(BASE, "data") + os.sep):
                    colpevoli.append(f"{f}: scrive {p} (fuori da data/)")
        self.assertEqual(colpevoli, [], "un fetcher scrive dove l'import non legge:\n" + "\n".join(colpevoli))

    def test_i_file_letti_da_ingest_esistono_dove_ingest_li_cerca(self):
        _salta_senza_dati('catalogo-grezzo.json')
        """`ingest.py` legge `data/` e `data/fonti/`: ogni nome che cita deve esistere
        in una delle due, o la pipeline parte con una fonte vuota."""
        mancanti = []
        for nome in sorted(_percorsi_letti("ingest.py")):
            if os.path.exists(os.path.join(BASE, "data", nome)) or os.path.exists(os.path.join(FONTI, nome)):
                continue
            mancanti.append(nome)
        self.assertEqual(mancanti, [],
                         f"ingest.py cita file che non esistono in data/ ne' in data/fonti/: {mancanti}")

    def test_il_canonico_e_la_sorgente_e_il_payload_un_derivato(self):
        """`importa.py` e' stato rimosso con il DB: la FONTE di verita' e' ora
        `data/canonico/` (versionata, curata a mano) e `data/catalogo.json` e' un derivato
        ricostruito da `scripts/esporta.py`. Questo test difende il contratto: il canonico
        deve esistere dove `canonico.py` lo cerca, o la build parte a vuoto."""
        import canonico
        for nome in ("giochi.json", "releases.json", "riferimenti.json"):
            p = os.path.join(canonico.DOMINIO, nome)
            self.assertTrue(os.path.exists(p), f"canonico incompleto: manca {nome}")
        self.assertTrue(os.path.isdir(os.path.join(canonico.DOMINIO, "prezzi")),
                        "canonico incompleto: manca la cartella prezzi/")

    def test_fetch_barcodes_legge_cex_dove_cex_vive(self):
        _salta_senza_dati('catalogo-grezzo.json')
        """La trappola dichiarata dal piano: `leggi_cex()` leggeva `data/cex.json`.
        Con il file in `data/fonti/` la lettura tornerebbe vuota **in silenzio**, e il
        fetcher perderebbe gli EAN europei che esistono proprio per questo.

        Si ESEGUE la funzione, non si ispeziona il testo: un percorso sbagliato produce
        una lista vuota senza sollevare nulla, quindi solo il valore di ritorno lo rivela.
        """
        import fetch_barcodes
        righe = fetch_barcodes.leggi_cex()
        self.assertTrue(righe,
                        "leggi_cex() non ha trovato cex.json: gli EAN europei sparirebbero "
                        "in silenzio (il file e' in data/fonti/)")
        self.assertIn("ean", righe[0], f"leggi_cex() non restituisce EAN: {righe[0]}")

    def test_ogni_file_in_fonti_ha_uno_scrittore_o_e_dichiarato_esterno(self):
        """Un file senza scrittore e senza dichiarazione e' un orfano: o e' un residuo
        dimenticato, o manca la dichiarazione. In entrambi i casi va deciso, non ignorato."""
        scrittori = set()
        for f in FETCHER:
            for p in _percorsi_scritti(f):
                scrittori.add(os.path.basename(p))
        if not os.path.isdir(FONTI):
            self.skipTest("data/fonti/ assente")
        orfani = [n for n in sorted(os.listdir(FONTI))
                  if n not in scrittori and n not in SORGENTI_ESTERNE]
        self.assertEqual(orfani, [],
                         f"file in data/fonti/ senza scrittore ne' dichiarazione: {orfani}")

    def test_nessun_fetcher_scrive_ancora_in_data_incoming(self):
        """Il piano prevedeva `data/incoming/`. Il riordino in `data/fonti/` ha risolto
        per una via diversa: il contratto e' verificato sui percorsi, e questo test
        impedisce di reintrodurre due convenzioni in parallelo."""
        colpevoli = [f for f in FETCHER if "incoming" in _testo(f)]
        self.assertEqual(colpevoli, [],
                         f"fetcher che scrivono in data/incoming/ mentre il resto usa data/fonti/: {colpevoli}")

    def test_la_cartella_di_scambio_e_quella_che_import_legge(self):
        _salta_senza_dati('catalogo-grezzo.json')
        """Il contratto in una riga: `data/fonti/` e' scritta dai fetcher e letta da ingest."""
        self.assertIn('FONTI', _testo("ingest.py"), "ingest.py non usa piu' una costante FONTI")
        costante = re.search(r"""FONTI\s*=\s*os\.path\.join\(\s*DATI\s*,\s*["']([^"']+)["']""", _testo("ingest.py"))
        self.assertIsNotNone(costante, "ingest.py non dichiara piu' la costante FONTI")
        self.assertEqual(costante.group(1), os.path.basename(FONTI))
        self.assertTrue(os.path.isdir(FONTI), f"{FONTI} non esiste")


if __name__ == "__main__":
    unittest.main()

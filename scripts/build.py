"""template.html + data/catalogo.json -> app/index.html. Legge il TEMPLATE, mai il proprio output."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from canonico import scrivi_atomico  # noqa: E402
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(BASE, "app", "template.html")
DEST = os.path.join(BASE, "app", "index.html")
PAYLOAD = os.path.join(BASE, "data", "catalogo.json")
def sostituisci_obbligatorio(testo, pattern, valore, descrizione):
    """str.replace che non trova e' un no-op e la build riporta successo: qui invece si muore."""
    if pattern not in testo:
        raise SystemExit(f"BAND non trovato ({descrizione}): la sostituzione fallirebbe in silenzio")
    return testo.replace(pattern, valore)
def main():
    if not os.path.exists(PAYLOAD):
        raise SystemExit("data/catalogo.json assente: esegui prima scripts/ingest.py")
    if not os.path.exists(TEMPLATE):
        raise SystemExit("app/template.html assente: e' il template, non si costruisce da zero")
    cat = json.load(open(PAYLOAD, encoding="utf-8"))
    # Le chiavi del payload servito sono ESPLICITE: una chiave nuova che non si aggiunge
    # qui viene scartata in silenzio (e' successo con `cambi`, i tassi per la conversione).
    # `categorie` e' il registro delle caratteristiche: senza, il render data-driven non
    # saprebbe come raggruppare `righe[].caratteristiche` (coppie [chiave, valore]).
    dati = json.dumps({"generato": cat["generato"], "ancore": cat["ancore"],
                       "cambi": cat.get("cambi", {}),
                       "categorie": cat.get("categorie", []), "righe": cat["righe"]},
                      ensure_ascii=False, separators=(",", ":"))
    if "</script>" in dati:
        raise SystemExit("il payload contiene '</script>': romperebbe l'HTML incorporato")
    tpl = open(TEMPLATE, encoding="utf-8").read()
    out = sostituisci_obbligatorio(tpl, "__DATI__", dati, "payload dati")
    # ATOMICO: `index.html` e' il file che GitHub Pages PUBBLICA. Una scrittura interrotta
    # lascerebbe un artefatto troncato nel working tree, e nessun gate lo vedrebbe (il gate
    # dell'artefatto non girava in CI). `scrivi_atomico` e' gia' nel repo: non se ne aggiunge
    # una seconda implementazione. Unico file scritto da build.py: la lista `pesoTOT` sotto
    # calcola solo PESI, non apre nulla in scrittura.
    scrivi_atomico(DEST, out)
    pesoTOT = len(out) + sum(os.path.getsize(os.path.join(DEST.rsplit("/", 1)[0], p))
                             for p in ("vendor/zxing_reader.wasm", "vendor/barcode-detector-polyfill.min.js",
                                       "app.js", "style.css") if os.path.exists(os.path.join(DEST.rsplit("/", 1)[0], p)))
    print(f"build ok: {len(out):,} byte HTML, {len(cat['righe'])} giochi -> {DEST}")
    print(f"  peso totale servito: {pesoTOT/1048576:.2f} MB (limite Pages: 1 GB per sito, 100 MB per file)")
    if pesoTOT > 100 * 1048576:
        raise SystemExit("artefatto oltre 100 MB: GitHub blocca i file singoli sopra 100 MiB")
if __name__ == "__main__":
    main()

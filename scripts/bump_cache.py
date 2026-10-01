"""Incrementa la versione della cache del service worker (app/sw.js).

PERCHE' SERVE UNO SCRIPT. `app/index.html` incorpora i dati ed e' tracciato dal
service worker: senza cambiare `CACHE`, il telefono continua a servire la pagina
precedente dalla cache e una rigenerazione dei dati non arriva mai all'utente
(vedi README, «sw.js va aggiornato nel campo CACHE»). Il workflow di rigenerazione
lo esegue solo quando l'HTML e' davvero cambiato, cosi' un run senza modifiche non
produce un commit inutile.

Usage:
    bump_cache.py [--file app/sw.js]   # incrementa e stampa la nuova versione
    bump_cache.py --current            # stampa la versione senza modificarla
"""
import argparse, os, re, sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SW = os.path.join(BASE, "app", "sw.js")
RE_CACHE = re.compile(r'(const\s+CACHE\s*=\s*"switch-prezzi-v)(\d+)(")')


def versione(testo):
    m = RE_CACHE.search(testo)
    return int(m.group(2)) if m else None


def incrementa(testo, delta=1):
    """Ritorna (nuovo_testo, nuova_versione). Solleva se la riga non c'e'."""
    m = RE_CACHE.search(testo)
    if not m:
        raise ValueError('riga `const CACHE = "switch-prezzi-vN";` non trovata in sw.js')
    nuova = int(m.group(2)) + delta
    return RE_CACHE.sub(lambda _: f"{m.group(1)}{nuova}{m.group(3)}", testo, count=1), nuova


def main(argv=None):
    ap = argparse.ArgumentParser(description="Incrementa CACHE in app/sw.js")
    ap.add_argument("--file", default=SW)
    ap.add_argument("--current", action="store_true")
    a = ap.parse_args(argv)
    with open(a.file, encoding="utf-8") as f:
        testo = f.read()
    v = versione(testo)
    if v is None:
        print(f"sw.js senza la riga CACHE: {a.file}", file=sys.stderr)
        return 1
    if a.current:
        print(v)
        return 0
    nuovo, v = incrementa(testo)
    with open(a.file, "w", encoding="utf-8") as f:
        f.write(nuovo)
    print(f"CACHE: v{v - 1} -> v{v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

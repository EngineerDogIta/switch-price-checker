"""Scarica UNA VOLTA polyfill e wasm dentro app/vendor/ E BLOCCA IL WASM SU PERCORSO LOCALE.
Punto C della revisione 3. Il bundle di barcode-detector contiene l'URL hardcoded
    https://fastly.jsdelivr.net/npm/zxing-wasm@3.1.3/dist/
e chiama locateFile. Vendorizzare il .wasm NON basta: senza il pin, la prima scansione
in modalita' aereo scaricherebbe il wasm dalla CDN e fallirebbe.
Verificato 2026-09-30: polyfill 44264 byte; wasm v3.1.3 = 1.093.289 byte (application/wasm)."""
import os, sys, urllib.request
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(BASE, "app", "vendor")
VERSIONE_WASM = "3.1.3"          # pinnata: e' la versione che il bundle si aspetta
FONTI = {
    "barcode-detector-polyfill.min.js":
        "https://cdn.jsdelivr.net/npm/barcode-detector@3/dist/iife/polyfill.min.js",
    "zxing_reader.wasm":
        f"https://cdn.jsdelivr.net/npm/zxing-wasm@{VERSIONE_WASM}/dist/reader/zxing_reader.wasm",
}
MARCA_PIN = "switch-price-checker: wasm locale"
PIN = f"""
/* {MARCA_PIN} — SOVRASCRIVE la CDN hardcoded nel bundle.
   Senza questo blocco, locateFile tornerebbe su fastly.jsdelivr.net e la prima
   scansione in modalita' aereo fallirebbe. Modifica di vendor.py, non del bundle. */
(function () {{
  if (typeof BarcodeDetectionAPI === "undefined") {{ console.warn("polyfill assente"); return; }}
  BarcodeDetectionAPI.prepareZXingModule({{
    overrides: {{
      locateFile: function (path, prefix) {{
        if (path && path.slice(-5) === ".wasm") {{ return "./vendor/zxing_reader.wasm"; }}
        return prefix + path;
      }}
    }}
  }});
}})();
"""
def scarica(url):
    req = urllib.request.Request(url, headers={"User-Agent": "switch-price-checker/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()
def main():
    os.makedirs(DEST, exist_ok=True)
    for nome, url in FONTI.items():
        p = os.path.join(DEST, nome)
        if os.path.exists(p) and os.path.getsize(p) > 1000:
            print(f"  {nome}: gia' presente ({os.path.getsize(p)} byte)")
            continue
        b = scarica(url)
        open(p, "wb").write(b)
        print(f"  {nome}: {len(b)} byte da {url}")
    js_p = os.path.join(DEST, "barcode-detector-polyfill.min.js")
    js = open(js_p, encoding="utf-8").read()
    if MARCA_PIN in js:
        print("  pin del percorso locale: gia' presente")
    else:
        open(js_p, "a", encoding="utf-8").write(PIN)
        print("  pin del percorso locale: aggiunto (la CDN non sara' piu' contattata)")
    wasm = os.path.join(DEST, "zxing_reader.wasm")
    dim = os.path.getsize(wasm)
    if dim < 1000000:
        raise SystemExit(f"wasm di {dim} byte: atteso ~1093289 per zxing-wasm v{VERSIONE_WASM}")
    print(f"vendoring ok — wasm {dim} byte, versione attesa {VERSIONE_WASM}")
if __name__ == "__main__":
    main()

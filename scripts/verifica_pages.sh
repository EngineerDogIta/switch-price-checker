#!/usr/bin/env bash
set -euo pipefail
B="${1:?uso: verifica_pages.sh https://<utente>.github.io/<repo>}"
fails=0
chk() { printf "%-46s %s\n" "$1" "$2"; }
echo "== file singoli (limite: 100 MiB blocca, avviso da 50 MiB) =="
for f in index.html app.js style.css sw.js manifest.webmanifest \
         vendor/zxing_reader.wasm vendor/barcode-detector-polyfill.min.js; do
  read -r code dim tipo < <(curl -s -o /dev/null -w "%{http_code} %{size_download} %{content_type}" "$B/$f")
  chk "$f" "$code $(echo "scale=2; $dim/1048576" | bc) MB [$tipo]"
  [ "$code" = "200" ] || { fails=$((fails+1)); echo "   ^^ NON 200"; }
  [ "$dim" -lt 104857600 ] || { fails=$((fails+1)); echo "   ^^ oltre 100 MiB: BLOCCATO"; }
done
echo "== MIME del wasm (atteso application/wasm) =="
tipo=$(curl -s -o /dev/null -w "%{content_type}" "$B/vendor/zxing_reader.wasm")
chk "Content-Type wasm" "$tipo"
[ "$tipo" = "application/wasm" ] || { fails=$((fails+1)); echo "   ^^ atteso application/wasm"; }
echo "== peso totale del sito (limite pubblicato: 1 GB) =="
tot=$(curl -s "$B/" -o /dev/null -w "%{size_download}")
for f in app.js style.css sw.js vendor/zxing_reader.wasm vendor/barcode-detector-polyfill.min.js; do
  tot=$((tot + $(curl -s -o /dev/null -w "%{size_download}" "$B/$f")))
done
chk "totale" "$(echo "scale=2; $tot/1048576" | bc) MB / 1024 MB"
[ "$tot" -lt 1073741824 ] || { fails=$((fails+1)); echo "   ^^ oltre 1 GB"; }
echo "== .nojekyll servito (necessario per i file con underscore) =="
chk ".nojekyll" "$(curl -s -o /dev/null -w "%{http_code}" "$B/.nojekyll")"
echo "== header personalizzati: NON supportati da Pages (atteso l'assenza di prova) =="
chk "x-content-type-options" "$(curl -s -I "$B/index.html" | grep -ci 'x-content-type-options' || true) (0 = conferma: non configurabili)"
echo
[ "$fails" -eq 0 ] && echo "LIMITI PAGES OK" || { echo "LIMITI PAGES: $fails problemi"; exit 1; }

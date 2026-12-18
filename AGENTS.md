# AGENTS.md — Prezzi Switch

PWA statica offline-first (HTML/CSS/JS vanilla, nessun framework né bundler client) per valutare
**in negozio** il prezzo di una cartuccia Nintendo Switch e Switch 2. Gira su GitHub Pages,
funziona offline e da `file://`, UI in italiano. I dati vivono in `data/` come file JSON
testuali sharded per gioco; il payload `data/catalogo.json` e l'artefatto in `dist/` sono
**derivati** e gitignorati. Il repository **non genera prezzi** e **non esegue scraping automatico**:
tutte le modifiche ai dati passano esclusivamente da **pull request**.

Tutto è in **italiano**: codice, commenti, README, test, messaggi di commit e PR. Le docstring
spiegano *perché* una scelta è stata fatta: non riscriverle in inglese.

## Comandi

```bash
npm ci                                        # installa Node deps (Zod, TypeScript, Vitest, Playwright)
npm run schema                                # rigenera schema/*.schema.json da Zod
npm run typecheck                             # controllo tipi TypeScript (tsc --noEmit)
npm run esporta                               # data/ -> data/catalogo.json (gitignorato)
npm run build                                 # data/catalogo.json + app/ -> dist/ (gitignorato)
npm run verifica                              # il gate: non-zero al primo problema
npm test                                      # suite Vitest (contratti, schema, gate, CI)
SE_PREZZI_NO_SANDBOX=1 npm run test:e2e       # suite browser Playwright su Chromium
```

Un singolo file di test: `npx vitest run pipeline/tests/schema.test.ts`.
Il gate va eseguito **dopo** `npm run esporta` e `npm run build`: verifica i domini canonici,
l'allineamento byte per byte di `schema/*.schema.json`, il payload `data/catalogo.json`, l'HTML
costruito in `dist/index.html`, il WASM locale, l'hash di `dist/sw.js` e il vocabolario non
giudicante.

## Fonte di verità e derivati

- **Modello esclusivamente PR-only (nessuna estrazione automatica di rete)**: non esistono fetcher
  HTTP, scraper locali né workflow CI con permessi di scrittura sui dati. Ogni aggiunta o modifica
  arriva da pull request ed è tracciata dalla storia Git (`git log` funge da storico prezzi).
- **Schema canonico a 3 livelli (`Gioco -> Edizione -> Uscita`)** definito in
  `pipeline/src/schema/` ed esportato in `schema/*.schema.json`:
  - `data/giochi/<bucket>/<id>.json` (`<bucket>` = `a`..`z` o `0-9`): un file per gioco, con le
    sue edizioni fisiche (`nsw1`/`nsw2`), uscite regionali (`cart_id`, barcode EAN-13) e prezzi
    correnti (a livello `Edizione` o `Uscita`).
  - `data/uscite_senza_gioco/uscite.json`: uscite regionali non ancora agganciate a un gioco.
  - `data/riferimenti.json`: soglie (`soglia_eur`, `soglia_dispersione`, `min_comparabili_usato`),
    tassi di cambio BCE, registro fonti ammesse e categorie delle caratteristiche.
- `data/modifiche/` è **archivio storico**: la pipeline non legge quella cartella e il suo
  contenuto non entra nel catalogo.
- `data/catalogo.json` e `dist/` **non sono versionati**: vengono costruiti in locale per
  verifiche o apertura da `file://`, e in CI da `.github/workflows/pages.yml` (`enablement: true`)
  per GitHub Pages. `dist/sw.js` riceve automaticamente un nome `CACHE` basato sull'hash SHA-256
  degli asset e adotta una strategia opzionale *network-first* sull'HTML e *cache-first* resiliente
  sugli asset statici.

## Convenzioni

- Commit: `tipo(ambito): frase in minuscolo` — `feat`, `fix`, `refactor`, `chore`, `test`, `ci`, `merge`.
- Soglie del catalogo vivono in `data/riferimenti.json`, mai hardcoded in `app/app.js`.
- I contratti condivisi di normalizzazione (titoli, EAN-13, `cart_id`, esclusioni CIAB) vivono in
  `pipeline/src/lib/normalizza.ts`; le regole sul vocabolario in `pipeline/src/lib/vocabolario.ts`.
- Ogni modifica ai dati passa da una **pull request**: il diff è il documento e i numeri
  dichiarati vanno verificati sul repo.
- `.opencode/` e `.hermes/` sono gitignorati e non appartengono al repo: controlla sempre
  `git show --stat` prima di pushare.

## Il gate: vincoli non negoziabili

- `app/app.js` **non** deve essere caricato come `type="module"` (su `file://` il CORS lo blocca e
  l'app resta muta) e il polyfill barcode deve **precedere** `app.js` in `app/template.html`.
- Il wasm in `app/vendor/` (`zxing_reader.wasm`) deve restare **locale** (pin `locateFile` +
  `prepareZXingModule` in `app/vendor/barcode-detector-polyfill.min.js`) e mai contattare CDN.
- L'app **non emette giudizi**: mostra numeri con fonte e data, o `—` (in lista, se manca
  `listino_fisico`, mostra il minimo acquistabile esplicitamente etichettato per natura). Un
  vocabolario vietato (`FRASI_VIETATE_NEL_TESTO`, `PAROLE_VIETATE_NEL_SORGENTE`) è sorvegliato nel
  sorgente e nel testo visibile: niente "conviene", "meglio", "affare", "ottimo", "consiglio",
  "fino a", "n/d".
- **Solo cartucce fisiche**: ogni `Uscita` richiede `supporto: "cartuccia"`. Nessun titolo solo
  digitale o Code-in-a-Box (CIAB).
- **Provenienza obbligatoria**: ogni prezzo dichiara `tipo`, `valore > 0`, `valuta`, `fonte`
  (registrata in `data/riferimenti.json`) e `data_lettura` (`YYYY-MM-DD`); `usato_mediano`
  richiede `n >= 3`. Non si mediano mai valute miste.
- **Integrità dei JSON**: nomi file e bucket corrispondono a `Gioco.id`, `$schema` punta al
  relativo file in `schema/*.schema.json` (`../../../schema/gioco.schema.json`,
  `../../schema/uscite-senza-gioco.schema.json`, `../schema/riferimenti.schema.json`).

## Modificare il catalogo

1. `git switch -c modifica/<cosa>`: mai lavorare su `main`.
2. Si edita direttamente il dominio canonico interessato (anche dall'editor web di GitHub,
   assistito da `"$schema"`):
   - gioco / edizioni / uscite / prezzi: `data/giochi/<bucket>/<id>.json`
   - uscite regionali ancora scollegate: `data/uscite_senza_gioco/uscite.json`
   - soglie, cambi o nuove fonti: `data/riferimenti.json`
   Un prezzo sostituito sovrascrive l'osservazione corrente; la versione precedente resta in Git.
3. Si rigenera e si verifica tutto in sequenza:
   `npm run esporta && npm run build && npm run verifica && npm test && SE_PREZZI_NO_SANDBOX=1 npm run test:e2e`.
4. `git push` e **pull request**.

## Trappole

- **L'ordine conta**: `esporta` -> `build` -> `verifica` -> `test` -> `test:e2e`.
- **Non lavorare mai su `main` e mai usare `git push --force`**: se un push è respinto, fai
  merge/rebase e riesegui i controlli prima di ripushare.
- `dist/index.html` si apre da `file://` (i dati sono incorporati), ma la **fotocamera** richiede
  `https://` o `localhost`.
- Non concedere permessi `contents: write` o `pull-requests: write` ai workflow CI (`ci.test.ts`
  sorveglia tutti i file in `.github/workflows/`).

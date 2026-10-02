# AGENTS.md

Repo in italiano: codice, commenti, README, test, messaggi di commit e PR sono **in italiano**. Scrivi allo stesso modo. Le docstring spiegano *perche'* una scelta e' stata fatta (spesso con il difetto gia' pagato): non riscriverle in inglese.

## Cos'e'

Pagina statica (HTML/CSS/JS, nessun framework) per riferimenti di prezzo dei giochi fisici Nintendo Switch. I dati vivono in SQLite; il JSON che il sito consuma e `app/index.html` sono **derivati**.

L'app **non emette giudizi**: mostra numeri con fonte e data, o `—`. I test sorvegliano un vocabolario vietato nel testo visibile e nel sorgente (`app/app.js`, `app/style.css`, commenti): niente "conviene", "meglio", "affare", "ottimo", "consiglio", "fino a", "n/d"… Vedi `tests/comuni.py`. Non introdurli.

## Comandi

Pipeline dati (Python 3, **solo libreria standard**; in CI Python 3.13):

```bash
python3 scripts/db.py init            # migrazioni, idempotente
python3 scripts/esporta.py            # DB -> data/catalogo.json
python3 scripts/build.py              # data/catalogo.json -> app/index.html
python3 scripts/verify.py; echo "exit=$?"   # il gate: non-zero al primo problema
python3 -m unittest discover -s tests -t .
```

Un singolo test: `python3 -m unittest tests.test_build` (o `-k`). Non serve installare nulla per la suite normale.

Test opzionali (dev-only, `requirements-dev.txt`): `tests/test_selenium.py` guida il browser vero e `tests/test_ci.py` valida i workflow YAML. Senza Selenium/PyYAML **si saltano**, la suite resta verde.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m unittest tests.test_selenium -v
```

Ordine corretto quando si tocca la pipeline: `importa.py` -> `applica_modifiche.py` -> `esporta.py` -> `build.py` -> `verify.py` -> test. `importa.py` richiede `data/fonti/*` non versionati; su un clone fresco parti da `esporta.py` (il DB e' versionato e gia' popolato).

## Fonte di verita' e artefatti

- **`db/catalogo.sqlite` e' la fonte di verita'** ed e' versionato. Non modificarlo a mano: le correzioni sono overlay testuali in `data/modifiche/<slug>.json` (versionati), applicati in coda all'import. Le fonti riscrivono i valori corretti a mano, gli overlay no.
- **Non modificare `app/index.html`**: e' un artefatto. Si modifica `app/template.html`; `build.py` ricostruisce. La build e' idempotente.
- **`data/*.json` e `data/fonti/*` NON sono versionati** (si rigenerano). `data/modifiche/` invece **e' versionato** (e' la sorgente testuale).
- In una PR i binari (`db/catalogo.sqlite`, `app/index.html`) **non si toccano**: li rigenera il bot dopo il merge (`rigenera-db.yml`). Ma `tests/test_db_tracciato.py` confronta il DB su disco con `HEAD`: se rigeneri in locale, committa il DB o i test falliscono.

### Gotcha del database: WAL

SQLite gira in modalita' WAL e `-wal`/`-shm` sono gitignorati. Apri/chiudi **solo** con `db.apri()` / `db.chiudi()`: `chiudi()` fa `wal_checkpoint(TRUNCATE)`. Con `c.close()` i dati restano nel WAL e il `.sqlite` committato e' indietro **senza che `git status` lo segnali**. Questo difetto e' documentato in `scripts/db.py:15` e testato in `tests/test_db_tracciato.py`.

## Il gate (`scripts/verify.py`) — vincoli non ovvi

Modificare questi punti fa fallire il gate: non sono dettagli.

- `app.js` **non** deve essere caricato come `type="module"` (su `file://` il CORS lo blocca e l'app resta muta).
- Il polyfill barcode deve **precedere** `app.js` nell'HTML.
- Il wasm in `app/vendor/` deve restare **locale** (pin di `locateFile`). Il codice e' scaricato da `scripts/vendor.py`; non editare il bundle a mano.
- `verify.py` esige conteggi esatti di costanti in `app/app.js` (`const ANCORE`, `const TOLLERANZA`, `TOLLERANZA`, `SOGLIA_EUR`, `const GIOCHI`). Se tocchi quelle costanti aggiorna i conteggi e i commenti.
- I tipi di osservazione/listino sono chiusi: aggiungerne uno richiede update coordinato di schema, `verifica_modifica.py`, il gate e `app.js`.

## Convenzioni

- **Cache/offline**: `app/sw.js` ha `const CACHE = "switch-prezzi-vN"`. Va incrementato a ogni modifica di `style.css`, `app.js` o dei dati, altrimenti il telefono serve la versione vecchia. Usa `python3 scripts/bump_cache.py` (il bot lo fa solo se l'HTML e' cambiato).
- Chiavi del payload servito sono **esplicite** in `scripts/build.py:20`: una chiave nuova non aggiunta li' viene scartata in silenzio.
- `scripts/esporta.py:101`: il codice base del `cart_id` e' `cart_id.rsplit("-", 1)[0]`. Prendere le prime due parti da `LA-H` e fa esplodere il payload (1,9 GB).
- Le soglie del catalogo (tolleranza, soglia euro, dispersione) vivono nella tabella `costante` del DB, non nel codice.
- `scripts/stato_db.py` da' l'**impronta logica** del catalogo (SQLite non e' byte-riproducibile): usala per confrontare due DB, non `sha256`.
- `.opencode/` e `.hermes/` sono gitignorati: non committarli.
- `CODEOWNERS`: `scripts/`, `.github/workflows/`, `db/`, `app/index.html`, `data/modifiche/` richiedono review di `@EngineerDogIta`.

## Correggere un gioco (flusso tipico)

```bash
python3 scripts/genera_modifica.py --search "mario kart"   # trova l'uid
python3 scripts/genera_modifica.py --uid nsw1:AACCA        # scheletro coi valori correnti
# compila 'motivo' + almeno una voce in 'modifiche'
python3 scripts/verifica_modifica.py --cartella data/modifiche --db db/catalogo.sqlite
python3 scripts/applica_modifiche.py
```

Schema editor (non autorevole): `data/modifiche/schema.json`. La validazione vera e' `scripts/verifica_modifica.py`. Ogni overlay dichiara `motivo`, `fonte`, `data_lettura`; l'applicazione e' idempotente.

## Test: cose da sapere

- La cartella `tests/` usa helper condivisi in `tests/comuni.py` (lettori `js()`/`css()`/`tpl()`, estrattori di blocchi, vocabolario vietato). Non duplicarli nei file.
- I test che dipendono da file locali non versionati **si saltano** se assenti; non "aggiustarli" facendoli fallire.
- `tests/test_ci.py` richiede PyYAML; senza, si salta.

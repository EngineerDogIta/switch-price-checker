# AGENTS.md — Prezzi Switch

PWA statica (HTML/CSS/JS vanilla, nessun framework né bundler) per valutare **in negozio** il prezzo di
una cartuccia Nintendo Switch. Gira su GitHub Pages, funziona offline, UI in italiano. I dati vivono in
`data/canonico/` (JSON testuali, curati a mano); il payload e l'artefatto pubblicato sono **derivati**.
Il repository **non genera prezzi**: raccoglie dati pubblicamente visibili, con fonte e data.

Tutto è in **italiano**: codice, commenti, README, test, messaggi di commit. Le docstring spiegano
*perché* una scelta è stata fatta, spesso nominando il difetto già pagato: non riscriverle in inglese.

## Comandi

```bash
python3 scripts/esporta.py                    # canonico -> data/catalogo.json (payload)
python3 scripts/build.py                      # payload + template.html -> app/index.html
python3 scripts/verify.py; echo "exit=$?"     # il gate: non-zero al primo problema
python3 -m unittest discover -s tests -t .    # 411 test, ~19s, sola libreria standard
python3 scripts/bump_cache.py --current       # stampa la versione di CACHE (ora 33)
```

Un singolo test: `python3 -m unittest tests.test_build`. Il gate va eseguito **dopo** `esporta.py` e
`build.py`: confronta il payload col canonico *e* l'artefatto col payload. Senza `data/catalogo.json`
`verify.py` non gira: stampa la sequenza dei fetcher ed esce 1.

Solo se servono le fonti grezze (non versionate, richiedono rete) — `verify.py` le nomina in quest'ordine:

```bash
python3 scripts/fetch_nintendo_eu.py && python3 scripts/fetch_nintendo_us.py \
  && python3 scripts/fetch_barcodes.py && python3 scripts/fetch_deku.py \
  && python3 scripts/fetch_vinted.py && python3 scripts/ingest.py
```

Solo se serve aggiornare le uscite regionali da nswitch-db (richiede il DB a monte):

```bash
NSWITCH_DB=~/hermes_workspace/projects/nswitch-db/data/catalogo.db \
  python3 scripts/fetch_nswitch.py    # -> data/fonti/nswitch_uscite.json
python3 scripts/esporta_domini.py     # -> data/canonico/releases.json (dominio versionato)
```

`scripts/ingest.py` è lo script che arricchisce le fonti grezze e scrive `data/catalogo-grezzo.json`
(l'**ingresso** della pipeline); `esporta.py` produce invece `data/catalogo.json`, l'**uscita** che l'app
consuma. I due file sono distinti di proposito: se fossero lo stesso, il primo export renderebbe l'import
non riproducibile. `ingest.py` richiede `data/fonti/*` (gitignorati), `esporta.py` no: su un clone fresco
si parte da `esporta.py`.

Test nel browser (dev-only, `requirements-dev.txt`; in CI Selenium gira con `SE_PREZZI_NO_SANDBOX=1`,
impostato in `.github/workflows/test.yml`):

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m unittest tests.test_selenium -v
```

Senza Selenium/PyYAML i test opzionali **si saltano** e la suite resta verde: non "aggiustarli"
facendoli fallire.

## Fonte di verità e artefatti

- **`data/canonico/` è la fonte di verità** (`giochi.json`, `releases.json`, `riferimenti.json`,
  `prezzi/*.ndjson` + `prezzi_corrente.json`). Le correzioni sono **manuali**: si edita il dominio
  canonico e si apre una pull request (vedi «Modificare il catalogo»).
- **`app/index.html` è un artefatto**: si modifica `app/template.html`, `build.py` ricostruisce.
  È marcato `binary -diff -merge` in `.gitattributes`: **non si fonde a mano**.
- **`data/*.json` e `data/fonti/*` non sono versionati** (si rigenerano); `data/canonico/`,
  `data/modifiche/` e `app/index.html` lo sono.
- Il log prezzi è **append-only**: una sostituzione non cancella l'evento vecchio, lo marca `superato`.
  Il valore corrente è l'ultimo evento per `(uid, tipo, fonte)`.
- `data/modifiche/` è **storia**: `data/canonico/` non legge quella cartella, e il suo contenuto non
  entra nel catalogo.

## Convenzioni

- Commit: `tipo(ambito): frase in minuscolo` — `feat`, `fix`, `refactor`, `chore`, `test`, `ci`, `merge`.
- Soglie del catalogo (tolleranza, soglia in euro, dispersione) vivono in `riferimenti.json`, mai nel codice.
- Le chiavi del payload sono **esplicite** in `scripts/build.py`: una chiave nuova non aggiunta lì
  viene scartata in silenzio. La stessa regola vale per `app/sw.js` → `CACHE`, da incrementare con
  `python3 scripts/bump_cache.py` a ogni modifica di `style.css`, `app.js` o dei dati.
- `tests/comuni.py` fornisce gli helper condivisi (`js()`, `css()`, `tpl()`, `blocco()`,
  `FRASI_VIETATE_NEL_TESTO`): non duplicarli nei file di test.
- Ogni modifica passa da una **pull request**: il diff è il documento, e i numeri che dichiara vanno
  rimisurati sul repo prima di approvarlo.
- `.opencode/` e `.hermes/` sono gitignorati: `git add -A` li prende lo stesso se la regola cambia.
  Sono definizioni di agenti di altri strumenti e file di lavoro dell'agente, non appartengono al repo.
  Prima di pushare, guarda sempre `git show --stat`.

## Il gate: vincoli che rompono la build

- `app/app.js` **non** deve essere caricato come `type="module"` (su `file://` il CORS lo blocca e l'app
  resta muta) e il polyfill barcode deve **precedere** `app.js`.
- Il wasm in `app/vendor/` deve restare **locale** (pin di `locateFile`): si scarica con
  `scripts/vendor.py`, non si edita il bundle a mano.
- `verify.py` esige conteggi **esatti** di costanti in `app/app.js`: `const ANCORE` 1,
  `const TOLLERANZA` 1, `TOLLERANZA` 1, `SOGLIA_EUR` 1, `const GIOCHI` 1. Toccarle senza aggiornare i
  conteggi fa fallire il gate.
- L'app **non emette giudizi**: mostra numeri con fonte e data, o `—`. Un vocabolario vietato è
  sorvegliato nel testo visibile e nel sorgente: niente "conviene", "meglio", "affare", "ottimo",
  "consiglio", "fino a", "n/d". Vedi `FRASI_VIETATE_NEL_TESTO`.
- Il codice base del `cart_id` è `cart_id.rsplit("-", 1)[0]` (`codice_base_cart_id()` in
  `scripts/canonico.py`): il `cart_id` ha **quattro** parti (`LA-H-AEUCA-EUR`). Prendere le prime due da
  `LA-H` fa esplodere il payload.
- **`releases.json` ha UNO scrittore e uno solo**: `scripts/esporta_domini.py`. Non si edita a
  mano: si rigenera dalla fonte. Se lo script manca, la catena di aggiornamento e' interrotta —
  `tests/test_ciclo_aggiornamento.py` lo verifica.

## Modificare il catalogo

1. `git switch -c modifica/<cosa>`: mai lavorare su `main`.
2. Si edita il **dominio**, non il derivato: anagrafica in `giochi.json`, uscite regionali in
   `releases.json`, un prezzo appendendo un evento a `prezzi/prezzi-<anno>.ndjson`, soglie, tassi e
   fonti in `riferimenti.json`. Il log è append-only: una sostituzione marca `superato` l'evento
   vecchio, non lo cancella.
3. Si rigenera nell'ordine: `prezzi_corrente.json` (fold del log), `esporta.py`, `build.py`, e
   `bump_cache.py` se è cambiato `style.css`, `app.js` o un dato.
4. `verify.py` e la suite devono essere verdi **prima** del commit.
5. `git push` e **pull request**. Chi revisiona rimisura i numeri che il diff dichiara
   (`git show --stat`) e controlla che l'artefatto sia stato rigenerato.

## Trappole

- **L'ordine conta**: `esporta.py` → `build.py` → `verify.py` → test.
- **`app/index.html` è tracciato**: dopo ogni modifica ai dati o al template va rigenerato **e
  committato insieme al sorgente**. Pubblicare il codice nuovo coi dati vecchi non fa fallire niente.
- **Il proprietario lavora dal web di GitHub**: un `git push` respinto è normale, **mai `--force`**.
  Rifai il merge e riverifica suite, gate e artefatto prima di ripushare.
- `app/index.html` si apre da `file://` (i dati sono incorporati), ma la **fotocamera** richiede `https://`
  o `localhost`.
- I test che dipendono da file locali non versionati **si saltano** se assenti: non sono rossi da
  aggiustare. `tests/test_ci.py` richiede PyYAML; senza, si salta.

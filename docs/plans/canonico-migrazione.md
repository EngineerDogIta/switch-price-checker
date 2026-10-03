# Piano — migrazione da SQLite a canonico testuale a 3 domini

Riferimento: `docs/ideas/catalogo-json-canonico.md`.
Obiettivo: esportare i dati da `db/catalogo.sqlite` ai domini canonici, **validarli**,
e solo dopo **ripulire** SQLite, gli script e i workflow che lo usano.

Regola d'oro: **nessuna cancellazione prima che il canonico sia validato e il payload
ricostruito sia deep-equal a quello attuale.** Finché la fase 2 non passa, SQLite resta
l'unica fonte e si può tornare indietro senza perdita.

Baseline misurata (2 ott 2026):
`gioco 2919 · osservazione 5633 · osservazione_storico 1 · uscita_regionale 9463 ·
codice_a_barre 1116 · tiratura 323 · titolo_alt 2919 · cambio 2 · cambio_storico 0 ·
costante 7 · fonte 8`; impronta logica `c715f0130b5fe6f0a27a696149fa3c524d780915c2794dab995576ba37f0a6dd`.

---

## Domini canonici (forma concordata)

```
data/canonico/
  giochi.json            # array, 1 riga per gioco, ordine uid — anagrafica stabile
  releases.json          # array, TUTTE le 9463 uscite, 1 riga per (cart_id,regione,chiave_naturale)
  riferimenti.json       # {costante, cambio, fonte} — piccoli, stabili
  prezzi/
    prezzi-YYYY.ndjson   # log append-only, 1 evento per riga, shardato per anno
    prezzi_corrente.json # snapshot derivato = fold(log), cache O(1)
```

### `giochi.json` — un oggetto per gioco
Campi (da `gioco` + `codice_a_barre` + `tiratura` + `titolo_alt`):
`id, titolo, titolo_norm, piattaforma, cartuccia, publisher, data_uscita, boxart,
barcode[], cart_id, codice_gioco, regione_cartuccia, numero_catalogo, edizione,
edizione_limitata, regione_edizione, url_nintendo, stato_identita, identita_chiave,
provenienza, cart_id_grezzo, tirature[], titoli_alt[]`.

**NON in `giochi.json`**: `listini`, `statistiche`, `uscite_regionali` (vanno nei rispettivi
domini) **e i campi derivati `ancora*`/`note`** — si ricalcolano dai prezzi a build-time,
altrimenti diventano stantii quando cambia un prezzo. (Il prototipo li teneva in `giochi`:
qui si corregge.)

### `releases.json` — una riga per uscita
Campi: `cart_id, regione, edizione, numero_lp, stato, supporto, data_uscita, publisher,
chiave_naturale, fonte, data_lettura, uid`. `uid` può essere **null** per le uscite non
agganciate (restano tutte, è copertura da arricchire). Ordine stabile: `(cart_id, regione,
chiave_naturale)`.

### `prezzi/prezzi-YYYY.ndjson` — un evento per riga
`{seq, uid, tipo, valore, valuta, fonte, data_lettura, n, origine, evento, ts}`.
`origine ∈ {fonte, manuale_prezzo}`; `evento ∈ {corrente, superato}`; `ts` = istante di
registrazione (decide lo shard e l'ordinamento del fold). Dedup in scrittura sulla tupla
completa. **Fold**: per `(uid,tipo)` vince `origine=manuale_prezzo` su `fonte`, poi `ts`
maggiore; `valore=None` non batte un valore non-None.
Shard per anno di `ts`; nell'export iniziale `ts = COALESCE(data_lettura, archiviato_il, oggi)`.

### `prezzi/prezzi_corrente.json`
Cache deterministica di `fold(log)`. Rigenerata a ogni build e **verificata uguale** al
fold prima della pubblicazione; se disallineata il gate fallisce. Mai fonte di verità.

### `riferimenti.json`
`{"costante": {...}, "cambio": {...}, "fonte": {...}}` — le tabelle piccole del DB.

---

## Fase 0 — Congelamento e base di confronto ✅ (completata)

- [x] `python3 scripts/db.py health` → exit=0, user_version 6, tutti verdi.
- [x] `python3 scripts/esporta.py && python3 scripts/build.py` → baseline salvata in
      `/var/folders/.../opencode/baseline/`: `baseline-catalogo.json` (5.160.271 B),
      `baseline-index.html` (4.010.686 B).
- [x] Hash normalizzati (escluso `generato`): payload `b463ce43…`, HTML `ef870e62…`.
      Build **deterministico** verificato.
- [x] Impronta logica `c715f0130b5fe…` + conteggi per tabella registrati
      (`baseline-impronta.json`, `baseline-conteggi.txt`, `baseline-schema.sha`).
- [x] `git tag canonico-baseline` → commit `4af24f0`.
- [x] SQLite **non alterato**: impronta logica invariata, `git status db/` pulito.

**Criterio di fine fase:** raggiunto.

---

## Fase 1 — Esportazione SQLite → domini canonici ✅ (completata)

Script **sola lettura** sul DB: `scripts/esporta_domini.py` (connessione URI `mode=ro`,
nessun `journal_mode`, scrive solo in `data/canonico/`).

- [x] `giochi.json` (ordine `uid`), con barcode/tirature/titoli_alt annidati,
      `extra_json` → oggetto `extra`, senza campi derivati. **2919 righe**.
- [x] `releases.json` (tutte le **9463**), `uid` per codice base del `cart_id`, `null`
      se non agganciata (5600 agganciate).
- [x] `riferimenti.json` (`costante`, `cambio`, `fonte`).
- [x] Log `prezzi/prezzi-YYYY.ndjson`: evento `corrente` per `osservazione`, `superato`
      per `osservazione_storico`, `origine` = `manuale_prezzo` se fonte manuale.
      **5634 eventi** in 1 shard (2026).
- [x] `prezzi_corrente.json` = `fold_prezzi()` (unica implementazione, usarà la build).
      Fold per `(uid,tipo,fonte)` — 1157 coppie `(uid,tipo)` hanno più fonti: non
      collassare. **5633 osservazioni, fold == osservazione: True**.
- [x] Scrittura **atomica** (`tempfile` + `os.replace`).

**Esito verificato:** conteggi == baseline (2919 / 9463 / 5633+1); **fold == tavola
`osservazione` (True)**; esportazione **deterministica** (2 run → sha identici);
SQLite **intatto** (impronta `c715f013…` invariata).

Sha dei domini: `giochi.json 387b7ea1…`, `releases.json 464f78bb…`,
`riferimenti.json 4863a9c6…`, `prezzi-2026.ndjson e3cf240e…`,
`prezzi_corrente.json b18f2a44…`.

---

## Fase 2 — Validazione del canonico (gate) ✅ (completata)

Nuovi artefatti: `scripts/ricostruisci_da_domini.py` (ricostruttore + gate di parità),
`verifica_domini()` in `scripts/verify.py`, `tests/test_canonico.py` (8 test).

- [x] **Parità payload**: `ricostruisci_da_domini.py --baseline …` → **PARITA': OK**,
      2919/2919 righe identiche campo per campo (esclusi `generato`/`data_lettura`).
- [x] **Parità HTML**: `build.py` dal payload ricostruito → blocco `<script id="dati">`
      **0 righe diverse**, ancore/cambi uguali; `verify.py` **GATE OK**.
- [x] **Determinismo**: 2 run dei domini → sha identici; 2 run della ricostruzione →
      payload identico (senza metadati).
- [x] **`verify.py` esteso** (`verifica_domini`): enum, `cart_id` GLOB, `data_uscita` ISO,
      checksum EAN, FK osservazione→gioco e fonte, PK releases, `seq` del log.
      **GATE OK** sul canonico e **6/6 iniezioni catturate**.
- [x] **Gap strutturali** in `tests/test_canonico.py`: append-only (`seq` unico/monotono,
      `superato` ≠ `corrente`) e cascata (nessun orfano). 8 test, tutti verdi.
- [x] **Validazione sulla fonte**: `nswitch_uscite.json` per la PK delle uscite
      (la `chiave_naturale` non è nel payload).
- [x] Suite completa: **467 test OK** (459 + 8 nuovi), 1 skip noto.
- [x] SQLite **intatto**: impronta `c715f013…` invariata.

### Scoperte che cambiano la Fase 3

1. **Riordino delle righe (canonico `uid` vs payload `rowid`).** Il payload storico era
   ordinato per `rowid` (artefatto d'import, non un fatto); il canonico è `uid`-sorted. La
   parità di **contenuto** è piena, ma l'ordine dell'array cambia: su query con **>60
   risultati** (il tetto di `cercaTitolo`) cambiano *quali* 60 si vedono. Impatto basso ma
   reale: `"the"` 607 risultati → 4/60 diversi, `"super"` 62 → 2/60; sotto i 60 identico.
   Nessun ordinamento stabile riproduce `rowid`; `(piattaforma, titolo_norm)` è il più
   vicino (è l'ordine originale di `join.py`). **Decisione richiesta in Fase 3**: adottare
   esplicitamente `(piattaforma, titolo_norm)` come ordine canonico (e aggiornare
   `test_esporta.py:168`, che oggi asserisce `rowid`).
2. **Correzione di un mio errore di lettura.** In esplorazione avevo riportato "1157
   coppie `(uid,tipo)` con più fonti": era un **falso** — la query `HAVING n>1` risolveva
   `n` alla colonna `osservazione.n` (numero di offerte), non all'alias. In realtà ogni
   `(uid,tipo)` ha **una sola fonte** (l'overlay le collassa). Il fold per `(uid,tipo,fonte)`
   resta corretto per costruzione, ma il test multi-fonte è ora **sintetico**.

**Criterio di fine fase:** raggiunto. La pulizia (Fase 3) può procedere.

---

## Fase 3 — Pulizia ✅ (completata)

- [x] **GitHub Actions**: rimossi `rigenera-db.yml`, `valida-modifiche.yml`,
      `genera-modifica.yml`; rimossa l'Issue Form `correzione-gioco.yml` (la consumava
      il generatore). Restano `pages.yml` (pubblica solo `app/`) e `test.yml` (suite).
      `CODEOWNERS` e `pull_request_template.md` aggiornati al canonico.
- [x] **`esporta.py` riscritto**: legge `data/canonico/` via il nuovo `scripts/canonico.py`
      (fold, ricostruzione, parità). Nuova modalità `--baseline`.
- [x] **SQLite rimosso**: `db/` (catalogo, schema, migrazioni) eliminata; script DB-only
      rimossi (`db.py`, `stato_db.py`, `importa.py`, `applica_modifiche.py`, `conflitti.py`,
      `genera_modifica.py`, `da_issue.py`, `verifica_modifica.py`). `ingest.py`/`fetch_cambi.py`
      aggiornati nei commenti.
- [x] **Lo scrittore di `releases.json` e' stato RICREATO** (`scripts/esporta_domini.py`): la
      Fase 1 esportava dallo SQLite con uno script mai committato, quindi dal 2026-10-02
      `releases.json` era una copia senza generatore. Lo script legge
      `data/fonti/nswitch_uscite.json` (prodotto da `fetch_nswitch.py`) e aggancia l'`uid`
      per codice base del `cart_id`.
- [x] **`data/modifiche/` ritirata** (nessun lettore; la correzione BQRWA e' gia' nel log).
- [x] **Test**: rimossi i DB-only (`test_db`, `test_migrazioni`, `test_db_tracciato`,
      `test_importa`, `test_modifiche`, `test_aggiornamento`, `test_nonperdita`); portati
      `test_valute`, `test_ci`, `test_ciclo_aggiornamento`, `test_esporta` sui domini.
- [x] **`.gitignore`/`.gitattributes`**: `data/canonico/**` versionato; tolto il `db/`.
- [x] **README** aggiornato (Stack, Sviluppo, correzione, Struttura).
- [x] **Gate finale**: `verify.py` GATE OK; suite **347 test OK** (1 skip Selenium/PyYAML);
      build **idempotente**; parità payload e HTML col baseline (0 righe diverse);
      nessun import reale del modulo `db`; nessun riferimento a `sqlite` nel codice.

**Criterio di fine fase:** raggiunto. Il canonico testuale e' ora l'unica fonte di verità.

---

## Rischi e mitigazioni

| Rischio | Mitigazione |
|---|---|
| Perdita di dati nell'export | Fase 0 con baseline + impronta logica; Fase 1 sola lettura; parità in Fase 2 |
| `uid` delle releases non ricostruibile | join per codice base; `uid=null` ammesso (copertura, non errore) |
| Campi derivati stantii (`ancora*`) | esclusi da `giochi.json`; ricalcolati a build |
| Snapshot disallineato dal log | snapshot = cache verificata uguale al fold, gate che fallisce |
| Catalogo stantio (rimosse le Action) | documentato come tensione; esecuzione manuale controllata |
| Perdita dei vincoli del DB | `verify.py` + test per append-only e cascata (Fase 2) |

## Rollback
Fase 1 e 2 sono state **non distruttive**: finche' non e' partita la Fase 3, SQLite era
intatto. La Fase 3 e' irreversibile, ma e' partita solo a gate verde e SQLite e' ancora
recuperabile dal tag `canonico-baseline` (`git show canonico-baseline:db/catalogo.sqlite`).
In caso di problemi: `git revert` del commit di pulizia, oppure ripristinare `db/` dal tag.

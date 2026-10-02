# Catalogo Switch: canonico testuale a 3 domini (giochi / releases / prezzi)

Stato: idea validata — pronta per un piano di implementazione.
Data: 2026-10-02
Ambito: persistenza e pipeline dati (il runtime del sito NON cambia).

---

## Problem Statement

Come potremmo rendere la fonte di verità del catalogo un artefatto **testuale,
diffabile e deterministico**, separando i fatti per frequenza di scrittura, così che
git mostri solo ciò che cambia — senza reintrodurre un binario/DB e senza toccare
l'offline-first del sito?

Il problema di partenza, misurato: `db/catalogo.sqlite` è un binario **non diffabile**
né byte-riproducibile, il WAL è gitignorato (scritture "perdute" in silenzio), lo
storico prezzi cresce senza tetto, e ogni rigenerazione riscrive un blob da ~6 MB.

---

## Recommended Direction

Il catalogo canonico diventa **tre file testuali, divisi per dominio di churn** (non
per ontologia):

| File | Contenuto | Volatilità | Formato |
|---|---|---|---|
| `data/giochi.json` | anagrafica: id, titolo, piattaforma, publisher, boxart, barcode, cart_id, codice, edizione, tirature… | stabile | `indent=1`, ordinato per `uid` |
| `data/releases.json` | **tutte** le uscite regionali (9463), anche le non agganciate | volatile (re-sync `nswitch-db`) | `indent=1`, ordinato |
| `data/prezzi/prezzi-YYYY.ndjson` | prezzi append-only, una riga per cambiamento, **shardati per anno** | volatile (ogni fetch) | NDJSON |
| `data/prezzi/prezzi_corrente.json` | snapshot materializzato di `fold(log)`, cache O(1) | derivato | `indent=1` |

Il **payload inline** (`app/index.html`) resta **identico a oggi**: un `esporta.py`
ricostruisce le righe annidate (`listini`/`statistiche`/`uscite_regionali`) dai file
canonici in **~31 righe di Python stdlib**, con uguaglianza profonda verificata (~0,03–0,05 s).
Quindi **`app.js`, `sw.js` e i 427 test non cambiano**.

Il canonico è **fonte autorevole curata dall'autore**: le modifiche sono **tutte manuali**,
il generatore e le Action che usavano SQLite vengono rimossi. SQLite **è eliminato del
tutto**: nessun DB versionato né usato come validatore. La validazione di forma vive in
`verify.py`, i due gap strutturali (append-only, cascata) in test + gate della PR.

### Perché non le alternative

- **I 11 database di awesome-json** (Mongo, Rethink, CouchDB, Kinto, EJDB, JSONlite,
  lowdb, Lawnchair, JSON ODM, JSON Server, RxDB): tutti esclusi. Sono server, runtime
  JS, o file binari — nessuno è sola-stdlib e git-diffabile. JSON è un **formato**,
  non un framework. Due idee riusabili senza dipendenze: scrittura atomica stile lowdb
  (`tempfile` + `os.replace`) e schema-come-gate stile RxDB (validare prima di scrivere).
- **Un file per tipo schema.org** (VideoGame/GameRelease/Organization/Person/Offer):
  respinto. Le entità condivise hanno cardinalità minuscola (Organization 590,
  Country 8, `fonte` 4, regione 5; **Person/Genre/Rating/GameGroup = 0**) e valgono
  ≤2% dei byte. Il peso è nel nesting (fatti 67%). Lo split schema.org risparmia
  **−2% di byte** ma aggiunge 4 file e 2 join, e i riferimenti `@id` costano **+21%**.
  Regola: **separa per frequenza di scrittura, non per ontologia.**
- **Dolt / DuckDB / TerminusDB / libSQL / PGlite / Parquet / MessagePack / YAML /
  Frictionless / DVC**: violano la sola-stdlib o peggiorano il git. Nessuna batte
  "file testuali + git" sotto i vincoli del progetto.

### Evidenze (misurate in scratch, repo intatto)

| Misura | Risultato |
|---|---|
| Churn release, 10 aggiunte di uscita | 3 file **1.468 KB** vs 2 file 4.368 KB vs 1 file ~5.3 MB |
| Churn prezzi, 10 cambi | 3 file ~1.2 MB vs 1 file ~5.3 MB (≈4,7×) |
| Diff, 1 prezzo + 1 release | pretty +10 righe; NDJSON +2−2; **compatto = +1−1 (tutto il file)** |
| Riordino input | pretty +392.788 righe; NDJSON ordinato **0** |
| Ricostruzione payload | deep-equal **uguale**, 31 LOC, 0,03–0,05 s |
| Determinismo canonico `uid`-sorted senza `generato` | sha256 **identico** su due run |
| Dimensione: `giochi` vs payload unico | 0,468× (1768 → 827 B/gioco) |
| Payload inline | ~4,0 MB raw, ~310 KB gzip; **resta invariato** |

Incidentalmente: il binario **non** cresce linearmente in git (49,8 MB DB + 72,8 MB
HTML storici stanno in 7,61 MiB di pack), e SQLite è già deterministico se si neutralizza
`datetime('now')` in `import_run`/`archiviato_il`. Il collo di bottiglia non è lo spazio:
è la **revisione umana** e il rischio WAL, che il canonico testuale elimina.

---

## Key Assumptions to Validate

- [x] **Separare i 3 domini riduce il churn.** 3 file battono 2 file di ~3× sul churn
  reale delle release (1.468 vs 4.368 KB), perché il file "stabile" a 2 contiene le
  release annidate e riscrive un blob intero.
- [x] **Il payload si ricostruisce deep-equal dai 3 file.** Verificato: uguale in
  entrambi gli stili (pretty/NDJSON), ~31 righe stdlib, 0,03–0,05 s.
- [x] **Il canonico `uid`-sorted senza datetime è deterministico.** sha256 identico su
  due run (`generato` fuori dal canonico, `rowid` mai usato come ordine).
- [x] **I CHECK del DB si spostano in `verify.py` senza perdere copertura di forma.**
  Prototipo stdlib (0,12 s) sul catalogo reale: **zero falsi positivi**, 7/7 iniezioni
  + 3 sulle uscite catturate. Copertura **piena** sui vincoli di forma, in alcuni punti
  *superiore* al DDL (il checksum EAN è più forte del `length=13`).
  **Due gap strutturalmente altrove**, da coprire con test + gate della PR, non con
  `verify.py`: (1) append-only dello storico (`tr_osservazione_archivia`/`tr_cambio_aggiorna`
  non sono validabili su uno snapshot: servono i file di storico + gate sul diff git);
  (2) cascata di cancellazione (`ON DELETE CASCADE`).
- [x] **Il log prezzi può essere la FONTE, non ricostruito dal DB.** Fold `last-wins`
  con precedenza `origine=manuale` su `fonte`: **0 differenze su 5633 chiavi**, overlay
  reale rappresentato (es. `nsw1:BQRWA` 59,99 → 32,95), ordine import/overlay
  irrilevante. Deterministico (500 shuffle identici). **Risolve il bug data/valore** con
  dedup sulla tupla completa; il DB attuale invece va in `IntegrityError`.

---

## MVP Scope

- [ ] Esportare il canonico dai dati esistenti (una tantum, verificabile): `giochi.json`,
      `releases.json` (tutte le 9463), prezzi shardati per anno.
- [ ] `esporta.py` legge i file canonici e produce il payload invariato (deep-equal).
- [ ] `verify.py` coi vincoli ex-DB di forma + validazione pre-scrittura (stdlib).
- [ ] Log prezzi append-only shardato per anno con fold `last-wins`
      e `origine` (`fonte` / `manuale_prezzo`); `ts` per l'ordinamento.
- [ ] Snapshot `prezzi_corrente.json` rigenerato dal fold e **verificato uguale** prima
      della pubblicazione.
- [ ] Scrittura atomica (`tempfile` + `os.replace`) su canonico e payload.
- [ ] **Eliminare SQLite**: rimuovere `db/`, riscrivere `db.py`/`stato_db.py`/`importa.py`/
      `applica_modifiche.py` sui file canonici; pulire `.gitignore`/`.gitattributes`.
- [ ] **Rimuovere il generatore e le Action con SQLite**: eliminare/riscrivere
      `rigenera-db.yml`, `valida-modifiche.yml`, `genera-modifica.yml`; rivedere
      `test.yml` e `pages.yml`.
- [ ] Modifiche gestionale **manualmente** sul canonico (nessun overlay automatico).
- [ ] Gate della PR + test per i due gap non coperti da `verify.py` (append-only, cascata).

FUORI: schema.org/JSON-LD, motore documentale, split per tipo, modifica di
`app.js`/payload, ID esterni (MobyGames/Wikidata/nsuid).

---

## Not Doing (and Why)

- **Qualsiasi DB JSON di awesome-json** — server/JS/binario, nuova manutenzione, non
  risolve il blob.
- **Un file per tipo schema.org** — 0 entità condivise rilevanti, più join, +21% di byte
  per i riferimenti.
- **JSON compatto come canonico** — il diff diventa 1 riga = tutto il file.
- **Payload multi-file / lazy-load** — `fetch()` da `file://` è bloccato dal CORS;
  romperebbe offline-first, `sw.js` e i browser test.
- **Dolt/DuckDB/TerminusDB/PGlite/Parquet/MessagePack/YAML/Frictionless/DVC** — violano
  la sola-stdlib o peggiorano il git.
- **JSON Schema / JSON Patch / jq / dasel / gron** — dipendenze non-stdlib; git è già
  il differencer e `verify.py` il validatore.
- **`uscite_regionali` alleggerite dal payload** — è il 27,5% del payload, ma toglierle
  richiede lazy-load, che rompe `file://`.
- **Generatore e Action con SQLite** — rimossi: le modifiche sono tutte manuali. Meno
  parti fragili, ma il carico di aggiornamento passa all'autore (rischio catalogo stantio).

---

## Open Questions

- [RISOLTO] `releases.json` contiene **tutte le 9463 uscite**, non solo le 5633 raggiungibili.
  Le uscite non agganciate restano nel canonico e verranno arricchite da modifiche
  successive con più informazioni (oltre alle 5633): la copertura è un obiettivo, non un
  filtro all'ingestione.
- [RISOLTO] Il canonico è **fonte autorevole curata dall'autore**, non un derivato
  monouso. I file canonici sono versionati e leggibili; l'autore li edita. Le fonti grezze
  (`data/fonti/*`) restano un ingresso di arricchimento, non la verità.
  **Il generatore è rimosso e TUTTE le modifiche sono gestite manualmente.**
  Conseguenza: niente più automazione che propone overlay o rigenera il catalogo.
  Workflow GitHub coinvolti (tutti da eliminare o riscrivere senza SQLite):
  `rigenera-db.yml` (bot che rigenerava e committava il DB),
  `valida-modifiche.yml` (validava via DB),
  `genera-modifica.yml` (Issue → overlay + PR),
  `test.yml` (test che costruivano un DB da `schema.sql`),
  `pages.yml` (da rivedere).
  *Tensione dichiarata*: l'obiettivo era "meno manutenzione" e l'automazione riduceva il
  lavoro umano. Rendere tutto manuale riduce le parti fragili ma sposta il carico
  sull'autore e riapre il rischio di **catalogo stantio** (la classe di bug già vista
  con `data/catalogo.json` disallineato). Da rivalutare se, in futuro, serve almeno una
  Action che costruisca e pubblichi *dai* file canonici (senza toccare i dati).
- [RISOLTO] I prezzi sono **shardati per anno da subito**: `data/prezzi/prezzi-YYYY.ndjson`.
  I file degli anni passati non cambiano più, quindi il diff resta piccolo e i vecchi
  shard si possono archiviare. Lo snapshot corrente si folda su tutti gli shard.
- [RISOLTO] Oltre al log shardato si materializza uno **snapshot
  `prezzi_corrente.json`** dal fold, per l'accesso O(1). Regola di sicurezza: lo snapshot
  è una **cache deterministica** di `fold(log)`, rigenerato a ogni build e **verificato
  uguale** al fold prima della pubblicazione; se disallineato il gate fallisce. Mai una
  seconda fonte di verità (evita la classe di bug "derivato stantio").
- [RISOLTO] **SQLite si elimina del tutto.** Nessun validatore in CI basato sul DB: la
  validazione di forma vive in `verify.py` (copertura piena, zero falsi positivi misurati);
  i due gap strutturali (append-only dello storico, cascata) sono coperti da **test** e dal
  **gate della PR**. Codice/script che oggi dipendono dal DB (`db.py`, `stato_db.py`,
  `importa.py`, `applica_modifiche.py`) vanno riscritti sui file canonici.

---

## Riferimenti

- Analisi schema.org: `/Users/yari/hermes_workspace/research/schemaorg-videogame`
- Analisi MobyGames: `/Users/yari/hermes_workspace/research/mobygames-relational-schema`
- Esperimenti e report (scratch, fuori dal repo):
  `.../T/opencode/idea-experiment/` — `REPORT-decomposizione-entita.md`,
  `proto3/REPORT.md`, `strategie-persistenza.md`, `checkmap/REPORT.md`, `logfonte/REPORT.md`
- Codice rilevante: `scripts/esporta.py`, `scripts/build.py`, `scripts/verify.py`,
  `scripts/importa.py`, `scripts/applica_modifiche.py`, `db/schema.sql`

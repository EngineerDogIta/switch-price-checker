# Migrazione a SQLite canonico + generazione del JSON per la web app

> **For Hermes:** il piano è **sequenziale**: le fasi condividono file (`scripts/db.py` cresce in Fase 3,
> `.gitignore` in Fase 0 e 5). Non parallelizzare agenti sugli stessi file. Un lotto per fase, verifica
> dopo ogni lotto. La skill `subagent-driven-development` **non è installata** in questo profilo.
>
> **Contratto di verifica a ogni lotto:** `python3 -m unittest discover -s tests -t .` verde (200 alla
> baseline) **e** `python3 scripts/verify.py` → `GATE OK` exit 0. Un rosso dopo il lotto è attribuibile al
> lotto.

**Goal:** sostituire i JSON sparsi con un **unico database SQLite versionato** che è la fonte di verità di
tutto ciò che abbiamo raccolto su un gioco Switch/Switch 2, verificare che l'import non perda nulla,
generare da lì il singolo `data/catalogo.json` che la web app consuma, e solo dopo eliminare i JSON
diventati ridondanti.

**Architecture:** tre script (`db.py` init/migra/health, `importa.py` JSON→DB, `esporta.py` DB→JSON) attorno
a un DB in `db/catalogo.sqlite`, versionato con `PRAGMA user_version` + migrazioni numerate. La web app non
cambia: l'export riproduce **esattamente il contratto attuale**. Il gate `scripts/verify.py` viene esteso per
verificare anche i valori dentro l'artefatto, non solo il numero di righe.

**Tech Stack:** Python 3.14 stdlib (`sqlite3`, `json`, `unittest`), SQLite 3.54, HTML/JS vanilla esistente.
Nessuna dipendenza nuova. Nessun servizio esterno.

---

## 1. Contesto attuale (misurato)

| | valore | fonte della misura |
|---|---|---|
| righe catalogo | 2911 | `data/catalogo.json` |
| campi per riga | 25 | idem |
| payload incorporato | `app/index.html` 2.494.365 B (3,11 MB il JSON sorgente) | `os.path.getsize` |
| `id` | `f"{piattaforma}:{titolo_norm}"` → **derivato dal titolo** | `scripts/ingest.py` |
| gruppi titolo duplicato | 52, **tutti nsw1↔nsw2**, fatti identici 52/52 | misura |
| coppie corto/lungo stessa piattaforma | **17** (edizioni e seguiti mescolati) | misura |
| `cart_id` | 2403 pieni, di cui **45 con un nome di editore** → 26 pseudo-codici, 12 gruppi/31 titoli | misura |
| collisione sul codice | **1**: `LA-H-A3NXA-EUR` → 2 titoli *Koh-Lanta* | misura |
| date `data_uscita` | `gg/mm/aaaa` 2271 · ISO 625 · anno nudo 3 · `TBD` 1 · vuote 11 | misura |
| campi morti | `note`, `ancora_tipo`, `ancora_incerta`, `ancora_dispersione` — un valore su 2911 righe | misura |
| `etichetta` dentro i dati | 5360 occorrenze, 129.064 B (4,1%) | misura |

**Perché SQLite e non un JSON più ricco:** le tre classi di difetto che gli esperti hanno confermato —
identità derivata dal testo, derivati salvati che restano stantii, provenienza annidata che obbliga a
riscrivere 1140 documenti per aggiungere una fonte — si risolvono **strutturalmente** con vincoli
(`UNIQUE`, `CHECK`, `REFERENCES`) e viste. In un file statico si possono solo *sperare*, perché il gate gira
solo quando lo esegui. Inoltre **SQLite elimina il registro `identita.json`** che l'esperto documentale
aveva dovuto proporre: il DB *è* il registro.

**Nota che rimuove un'obiezione:** `.gitignore` tiene fuori `data/*.json` perché «contengono listini e prezzi
raccolti localmente: non vanno pubblicati». Ma `app/index.html` **è tracciato** e contiene già tutti quei
listini e statistiche dentro `<script id="dati">` (lo prova `verifica_html()` in `scripts/verify.py`, che li
rilegge da lì). Quindi tracciare il DB non pubblica nulla di nuovo.

---

## 2. Decisioni di fondo (non negoziabili nel corso dell'implementazione)

| # | Decisione | Perché |
|---|---|---|
| D1 | **`uid` stabile, mai derivato dal titolo *come identità*.** Catena: `codice_gioco` → **codice ricavato dal `cart_id`** → `ean:<ean13>` → `tmp:<titolo_norm>`. **L'ultimo caso usa il titolo come ultima spiaggia, non collassa** (senza di che 398 righe diventano un gioco solo) | è la causa radice delle fusioni da pseudo-codice. Il `cart_id` contiene `LA-H-<CODICE>-<REGIONE>` e **recupera codice dove `codice_gioco` è vuoto** |
| D2 | **La provenienza è una dimensione**: tabella `osservazione` + tabella `fonte`. Il valore non contiene né fonte né etichetta | aggiungere una fonte = N righe, zero modifiche alle esistenti |
| D3 | **Nessun derivato importato.** `ancora*` si ricalcola nell'export riusando `scripts/prezzo.py::media_listini_fisici` | un derivato salvato è la classe di guasto già pagata; ricalcolarlo in un punto solo lo rende impossibile |
| D4 | **Le etichette non sono dati**: si calcolano nell'export da `tipo` + `n` | 129 KB in meno e il refuso «1 offerte» sparisce da solo |
| D5 | **Un dominio per campo**: date ISO nel DB, `cart_id` solo `LA-H-…`, editore in `editore` | tre violazioni misurate, tre rimedi meccanici |
| D6 | **La web app non cambia in questa fase.** L'export riproduce il contratto attuale (§5) | tenere separati «cambiare modello» e «cambiare interfaccia» |
| D7 | **Nessun JSON sorgente viene cancellato prima che l'export sia provato** e che la app funzioni col JSON rigenerato | cancellare le fonti prima di provare l'esportatore è un rischio a senso unico |
| D8 | **Il `codice_nintendo` identifica il GIOCO, non l'USCITA (la scatola).** L'`uid` identifica l'**uscita** e si disambigua con la data quando il codice è condiviso. **Nessun `UNIQUE` sul codice** | misurato: 6 codici condivisi da 11 righe con **date diverse** — `AFJWA` → *Human: Fall Flat* (2017-12-07), *Anniversary Edition* (2020-10-02), *Dream Collection* (2023-08-18). Sono tre prodotti distinti: un `UNIQUE` rifiuterebbe dati veri e la fusione mostrerebbe un prezzo solo per tre scatole diverse |

**Perché l'ordine di D7 differisce dalla richiesta originale.** La richiesta metteva la pulizia *prima* di
«generato il json». Ma se l'esportatore è rotto e i sorgenti sono già cancellati, la fonte è perduta e
l'unica copia è il JSON dell'app, incompleto (niente `titolo_norm` alternativi, niente `extra_json`, niente
`nintendo_eu`). La sequenza sicura è: import provato non perdente → conflitti risolti → **export provato** →
app testata → *poi* pulizia. Il risultato finale è identico (i JSON spariscono, il DB resta la fonte), ma
l'ultimo passo è reversibile.

---

## 3. Schema — DDL completo

**File:** `db/schema.sql` (identico a `db/migrazioni/0001_baseline.sql`).

```sql
-- db/migrazioni/0001_baseline.sql
-- Schema canonico del catalogo Switch. Ogni migrazione successiva e' 0002_*.sql ecc.
PRAGMA foreign_keys = ON;

CREATE TABLE fonte (
  fonte_id TEXT PRIMARY KEY,
  nome     TEXT NOT NULL,
  tipo     TEXT NOT NULL CHECK (tipo IN ('listino','statistica','censimento','catalogo')),
  url      TEXT,
  licenza  TEXT
);

CREATE TABLE costante (
  chiave TEXT PRIMARY KEY,
  valore TEXT NOT NULL,
  nota   TEXT
);

CREATE TABLE gioco (
  uid               TEXT PRIMARY KEY,
  piattaforma       TEXT NOT NULL CHECK (piattaforma IN ('nsw1','nsw2')),
  titolo            TEXT NOT NULL,
  titolo_norm       TEXT NOT NULL,
  editore           TEXT,
  data_uscita       TEXT,
  supporto          TEXT NOT NULL DEFAULT 'cartuccia'
                    CHECK (supporto IN ('cartuccia','digitale')),
  codice_nintendo   TEXT,
  cart_id           TEXT,
  regione_cartuccia TEXT,
  numero_catalogo   TEXT,
  edizione          TEXT,
  edizione_limitata INTEGER NOT NULL DEFAULT 0 CHECK (edizione_limitata IN (0,1)),
  regione_edizione  TEXT,
  boxart            TEXT,
  url_nintendo      TEXT,
  stato_identita    TEXT NOT NULL CHECK (stato_identita IN ('confermata','provvisoria')),
  identita_chiave   TEXT NOT NULL CHECK (identita_chiave IN ('codice','codice+data','ean','provvisoria')),
  extra_json        TEXT,
  CHECK (cart_id IS NULL OR cart_id GLOB 'LA-H-*-*'),
  CHECK (data_uscita IS NULL
         OR data_uscita GLOB '[0-9][0-9][0-9][0-9]'
         OR data_uscita GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'
         OR data_uscita GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]')
);
-- Il codice Nintendo identifica il GIOCO (software), NON l'uscita (scatola): 6 codici sono
-- condivisi da 11 righe con date di uscita diverse (AFJWA -> Human: Fall Flat, Anniversary
-- Edition, Dream Collection). Un UNIQUE qui rifiuterebbe dati veri. L'uid distingue l'uscita
-- (vedi uid_da in scripts/importa.py); il codice RAGGRUPPA le uscite dello stesso gioco.
CREATE INDEX ix_gioco_codice ON gioco(piattaforma, codice_nintendo);

CREATE TABLE codice_a_barre (
  ean13        TEXT NOT NULL CHECK (length(ean13) = 13),
  gioco_uid    TEXT NOT NULL REFERENCES gioco(uid) ON DELETE CASCADE,
  fonte        TEXT REFERENCES fonte(fonte_id),
  data_lettura TEXT,
  PRIMARY KEY (ean13, gioco_uid)
);

CREATE TABLE osservazione (
  id           INTEGER PRIMARY KEY,
  gioco_uid    TEXT NOT NULL REFERENCES gioco(uid) ON DELETE CASCADE,
  tipo         TEXT NOT NULL CHECK (tipo IN (
                 'listino_fisico','listino_digitale','minimo_negozio_oggi',
                 'usato_negozio','acquisto_contanti','permuta','usato_mediano')),
  valore       REAL,
  valuta       TEXT NOT NULL DEFAULT 'EUR',
  fonte        TEXT NOT NULL REFERENCES fonte(fonte_id),
  data_lettura TEXT,
  n            INTEGER,
  UNIQUE (gioco_uid, tipo, fonte, data_lettura, valore)
);

CREATE TABLE tiratura (
  gioco_uid TEXT NOT NULL REFERENCES gioco(uid) ON DELETE CASCADE,
  tipo      TEXT NOT NULL,
  quantita  INTEGER,
  PRIMARY KEY (gioco_uid, tipo)
);

CREATE TABLE titolo_alt (
  gioco_uid TEXT NOT NULL REFERENCES gioco(uid) ON DELETE CASCADE,
  titolo    TEXT NOT NULL,
  PRIMARY KEY (gioco_uid, titolo)
);

CREATE TABLE import_run (
  run_id     INTEGER PRIMARY KEY,
  iniziato_il TEXT NOT NULL,
  finito_il  TEXT,
  stato      TEXT NOT NULL CHECK (stato IN ('aperto','ok','interrotto')),
  fonte      TEXT
);

CREATE TABLE import_fase (
  run_id   INTEGER NOT NULL REFERENCES import_run(run_id),
  fase     TEXT NOT NULL,
  letti    INTEGER NOT NULL DEFAULT 0,
  scritti  INTEGER NOT NULL DEFAULT 0,
  scartati INTEGER NOT NULL DEFAULT 0,
  errore   TEXT,
  PRIMARY KEY (run_id, fase)
);

PRAGMA user_version = 1;
```

**Perché non c'è una tabella `listino` separata da `statistica`:** hanno la stessa forma
(`tipo, valore, fonte, data_lettura, n`) e differiscono solo per l'enum `tipo`. Una tabella sola con
`CHECK` sull'enum è DRY; due tabelle con le stesse colonne no.

**Perché `valore` è nullable:** esistono osservazioni reali senza valore (`listino_digitale` dei Prinny ha
`valore: None`). Un `NOT NULL` qui sarebbe falso.

**Perché `extra_json`:** i dettagli di `nintendo_eu.json` non ancora mappati (es. `fs_id`,
`physical_version_b`, `playable_on_txt`) entrano lì invece di forzare una colonna per ogni campo che
potrebbe non servire (YAGNI). Quando un campo si rivela utile, una migrazione lo promuove a colonna.

---

## 4. Mappa JSON → DB (campo per campo)

Sorgente immediato: `data/catalogo.json` (l'unico file che contiene tutto ciò che la app usa).
Sorgenti supplementari per i dettagli: `data/nintendo_eu.json`, `data/nscollectors.json`.

| campo JSON | destinazione | regola |
|---|---|---|
| `id` | `gioco.uid` | **ricalcolato** da D1, non copiato (l'id vecchio è titolo-derivato) |
| `titolo` | `gioco.titolo` | così com'è |
| `titolo_norm` | `gioco.titolo_norm` | così com'è (serve all'export) |
| `piattaforma` | `gioco.piattaforma` | `nsw1`/`nsw2` |
| `cartuccia` (bool) | `gioco.supporto` | `true`→`cartuccia`, `false`→`digitale` |
| `publisher` | `gioco.editore` | così com'è |
| `data_uscita` | `gioco.data_uscita` | **ISO-izzata**: `gg/mm/aaaa`→`aaaa-mm-gg`; anno nudo resta `aaaa`; `TBD`/vuoto→`NULL` |
| `boxart` | `gioco.boxart` | così com'è |
| `barcode[]` | `codice_a_barre` | una riga per EAN, `fonte='cataloghi'` |
| `listini[]` | `osservazione` | `tipo,valore,fonte,data_lettura`; **`etichetta` scartata** |
| `statistiche[]` | `osservazione` | `tipo,valore,fonte,data_lettura,n`; **`etichetta` scartata** |
| `cart_id` | `gioco.cart_id` + `regione_cartuccia` | se matcha `^LA-H-([A-Z0-9]+)-(.+)$` → `codice`+`regione`; altrimenti `cart_id = NULL` e il **valore originale va in `extra_json.cart_id_grezzo`** (nessun dato perso) |
| `codice_gioco` | `gioco.codice_nintendo` | solo se `^[A-Z0-9]{4,6}$`, altrimenti `NULL`. **Non è unico**: raggruppa le uscite dello stesso gioco (D8) |
| `numero_catalogo` | `gioco.numero_catalogo` | `'Standard'` → `NULL` (non è un codice) |
| `edizione` | `gioco.edizione` | così com'è |
| `edizione_limitata` | `gioco.edizione_limitata` | bool→0/1 |
| `tirature` | `tiratura` | una riga per `[tipo, quantità]` |
| `regione_edizione` | `gioco.regione_edizione` | così com'è |
| `ancora`, `ancora_tipo`, `ancora_n_listini`, `ancora_fonte_unica`, `ancora_dispersione`, `ancora_incerta` | **non importati** | ricalcolati dall'export (D3). La non-perdita è dimostrata dal test `test_export_riproduce_le_ancore_di_oggi` |
| `note` | **non importato** | morto su 2911 righe su 2911 |

Da `data/ancore.json` → tabella `costante`: `tolleranza`, `soglia_eur`, `soglia_dispersione`,
`min_comparabili_usato`, più le tre `nota_*` come colonna `nota`.

Da `data/nscollectors.json` → `gioco` (upsert per `codice_nintendo`) + `extra_json` con
`{"cart_id": ..., "numero_catalogo": ..., "tirature": ...}` per i campi non ancora mappati.

---

## 5. Contratto di export (cosa la app legge DAVVERO)

Estratto da `app/app.js` e da `scripts/verify.py`. Ogni chiave qui sotto **deve** esistere nel JSON
esportato, o la app o il gate si rompono.

| chiave | letta da | note |
|---|---|---|
| `generato`, `ancore`, `righe` | `scripts/build.py:18` | struttura esterna del payload |
| `id`, `piattaforma`, `titolo`, `titolo_norm` | `app.js`, gate | |
| `barcode[]` | `app.js` (1 volta), gate (`ean13_valido`) | |
| `listini[]` di `{tipo,valore,fonte,data_lettura,etichetta}` | `app.js` 8×, gate (esige tutti e 5 i campi) | `etichetta` **rigenerata** dall'export |
| `statistiche[]` di `{tipo,valore,n,fonte,data_lettura,etichetta}` | `app.js` 5×, gate | idem |
| `ancora`, `ancora_tipo`, `ancora_n_listini`, `ancora_fonte_unica`, `ancora_dispersione`, `ancora_incerta` | `app.js` 11×, gate | ricalcolate dall'export |
| `cartuccia` (bool), `boxart`, `publisher`, `data_uscita`, `cart_id`, `codice_gioco`, `numero_catalogo` | `app.js` | |
| `note` | `app.js` 2× | riesportato come `""` (vuoto) per non toccare la app |

**Le 6 stringhe di `etichetta` da riprodurre** (dall'export, non dal DB): `'listino cartuccia'`,
`'listino eShop (edizione digitale)'`, `'minimo in negozio oggi (N offerte)'`, `'Vendita usato'`,
`'Acquisto contanti'`, `'Permuta'`, `'usato mediano su N annunci Vinted'`.
Per `N == 1` scrivere **`(1 offerta)`** al singolare (corregge il refuso oggi servito).

**Il refuso non è una riga: sono 799.** Misurato sul file di oggi: `'minimo in negozio oggi (1 offerte)'`
compare **799 volte** (più 226 a 2 offerte, 85 a 3, 18 a 4, 12 a 5, 4 a 6). Ogni etichetta di `usato_mediano`
è di forma `'usato mediano su N annunci Vinted'` con N in {3,5,6,10,11,16}.

**La struttura esterna è `{generato, data_lettura, ancore, righe}`**, non `{generato, ancore, righe}`: il
campo `data_lettura` va riesportato. In `ancore` le chiavi utili sono `tolleranza` e `soglia_eur` (le sole che
`app.js` legge, righe 4-5); la chiave `ancore.data_lettura` del file attuale non è necessaria.

**Verificato che il ricalcolo è sicuro:**
- `ancora` ricalcolata dai listini fisici è **identica** al valore salvato in **2911/2911** righe (0 differenze).
- **Nessun** gioco ha 2+ listini fisici distinti: `media_listini` conta i valori **distinti**, quindi
  `dispersione` resta `0.0` e `ancora_incerta` resta `False` — gli stessi valori di oggi (dove `ancora_incerta`
  è `False` su 2911 righe e `ancora_dispersione` è `None` su 2911). Ricalcolare **non accende nessun avviso
  nuovo** e non cambia la UI (l'avviso vive in `app.js` riga 272, oggi morto).
- `data_uscita` **non è letta da `app.js`** (0 occorrenze): normalizzarla a ISO non cambia ciò che si vede.
  I formati di oggi sono 2271 `gg/mm/aaaa`, 625 ISO, 3 anni nudi, 1 `TBD`, 11 vuote.

**Le 3 divergenze ammesse** (registrate, così il confronto col baseline resta utile):
1. le etichette (ricalcolate, con il singolare corretto) — **799 righe**;
2. `data_uscita` in ISO — **2271 righe**;
3. `cart_id`: 45 righe con l'editore al posto del codice diventano `None` in `cart_id` con il valore
   originale in `extra_json.cart_id_grezzo`; e i campi assenti passano da `''`/assente a `None`.

---

## 6. Task

Convenzioni per l'implementatore:
- ogni comando si esegue da `~/hermes_workspace/projects/switch-price-checker`;
- commit dopo ogni task, senza push:
  `git add -A && git commit -m "tipo: descrizione"`;
- la suite è `python3 -m unittest discover -s tests -t .` — **non fissare il numero di test**, cresce;
- il gate è `python3 scripts/verify.py` e deve stampare `GATE OK` con exit 0.

### Fase 0 — Preparazione

#### Task 0.1 — Ignorare i file di lavoro del DB

**File:** `.gitignore`

Aggiungere in fondo:

```
# File di lavoro del DB: backup e WAL non si versionano (il .sqlite SI).
db/*.bak
db/*.sqlite-wal
db/*.sqlite-shm
data/incoming/
```

Verifica:
```bash
search_files "db/\*\.bak" path=.gitignore      # atteso: 1 riga trovata
```

Commit: `chore: ignora backup e WAL del database`.

#### Task 0.2 — Snapshot delle fonti prima di toccare nulla

```bash
mkdir -p .snapshots/2026-09-30-pre-sqlite
cp data/*.json .snapshots/2026-09-30-pre-sqlite/
ls -la .snapshots/2026-09-30-pre-sqlite/ | wc -l
```
Atteso: 10 file `.json` copiati. `.snapshots/` è già in `.gitignore`: è una rete di sicurezza locale, non
finisce nel repo.

#### Task 0.3 — Copia di lavoro del DB (mai la produzione nei test)

```bash
mkdir -p db/migrazioni
cp /dev/null db/catalogo.sqlite   # segnaposto: db.py init lo popola
```
Convenzione da qui in poi: **i test girano su `/tmp/switch-db-test.sqlite`**, mai su `db/catalogo.sqlite`.
Ogni script stampa in testa il percorso del DB su cui sta lavorando.

---

### Fase 1 — DB, migrazioni, diagnostica

#### Task 1.1 — Scrivere il DDL

**File:** `db/schema.sql` → incollare il DDL di §3. Poi copiarlo identico:

```bash
cp db/schema.sql db/migrazioni/0001_baseline.sql
```

Verifica:
```bash
sqlite3 /tmp/prova-ddl.sqlite < db/schema.sql && \
sqlite3 /tmp/prova-ddl.sqlite "PRAGMA user_version; SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;"
```
Atteso: `1` seguito da `codice_a_barre, costante, fonte, gioco, import_fase, import_run, osservazione, tiratura, titolo_alt`.

Commit: `feat(db): schema canonico baseline del catalogo`.

#### Task 1.2 — Test dello schema (TDD)

**File:** `tests/test_db.py`

```python
import os, sqlite3, subprocess, tempfile, unittest
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMA = os.path.join(BASE, "db", "schema.sql")

def nuovo_db():
    p = tempfile.mktemp(suffix=".sqlite")
    c = sqlite3.connect(p)
    c.executescript(open(SCHEMA, encoding="utf-8").read())
    return c

class TestSchema(unittest.TestCase):
    def test_user_version_e_1(self):
        self.assertEqual(nuovo_db().execute("PRAGMA user_version").fetchone()[0], 1)

    def test_cart_id_rifiuta_un_nome_di_editore(self):
        c = nuovo_db()
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,stato_identita,cart_id)"
                      " VALUES('nsw1:x','nsw1','X','x','provvisoria','Silver Lining Interactive')")

    def test_codice_nintendo_puo_ripetersi_sulla_stessa_piattaforma(self):
        """Il codice identifica il gioco, non l'uscita: 3 uscite di Human: Fall Flat lo condividono."""
        c = nuovo_db()
        ins = ("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,stato_identita,identita_chiave,"
               "codice_nintendo) VALUES(?,?,?,?,?,?,?)")
        c.execute(ins, ("nsw1:AFJWA", "nsw1", "Human: Fall Flat", "human fall flat",
                        "confermata", "codice", "AFJWA"))
        c.execute(ins, ("nsw1:AFJWA:2020-10-02", "nsw1", "Human: Fall Flat Anniversary Edition",
                        "human fall flat anniversary edition", "confermata", "codice+data", "AFJWA"))
        n = c.execute("SELECT count(*) FROM gioco WHERE codice_nintendo='AFJWA'").fetchone()[0]
        self.assertEqual(n, 2)

    def test_identita_chiave_fuori_enum_rifiutata(self):
        c = nuovo_db()
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,stato_identita,identita_chiave)"
                      " VALUES('nsw1:x','nsw1','X','x','confermata','magia')")

    def test_tipo_osservazione_fuori_enum_rifiutato(self):
        c = nuovo_db()
        c.execute("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,stato_identita)"
                  " VALUES('nsw1:a','nsw1','A','a','confermata')")
        c.execute("INSERT INTO fonte(fonte_id,nome,tipo) VALUES('x','X','listino')")
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("INSERT INTO osservazione(gioco_uid,tipo,fonte) VALUES('nsw1:a','prezzo_magico','x')")

    def test_data_in_formato_libero_rifiutata(self):
        c = nuovo_db()
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,stato_identita,data_uscita)"
                      " VALUES('nsw1:a','nsw1','A','a','confermata','22/03/2025')")

    def test_unicita_osservazione(self):
        c = nuovo_db()
        c.execute("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,stato_identita)"
                  " VALUES('nsw1:a','nsw1','A','a','confermata')")
        c.execute("INSERT INTO fonte(fonte_id,nome,tipo) VALUES('x','X','listino')")
        ins = "INSERT INTO osservazione(gioco_uid,tipo,valore,fonte,data_lettura) VALUES('nsw1:a','listino_fisico',9.9,'x','2026-09-22')"
        c.execute(ins)
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute(ins)

if __name__ == "__main__":
    unittest.main()
```

Esegui per vedere il ROSSO (prima di `db/schema.sql` esiste? allora il file manca: crea prima il Task 1.1):
```bash
python3 -m unittest tests.test_db -v
```
Atteso dopo 1.1: `OK` con 7 test. Se un `CHECK` non scatta, la causa tipica è `GLOB` case-sensitive:
verifica il valore esatto con `sqlite3 :memory: "SELECT 'Silver Lining Interactive' GLOB 'LA-H-*-*';"` → `0`.

Commit: `test(db): vincoli dello schema baseline`.

#### Task 1.3 — Runner migrazioni + `init`/`health`

**File:** `scripts/db.py`

```python
"""init | health | query  — il DB e' la fonte; ogni comando stampa su quale file lavora."""
import argparse, os, sqlite3, sys, glob
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.environ.get("SWITCH_DB", os.path.join(BASE, "db", "catalogo.sqlite"))
MIGRAZIONI = os.path.join(BASE, "db", "migrazioni")

def apri(path=DB):
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    c.execute("PRAGMA journal_mode = WAL")
    c.execute("PRAGMA busy_timeout = 5000")
    return c

def migrazioni_disponibili():
    return sorted(glob.glob(os.path.join(MIGRAZIONI, "[0-9][0-9][0-9][0-9]_*.sql")))

def versione_attesa():
    return len(migrazioni_disponibili())

def init(path=DB):
    print(f"DB: {path}")
    if os.path.exists(path) and os.path.getsize(path) > 0:
        c = apri(path)
        v = c.execute("PRAGMA user_version").fetchone()[0]
        tab = c.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
        if v == 0 and tab > 0:
            c.execute("PRAGMA user_version = 1"); c.commit()
            print(f"adozione: DB esistente con {tab} tabelle -> user_version 1")
            v = 1
        print(f"DB gia' presente, user_version={v}; migrazioni da {v+1} a {versione_attesa()}")
        da = [p for p in migrazioni_disponibili()[v:]]
    else:
        da = migrazioni_disponibili()
    c = apri(path)
    for p in da:
        sql = open(p, encoding="utf-8").read()
        try:
            c.executescript("BEGIN;\n" + sql + "\nCOMMIT;")
        except Exception as e:
            c.rollback()
            print(f"MIGRAZIONE FALLITA {os.path.basename(p)}: {e}")
            return 1
        print(f"  applicata {os.path.basename(p)}")
    print(f"user_version = {c.execute('PRAGMA user_version').fetchone()[0]}")
    return 0

def health(path=DB):
    print(f"DB: {path}")
    if not os.path.exists(path):
        print("DB ASSENTE: esegui db.py init"); return 1
    c = apri(path)
    v = c.execute("PRAGMA user_version").fetchone()[0]
    print(f"  user_version: {v} (attesa {versione_attesa()})")
    rossi = 0
    for t in ("gioco", "osservazione", "codice_a_barre", "fonte", "costante"):
        try:
            n = c.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            print(f"  {t:16} {n:6} righe")
        except sqlite3.OperationalError as e:
            print(f"  {t:16} MANCANTE ({e})"); rossi += 1
    controlli = [
        ("cart_id fuori dominio",
         "SELECT count(*) FROM gioco WHERE cart_id IS NOT NULL AND cart_id NOT GLOB 'LA-H-*-*'"),
        ("data_uscita non ISO",
         "SELECT count(*) FROM gioco WHERE data_uscita IS NOT NULL AND data_uscita NOT GLOB '[0-9][0-9][0-9][0-9]*'"),
        ("osservazioni senza fonte",
         "SELECT count(*) FROM osservazione o LEFT JOIN fonte f USING(fonte_id) WHERE f.fonte_id IS NULL"),
        ("giochi senza alcuna osservazione",
         "SELECT count(*) FROM gioco g WHERE NOT EXISTS (SELECT 1 FROM osservazione o WHERE o.gioco_uid=g.uid)"),
        ("orfani in osservazione",
         "SELECT count(*) FROM osservazione o LEFT JOIN gioco g ON g.uid=o.gioco_uid WHERE g.uid IS NULL"),
    ]
    for nome, q in controlli:
        n = c.execute(q).fetchone()[0]
        print(f"  {'ROSSO' if n and nome != 'giochi senza alcuna osservazione' else 'verde'} {nome}: {n}")
        if n and nome != "giochi senza alcuna osservazione":
            rossi += 1
    return 1 if rossi else 0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("comando", choices=["init", "health", "query"])
    ap.add_argument("sql", nargs="?")
    ap.add_argument("--db", default=DB)
    a = ap.parse_args()
    if a.comando == "init":   sys.exit(init(a.db))
    if a.comando == "health": sys.exit(health(a.db))
    c = apri(a.db)
    for r in c.execute(a.sql): print(tuple(r))

if __name__ == "__main__":
    main()
```

Verifica:
```bash
python3 scripts/db.py init
```
Atteso: `DB: .../db/catalogo.sqlite`, `applicata 0001_baseline.sql`, `user_version = 1`.

```bash
python3 scripts/db.py health; echo "exit=$?"
```
Atteso: `user_version: 1 (attesa 1)`, tutte le tabelle a `0 righe`, e i 4 controlli rossi a `0`
(`giochi senza alcuna osservazione: 0` perché il DB è vuoto). `exit=0`.

Commit: `feat(db): runner init/health con migrazioni numerate`.

#### Task 1.4 — Il runner non riapplica la baseline

```bash
python3 scripts/db.py init      # seconda volta
```
Atteso: `DB gia' presente, user_version=1; migrazioni da 2 a 1` e **nessuna** `applicata 0001_baseline.sql`.
`user_version` resta 1. Se riapplicasse, `executescript` fallirebbe su `CREATE TABLE` esistente: il test è
che non succede.

Commit: `test(db): init idempotente`.

---

### Fase 2 — Import

#### Task 2.1 — Registro delle fonti

**File:** `scripts/importa.py` (scheletro con solo le fonti)

```python
"""Importa i JSON raccolti nel DB. Ogni fase e' tracciata in import_fase e ripartibile."""
import json, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db import apri, DB
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATI = os.path.join(BASE, "data")

FONTI = [
    ("deku_deals",          "eShop Nintendo", "listino",     "https://www.nintendo.it/",  None),
    ("cex_it",              "CeX Italia",     "statistica",  "https://it.webuy.com/",     None),
    ("vinted_switch_deals", "Vinted",         "statistica",  "https://www.vinted.it/",    None),
    ("nscollectors",        "r/NSCollectors", "censimento",  None,                        None),
    ("cataloghi",           "Cataloghi",      "catalogo",    None,                        None),
]
```

Verifica: `python3 -c "import sys; sys.path.insert(0,'scripts'); import importa; print(len(importa.FONTI))"`
→ `5`.

#### Task 2.2 — Normalizzatori: date e titoli (TDD)

**File:** `tests/test_importa.py`

```python
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from importa import iso_data, ean13_ok

class TestNormalizzatori(unittest.TestCase):
    def test_iso_data_da_italiano(self):
        self.assertEqual(iso_data("22/03/2025"), "2025-03-22")
    def test_iso_data_da_iso_e_idempotente(self):
        self.assertEqual(iso_data("2025-03-22"), "2025-03-22")
    def test_iso_data_anno_nudo(self):
        self.assertEqual(iso_data("2026"), "2026")
    def test_iso_data_tbd_e_vuoto_diventano_None(self):
        self.assertIsNone(iso_data("TBD")); self.assertIsNone(iso_data("")); self.assertIsNone(iso_data(None))
    def test_iso_data_spazzatura_diventa_None(self):
        self.assertIsNone(iso_data("prossimamente"))
    def test_ean13_ok(self):
        self.assertTrue(ean13_ok("0045496420352")); self.assertFalse(ean13_ok("123"))

if __name__ == "__main__":
    unittest.main()
```

Esegui per vedere il rosso:
```bash
python3 -m unittest tests.test_importa -v
```
Atteso: FAIL / ImportError (`cannot import name 'iso_data'`).

Aggiungi in `scripts/importa.py`:

```python
def iso_data(v):
    """gg/mm/aaaa -> aaaa-mm-gg; ISO resta; anno nudo resta; TBD/vuoto/ignoto -> None."""
    s = (v or "").strip()
    if not s: return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s): return s
    if re.fullmatch(r"\d{4}", s): return s
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m:
        g, me, a = m.groups()
        return f"{a}-{int(me):02d}-{int(g):02d}"
    return None

def ean13_ok(codice):
    return bool(re.fullmatch(r"\d{13}", codice or ""))
```

Riesegui:
```bash
python3 -m unittest tests.test_importa -v
```
Atteso: `OK` (6 test).

Commit: `feat(import): normalizzatori data ISO e validazione EAN`.

#### Task 2.3 — Calcolo dell'`uid` (TDD)

Aggiungi al test:

```python
from importa import uid_da

class TestUid(unittest.TestCase):
    E = "0045496420352"
    def test_preferisce_il_codice(self):
        self.assertEqual(uid_da("nsw1", ["AABQA"], [self.E], "arms", "2017-06-16"), "nsw1:AABQA")
    def test_usa_il_cart_id_se_codice_gioco_e_vuoto(self):
        self.assertEqual(codice_da_cart_id("LA-H-AABQA-EUR"), "AABQA")
    def test_cart_id_con_editore_non_da_codice(self):
        self.assertIsNone(codice_da_cart_id("Silver Lining Interactive"))
    def test_codice_condiviso_con_data_diversa_si_disambigua(self):
        """Le 3 uscite di Human: Fall Flat condividono AFJWA: l'uid deve distinguerle."""
        self.assertEqual(uid_da("nsw1", ["AFJWA"], [], "human fall flat", "2020-10-02"),
                         "nsw1:AFJWA:2020-10-02")
        self.assertNotEqual(uid_da("nsw1", ["AFJWA"], [], "hff dream", "2023-08-18"),
                            uid_da("nsw1", ["AFJWA"], [], "hff anniv", "2020-10-02"))
    def test_senza_codice_usa_il_primo_ean(self):
        self.assertEqual(uid_da("nsw1", [], [self.E], "x", None), "nsw1:ean:0045496420352")
    def test_senza_niente_non_collassa_su_altre_righe(self):
        """IL TEST CHE REGGE TUTTO: 398 righe non hanno codice ne' EAN. Un segnaposto fisso
        le fonderebbe in un gioco solo (misurato: 2911 -> 2513 righe)."""
        a = uid_da("nsw1", [], [], "balatro", None)
        b = uid_da("nsw1", [], [], "city hunter", None)
        self.assertNotEqual(a, b)
        self.assertEqual(a, "nsw1:tmp:balatro")
    def test_chiave_da_uid(self):
        self.assertEqual(chiave_da_uid("nsw1:AABQA"), "codice")
        self.assertEqual(chiave_da_uid("nsw1:AABQA:2020-10-02"), "codice+data")
        self.assertEqual(chiave_da_uid("nsw1:ean:0045496420352"), "ean")
        self.assertEqual(chiave_da_uid("nsw1:tmp:balatro"), "provvisoria")
```


**Nota — perché `uid_da` ha `disambigua`.** Il codice Nintendo identifica il **gioco**, non l'**uscita**:
`AFJWA` è condiviso da *Human: Fall Flat*, *Anniversary Edition* e *Dream Collection*, con date diverse. Se
l'uid fosse solo il codice, tre prodotti da scaffale distinti diventerebbero una riga sola — e la app
mostrerebbe **un prezzo per tre scatole**, che è peggio del difetto che stiamo correggendo. Il parametro
`disambigua` è il secondo pezzo dell'identità quando il codice è già stato visto: il chiamante (Task 2.4)
lo valorizza solo in quel caso, quindi l'uid dell'uscita base resta pulito (`nsw1:AABQA`).

Implementa:

```python
def uid_da(piattaforma, codici, eans, titolo_norm, disambigua=None):
    """Identita' STABILE dell'USCITA. Vedi D1 e D8.

    `codici` e' una lista ordinata di candidati, dal piu' affidabile: il codice da
    `codice_gioco`, poi quello ricavato dal `cart_id`. Il primo valido vince.
    L'ultima spiaggia e' `tmp:<titolo_norm>`: NON un segnaposto fisso, o 398 righe
    collassano in un gioco solo (misurato: da 2911 giochi a 2513).
    """
    for cod in codici or []:
        cod = (cod or "").strip().upper()
        if re.fullmatch(r"[A-Z0-9]{4,6}", cod):
            return f"{piattaforma}:{cod}:{disambigua}" if disambigua else f"{piattaforma}:{cod}"
    for e in eans or []:
        if ean13_ok(e):
            return f"{piattaforma}:ean:{e}"
    return f"{piattaforma}:tmp:{titolo_norm}"


def codice_da_cart_id(cart_id):
    """'LA-H-AABQA-EUR' -> 'AABQA'. None se il campo non e' un codice (45 righe hanno un editore)."""
    m = re.fullmatch(r"LA-H-([A-Z0-9]{4,6})-[A-Z0-9]+", (cart_id or "").strip())
    return m.group(1) if m else None


def chiave_da_uid(uid):
    """Per la colonna identita_chiave. Distingue una chiave forte da un titolo di ripiego."""
    coda = uid.split(":", 1)[1]
    if coda.startswith("tmp:"): return "provvisoria"
    if coda.startswith("ean:"): return "ean"
    return "codice+data" if coda.count(":") >= 1 else "codice"
```



Verifica: `python3 -m unittest tests.test_importa -v` → `OK` (10 test).

Commit: `feat(import): uid stabile da codice Nintendo o EAN`.

#### Task 2.4 — Import del catalogo nel DB

Aggiungi a `scripts/importa.py`:

```python
def carica_catalogo(c):
    righe = json.load(open(os.path.join(DATI, "catalogo.json"), encoding="utf-8"))["righe"]
    for f in FONTI:
        c.execute("INSERT OR IGNORE INTO fonte(fonte_id,nome,tipo,url,licenza) VALUES(?,?,?,?,?)", f)
    c.execute("INSERT INTO import_run(iniziato_il,stato,fonte) VALUES(datetime('now'),'aperto','catalogo.json')")
    run = c.execute("SELECT last_insert_rowid()").fetchone()[0]
    letti = scritti = 0
    visti, usati_uid = {}, set()   # codice -> data gia' usata; uid gia' emessi (D8)
    for r in righe:
        letti += 1
        eans = [e for e in (r.get("barcode") or []) if ean13_ok(e) and not e.startswith("978")]
        data = iso_data(r.get("data_uscita"))
        cod = (r.get("codice_gioco") or "").strip().upper()
        cod = cod if re.fullmatch(r"[A-Z0-9]{4,6}", cod) else None
        # il cart_id contiene il codice: recupera dove codice_gioco e' vuoto
        cod_cart = codice_da_cart_id(r.get("cart_id"))
        # se il codice e' gia' usato con un'ALTRA data, questa e' un'uscita diversa (D8)
        cod_eff = cod or cod_cart
        dis = data if (cod_eff and visti.get(cod_eff) and visti[cod_eff] != data) else None
        if cod_eff: visti.setdefault(cod_eff, data)
        uid = uid_da(r["piattaforma"], [cod, cod_cart], eans, r["titolo_norm"], dis)
        if uid in usati_uid:                      # stesso codice E stessa data: resta unico
            uid = f"{uid}:{hashlib.sha1(r['titolo_norm'].encode()).hexdigest()[:6]}"
        usati_uid.add(uid)
        cart, reg = None, None
        m = re.fullmatch(r"(LA-H-[A-Z0-9]+)-([A-Z0-9]+)", (r.get("cart_id") or "").strip())
        if m: cart, reg = m.group(1), m.group(2)
        num = r.get("numero_catalogo")
        if num in ("Standard", "", None): num = None
        edizione, limitata, tir = dettagli_nscollectors(c, uid)
        ex = {}
        if r.get("cart_id") and not cart:
            ex["cart_id_grezzo"] = r["cart_id"]      # 45 righe: NIENTE perdita di dati (risposta 4)
        c.execute("""INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,editore,data_uscita,supporto,
                     codice_nintendo,cart_id,regione_cartuccia,numero_catalogo,edizione,edizione_limitata,
                     regione_edizione,boxart,stato_identita,identita_chiave,extra_json)
                     VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                     ON CONFLICT(uid) DO UPDATE SET
                       titolo=excluded.titolo, editore=COALESCE(excluded.editore,gioco.editore),
                       data_uscita=COALESCE(excluded.data_uscita,gioco.data_uscita),
                       cart_id=COALESCE(excluded.cart_id,gioco.cart_id),
                       regione_cartuccia=COALESCE(excluded.regione_cartuccia,gioco.regione_cartuccia),
                       numero_catalogo=COALESCE(excluded.numero_catalogo,gioco.numero_catalogo),
                       edizione=COALESCE(excluded.edizione,gioco.edizione),
                       boxart=COALESCE(excluded.boxart,gioco.boxart)""",
                  (uid, r["piattaforma"], r["titolo"], r["titolo_norm"], r.get("publisher"),
                   data, "cartuccia" if r.get("cartuccia") else "digitale",
                   cod, cart, reg, num, edizione, 1 if limitata else 0, r.get("regione_edizione"),
                   r.get("boxart"), "confermata" if (cod or eans) else "provvisoria",
                   chiave_da_uid(uid), json.dumps(ex, ensure_ascii=False)))
        for e in eans:
            c.execute("INSERT OR IGNORE INTO codice_a_barre(ean13,gioco_uid,fonte,data_lettura)"
                      " VALUES(?,?,'cataloghi',?)", (e, uid, r.get("data_lettura")))
        for o in (r.get("listini") or []):
            c.execute("INSERT OR IGNORE INTO osservazione(gioco_uid,tipo,valore,fonte,data_lettura,n)"
                      " VALUES(?,?,?,?,?,NULL)",
                      (uid, o["tipo"], o.get("valore"), o["fonte"], o.get("data_lettura")))
        for s in (r.get("statistiche") or []):
            if s.get("titolo_norm"):        # chiave di join estranea: non entra nel DB
                continue
            c.execute("INSERT OR IGNORE INTO osservazione(gioco_uid,tipo,valore,fonte,data_lettura,n)"
                      " VALUES(?,?,?,?,?,?)",
                      (uid, s["tipo"], s.get("valore"), s["fonte"], s.get("data_lettura"), s.get("n")))
        for t, q in (tir or []):
            c.execute("INSERT OR REPLACE INTO tiratura(gioco_uid,tipo,quantita) VALUES(?,?,?)", (uid, t, q))
        c.execute("INSERT OR IGNORE INTO titolo_alt(gioco_uid,titolo) VALUES(?,?)", (uid, r["titolo_norm"]))
        scritti += 1
    c.execute("UPDATE import_run SET finito_il=datetime('now'), stato='ok' WHERE run_id=?", (run,))
    c.execute("INSERT INTO import_fase(run_id,fase,letti,scritti,scartati) VALUES(?,?,?,?,0)",
              (run, "catalogo.json", letti, scritti))
    return letti, scritti


def main(percorso=DB):
    print(f"DB: {percorso}")
    c = apri(percorso)
    letti, scritti = carica_catalogo(c)
    carica_costanti(c)
    c.commit()
    print(f"  catalogo.json: letti {letti} · scritti {scritti}")
    print(f"  gioco={c.execute('SELECT count(*) FROM gioco').fetchone()[0]}"
          f" osservazione={c.execute('SELECT count(*) FROM osservazione').fetchone()[0]}"
          f" barcode={c.execute('SELECT count(*) FROM codice_a_barre').fetchone()[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

Aggiungi anche `carica_costanti`:

```python
def carica_costanti(c):
    a = json.load(open(os.path.join(DATI, "ancore.json"), encoding="utf-8"))
    for k in ("tolleranza", "soglia_eur", "soglia_dispersione", "min_comparabili_usato"):
        c.execute("INSERT OR REPLACE INTO costante(chiave,valore,nota) VALUES(?,?,?)",
                  (k, json.dumps(a[k]), None))
    for k in ("nota_tolleranza", "nota_soglia_eur", "nota_ancora"):
        c.execute("INSERT OR REPLACE INTO costante(chiave,valore,nota) VALUES(?,?,NULL)",
                  (k, json.dumps(a.get(k))))
```

Verifica (su una copia, mai sulla produzione):
```bash
SWITCH_DB=/tmp/import-test.sqlite python3 scripts/db.py init
SWITCH_DB=/tmp/import-test.sqlite python3 scripts/importa.py
```
Atteso, con numeri **attesi** (sono la prova che non si perde nulla):
```
DB: /tmp/import-test.sqlite
  catalogo.json: letti 2911 · scritti 2911
  gioco=2911 osservazione=5360 barcode=982
```
Il **982** è il numero di **righe EAN** (una per codice a barre); **814** è il numero di **giochi coperti**,
che è ciò che stampa `verify.py` da sempre. I due numeri non sono in conflitto: misurano cose diverse.
`983` non deve comparire — significherebbe che un EAN è entrato due volte.

Se `osservazione` non è `5360` (2187 listini + 3173 statistiche), fermati: **non proseguire**. Il numero
5360 è quello misurato sul file di oggi.

Controlla anche che la disambiguazione abbia agito (D8) e **non** abbia creato doppioni:
```bash
python3 scripts/db.py query "SELECT identita_chiave, count(*) FROM gioco GROUP BY identita_chiave" --db /tmp/import-test.sqlite
```
Atteso, **calcolato sulla catena di D1** (non stimato):

| `identita_chiave` | righe | dove viene l'identità |
|---|---|---|
| `codice` | **2350** | `codice_gioco` (o ricavato dal `cart_id`) |
| `provvisoria` | **398** | ultima spiaggia: `tmp:<titolo_norm>` |
| `ean` | **156** | nessun codice, ma un EAN valido |
| `codice+data` | **7** | seconda uscita di un codice già visto (`AF3BA`, `A2APB`, `AQBNA`, `AFJWA` ×2, `A3NXA`, `AVC3B` senza data) |
| **totale `gioco`** | **2911** | **nessuna riga persa, nessuna fusione** |

**Il numero che non deve mai scendere sotto 2911 è il totale.** Se è `2513`, il ripiego sta collassando
398 righe in una (difetto misurato in fase di piano): il `test_senza_niente_non_collassa` del Task 2.3 è la
difesa, e deve essere verde **prima** di questo comando.

Commit: `feat(import): carica catalogo e costanti nel database`.

#### Task 2.5 — Dettagli da r/NSCollectors

**File:** `scripts/importa.py`

```python
def dettagli_nscollectors(c, uid):
    """edizione / limitata / tirature del censimento fisico, indicizzate per codice cartuccia."""
    global _NSC
    if "_NSC" not in globals():
        p = os.path.join(DATI, "nscollectors.json")
        if not os.path.exists(p):
            _NSC = {}
        else:
            idx = {}
            for r in json.load(open(p, encoding="utf-8"))["righe"]:
                cod = (r.get("codice_gioco") or "").strip().upper()
                if cod: idx[cod] = r
            _NSC = idx
    cod = None
    if uid.startswith(tuple(f"{p}:" for p in ("nsw1", "nsw2"))) and ":ean:" not in uid and ":tmp:" not in uid:
        cod = uid.split(":", 1)[1].split(":")[0]     # regge anche uid con la disambiguazione (codice:data)
    r = _NSC.get(cod) if cod else None
    if not r:
        return None, False, []
    return r.get("edizione") or None, bool(r.get("edizione_limitata")), (r.get("tirature") or [])
```

Verifica: rieseguire l'import e controllare che i campi che prima erano popolati restino popolati:
```bash
python3 scripts/db.py query "SELECT count(*) FROM gioco WHERE edizione IS NOT NULL" --db /tmp/import-test.sqlite
```
Atteso: `>= 244` (oggi `tirature` è popolato su 244 righe del catalogo). Se è `0`, il join per codice non
ha agganciato: l'uid non contiene il codice — controlla `SELECT count(*) FROM gioco WHERE uid LIKE '%:tmp:%'`.

Commit: `feat(import): dettagli di edizione dal censimento NSCollectors`.

#### Task 2.6 — Import dell'anagrafica da `nintendo_eu.json` (dettagli + url)

**File:** `scripts/importa.py`, nuovo passo `arricchisci_nintendo(c)`:
per ogni riga di `nintendo_eu.json` con `piattaforma` in `('nsw1','nsw2')`, calcola l'uid (stesso `uid_da`),
e se il gioco esiste già, aggiorna `url_nintendo` e mette in `extra_json` i campi non mappati:

```python
EXTRA = ("fs_id", "physical_version_b", "digital_version_b", "cartuccia", "url_nintendo")

def arricchisci_nintendo(c):
    righe = json.load(open(os.path.join(DATI, "nintendo_eu.json"), encoding="utf-8"))["righe"]
    n = 0
    for r in righe:
        if r.get("piattaforma") not in ("nsw1", "nsw2"): continue
        # il dataset Nintendo NON ha il codice Nintendo: si aggancia per piattaforma + titolo_norm
        row = c.execute("SELECT uid, extra_json FROM gioco WHERE piattaforma=? AND titolo_norm=?",
                        (r["piattaforma"], r["titolo_norm"])).fetchone()
        if not row: continue
        ex = json.loads(row["extra_json"] or "{}")
        for k in EXTRA:
            if r.get(k) is not None: ex[k] = r[k]
        c.execute("UPDATE gioco SET url_nintendo=COALESCE(url_nintendo,?), extra_json=? WHERE uid=?",
                  (r.get("url_nintendo"), json.dumps(ex, ensure_ascii=False), row["uid"]))
        n += 1
    return n
```

Verifica:
```bash
python3 scripts/db.py query "SELECT count(*) FROM gioco WHERE url_nintendo IS NOT NULL" --db /tmp/import-test.sqlite
```
Atteso: `>= 2286` (i giochi che oggi hanno `boxart`, preso dalla stessa fonte).

Commit: `feat(import): dettagli Nintendo EU in extra_json e url_nintendo`.

---

### Fase 3 — Conflitti e cicli di revisione

#### Task 3.1 — Test di non-perdita (il test che autorizza la pulizia)

**File:** `tests/test_nonperdita.py`

```python
"""Prova che il DB contiene tutto cio' che il catalogo di oggi usava. E' il test che
autorizza a cancellare i JSON nella Fase 5."""
import json, os, sqlite3, subprocess, sys, tempfile, unittest
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))

class TestNonPerdita(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = tempfile.mktemp(suffix=".sqlite")
        env = dict(os.environ, SWITCH_DB=cls.db)
        for cmd in (["python3","scripts/db.py","init"], ["python3","scripts/importa.py"]):
            r = subprocess.run(cmd, cwd=BASE, env=env, capture_output=True, text=True)
            assert r.returncode == 0, r.stdout + r.stderr
        cls.c = sqlite3.connect(cls.db); cls.c.row_factory = sqlite3.Row
        cls.cat = json.load(open(os.path.join(BASE,"data","catalogo.json"), encoding="utf-8"))["righe"]

    def test_conteggio_giochi(self):
        self.assertEqual(self.c.execute("SELECT count(*) FROM gioco").fetchone()[0], len(self.cat))

    def test_ogni_listino_e_nel_db(self):
        atteso = sum(len(g.get("listini") or []) for g in self.cat)
        self.assertEqual(self.c.execute(
            "SELECT count(*) FROM osservazione WHERE tipo LIKE 'listino_%'").fetchone()[0], atteso)

    def test_ogni_statistica_e_nel_db(self):
        """3173, non 3158: le 15 voci che portano 'titolo_norm' sono osservazioni VERE
        (usato_mediano da vinted, col titolo_norm identico a quello del gioco), non chiavi di
        join. Filtrare su titolo_norm ne perderebbe 15 su dati corretti."""
        atteso = sum(len(g.get("statistiche") or []) for g in self.cat)
        self.assertEqual(atteso, 3173, "il numero di statistiche della fonte e' cambiato")
        self.assertEqual(self.c.execute(
            "SELECT count(*) FROM osservazione WHERE tipo NOT LIKE 'listino_%'").fetchone()[0], atteso)

    def test_ogni_barcode_valido_e_nel_db(self):
        """982 = le OCCORRENZE EAN valide di catalogo.json (959 distinte su 814 giochi).

        NON confrontare con l'unione di barcode.json: quella fonte e' GIA' stata fusa dentro
        catalogo.json da `ingest.py` (riga 161: `carica("barcode.json")` -> `unisci(...)`) e
        `importa.py` non la rilegge. Contare anche barcode.json darebbe 0 corrispondenze
        perche' li' la chiave e' `ean`, non `barcode`."""
        atteso = sum(1 for g in self.cat for e in (g.get("barcode") or [])
                     if len(e) == 13 and not e.startswith("978"))
        n = self.c.execute("SELECT count(*) FROM codice_a_barre").fetchone()[0]
        self.assertEqual(n, atteso, f"DB={n} catalogo={atteso}")
        self.assertGreaterEqual(n, 982)

    def test_nessuna_etichetta_nel_db(self):
        cols = [r[1] for r in self.c.execute("PRAGMA table_info(osservazione)")]
        self.assertNotIn("etichetta", cols)
        testo = self.c.execute("SELECT count(*) FROM osservazione WHERE typeof(valore)='text'").fetchone()[0]
        self.assertEqual(testo, 0, "un valore non numerico e' un'etichetta entrata nel dato")

    def test_nessun_id_derivato_dal_titolo(self):
        """L'uid usa codice (e data), ean, o — ultima spiaggia — tmp:<titolo_norm>.
        Il titolo e' ammesso SOLO nel ripiego tmp:, dove non esiste identificatore esterno."""
        for r in self.c.execute("SELECT uid FROM gioco"):
            coda = r["uid"].split(":", 1)[1]
            if coda.startswith("tmp:") or coda.startswith("ean:"):
                continue
            testa = coda.split(":")[0]
            self.assertRegex(testa, r"^[A-Z0-9]{4,6}$", r["uid"])
```

Verifica: `python3 -m unittest tests.test_nonperdita -v` → `OK` (6 test).
Se `test_ogni_barcode_valido_e_nel_db` fallisce, **non proseguire**: significa che il filtro ISBN/EAN ha
scartato righe vere.

Commit: `test(db): non-perdita dell'import verso il catalogo di oggi`.

#### Task 3.2 — Rapporto dei conflitti (diagnostica, non fix)

**File:** `scripts/conflitti.py`

```python
"""Elenca i conflitti di identita'. Diagnostica: non modifica nulla."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db import apri, DB

def main(percorso=DB):
    c = apri(percorso)
    print(f"DB: {percorso}")
    print("\n1) uid provvisori (nessun codice, nessun EAN):")
    for r in c.execute("SELECT uid,titolo,piattaforma FROM gioco WHERE uid LIKE '%:tmp:%' ORDER BY titolo LIMIT 20"):
        print(f"   {r['uid']:20} {r['titolo'][:60]}")
    print(f"   totale: {c.execute(\"SELECT count(*) FROM gioco WHERE uid LIKE '%:tmp:%'\").fetchone()[0]}")
    print("\n2) STESSO codice Nintendo, stessa piattaforma, DATE di uscita diverse:")
    print("   (legittimo: il codice identifica il gioco, la data distingue l'uscita — vedi D8)")
    for r in c.execute("""SELECT codice_nintendo, count(*) n, group_concat(uid,' | ') u, group_concat(titolo,' | ') t
                          FROM gioco WHERE codice_nintendo IS NOT NULL
                          GROUP BY piattaforma, codice_nintendo HAVING n>1 ORDER BY n DESC"""):
        print(f"   {r['codice_nintendo']}: {r['n']} uscite -> {r['u']}")
    print("\n2b) STESSO codice + STESSA data (questo si' sarebbe una fusione da esaminare):")
    n = c.execute("""SELECT count(*) FROM (SELECT piattaforma,codice_nintendo,data_uscita,count(*) n
                     FROM gioco WHERE codice_nintendo IS NOT NULL
                     GROUP BY piattaforma,codice_nintendo,data_uscita HAVING n>1)""").fetchone()[0]
    print(f"   {n}  (atteso: 0)")
    print("\n3) titoli identici su piattaforme diverse (fatti duplicati?):")
    for r in c.execute("""SELECT titolo_norm, count(*) n FROM gioco GROUP BY titolo_norm HAVING n>1 LIMIT 10"""):
        print(f"   {r['titolo_norm'][:50]}: {r['n']}")
    print("\n4) cart_id nel dominio sbagliato (dovrebbe essere 0 dopo l'import):")
    print(f"   {c.execute(\"SELECT count(*) FROM gioco WHERE cart_id IS NOT NULL AND cart_id NOT GLOB 'LA-H-*-*'\").fetchone()[0]}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
```

Verifica:
```bash
python3 scripts/conflitti.py --db /tmp/import-test.sqlite
```
Atteso: punto 4 = `0` (era 45 nel JSON: il `CHECK` dello schema li ha già respinti — questa è la prova che
il rimedio è strutturale e non una convenzione), punto 2 = 6 voci / 13 righe.

**Il punto 2b vale `1`, non `0`, ed è un fatto vero — non un difetto da aggiustare.** `AVC3B` ha due scatole
con la **stessa** data `2019-11-19`: *Bubble Bobble 4 Friends* (`LA-H-AVC3B-EUR`, SLG #11) e *Bubble Bobble 4
Friends: The Baron is Back!* (`LA-H-AVC3B-EUR1`). L'`uid` base va alla prima, la seconda prende l'hash del
titolo (`nsw1:AVC3B:4d6e16`). Il punto 2b esiste proprio per **far emergere** una fusione da esaminare:
quel `1` è il suo primo risultato utile. La **regione** del cartuccia (`EUR` vs `EUR1`) è la chiave che le
distingue in modo naturale — da valutare come migrazione `0002` (la decisione è dell'utente, non
dell'implementatore).

Commit: `feat(db): rapporto dei conflitti di identita`.

#### Task 3.3 — Ciclo di revisione dello schema (procedura, da ripetere)

Per ogni modifica dello schema, **non** riscrivere `schema.sql`:

1. scrivere `db/migrazioni/000N_<nome>.sql` che inizia con `BEGIN;` implicito (lo aggiunge `db.py`) e
   finisce con `PRAGMA user_version = N;`
2. se la migrazione **riscrive dati**, dichiararlo in testa con un commento
   `-- RISCRIVE-DATI: gioco.editore` (così un verificatore ammette quella differenza e fallisce su ogni altra)
3. `SWITCH_DB=/tmp/import-test.sqlite python3 scripts/db.py init` → applica solo le nuove
4. `python3 scripts/db.py health; echo "exit=$?"` → `exit=0`
5. rieseguire `python3 -m unittest discover -s tests -t .`
6. commit `feat(db): migrazione 000N <nome>`

Verifica del ciclo (casi negativi, da eseguire una volta):
```bash
SWITCH_DB=/tmp/import-test.sqlite python3 scripts/db.py init   # doppio init
```
Atteso: nessuna migrazione riapplicata, `user_version` invariato.

---

### Fase 4 — Export

#### Task 4.1 — Etichette a runtime (TDD)

**File:** `tests/test_esporta.py`

```python
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from esporta import etichetta

class TestEtichetta(unittest.TestCase):
    def test_listino_fisico(self):
        self.assertEqual(etichetta("listino_fisico", None, "deku_deals"), "listino cartuccia")
    def test_listino_digitale(self):
        self.assertEqual(etichetta("listino_digitale", None, "deku_deals"),
                         "listino eShop (edizione digitale)")
    def test_minimo_singolare(self):
        self.assertEqual(etichetta("minimo_negozio_oggi", 1, "deku_deals"), "minimo in negozio oggi (1 offerta)")
    def test_minimo_plurale(self):
        self.assertEqual(etichetta("minimo_negozio_oggi", 3, "deku_deals"), "minimo in negozio oggi (3 offerte)")
    def test_usato_negozio(self):
        self.assertEqual(etichetta("usato_negozio", 0, "cex_it"), "Vendita usato")
    def test_acquisto_contanti(self):
        self.assertEqual(etichetta("acquisto_contanti", 0, "cex_it"), "Acquisto contanti")
    def test_permuta(self):
        self.assertEqual(etichetta("permuta", 0, "cex_it"), "Permuta")
    def test_usato_mediano(self):
        self.assertEqual(etichetta("usato_mediano", 3, "vinted_switch_deals"),
                         "usato mediano su 3 annunci Vinted")
    def test_tipo_ignoto_non_solleva(self):
        self.assertTrue(etichetta("tipo_nuovo", None, "fonte_x"))

if __name__ == "__main__":
    unittest.main()
```

Esegui: `python3 -m unittest tests.test_esporta -v` → FAIL (`No module named 'esporta'`).

**File:** `scripts/esporta.py`

```python
"""DB -> data/catalogo.json. Riproduce il contratto che app.js legge (vedi piano §5).
Nessun derivato e' salvato: ancora* si ricalcola qui, in un solo punto."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db import apri, DB
from prezzo import media_listini_fisici
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(BASE, "data", "catalogo.json")

def etichetta(tipo, n, fonte):
    if tipo == "listino_fisico":   return "listino cartuccia"
    if tipo == "listino_digitale": return "listino eShop (edizione digitale)"
    if tipo == "minimo_negozio_oggi":
        k = n or 1
        return f"minimo in negozio oggi ({k} offert{'a' if k == 1 else 'e'})"
    if tipo == "usato_negozio":    return "Vendita usato"
    if tipo == "acquisto_contanti":return "Acquisto contanti"
    if tipo == "permuta":          return "Permuta"
    if tipo == "usato_mediano":
        return f"usato mediano su {n} annunci Vinted"
    return tipo.replace("_", " ")          # tipo nuovo: non rompe la resa
```

Verifica: `python3 -m unittest tests.test_esporta -v` → `OK` (9 test).

Commit: `feat(export): etichette calcolate dal tipo, non salvate`.

#### Task 4.2 — Export del catalogo

Aggiungi a `scripts/esporta.py`:

```python
def esporta(c):
    cost = {r["chiave"]: json.loads(r["valore"]) for r in c.execute("SELECT chiave,valore FROM costante")}
    ancore = {k: cost[k] for k in ("tolleranza","soglia_eur","soglia_dispersione","min_comparabili_usato")
              if k in cost}
    for k in ("nota_tolleranza","nota_soglia_eur","nota_ancora"):
        if k in cost: ancore[k] = cost[k]
    righe = []
    for g in c.execute("SELECT * FROM gioco ORDER BY rowid"):
        oss = list(c.execute("SELECT tipo,valore,fonte,data_lettura,n FROM osservazione"
                             " WHERE gioco_uid=? ORDER BY tipo,data_lettura", (g["uid"],)))
        listini = [{"tipo": o["tipo"], "valore": o["valore"], "fonte": o["fonte"],
                    "data_lettura": o["data_lettura"],
                    "etichetta": etichetta(o["tipo"], o["n"], o["fonte"])}
                   for o in oss if o["tipo"].startswith("listino_")]
        stat = [{"tipo": o["tipo"], "valore": o["valore"], "n": o["n"], "fonte": o["fonte"],
                 "data_lettura": o["data_lettura"],
                 "etichetta": etichetta(o["tipo"], o["n"], o["fonte"])}
                for o in oss if not o["tipo"].startswith("listino_")]
        m = media_listini_fisici(listini)          # stessa funzione che usa il gate: una sola verita'
        righe.append({
            "id": g["uid"], "titolo": g["titolo"], "titolo_norm": g["titolo_norm"],
            "piattaforma": g["piattaforma"], "cartuccia": g["supporto"] == "cartuccia",
            "publisher": g["editore"], "data_uscita": g["data_uscita"] or "",
            "boxart": g["boxart"], "barcode": [r["ean13"] for r in c.execute(
                "SELECT ean13 FROM codice_a_barre WHERE gioco_uid=? ORDER BY ean13", (g["uid"],))],
            "listini": listini, "statistiche": stat,
            "ancora": m["ancora"], "ancora_tipo": "listino_medio", "ancora_n_listini": m["n"],
            "ancora_fonte_unica": len({l["fonte"] for l in listini if l["tipo"] == "listino_fisico"}) == 1,
            "ancora_dispersione": m["dispersione"], "ancora_incerta": bool(m["incerta"]),
            "note": "", "cart_id": g["cart_id"], "codice_gioco": g["codice_nintendo"],
            "numero_catalogo": g["numero_catalogo"], "edizione": g["edizione"],
            "edizione_limitata": bool(g["edizione_limitata"]), "regione_edizione": g["regione_edizione"],
            "tirature": [[r["tipo"], r["quantita"]] for r in c.execute(
                "SELECT tipo,quantita FROM tiratura WHERE gioco_uid=?", (g["uid"],))],
        })
    out = {"generato": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
           "data_lettura": cost.get("data_lettura") or __import__("datetime").date.today().isoformat(),
           "ancore": ancore, "righe": righe}
    txt = json.dumps(out, ensure_ascii=False, indent=1)
    if "</script>" in txt: raise SystemExit("payload con '</script>': romperebbe l'HTML")
    open(DEST, "w", encoding="utf-8").write(txt)
    return righe


def main(percorso=DB):
    print(f"DB: {percorso}")
    c = apri(percorso)
    righe = esporta(c)
    print(f"  scritto {DEST}: {len(righe)} righe")
    print(f"  ancora: {sum(1 for r in righe if r['ancora'] is not None)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

**Perché `ORDER BY rowid` e non `ORDER BY titolo`.** Misurato: l'ordine attuale di `catalogo.json` **non è
riproducibile da nessuna chiave**. Rispetto a `sorted(titolo)` differisce in **2911 posizioni su 2911**; lo
stesso per `titolo.lower()`, `titolo_norm` e `titolo_norm.lower()`. L'ordine attuale **è l'ordine di
inserimento** delle fonti — verificato: gli `uid` letti `ORDER BY rowid` coincidono al 100% con l'ordine di
righe del file. Quindi `rowid` è l'unica chiave che riproduce l'ordine di oggi, e rende il confronto
byte-per-byte un test utilizzabile.

**Perché `data_lettura`.** `build.py` la scarta e `app.js` non la legge, ma la **struttura esterna** del
payload la contiene da sempre: ometterla cambierebbe la forma del file per un consumatore futuro. Si prende
dalla tabella `costante` se presente, altrimenti da oggi. **Nota:** il file ha anche una chiave `ancore.data_lettura`, che non
serve (`app.js` legge solo `ANCORE.tolleranza` e `ANCORE.soglia_eur`) — non ricrearla.

Verifica:
```bash
SWITCH_DB=/tmp/import-test.sqlite python3 scripts/esporta.py
```
Atteso: `scritto .../data/catalogo.json: 2911 righe` e `ancora: 1129`.
**Se `ancora` non è 1129, non proseguire:** significa che `media_listini_fisici` non trova i listini fisici
nel formato esportato — controlla che l'export usi la chiave `valore` (non `price`) e `tipo`.

Commit: `feat(export): genera data/catalogo.json dal database`.

#### Task 4.3 — Test: l'export riproduce le ancore di oggi

**File:** `tests/test_esporta.py`, aggiungi:

```python
import json, os
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

class TestEquivalenzaColCatalogoDiOggi(unittest.TestCase):
    """Il derivato non e' importato: qui si prova che e' RICALCOLABILE identico.

    Il confronto e' col BASELINE, non con data/catalogo.json: l'export lo sovrascrive, quindi
    confrontarsi col file vivo significherebbe confrontare l'export con se stesso e passare sempre.
    Baseline: .hermes/baseline-catalogo-2026-09-30.json (sha256 9b5e67bb4aebb9f73a6f57a8da4f4ad7f42ec2da20e5d87a68f0e8222dfe9dcc)
    """
    BASE_FILE = os.path.join(BASE, ".hermes", "baseline-catalogo-2026-09-30.json")

    def test_le_ancore_e_i_listini_coincidono_col_baseline(self):
        self.assertTrue(os.path.exists(self.BASE_FILE), "baseline assente: impossibile provare l'equivalenza")
        oggi = {g["id"]: g for g in json.load(open(self.BASE_FILE, encoding="utf-8"))["righe"]}
        export = {r["id"]: r for r in json.load(open("/tmp/export-test.json", encoding="utf-8"))["righe"]}
        self.assertEqual(set(oggi), set(export), "insiemi di id diversi: righe perse o inventate")
        diff_anc = [k for k in oggi if oggi[k]["ancora"] != export[k]["ancora"]]
        self.assertEqual(diff_anc, [], f"{len(diff_anc)} ancore diverse")
        diff_n = [k for k in oggi if len(oggi[k]["listini"]) != len(export[k]["listini"])]
        self.assertEqual(diff_n, [], f"{len(diff_n)} giochi con un numero diverso di listini")
        diff_bc = [k for k in oggi if sorted(oggi[k]["barcode"]) != sorted(export[k]["barcode"])]
        self.assertEqual(diff_bc, [], f"{len(diff_bc)} giochi con barcode diversi")

    def test_l_ordine_delle_righe_e_riprodotto(self):
        """L'ordine attuale NON e' alfabetico: e' l'ordine di inserimento. ORDER BY rowid lo riproduce."""
        oggi = [g["id"] for g in json.load(open(self.BASE_FILE, encoding="utf-8"))["righe"]]
        export = [r["id"] for r in json.load(open("/tmp/export-test.json", encoding="utf-8"))["righe"]]
        self.assertEqual(oggi, export, "ordine diverso: l'export non usa ORDER BY rowid")

    def test_le_etichette_divergono_solo_dove_previsto(self):
        """Le etichette SONO ricalcolate: l'unica differenza ammessa e' il refuso corretto."""
        oggi = {g["id"]: g for g in json.load(open(self.BASE_FILE, encoding="utf-8"))["righe"]}
        export = {r["id"]: r for r in json.load(open("/tmp/export-test.json", encoding="utf-8"))["righe"]}
        diverse = {}
        for k in oggi:
            for campo in ("listini", "statistiche"):
                a = [x.get("etichetta") for x in oggi[k].get(campo, [])]
                b = [x.get("etichetta") for x in export[k].get(campo, [])]
                for x, y in zip(a, b):
                    if x != y:
                        diverse.setdefault((x, y), 0)
                        diverse[(x, y)] += 1
        # tutte e sole le differenze devono essere la correzione del singolare
        attese = {("minimo in negozio oggi (1 offerte)", "minimo in negozio oggi (1 offerta)")}
        inattese = {k: v for k, v in diverse.items() if k not in attese}
        self.assertEqual(inattese, {}, f"differenze di etichetta non previste: {inattese}")
```

Prima di eseguirlo, salva l'export in `/tmp/export-test.json`:
```bash
cp data/catalogo.json /tmp/export-test.json   # fatto dopo il Task 4.2, con il DB di prova
python3 -m unittest tests.test_esporta -v
```
Atteso: `OK`. Se ci sono differenze, **elencale**: sono esattamente la lista delle ancore cambiate
dall'import, e vanno spiegate una per una prima di proseguire (probabile causa: un `listino_fisico` con
`valore` nullo che `media_listini_fisici` salta e l'import no).

Commit: `test(export): le ancore esportate coincidono con quelle di oggi`.

#### Task 4.4 — Il gate verifica i VALORI dentro l'artefatto

**File:** `scripts/verify.py`, dentro `verifica_html`, dopo il controllo di `len(dati["righe"])`:

```python
    # Il difetto gia' pagato: l'artefatto pubblicato portava `ancora` vecchie e il gate
    # usciva "GATE OK". Qui si verifica il VALORE, non il numero di righe.
    for g in dati["righe"]:
        m = media_listini_fisici(g.get("listini", []))
        if g.get("ancora") != m["ancora"]:
            _fail(f"HTML: {g['id']} ancora={g.get('ancora')} ma dai listini incorporati "
                  f"la media e' {m['ancora']}: l'artefatto e' stantio")
    print("  HTML: ancore incorporate coerenti coi listini incorporati")
```

Verifica (deve PASSARE sull'artefatto appena ricostruito):
```bash
python3 scripts/export.py  2>/dev/null || SWITCH_DB=/tmp/import-test.sqlite python3 scripts/esporta.py
python3 scripts/build.py && python3 scripts/verify.py; echo "exit=$?"
```
Atteso: `build ok: ...`, `HTML: ancore incorporate coerenti...`, `GATE OK`, `exit=0`.

Verifica del ROSSO (prova che il gate ora morde): corrompi una ancora a mano **su una copia**:
```bash
python3 - <<'EOF'
import json,re
p="app/index.html"; s=open(p,encoding="utf-8").read()
s=s.replace('"ancora":29.9,','"ancora":11.11,',1)
open("/tmp/html-corrotto.html","w",encoding="utf-8").write(s)
EOF
python3 scripts/verify.py --html /tmp/html-corrotto.html; echo "exit=$?"
```
Atteso: `GATE FAIL: HTML: ... ancora=11.11 ma dai listini incorporati la media e' 29.9`, `exit=1`.

Commit: `fix(gate): verifica le ancore incorporate, non solo il numero di righe`.

---

### Fase 5 — Pulizia (ultima, e solo dopo che la app funziona col nuovo JSON)

#### Task 5.1 — Prova end-to-end prima di cancellare

```bash
SWITCH_DB=db/catalogo.sqlite python3 scripts/db.py init
SWITCH_DB=db/catalogo.sqlite python3 scripts/importa.py
SWITCH_DB=db/catalogo.sqlite python3 scripts/esporta.py
python3 scripts/build.py && python3 scripts/verify.py; echo "exit=$?"
python3 -m unittest discover -s tests -t . 2>&1 | tail -3
```
Atteso: `2911 righe`, `ancora: 1129`, `GATE OK`, `exit=0`, e la suite `OK`.
Poi la verifica in browser (Fase 6) **prima** di cancellare qualunque cosa.

#### Task 5.2 — Pulizia: MISURATO cosa si può cancellare (e cosa NO)

**La lista di cancellazione originale è falsificata dalla misura.** Quanto di ogni fonte **non** è nel DB,
contando i soli titoli del nostro catalogo (una riga per un gioco che non abbiamo non serve a nessuno):

| file | righe | per titoli nostri | **NON nel DB** | verdetto |
|---|---|---|---|---|
| `deku.json` | 1433 | 1220 | **122** | ✗ CANCELLARE PERDE PREZZI |
| `cex.json` | 1063 | 746 | **85** | ✗ CANCELLARE PERDE PREZZI |
| `vinted.json` | 24 | 18 | **3** | ✗ CANCELLARE PERDE DATI |
| `barcode.json` | 1598 | — | **124 EAN** | ✗ CANCELLARE PERDE CODICI |
| `nscollectors.json` | 2410 | 2410 | 3 edizioni + 3 tirature | ✗ (quasi assorbito: il piano accetta il join per codice) |
| `nintendo_eu.json` | 19841 | 2286 | **17555 righe** | ✗ NON RIPRODUCIBILE |
| `ancore.json` | 7 chiavi | — | `data_lettura` | ✗ letto da `importa.py:193` **senza fallback**: senza, l'import **crasha** |
| `catalogo-grezzo.json` | 2911 | 2911 | **0** (assorbito) | ✓ ma è l'**INPUT di `importa.py`**: cancellarlo rompe la rigenerazione |
| `catalogo.json` | 2911 | 2911 | **0** | ✓ è l'**OUTPUT**: lo consuma `build.py` |

**Quindi: nessun sorgente si cancella.** `data/*.json` è **gitignored**: i file non sono nel repo, e la
"pulizia" della cartella è cosmetica. La copia nel DB **non basta** a sostituirli — sono la copia di
recupero dei 210 prezzi e dei 124 EAN che l'import non ha assorbito.

```bash
# NESSUNA cancellazione. Solo riordino: i sorgenti in una sottocartella, cosi' data/ resta leggibile.
mkdir -p data/fonti && mv data/deku.json data/cex.json data/vinted.json data/barcode.json \
   data/nscollectors.json data/nintendo_us.json data/ancore.json data/ns_collectors.xlsx data/fonti/
ls data/ data/fonti/
```
Atteso: in `data/` restano `catalogo.json` (output), `catalogo-grezzo.json` (input), `nintendo_eu.json`
(grandissimo e non riproducibile: spostarlo è Task 5.2-bis), `incoming/`, `fonti/`, `README.md`.

**Poi `ingest.py` deve leggere da `data/fonti/`** (una costante), o smette di funzionare: i suoi
`carica("nintendo_eu.json")` ecc. puntano a `data/`. Verifica con la prova del punto fisso del Task 5.1.

#### Task 5.2-ter — Il vero residuo: 210 prezzi persi dal join, non dal DB

I 122+85+3 prezzi **non sono nel catalogo di oggi** a causa di disallineamenti di `titolo_norm` nel join
(es. Deku `1971 Project Helios - Collector's Edition` vs catalogo `1971 Project Helios: Collector's Edition`).
**Non sono un difetto di questa migrazione**: il DB rispecchia fedelmente il catalogo, e i test lo provano.
Sono un difetto **a monte**, nella stessa classe di quelli che questa migrazione elimina (decidere
l'identità da una stringa). Vanno chiusi **dopo**, importando le fonti grezze con identità per codice/EAN.
**Finché non sono chiusi, i sorgenti in `data/fonti/` sono l'unica copia di quei prezzi.**

#### Task 5.2-bis — `nintendo_eu.json` NON si cancella: si archivia

**Verdetto misurato: NON RIPRODUCIBILE.** `fetch_nintendo_eu.py` legge l'endpoint Solr **vivo**
`searching.nintendo-europe.com/en/select` (`fq=playable_on_txt:("hac" OR "bee")`) **senza `sort` fisso**:
l'ordine è remoto e mutevole. E il file non è **mai** stato versionato (`git log -- data/nintendo_eu.json`
è vuoto), quindi non esiste una baseline con cui provare che il contenuto coincide.

Su 19.841 righe, **17.555 non agganciano il catalogo** (il DB ne assorbe 2.275): il DB **non le
contiene**. Inoltre `fs_id` è valorizzato su **tutte** le 19.841 righe, comprese le 17.555 non importate.

```bash
mkdir -p .snapshots && mv data/nintendo_eu.json .snapshots/nintendo_eu-2026-09-30.json
ls -la .snapshots/
```
Poi aggiungi `.snapshots/` a `.gitignore` (12 MB: stessa politica di `data/*.json` oggi). **Solo dopo** che
l'export è provato e la app funziona col JSON rigenerato.

**ATTENZIONE — se `nintendo_eu.json` va in `.snapshots/`, `importa.py` non deve più leggerlo da `data/`.**
`arricchisci_nintendo()` legge `data/nintendo_eu.json` (riga ~172) e arricchisce 2275 giochi con
`url_nintendo` + `extra_json`. Spostandolo senza aggiornare quel percorso, l'arricchimento sparisce **in
silenzio** (il piano lo prevede opzionale? no: `arricchisci_nintendo` non è difensiva, e il conteggio
`arricchiti 2275` è pinnato in `test_importa`). Due opzioni, in ordine di preferenza:
1. **`nintendo_eu.json` resta in `data/`** (è già gitignored) e si sposta solo dopo che `importa.py` legge
   da `.snapshots/`; oppure
2. `importa.py` prova `data/nintendo_eu.json` e, se assente, `.snapshots/nintendo_eu-2026-09-30.json`.

Verifica: dopo lo spostamento, `python3 scripts/importa.py` deve ancora stampare
`nintendo_eu.json: arricchiti 2275`, e la suite deve restare verde. Se stampa `arricchiti 0`, il percorso
è rotto: **non proseguire**.

Commit: `chore(dati): archivia la fotografia di nintendo_eu, non e' riproducibile`.

**NON cancellare NULLA.** L'elenco sotto è la prova, non un elenco di eccezioni: ogni file di `data/` è
letto da `ingest.py`, e la copia nel DB non è completa (210 prezzi + 124 EAN fuori, 17.555 righe EU fuori).
`data/*.json` è gitignored: cancellarli non farebbe "pulizia" nel repo, toglierebbe solo la copia di
recupero locale. L'unica "pulizia" di questa fase è il **riordino** in `data/fonti/` (Task 5.2).

#### Task 5.3 — Aggiornare i fetch per scrivere nella cartella di scambio

**Il flusso dopo questa migrazione (tre file, tre responsabilità):**
`fetch_*.py` → `data/incoming/*.json` · `ingest.py` → `data/catalogo-grezzo.json` (**input** dell'import)
· `esporta.py` → `data/catalogo.json` (**output** per la web app).

**Perché il ciclo è stato rotto e una trappola evitata.** Prima di questa fase `ingest.py`,
`importa.py` ed `esporta.py` **usavano tutti `data/catalogo.json`**: il primo export rendeva l'import
non riproducibile (45+2 righe perdevano `cart_id_grezzo`), due test andavano rossi. Non era un difetto
della Fase 4: era il **piano** a non affrontare il ciclo. Rimedio applicato: `ingest.py` scrive
`catalogo-grezzo.json` e `importa.py` legge **quello**. Prova: eseguendo la pipeline due volte, le 7
tabelle del DB sono **identiche** (`export(import(export(db))) == export(db)`). **Non riunificare i due
file "per semplicità": è il difetto che questa fase rimuove.**

**File:** ogni `scripts/fetch_*.py`, cambiare la costante di destinazione in `data/incoming/` e aggiungere
una riga in testa: `"""Scrive su data/incoming/: NON e' la fonte di verita'. La fonte e' db/catalogo.sqlite."""`

**E `importa.py` deve leggere anche `data/incoming/`** (altrimenti l'aggiornamento prezzi si perde in
silenzio): dopo aver letto le fonti storiche, importare anche i file in `data/incoming/*.json` come
osservazioni nuove, con la data di lettura che le distingue. **Secondo fix, facile da dimenticare:**
`fetch_barcodes.leggi_cex()` legge `data/cex.json` (righe ~57-66) — va ripuntata a
`data/incoming/cex.json`, altrimenti il fetcher perde gli EAN europei (è il suo stesso commento a dirlo).

Verifica **funzionale** (non solo testuale) — è il punto che il piano originale sbagliava:

```bash
ls data/incoming/ 2>/dev/null || echo "(vuota: esegui prima un fetcher)"
python3 scripts/importa.py && python3 scripts/db.py query "SELECT count(*) FROM osservazione"
```
Atteso: dopo un aggiornamento dei prezzi, `osservazione` **cresce** oltre 5360. Se resta 5360, l'import non
sta leggendo `incoming` e il DB ha smesso di aggiornarsi **senza dare errore**.

Verifica testuale: `search_files "data/incoming" path=scripts/` → almeno **6** file (i 5-6 fetcher +
`importa.py`).

Commit: `chore(fetch): i fetcher scrivono in data/incoming, la fonte e' il DB`.

#### Task 5.4 — Aggiornare `README.md`

Sostituire la sezione di rigenerazione con:

```bash
python3 scripts/db.py init && python3 scripts/importa.py && python3 scripts/esporta.py
python3 scripts/build.py && python3 scripts/verify.py
```

E aggiungere al README: cos'è `db/catalogo.sqlite`, che è la **fonte di verità**, che `data/*.json` non
esistono più, e che i `fetch_*.py` scrivono in `data/incoming/`.

Verifica: `search_files "db/catalogo.sqlite" path=README.md` → almeno 1 riga.

Commit: `docs: il DB e' la fonte di verita', il JSON si genera`.

#### Task 5.5 — Eliminare i file di test e i documenti morti

Candidati da esaminare **uno per uno** e cancellare solo se non citati da nessun test:
```bash
search_files "prova_decoder|fixtures/" path=tests/ output_mode=files_only
python3 -m unittest discover -s tests -t . 2>&1 | tail -3
```
- cancellare `docs/ricognizione-modellazione-dati.md` **solo dopo** averne estratto le 5 lezioni utili in
  `references/` della skill `switch-price-checker` (sono conoscenza, non file di lavoro);
- non cancellare `tests/` intero: è la rete di sicurezza della app.

Commit: `chore: rimuovi documenti di lavoro superati`.

---

### Fase 6 — Test dell'interfaccia e cicli di fix

#### Task 6.1 — Verifica della app col JSON rigenerato

```bash
python3 scripts/build.py
ls -la app/index.html
sha256sum app/index.html && python3 scripts/build.py && sha256sum app/index.html
```
Atteso: le due impronte **coincidono** (build idempotente).

Poi apri `file://` in browser a 390×844 e verifica, con misura e non a occhio:

| prova | come | atteso |
|---|---|---|
| ricerca `minecraft` | digitare in `#q` | ≥ 8 righe, la prima con un prezzo |
| cifra di testa ≠ prezzo di ritiro | aprire la scheda | la cifra è il **listino**, mai `acquisto_contanti` |
| vocabolario vietato | `document.body.innerText` | nessuna di `non pagare, non spendere, conviene, affare, attenzione, meglio, evita, sovrapprezzato, ottimo, consiglio, n/d` |
| underscore visibili | idem | `0` |
| date | idem | solo `gg/mm/aaaa` |
| righe in lista | `#lista li` | 8 per `minecraft` |

#### Task 6.2 — Bump della cache del service worker

**File:** `app/sw.js`, `const CACHE = "switch-prezzi-v7"` → `v8`.
Verifica: `search_files "switch-prezzi-v8" path=app/sw.js` → 1 riga.
Commit: `chore(sw): cache v8 dopo la rigenerazione dei dati`.

#### Task 6.3 — Pubblicazione e verifica del sito

```bash
git add -A && git commit -m "feat: dati da SQLite, JSON rigenerato" 
git push origin main
```
Poi: `Pages` run **success**, e a cache svuotata il sito serve `switch-prezzi-v8` e le ancore nuove.

---

## 7. Rischi, compromessi, domande aperte

| rischio | probabilità | mitigazione già nel piano |
|---|---|---|
| cancellare i JSON prima di aver provato l'export | alta se si segue l'ordine originale | D7 e Fase 5 ultima |
| **cancellare un sorgente "ridondante" che non lo è** | **certa, e il piano la conteneva** | misurato: il catalogo usa 210 prezzi e 124 EAN che il DB **non** ha; `nintendo_eu.json` ha 17.555 righe fuori; `ancore.json` è letto da `importa.py` **senza fallback**. **Nessuna cancellazione**: solo riordino in `data/fonti/` (Task 5.2) |
| spostare un file senza aggiornare chi lo legge | alta | ogni spostamento richiede il fix del lettore **nella stessa modifica**, con la prova del punto fisso a valle |
| l'`uid` da codice fonde due giochi *davvero* diversi | **risolta** | il codice identifica il GIOCO, non l'uscita (D8): 6 codici condivisi da 11 righe con date diverse. L'`uid` si disambigua con la data; **nessun `UNIQUE`**, nessuna import che fallisce. Simulato sulla catena di D1: **2911 giochi, 0 collisioni** |
| cancellare un JSON **non riproducibile** | **alta, e il piano la conteneva** | `data/nintendo_eu.json` è prodotto da un endpoint Solr vivo senza `sort` fisso: **non riproducibile**. Spostato in `.snapshots/`, mai cancellato (Task 5.2-bis) |
| l'aggiornamento prezzi si rompe **in silenzio** | alta | i fetcher spostati in `data/incoming/` ma `importa.py` legge `data/`: servono **due** fix, non uno (Task 5.3) |
| **96 giochi del catalogo non hanno il loro barcode** | **certa, misurata** | `unisci_barcode()` aggiunge un solo EAN per titolo e gira prima che `aggiungi_mancanti()` crei i titoli NSCollectors: i 96 giochi aggiunti dopo restano senza EAN anche se `barcode.json` ce l'ha. **Fuori scope** per la migrazione (il DB rispecchia la fonte attuale), ma va corretto in `ingest.py`/`join.py` — e `barcode.json` va conservato |
| **ciclo import↔export** | **era certo, e il piano lo conteneva** | `ingest.py`, `importa.py` ed `esporta.py` scrivevano/leggevano lo stesso `data/catalogo.json`: il primo export perdeva `cart_id_grezzo` su 45+2 righe (2 test rossi). **Risolto**: `ingest.py` → `catalogo-grezzo.json`, `importa.py` legge quello. Prova: pipeline due volte → DB identici |
| il `CHECK` sull'enum dei tipi rifiuta una fonte nuova | bassa | l'enum è chiuso: una fonte nuova richiede una migrazione `000N`, che è la procedura voluta (Task 3.3) |
| l'import scarta EAN validi (ISBN, prefissi) | media | il test di non-perdita conta gli EAN validi attesi; se differiscono, l'import si ferma |
| `extra_json` diventa un cimitero di campi | media | promuovere a colonna appena un campo è usato due volte in una query |
| il DB cresce oltre il ragionevole per git | bassa oggi (~3 MB), da rivedere | se supera ~50 MB, passare a un backup fuori repo (`db/*.bak` già ignorato) |
| un vincolo `CHECK` blocca righe vere in futuro | media | il `GLOB` su `cart_id` va allentato con una migrazione, non aggirato dal codice |

**Decisioni prese** (le quattro domande aperte, chiuse il 2026-09-30):

| # | Decisione | Motivo verificato |
|---|---|---|
| 1 | **`db/catalogo.sqlite` VA in git, nel branch `main`** | l'obiezione «il DB pubblica i prezzi» è **falsa**: `app/index.html` è tracciato (`git ls-files` → `app/index.html`) e contiene **1405 righe con prezzi** dentro `<script id="dati">` (2,49 MB). Il workflow Pages **non ha nessun passo di build** e pubblica `app/` così com'è, quindi i prezzi sono già pubblici. Se il DB non fosse tracciato, il ripristino dipenderebbe da un solo Mac |
| 2 | **Solo i campi usati di `nintendo_eu.json`, in `extra_json`** | 19.841 righe di cui ~2.300 agganciano il catalogo. YAGNI confermato: si promuove a colonna appena un campo serve due volte |
| 3 | **Il codice Nintendo NON identifica l'uscita: l'`uid` si disambigua con la data. Nessun `UNIQUE`, nessuna import che fallisce** | misurato: 6 codici condivisi da 11 righe con **date diverse** — `AFJWA` → 3 uscite di *Human: Fall Flat*; `AF3BA` → *DOOM* (2017) e *Doom Slayers Collection* (2021). Non è un'eccezione di *Koh-Lanta*: è **come funziona Nintendo**. L'«import fallisce + correzione manuale» avrebbe bloccato la pipeline su dati corretti |
| 4 | **`cart_id_grezzo` in `extra_json`** (confermato) | le 45 righe non perdono nulla; il conteggio `SELECT count(*) FROM gioco WHERE extra_json LIKE '%cart_id_grezzo%'` deve scendere a 0 |

**Sulla decisione 1: cosa NON fare.** La variante «il DB solo come artefatto di release, mai nel branch
principale» è stata scartata: il progetto **non ha CI/CD** (il workflow pubblica `app/` così com'è, senza
build) e c'è **un solo autore su un solo Mac**. Introdurre una pipeline di release per 3 MB è costo senza
beneficio, e sposta la fonte di verità da un file versionato a un artefatto che nessun comando rigenera.
Se un giorno il repo cresce oltre ~50 MB, la migrazione naturale è `git lfs`, non un artefatto di release.

**Domande aperte — chiuse dalla ricognizione (2026-09-30), con verdetto misurato:**

1. **`nintendo_eu.json` è riproducibile? → NO.** Endpoint Solr vivo, senza `sort` fisso, file mai
   versionato: 0 baseline per provare l'identità. **Non si cancella**, si archivia (Task 5.2-bis).
   Cancellarlo perderebbe **17.566 righe** che il DB non contiene e il campo `fs_id` di tutte le 19.841.
2. **Dopo la pulizia il DB si aggiornerebbe? → NO, col piano originale.** I fetcher scrivono in `data/` e
   `importa.py` legge da `data/`: spostare *solo* i fetcher rompe l'aggiornamento **in silenzio**. Servono
   **due** fix: `importa.py` deve leggere `data/incoming/*.json` **e** `fetch_barcodes.leggi_cex()` (che
   legge `data/cex.json`, righe ~57-66) va ripuntata a `data/incoming/cex.json`. Ora è nel Task 5.3.
3. **I 398 giochi senza codice né EAN** — chiusa in fase di piano: ripiego `tmp:<titolo_norm>`, perché un
   segnaposto fisso collassava **2911 giochi in 2513** (misurato).
4. **`blawar/titledb` → copre il 74,6% del catalogo** (2.133/2.859 titoli distinti), licenza **MIT**,
   `IT.it.json` 85 MiB / 36.927 voci. Dà `id`/`rightsId`/`nsuId` (`Mario Kart World` →
   `0400C3F00006E000`) ma **non contiene `LA-H-…` né barcode**: arricchisce l'identità, **non** sostituisce
   il codice cartuccia. **Fuori scope**: l'identità è ora risolta senza indovinare. Da valutare come
   migrazione `0002` **dopo** che l'export è provato — l'aggancio è per nome, cioè con lo stesso rischio
   che usare il titolo come chiave comporta.

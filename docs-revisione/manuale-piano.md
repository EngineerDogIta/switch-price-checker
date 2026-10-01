# Piano di implementazione — revisione manuale dell'utente

**Ruolo**: `design-ux-architect` (`.opencode/agents/design-ux-architect.md` — ArchitectUX: *foundation-first*,
specifiche pronti-per-l'implementatore, ordine di priorità esplicito, matrice delle dipendenze).
**Metodo**: misura riproducibile, non opinione. Ogni numero in questo piano è **misurato ora** su
`data/catalogo.json`, `db/catalogo.sqlite`, `app/app.js`, `scripts/verify.py` e
`~/git/nswitch-db/build/nswitch.db`.
**Vincolo di ruolo**: questo documento **non modifica nessun file dell'app** (`app/`, `scripts/`, `db/`).
Le correzioni le applica il coordinatore, un lotto per fase.

---

## 0 · Obiettivo

Portare nell'app le sei indicazioni dell'utente (**A** prezzo fisico, **B** edizione/regione, **C** nome
della fonte, **D** rimozione del campo «Hai un prezzo in mano? Confronta…», **E** minimo di riferimento in
lista, **F** dati di `nswitch-db`), **senza rompere** i quattro invarianti del progetto: nessun tono
prescrittivo, solo cartucce fisiche, offline-first, DB-come-fonte (il JSON è un derivato).

**Il punto onesto, misurato, che cambia il piano.** La premessa di **A** è inesatta: la cifra mostrata per
Minecraft (29,90) **è già il `listino_fisico`**. È la sua **etichetta di fonte** («eShop Nintendo») a farla
sembrare digitale. Quindi **A e C sono lo stesso difetto** e si chiudono insieme: *nominare la fonte per
quello che è*. **D** non è la rimozione di una cosa sola: il campo alimenta **tre** funzioni (confronto vivo,
storico con prezzo+scarto, forma ▲▼●). **B** non può dire «Italiana»: misurato, **0 uscite IT** in tutto
`nswitch-db`; `EUR` copre EU **e** AUS. **F** non può promettere «tutti i dati»: la tabella `giochi` è
popolata all'1%, il barcode non è in `nswitch-db`.

---

## 1 · Decisioni di fondo (non negoziabili durante l'implementazione)

| # | Decisione | Perché (misura) |
|---|---|---|
| **Q1** | **Il derivato non si scrive a mano.** Un dato nuovo entra così: `db/migrazioni/000N_*.sql` → `scripts/importa.py` → `scripts/esporta.py` → `data/catalogo.json` → `scripts/build.py` → `app/index.html`. | vincolo n.5; `esporta.py` è l'unico punto che ricostruisce `ancora*` e `app.js` legge solo il JSON incorporato. |
| **Q2** | **Si nomina la REGIONE DELL'ETICHETTA, mai il Paese.** Diciture ammesse: «Etichetta europea (EUR)», «Etichetta nordamericana (USA)», «Etichetta giapponese (JPN)». **Vietate**: «Italiana», «Spagnola», «venduto in Italia», bandiere. | misurato: `IT` = **0** uscite in `nswitch-db`; `cart_id` `…-EUR` è archiviato sotto **EU *e* AUS** (Minecraft: `LA-H-AEUCA-EUR` → regioni {EU, AUS}). «Italiana» sarebbe falso. |
| **Q3** | **Solo campi con copertura alta.** Si mostrano solo i campi popolati sopra la soglia; un campo NULL per la maggioranza **non si disegna** (mai una riga vuota). | misurato su `nswitch-db`: `giochi.giocatori_max_locale` **27/4628**, `dimensioni_dati_gb` 25, `linguaggio_interfaccia` 27 → rumore. Utili: `edizione_info` 3527/3527, `cart_id` 3527/3527, `numero_lp` 257/3527. |
| **Q4** | **Il barcode resta la NOSTRA fonte.** Non si promette il barcode da `nswitch-db`. | misurato: nessuna colonna barcode/ean su `uscite_fisiche`; l'unico EAN è `edizioni.codice_ean`, **17** righe. I 919 barcode dell'app vengono da `fetch_barcodes.py`. |
| **Q5** | **Il «minimo» non include i prezzi di RITIRO.** Ammessi: `minimo_negozio_oggi`, `usato_negozio`, `usato_mediano`. Esclusi: `permuta`, `acquisto_contanti` (il negozio **paga** l'utente). | misurato: includendo il ritiro, il «minimo» di Minecraft sarebbe 11,00 € (il negozio paga te), 63% sotto il listino. È il difetto già pagato nel repo. |
| **Q6** | **Il campo `#prezzo` si rimuove CON la sua coda**: confronto vivo + salvataggio prezzo/scarto + forma ▲▼●. Le tre cose sono una sola decisione. | misurato nel sorgente: `#prezzo` → `bloccoConfronto` → `registraStorico` → `esitoStorico`. Rimosso il solo `<div>`, lo storico resta senza `prezzo` e senza `scarto`, e la legenda ▲▼● descrive il nulla. |
| **Q7** | **`verify.py` è l'autorità sui conteggi letterali di `app.js`.** Un uso letterale che cambia **modifica la tupla di `verify.py` nello stesso commit**. | misurato oggi: `const ANCORE`=1, `const TOLLERANZA`=1, `TOLLERANZA`=1, `SOGLIA_EUR`=1, `const GIOCHI`=1. |
| **Q8** | **Un lotto = un commit, una verifica.** Nessun parallelismo su `app.js` / `app/style.css` (sono gli stessi file per tutte le fasi UI). | il repo ha già pagato due scrittori su `app.js`. |

---

## 2 · Contratto di verifica (ogni lotto, senza eccezioni)

Da eseguire **dalla radice** `~/hermes_workspace/projects/switch-price-checker`, dopo ogni fase:

```bash
python3 -m unittest discover -s tests -t .   # deve stampare: OK
python3 scripts/verify.py; echo "exit=$?"    # deve stampare: GATE OK — exit=0
```

**Baseline misurata adesso (da CONFERMARE a ogni lotto, non solo «non peggiorata»):**

| grandezza | valore atteso | dove si legge |
|---|---|---|
| test nella suite | **343** a inizio lavoro; cresce del numero di test aggiunti dal lotto | `Ran N tests … OK` |
| righe di `data/catalogo.json` | **2919** (`nsw1` 2814, `nsw2` 105) | `verify.py` → `righe: 2919` |
| gate | `GATE OK`, `exit=0` | `verify.py` |
| conteggi letterali `app.js` | `const ANCORE`/`const TOLLERANZA`/`TOLLERANZA`/`SOGLIA_EUR`/`const GIOCHI` = **1,1,1,1,1** | `verify.py` (o `grep -c`) |
| `user_version` DB | **3** a inizio lavoro; **4** dopo la migrazione `0004` | `python3 scripts/db.py init` |
| migrazioni | catena `0001..000N` senza buchi; `schema.sql` con `PRAGMA user_version = N` | `tests/test_migrazioni.py`, `tests/test_db.py` |

**Regola dei numeri.** Ogni fase dichiara i numeri **attesi** (dai dati misurati in questo piano). Il
verificatore **conferma il numero stampato** e lo **registra come nuova baseline** nel commit; un numero
diverso dall'atteso si **spiega**, non si aggiusta la soglia.

---

## 3 · Matrice delle dipendenze (ordine esplicito)

```
F0 congelamento
 └─> F1 dato: fetcher + migrazione 0004 + importa        (DB)
      └─> F1b export                                      (JSON)
           ├─> F2  C  — nominare la fonte (etichette)     (chiude anche A)
           ├─> F3  B  — regione dell'etichetta            (usa F1b)
           │    └─> F4 F — scheda della scatola           (usa F1b + F3)
           └─> F5  E  — minimo di riferimento in lista    (usa statistiche esistenti)
                └─> F6  D — rimozione del campo #prezzo   (indipendente, il più rischioso: ultimo)
                     └─> F7 --acc/token (cosmetico)
                          └─> F8 build + bump sw.js + pubblicazione
```

Vincoli di ordine che **non** si possono invertire:
1. **dato → export → app**: `esporta.py` legge la tabella nuova; `app.js` legge il JSON. Non si tocca
   `app.js` per un campo che l'export non emette ancora.
2. **F1b prima di F3/F4**: le uscite regionali non esistono nel payload fino all'export.
3. **F6 ultima fra le UI**: rimuove funzioni condivise (`confrontoPrezzo`, `bloccoConfronto`,
   `esitoStorico`) e tocca **33 asserzioni** in 3 file di test; farla prima farebbe conflitto con ogni
   altra fase su `renderRisultato`/`mostraLista`.
4. **F8 bump unico, alla fine**: `app/sw.js` precachea `index.html`/`app.js`/`style.css`. Un bump prima
   dell'ultima build fa precaricare a un client una coppia (nome-cache nuovo, asset vecchio).

---

## 4 · Le fasi

### Fase 0 — Congelamento e snapshot

**Scopo.** Avere un punto di ritorno provato prima di toccare il dataset.

**File toccati.** Nessuno dell'app. `docs-revisione/manuale-piano.md` (questo file).

**Comandi.**
```bash
git status                                   # atteso: pulito sul codice, solo i nuovi report in docs-revisione/
git log --oneline -1
python3 -m unittest discover -s tests -t .   # atteso: Ran 343 tests ... OK
python3 scripts/verify.py; echo "exit=$?"    # atteso: GATE OK — exit=0
cp db/catalogo.sqlite .snapshots/catalogo-pre-revisione-manuale.sqlite 2>/dev/null || true
```

**Numeri da CONFERMARE.** 343 test · 2919 righe · gate OK · `user_version` 3.
**Criterio di uscita.** Il coordinatore annota questi quattro numeri: sono la baseline contro cui ogni
lotto si confronta.

---

### Fase 1 — Il dato nuovo scende nel DB (`nswitch-db` → SQLite del progetto)

Questa fase risponde al punto **F** («come si importano le uscite fisiche di nswitch-db nel nostro DB»).

#### F1a — Fetcher + migrazione `0004` + import

**1. Il fetcher (read-only sulla fonte esterna).**

**File nuovo**: `scripts/fetch_nswitch.py`.
Legge `~/git/nswitch-db/build/nswitch.db` in `mode=ro` (stesso pattern di `fetch_deku.py`, riga 13:
`sqlite3.connect("file:" + db + "?mode=ro", uri=True)`) e scrive **solo** i campi ad alta copertura,
senza toccare il database sorgente:

```
uscite_fisiche u
JOIN regioni r ON r.id_regione = u.id_regione
JOIN tipologie_supporto ts ON ts.id_supporto = u.id_supporto
LEFT JOIN publishers p ON p.id_pub = u.id_pub
OUTPUT per riga: cart_id, regione (codice), edizione_info, numero_lp, stato,
                 supporto (ts.tipo), solo_ciab, data_uscita, publisher, chiave_naturale, id_source→nome
```

destinazione `data/fonti/nswitch_uscite.json` (forma `{"fonte": "nswitch_db", "data_lettura": ..., "righe": […]}`).
`data/fonti/` è già la cartella di scambio scritta dai fetcher e letta da `ingest`/`importa`
(`tests/test_ciclo_aggiornamento.py` verifica il contratto dei percorsi): un nuovo fetcher che scrive lì
**non** richiede modifiche a quel test; **non** usare `data/incoming/` (vietato da
`test_nessun_fetcher_scrive_ancora_in_data_incoming`).

> **Filtro obbligatorio a monte**: scartare `supporto != 'Cartuccia fisica'` e `solo_ciab = 1` (151 righe
> nel DB completo sono code-in-a-box, **senza** cartuccia → violano «solo fisici»). Sui **nostri** cart_id
> `solo_ciab` è NULL e `supporto` è sempre «Cartuccia fisica» (misurato: 3527/3527), quindi il filtro non
> toglie nulla oggi ma è la difesa per il domani.

**2. La migrazione `0004_uscita_regionale.sql`.**

**File nuovo**: `db/migrazioni/0004_uscita_regionale.sql`. **Chiave: `cart_id`** (la join è al 100%,
2355/2355). Poiché un `cart_id` può appartenere a **2** uid (misurato: `LA-H-A3NXA-EUR` → due *Koh-Lanta*),
il legame è **per `cart_id`**, non per `uid`: la tabella è la dimensione «uscita regionale», e l'app la
raggiunge da `gioco.cart_id`.

```sql
-- 0004_uscita_regionale.sql
-- Le uscite fisiche regionali da nswitch-db, agganciate per cart_id (join 100%).
-- La provenienza e' una DIMENSIONE: ogni riga porta la sua fonte.
CREATE TABLE uscita_regionale (
  cart_id        TEXT NOT NULL,
  regione        TEXT NOT NULL,          -- EU / AUS / JP / US / KOR / CHT / ASI / CHN
  edizione       TEXT,                   -- edizione_info: Standard / Deluxe / Limited / ...
  numero_lp      TEXT,                   -- 'LRG #054' / 'SuRG #129' — solo tirature numerate
  stato          TEXT NOT NULL CHECK (stato IN ('rilasciata','annunciata')),
  supporto       TEXT NOT NULL,
  data_uscita    TEXT,
  publisher      TEXT,
  chiave_naturale TEXT NOT NULL,         -- chiave naturale della fonte: nessuna riga persa
  fonte          TEXT NOT NULL REFERENCES fonte(fonte_id),
  data_lettura   TEXT,
  PRIMARY KEY (cart_id, regione, chiave_naturale)
);

-- La fonte nuova, con il suo tipo. INSERT additivo: nessuna RISCRIVE-DATI.
INSERT INTO fonte(fonte_id,nome,tipo,url,licenza)
  VALUES('nswitch_db','nswitch-db','catalogo',NULL,'dati curati dal repository dell''utente');

PRAGMA user_version = 4;
```

> **Perché la PK include `chiave_naturale`.** Misurato su `nswitch-db`: `(cart_id, id_regione)` ha **6**
> duplicati e `(cart_id, id_regione, edizione_info)` ne ha **4**. Senza la chiave naturale si perdono
> righe. `3527` è il numero di uscite per i nostri `cart_id`; la tabella deve contenerne **3527**.

**3. Aggiornare `db/schema.sql`** allo stato risultante (aggiungere la tabella + `PRAGMA user_version = 4`).
`tests/test_db.py::test_user_version_allineata_alle_migrazioni` **pretende** `schema.sql.user_version ==
len(migrazioni)` = **4**, e che ogni `CREATE TABLE` di `schema.sql` esista nel DB dopo `init`.

**4. `scripts/importa.py`** — nuovo passo `carica_uscite_nswitch(c)` dopo `carica_catalogo`:
legge `data/fonti/nswitch_uscite.json`, fa `INSERT … ON CONFLICT DO UPDATE` su `uscita_regionale` con
`fonte='nswitch_db'`. Aggiornare anche la tupla `FONTI` con `("nswitch_db", "nswitch-db", "catalogo", ...)`
**senza** rimuovere le 5 esistenti (i test contano le fonti).

**Comandi e numeri da CONFERMARE.**
```bash
python3 scripts/db.py init; echo "exit=$?"        # atteso: applicata 0004_*.sql; user_version = 4; exit=0
python3 scripts/db.py health; echo "exit=$?"       # atteso: tutti i controlli verdi; exit=0
python3 scripts/fetch_nswitch.py                   # atteso: 3527 righe scritte in data/fonti/nswitch_uscite.json
python3 scripts/importa.py                         # atteso: uscita_regionale = 3527
python3 scripts/db.py query "SELECT count(*) FROM uscita_regionale"
python3 scripts/db.py query "SELECT count(*) FROM uscita_regionale WHERE fonte='nswitch_db'"   # atteso 3527
python3 -m unittest discover -s tests -t . && python3 scripts/verify.py; echo "exit=$?"
```
- `uscita_regionale` = **3527**; `fonte='nswitch_db'` su **3527/3527** (provenienza conservata).
- `giochi` restano **2919** (la migrazione non tocca i giochi).
- Il gate resta **GATE OK**: `catalogo.json` non è ancora cambiato.

---

#### F1b — L'export porta i nuovi campi all'app

**File**: `scripts/esporta.py`.

Per ogni gioco, **se `cart_id` esiste**, si derivano le uscite regionali. Due granularità:
1. **varianti correlate** = tutte le righe di `uscita_regionale` il cui `cart_id` condivide il **codice base**
   `LA-H-<CODICE>` (si estrae dal `cart_id` del gioco, che è nella forma completa `LA-H-<CODICE>-<REGIONE>`).
   Così Minecraft mostra anche `LA-H-AEUCA-JPN` e `-USA`: è la «variante per regione» che l'utente chiede (F).
2. **la propria regione** = `gioco.regione_cartuccia` (colonna già nel DB: EUR 2311, EUR1 33, USA 10,
   EUR2/EUR3 1 ciascuno su 2919) — **oggi non è nel payload**: va emessa.

Nuovi campi per riga (fuori dalla tupla vietata `rif`/`rif_tipo`/`edizione_rara`):
```jsonc
"regione_cartuccia": "EUR",              // o null se cart_id assente
"uscite_regionali": [                     // [] se senza cart_id
  {"regione":"EU","cart_id":"LA-H-AEUCA-EUR","edizione":"Standard",
   "numero_lp":null,"stato":"rilasciata","fonte":"nswitch_db","data_lettura":"2026-10-01"}
]
```
Il `fonte` e la `data_lettura` **viaggiano con ogni voce** (regola P5: mai un numero/fatto senza provenienza).

**Comandi e numeri da CONFERMARE.**
```bash
python3 scripts/esporta.py                         # atteso: 2919 righe
python3 - <<'EOF'
import json; c=json.load(open("data/catalogo.json"))["righe"]
print("con regione_cartuccia:", sum(1 for g in c if g.get("regione_cartuccia")))   # atteso 2356
print("con uscite_regionali:", sum(1 for g in c if g.get("uscite_regionali")))     # atteso 2356
print("uscite totali:", sum(len(g.get("uscite_regionali") or []) for g in c))       # >= 3527
EOF
python3 scripts/verify.py; echo "exit=$?"          # atteso: GATE OK
```
- `con regione_cartuccia` = **2356** (i giochi con `cart_id`).
- `con uscite_regionali` = **2356**; **i 563 giochi senza `cart_id` hanno `[]`** — nessuna regione inventata
  (misurato: 563 senza `cart_id`, di cui **398** senza codice né barcode; **1** ha un `codice_gioco`
  e resta comunque fuori dalla join per `cart_id`).
- `uscite totali` ≥ **3527**: sale col join per codice base (numero esatto da **confermare** al primo run,
  perché dipende da quante uscite JP/US/… dei giochi che possediamo sono presenti in `nswitch-db`).

> **Decisione sui 563 giochi senza `cart_id` (risposta alla domanda 4 del committente).** Restano **senza
> dato regionale**, e l'app lo dice in modo neutro («Regione dell'etichetta non nota per questa scatola»),
> mai una riga vuota e mai un'invenzione. Non c'è un percorso di recupero ragionevole: il fallback per
> `codice_nintendo` copre **1** gioco, il fallback per EAN coprirebbe al massimo **17** `edizioni.codice_ean`
> (e per giunta di titoli non nostri). Il recupero vero è **estendere il censimento** r/NSCollectors a
> portare il `cart_id`, non aggirare la join con il titolo — che è la fusione che questo repo ha già pagato.

---

### Fase 2 — C: nominare la fonte per quello che è (chiude anche A)

**Perché prima.** È la correzione più piccola e a più alto valore: l'utente legge «29,90 € · eShop Nintendo»
e conclude «è il prezzo digitale». Il numero è già fisico (29,90 = `listino_fisico`); è la **parola** a
mentire. A non richiede alcun cambio di cifra.

**File**: `app/app.js` (`ETICHETTE_FONTE`), `app/app.css` non serve; `scripts/importa.py` (nome della fonte
nel DB, per coerenza P5); eventuale migrazione `0005` per `fonte.nome`.

**Rimedio.**
- `ETICHETTE_FONTE.deku_deals`: `"eShop Nintendo"` → **`"Deku Deals"`**. Misurato: `fetch_deku.py` legge il
  database di **Deku Deals** (`msrp` = digitale, `listino_card` = fisico). «Deku Deals» è la **vera
  origine**, non contiene «eShop/store/online/negozio», e **non è prescrittivo** (nomina un fatto).
- **Non** rinominare globalmente `deku_deals → "Listino cartuccia"`: la **stessa** fonte alimenta la
  statistica `minimo_negozio_oggi` («Minimo in offerta»), che è un prezzo di **negozio**. La correzione è
  **di contesto**: in **lista** la coda mostra la **natura** del numero («cartuccia», oppure l'etichetta del
  tipo per una statistica), **non** il nome generico della fonte; in **scheda** la riga resta
  `<natura> · <fonte>` e lì `<fonte>` diventa «Deku Deals».
- Allineamento DB: `importa.py` tupla `FONTI` nome `"eShop Nintendo"` → `"Deku Deals"`. La riga in
  `fonte` già scritta si corregge con una **migrazione `0005`** che dichiara `-- RISCRIVE-DATI: fonte.nome`
  (obbligo di `tests/test_migrazioni.py::test_chi_riscrive_dati_lo_dichiara`). Se il committente preferisce
  il minimo, si cambia **solo** la mappa in `app.js` (la `fonte.nome` non è letta dall'app) e si rimanda la
  coerenza DB a una migrazione dedicata.

**Test da aggiornare (mutation)**: `tests/test_ui.py::TestListaConPrezzi`
`test_le_fonti_tecniche_hanno_una_etichetta_leggibile` oggi pretende `deku_deals → "eShop Nintendo"`: va
riscritto a `"Deku Deals"`. **E** si aggiunge l'asserzione negativa (vedi §5).

**Comandi e numeri da CONFERMARE.**
```bash
python3 scripts/db.py init && python3 scripts/importa.py && python3 scripts/esporta.py
python3 scripts/build.py
python3 -m unittest discover -s tests -t . && python3 scripts/verify.py; echo "exit=$?"
grep -c "eShop Nintendo" app/app.js         # atteso: 0 (resta solo il commento/etichetta digitale "eShop")
```
- Nessuna riga di `catalogo.json` cambia (2919). Il gate resta verde: i conteggi letterali non toccati.
- `grep -c "eShop Nintendo" app/app.js` = **0**; resta **1** occorrenza legittima di `"listino eShop (edizione digitale)"`
  (l'etichetta **del listino digitale** in scheda, che è corretta perché lì il numero **è** digitale).

---

### Fase 3 — B: regione dell'etichetta (lista + scheda)

**File**: `app/app.js`, `app/style.css`, `tests/`.

**Rimedio.**
- **In lista**: badge compatto accanto a `S1/S2`, con il **codice regionale** dal `regione_cartuccia`
  esportato: `EUR` / `USA` / `JPN` (mai una bandiera: prometterebbe una lingua non garantita).
- **In scheda** (una riga sotto la piattaforma): `Etichetta europea (EUR) — la regione stampata sulla confezione`
  e, se `uscite_regionali` è non vuoto, la riga neutra `Uscite regionali: EU, AUS, JP, US` (elenco, non consiglio).
- **Mai** la parola «Italiana» / «Spagnola» (Q2). Per i 563 senza `cart_id`: nessun badge, e in scheda la
  riga «Etichetta … non nota per questa scatola».

**Test nuovo (mutation)**: §5, `test_badge_regione_*` e `test_non_si_dice_italiana`.
**Numeri da CONFERMARE**: badge presente su **2356** righe (quelle con `regione_cartuccia`); **0** righe senza.
**Suite**: verde; `test_ogni_classe_del_css_ha_un_emettitore` impone che la classe del badge (es.
`.regione`) sia **emessa** da `app.js` nel **medesimo commit**.

---

### Fase 4 — F: la «scheda della scatola»

**File**: `app/app.js`, `app/style.css`, `tests/`.

**Rimedio** (sezione `<details>` «Scheda della scatola», solo campi ad alta copertura — Q3):
1. **Edizione** — da `uscite_regionali[].edizione` (che è `edizione_info`, popolato **3527/3527** sui nostri).
   Misurato: **1136** voci non-«Standard» (Deluxe/Limited/Collectors…).
2. **Codice prodotto** — `cart_id` (es. `LA-H-AEUCA-EUR`), verificabile sullo **spine** della scatola.
3. **Uscite regionali correlate** — l'elenco della Fase 3.
4. **Numero di tiratura** (`numero_lp`) — **solo quando presente** (**257** dei nostri): `LRG #054`, `SuRG #129`.
5. **Stato** — `annunciata` quando `stato='annunciata'` (1 sui nostri, 320 nel DB completo).
6. **NON mostrare**: `verificato_da` (rumore di curatela), `publisher`/`id_pub` (l'editore è già nel catalogo),
   `titolo_regionale`, `altre_info`, e tutto `giochi.*` (≈1%).

**Test nuovo (mutation)**: §5, `test_scheda_scatola_*` e `test_campi_vuoti_non_si_mostrano`.
**Numeri da CONFERMARE**: edizione non-«Standard» su **1136** voci; `numero_lp` su **257**; `stato='annunciata'` **1**.

---

### Fase 5 — E: minimo di riferimento nella lista

**File**: `app/app.js` (`mostraLista`), `app/style.css`, `tests/`.

**Rimedio.** Seconda cifra piccola in coda alla riga (colonna destra, sotto il listino):
- **Sorgente**: minimo fra i riferimenti **acquistabili** = `minimo_negozio_oggi`, `usato_negozio`,
  `usato_mediano` — **esclusi** `permuta` e `acquisto_contanti` (Q5).
- **Accorpamento** con la soglia già esistente (**2%**, `SOGLIA_ACCORPAMENTO`): se il minimo coincide col
  listino, **non** si mostra una seconda cifra identica.
- **Etichetta onesta**: `usato_mediano` è una **mediana** → si scrive `usato`, **mai** `minimo`.
  `minimo_negozio_oggi` → `in offerta`; `usato_negozio` → `usato in negozio`.

**Numeri misurati da CONFERMARE.**
| grandezza | atteso |
|---|---|
| giochi con ≥1 minimo acquistabile | **1497** |
| minimo presente e diverso dalla testa (≥2%) → **seconda cifra mostrata** | **622** |
| minimo ~ testa (<2%) → una sola cifra | **516** |
| minimo senza cifra di testa (testa `—`) | **359** |
| chi fornisce il minimo | `minimo_negozio_oggi` **796** · `usato_negozio` **687** · `usato_mediano` **14** |

**Test nuovo (mutation)**: §5, `test_minimo_esclude_ritiro` e `test_minimo_non_ripete_il_listino`.
**Nota di riga**: a 320px la riga è già piena (`Titolo · S1 · 12,00 € / CeX Italia`). La seconda cifra va su
**riga propria** dentro la colonna destra (`display:block`), **mai** `nowrap` che allarga la pagina — è il
difetto già pagato tre volte sul suffisso delle edizioni.

---

### Fase 6 — D: rimuovere «Hai un prezzo in mano? Confronta…» (e la sua coda)

**La sorte dello storico — proposta.** Il campo `#prezzo` è l'**unica sorgente** del prezzo digitato e dello
scarto. Rimuovendolo, lo storico **non muore**: si **riduce** a quello che è sempre stato — l'elenco delle
**cartucce viste**. La voce perde i campi `prezzo`, `scarto`, `riferimento` e la forma ▲▼●; conserva
`id`, `titolo`, `piattaforma`, `ancora`, `quando`. Si aggiunge la **cifra di riferimento** (`ancora`), che
resta disponibile dal catalogo.

**Perché la chiave passa a `v2`.** `CHIAVE_STORICO = "switch-prezzi:storico:v1"` descrive un **formato che
cambia** (un campo che non esiste più). Il progetto usa già la versione di chiave esattamente per non
leggere formati vecchi dopo un cambio. Regola: **migrazione in sola lettura** — al primo avvio, se `v2` è
vuoto e `v1` è presente, si convertono le voci (tenendo `id/titolo/piattaforma/ancora/quando`, scartando
`prezzo/scarto/riferimento`) e si scrive `v2`; **`v1` non si cancella** (dato personale dell'utente).
Il test `test_ui.py::TestStorico::test_chiave_versionata` accetta già `v\d+`: si aggiorna a `v2`.

**Cosa si rimuove, esattamente (misurato nel sorgente).**
- Markup: il `<div class="confronta">` con `<label>` + `<input id="prezzo">`, e `<div id="esito-prezzo">`.
- JS: `bloccoConfronto()`, `confrontoPrezzo()`, `esitoStorico()`, `ESITO_FORMA`, `prezzoCorrente()`,
  lo stato `prezzoDigitato`/`prezzoDi`/`giocoCorrente`, il delegato `#risultato` su `input` (righe ~1008-1019),
  e il ramo `scarto/riferimento/prezzo` di `registraStorico`. La firma `renderRisultato(g, prezzo, registra)`
  si semplifica a `renderRisultato(g, registra)`; `risolviCodice(..., prezzo)` perde il terzo parametro.
- CSS: `.confronto-riga`, `.confronta`, `#prezzo` (+ `::placeholder`, `:focus`), `.delta`, `.numeri`,
  `.minimo-in-coda` **no** (vivo), `.esito` (dello storico — muore con la forma), `.legenda-esito`.
  `test_ui.py::TestNessunCssMorto::test_ogni_classe_del_css_ha_un_emettitore` **fallisce** se resta una sola
  classe senza emettitore: la pulizia CSS va nello **stesso commit**.

**Cosa NON si tocca.** `riferimentiPrezzo()`, `fonteLeggibile()`, `fonteListino()`, `importo()`,
`dataBreve()`, `dataLettura()` — la lista dei riferimenti in scheda **resta**.
E le due `const` `TOLLERANZA` / `SOGLIA_EUR`: il gate le esige con conteggio **1**; restano documentate come
contratto dei dati (`ANCORE.tolleranza` / `.soglia_eur`). **Se il coordinatore decide di eliminarle**,
`verify.py` va aggiornato **nello stesso commit** (Q7) — non è un'opzione silenziosa.

**Test da riscrivere (enumerazione misurata: 33 asserzioni in 3 file).**
- `tests/test_ui.py`: `TestContrattoDom.ID_GENERATI` (`"prezzo","esito-prezzo"`),
  `test_prezzo_non_piu_nel_template`, `test_nessun_accesso_diretto_al_campo_prezzo`,
  `test_prezzo_corrente_legge_lo_stato_non_il_dom`; `TestCssValido.test_selettori_essenziali_presenti` (`#prezzo`);
  `TestOrdineDellaScheda.test_riferimenti_prima_del_campo_confronto`; `TestStoricoLeggibile`
  (`test_lo_storico_salva_il_prezzo_digitato`, `test_lo_storico_salva_lo_scarto_percentuale_firmato`,
  `test_l_esito_ha_una_forma_oltre_al_colore`, `test_l_esito_mostra_il_riferimento`,
  `test_nessun_testo_prescrittivo_nello_storico` — che pinna `js.count("non disponibile") == 2`: **ricontare**).
- `tests/test_ui_revisione.py`: l'intera classe `TestIlPrezzoNonColaSulGiocoSuccessivo` (3 metodi).
- `tests/test_riferimenti.py`: `TestVerdettoNeutro`, `TestConfrontoSempreVivo`, `TestConfrontoSenzaRipetizioni`
  (testano `confrontoPrezzo`/`bloccoConfronto`, rimossi). `TestRiferimentiBase`, `TestControlloDelTono`,
  `TestDirezioneDelPrezzo`, `TestAccorpaMinimo` **restano**.

**Regola del lotto.** Ogni asserzione rimossa è **sostituita** da un'asserzione del **nuovo** contratto (o
cancellata con una riga di motivazione nel docstring). Il criterio è: *se il rimedio fosse annullato, il
test tornerebbe rosso*.

**Comandi e numeri da CONFERMARE.**
```bash
python3 scripts/build.py
python3 -m unittest discover -s tests -t . && python3 scripts/verify.py; echo "exit=$?"
grep -c 'id="prezzo"' app/app.js        # atteso 0
grep -c "bloccoConfronto\|confrontoPrezzo\|esitoStorico\|prezzoDigitato" app/app.js   # atteso 0
grep -c "confronto-riga\|\.confronta" app/style.css                                   # atteso 0
```
- `2919` righe invariate; gate **OK**; suite **OK** (numero di test **confermato**, più basso del picco
  perché alcune classi si accorciano: il totale è la nuova baseline registrata).
- `verify.py` continua a stampare `const TOLLERANZA`/`SOGLIA_EUR` = 1 (le const restano).

---

### Fase 7 — `--acc` e i token (cosmetico)

**Che cos'è `--acc`.** Misurato: `app/style.css` riga 7, `--acc: #b3000d` — la **variabile del colore
dell'azione primaria** (il pulsante «Scansiona»). Il nome è opaco e ambiguo (`acc` si legge «accento» o
«accessibility»): è l'unico token del design-system con un'abbreviazione non semantica. Gli altri sono
parlanti: `--sfondo`, `--superficie`, `--testo`, `--tenue`, `--bordo-forte`, `--tocco`.

**Rimedio.** Rinominare `--acc` → **`--azione`** (coerente col vocabolario italiano degli altri token),
in `:root`, in `#azioni button:first-child` (riga 64), in `#azioni-foto button:first-child` (riga 159) e nei
commenti. **Aggiornare `tests/test_ui_revisione.py`** (riga 149: `re.search(r"--acc:\s*(#…)")`) al nuovo nome,
e **riverificare il contrasto** del pulsante (`#eef2f6` su `#b3000d` = **6,39:1**, minimo 4,5:1). Il valore
**non cambia**: è un cambio di **nome**, non di colore.

**Numeri da CONFERMARE.** `grep -c '\-\-acc' app/style.css` = **0**; contrasto `≥ 4,5:1` (il test lo calcola
dal CSS reale). **Perché è cosmetico e non bloccante**: non cambia un pixel; va isolato per non sporcare il
diff delle fasi sostanziali, ed è l'ultimo lotto prima della pubblicazione.

> **Nota di merito sulla domanda «cosa fare di `--acc`/token»**: la risposta è «dare un nome semantico e
> tenere il **sistema** di token come contratto». Il design-system della app ha già una scala di token
> coerente; l'unico fuori-scala è `--acc`. Nessun token nuovo va introdotto per le fasi precedenti oltre a
> quelli strettamente emessi (classe del badge in F3): `test_ogni_classe_del_css_ha_un_emettitore` impedisce
> token orfani.

---

### Fase 8 — Build, bump di `app/sw.js`, pubblicazione

**L'ordine del bump (risposta alla domanda 8 del committente).**
1. **Ultimo build**: `python3 scripts/build.py` (riscrive `app/index.html` col payload finale).
2. **Gate finale**: `python3 scripts/verify.py` → `GATE OK`, `exit=0`.
3. **Suite finale**: `python3 -m unittest discover -s tests -t .` → `OK`; si **registra** il numero.
4. **Idempotenza**: `python3 scripts/build.py && sha256sum app/index.html` due volte → **stesse** impronte.
5. **Ora, e solo ora, il bump**: `app/sw.js` `const CACHE = "switch-prezzi-v19"` → **`v20`**. Un **unico**
   bump per tutta la revisione (ogni bump invalida la cache di **ogni** client: bump multipli sono costosi e
   inutili).
6. `python3 -m unittest tests.test_ui` (verifica che gli asset di `sw.js` esistano) e gate di nuovo.
7. Commit finale e push.

**Perché non prima.** `sw.js` precachea `index.html`, `app.js`, `style.css`: bumpare prima dell'ultima build
farebbe installare a un client la coppia «nome-cache nuovo + asset vecchio» — cioè una cache che sembra
fresca e serve codice vecchio. È il gemello del difetto WAL già pagato: un file dice «aggiornato» mentre il
contenuto è indietro.

**Numeri da CONFERMARE.** `search_files "switch-prezzi-v20" path=app/sw.js` → **1**; `switch-prezzi-v19` → **0**.
Peso totale servito < 100 MB (il build lo stampa: oggi ~3 MB).

---

## 5 · Test nuovi, ognuno con l'asserzione che deve FALLIRE se il rimedio è rimosso (mutation)

Convenzione: nome · cosa asserisce · **mutazione** che lo fa cadere.

**Dato (F1)**
1. `test_uscita_regionale_copre_ogni_cart_id` — `SELECT count(DISTINCT cart_id) FROM uscita_regionale` = **2355**.
   *Mutazione*: filtrare male il fetcher → il conteggio scende → rosso.
2. `test_ogni_uscita_porta_la_provenienza` — ogni riga ha `fonte='nswitch_db'` e `data_lettura` non nullo.
   *Mutazione*: `INSERT` senza `fonte` → rosso.
3. `test_nessuna_riga_persa_nel_join` — `uscita_regionale` = **3527** (chiave naturale nella PK).
   *Mutazione*: PK senza `chiave_naturale` → 3523 → rosso.
4. `test_giochi_senza_cart_id_non_inventano_regione` — i **563** giochi senza `cart_id` esportano
   `uscite_regionali == []` e `regione_cartuccia is None`.
   *Mutazione*: fallback per titolo → compaiono regioni inventate → rosso.

**B (F3)**
5. `test_badge_regione_emesso_per_ogni_cart_id` — ogni riga con `regione_cartuccia` produce il badge in lista.
   *Mutazione*: rimuovere il badge dal render → rosso.
6. `test_non_si_dice_italiana` — `"Italiana"`/`"italiana"`/`"Spagnola"` **assenti** da `app.js`, e nessun
   `"IT"` come etichetta di regione.
   *Mutazione*: scrivere «Italiana» per un `EUR` → rosso.

**F (F4)**
7. `test_scheda_scatola_mostra_edizione_e_codice` — la scheda emette `edizione` (da `uscite_regionali`) e il
   `cart_id`. *Mutazione*: togliere il blocco → rosso.
8. `test_campi_vuoti_non_si_mostrano` — un gioco con sola edizione «Standard» e `numero_lp:null` **non**
   rende la riga numero_lp. *Mutazione*: renderizzare sempre → rosso.
9. `test_stato_annunciata_dichiarato` — `stato='annunciata'` produce la dicitura; `'rilasciata'` no.
   *Mutazione*: ignorare `stato` → rosso.

**E (F5)**
10. `test_minimo_esclude_ritiro` — con `acquisto_contanti` più basso di tutto, la cifra mostrata è la più
    bassa **acquistabile** (non 11,00 €).
    *Mutazione*: includere `permuta`/`acquisto_contanti` → rosso.
11. `test_minimo_etichettato_onesto` — `usato_mediano` → resa con `usato`, mai `minimo`.
    *Mutazione*: scrivere «minimo» per una mediana → rosso.
12. `test_minimo_non_ripete_il_listino` — minimo entro il **2%** dalla testa → **una sola** cifra.
    *Mutazione*: togliere la soglia → due cifre identiche → rosso.

**C (F2)**
13. `test_la_fonte_non_dice_eshop` — nessun valore di `ETICHETTE_FONTE` contiene `eShop`/`store`/`online`/`shop`.
    *Mutazione*: ripristinare «eShop Nintendo» → rosso.
14. `test_deku_deals_si_chiama_deku_deals` — la mappa rende `deku_deals` → «Deku Deals».
    *Mutazione*: tornare al nome vecchio → rosso.

**D (F6)**
15. `test_il_campo_prezzo_non_esiste_piu` — `assertNotIn('id="prezzo"', js)` e
    `assertNotIn("function bloccoConfronto", js)`. *Mutazione*: reintrodurre il campo → rosso.
16. `test_lo_storico_non_salva_piu_lo_scarto` — `registraStorico` non scrive `scarto`/`prezzo`/`riferimento`.
    *Mutazione*: rimetterli → rosso.
17. `test_chiave_storico_v2_e_migrazione_in_lettura` — la chiave è `…:storico:v2` e al primo avvio le voci
    `v1` vengono convertite senza `scarto`. *Mutazione*: lasciare `v1` → rosso.
18. `test_nessun_css_orfano_dopo_la_rimozione` — riuso di
    `TestNessunCssMorto.test_ogni_classe_del_css_ha_un_emettitore`. *Mutazione*: lasciare `.confronto-riga` → rosso.
19. `test_la_scheda_apre_e_chiude_senza_il_campo` — la scheda si apre, mostra i riferimenti e si chiude
    (nessun `TypeError` su `#prezzo` assente). *Mutazione*: lasciare un accesso a `prezzoDigitato` → rosso.

**Token (F7)**
20. `test_token_acc_rinominato` — `--acc` assente, `--azione` presente, contrasto `≥ 4,5:1` calcolato dal CSS.
    *Mutazione*: ripristinare `--acc` → rosso.

---

## 6 · Domande aperte da girare all'utente (massimo 3, solo quelle che cambiano il progetto)

1. **D — la sorte dello storico.** L'utente ha chiesto di **rimuovere** il campo. Il codice mostra che quel
   campo è l'**unica** sorgente del prezzo digitato e dello scarto: senza, lo storico perde prezzo, scarto e
   forma ▲▼● e resta un elenco di cartucce viste. **Confermi la rimozione piena** (storico = solo elenco,
   perdita accettata e dichiarata) **oppure** la variante «togli la domanda, non il gesto» (campo declassato
   dietro un tocco, storico intatto)? *Cambia il progetto: è la funzione che rende l'app unica in fiera.*

2. **A/C — la cifra di testa per i 359 giochi non-listino.** Misurato: **359** giochi (11 con solo listino
   digitale, 348 con sola statistica di negozio) non hanno un listino fisico e mostrano come cifra di testa
   qualcosa d'altro. **Preferisci** che la cifra di testa sia **sempre un listino** (e per quei 359 resta `—`),
   **oppure** che sia ammessa una statistica **nominata** («usato in negozio · 12,00 €», «in offerta · …»)?
   *Cambia il primo read del 12% del catalogo.*

3. **C — il nome della fonte.** Oggi la mappa rende `deku_deals` → «eShop Nintendo», che su un prezzo di
   cartuccia suona digitale (è la radice di A e C). Le due alternative difendibili sono **«Deku Deals»**
   (nomina la **vera origine**; nessuna parola «store/eShop») e **«Listino cartuccia»** (nomina la **natura**
   del numero). La prima è più veritiera e resta corretta anche per la statistica «Minimo in offerta» che
   viene dalla stessa fonte; la seconda è più intuitiva ma richiede di gestire il contesto.
   *Quale delle due?*

---

## 7 · Criterio di accettazione finale

- [ ] `python3 -m unittest discover -s tests -t .` → **OK** (numeri registrati per lotto).
- [ ] `python3 scripts/verify.py` → **GATE OK**, `exit=0`.
- [ ] `data/catalogo.json` = **2919** righe; `regione_cartuccia`/`uscite_regionali` su **2356**; i **563**
      senza `cart_id` con `[]` e nessuna regione inventata.
- [ ] `db/catalogo.sqlite` `user_version` = **4**; `uscita_regionale` = **3527**, provenienza `nswitch_db` su tutte.
- [ ] Vocabolario bandito assente (test sul sorgente, commenti inclusi); `"eShop Nintendo"` = 0 in `app.js`.
- [ ] `id="prezzo"` = 0, `bloccoConfronto`/`confrontoPrezzo`/`esitoStorico` = 0 in `app.js`; nessun CSS orfano.
- [ ] `--acc` = 0, `--azione` presente, contrasto pulsante ≥ 4,5:1.
- [ ] `app/sw.js` = `switch-prezzi-v20`, bump **unico** dopo l'ultima build.
- [ ] Build idempotente (due `sha256` uguali).

---

## Addendum del coordinatore — verifica indipendente dei numeri del piano

Il team ha prodotto 3 report. I numeri che **cambiano il progetto** li ho rimisurati io sul payload
servito e su `nswitch-db`; qui sotto lo stato di ciascuno. Dove il mio numero **diverge** da quello
del certifier, vale il mio (e la divergenza è spiegata).

### CONFERMATI (rimisurati)

| affermazione | esito | misura mia |
|---|---|---|
| A: la cifra di testa di Minecraft È il `listino_fisico` | **confermato** | `ancora=29.9`, `listini=[digitale 29.99, fisico 29.9]` → è il fisico |
| C: cifre di testa non-fisiche | **confermato** | 1138 listino fisico · 1422 «—» · **348 statistica** · **11 listino digitale unico** |
| B: uscite IT in nswitch-db | **confermato** | **0** (EU 2905, US 2498, JP 2137, AUS 1190, CHT 852, KOR 713, ASI 534, CHN 14) |
| B: suffissi dei nostri `cart_id` | **confermato** | EUR 2311 · EUR1 33 · USA 10 · EUR2 1 · EUR3 1 → **nessun IT** |
| D: il campo è l'unica fonte del prezzo nello storico | **confermato** | `prezzoDigitato` letto in `registraStorico` (r.80/351) e in `render`, scritto SOLO da `#prezzo` (r.1011) |
| F: `giochi` quasi vuoto, `uscite` popolato | **confermato** | `giochi`: multiplayer_online 100% ma descrizione/giocatori/dimensioni/lingua **1%**; `uscite`: cart_id **87%**, edizione_info **96%**, stato **100%**, numero_lp **6%** |
| F: nswitch-db NON ha barcode | **confermato** | 30 tabelle, **nessuna** con barcode/ean; `edizioni.codice_ean` = 17 righe → **l'EAN resta il nostro** (919) |
| F5: coda della riga | **confermato** | seconda cifra mostrata **622** · accorpata <2% **516** |
| join `cart_id` | **confermato** | nostri con cart_id **2356**, senza **563** |

### CORRETTO (un numero del certifier era tarato diversamente — e cambia il rimedio)

**E — «minimo > listino in 5 casi»: il mio numero è 0, e la differenza conta.**

Il certifier confrontava il minimo con un termine che per alcuni giochi non è il listino. Il
confronto corretto è **minimo dei prezzi d'acquisto vs `ancora`, sui soli 1138 giochi che hanno
entrambi**:

```
minimo > listino :   0   ← nessun caso fuorviante
minimo = listino : 513
minimo < listino : 625
```

Quindi **la paura del certifier («un minimo più alto del listino sarebbe fuorviante») NON si
verifica** sui giochi confrontabili. Ma **il suo allarme vero resta, in un'altra forma**, e il mio
numero lo conferma:

```
su 350 giochi (quelli SENZA listino) il minimo dei prezzi d'acquisto è MAGGIORE
della statistica che l'app mostrerebbe come cifra di testa
es. 1971 Project Helios: testa 6,00 (statistica) · "minimo" 12,00 → il minimo sembra peggio della testa
```

E soprattutto: **il minimo su TUTTE le statistiche sarebbe un prezzo di RITIRO in 752 giochi su
1497 (50%)** — cioè ciò che il negozio *paga a te*, non ciò che paghi. Per Minecraft il «minimo»
sarebbe **11,00 € (acquisto_contanti)**, −63% sul listino: un numero che non è un prezzo di vendita.

**Rimedio corretto di E (vincolante):** la seconda cifra in coda è il minimo dei **soli prezzi di
acquisto** (`minimo_negozio_oggi`, `usato_negozio`, `usato_mediano`), **esclusi** `permuta` e
`acquisto_contanti`; nominata con la sua natura («minimo in negozio · 22,00 €»); e quando il minimo
d'acquisto è **maggiore** della cifra di testa (350 giochi), **non si mostrano entrambi come
confronto** — è un confronto che non regge.

### RAGIONE DEL TUTTO — la domanda A è un no-op sul prezzo

La richiesta dell'utente («definire una variabile Prezzo del gioco fisico… il prezzo eShop non
dovrebbe essere mostrato per primo») **è già soddisfatta**: la variabile esiste (`listino_fisico`) ed
è già la cifra di testa. Il difetto è **solo l'etichetta della fonte**. Quindi A e C sono la stessa
correzione, e va fatta **una volta sola** (Fase 2).

---

## 8 · DECISIONI DELL'UTENTE (vincolanti — sostituiscono le domande aperte)

Le 3 domande aperte del §6 sono state **decise dall'utente**. Queste scelte vincono su ogni altra
indicazione dei report e vanno applicate come scritte.

### DEC-1 — D: rimozione PIENA del confronto

> «Rimuovi tutto — campo + confronto + scarto nello storico, dichiarando la perdita»

Si rimuovono: il blocco `#prezzo` / «Hai un prezzo in mano? Confronta…», `bloccoConfronto()`,
`confrontoPrezzo()`, `esitoStorico()`, `ESITO_FORMA`, `prezzoCorrente`, lo stato
`prezzoDigitato` / `prezzoDi` / `giocoCorrente`, e il CSS relativo. Lo **storico** perde il prezzo
digitato e lo scarto: resta l'elenco delle **cartucce viste** con la cifra di riferimento, chiave
`switch-prezzi:storico:v2`, migrazione in sola lettura da `v1` (che NON si cancella).
La perdita è **dichiarata** nei test, non mascherata.

**Verificato ora:** `TOLLERANZA` e `SOGLIA_EUR` hanno **1 sola occorrenza** in `app.js` (solo la
`const`, righe 4-5): erano già inutilizzate da quando è stata eliminata `verdetto()` e il gate le
esige come **contratto documentato** dei dati (`ANCORE.tolleranza` / `.soglia_eur`). **La rimozione
di DEC-1 NON le orfana e NON richiede di toccare il gate.**

### DEC-2 — A/C: la cifra di testa è SOLO il listino fisico

> «Solo listino fisico — quei 359 mostrano "—"»

Nella **lista** la cifra di testa è `ancora` (media dei soli `listino_fisico`). I **359 giochi**
senza listino fisico (11 con solo listino digitale + 348 con sola statistica di negozio) mostrano
**«—»**: nessuna statistica sale in testa. Effetto misurato: le cifre di testa non-fisiche passano
da 359 a **0**; i giochi con «—» passano da 1422 (48,7%) a **1781 (61,0%)**.

Questo **chiude anche la "seconda via"** rilevata dal certifier: nessuna statistica e nessun listino
digitale può più comparire come cifra di testa.

### DEC-3 — C: etichetta unica «Listino cartuccia»

> «"Listino cartuccia" come etichetta unica in lista e scheda»

L'etichetta della voce di listino **fisico** è, in lista e in scheda, **«Listino cartuccia»**.
`sotto` smette di mostrare il nome dello strumento («eShop Nintendo»): la parola sparisce.
Coerenza da rispettare: le **altre** voci mantengono l'etichetta della loro **natura** (il listino
digitale resta «Listino digitale», le statistiche «Usato in negozio» / «Usato fra privati» /
«Minimo in offerta»): «Listino cartuccia» non si applica a un numero che non è di cartuccia.

---

## 9 · Contratto di accettazione finale

1. `python3 -m unittest discover -s tests -t .` → verde (i test di DEC-1 riscritti dichiarano la perdita)
2. `python3 scripts/verify.py` → GATE OK (conteggi letterali **invariati**: `TOLLERANZA`, `SOGLIA_EUR` restano 1)
3. Vocabolario bandito **assente** da `app.js` E dal DOM reso (i 13 termini)
4. Nessuna cifra di testa non-fisica: **0** su 2919
5. «eShop Nintendo» **0 occorrenze** servite al client
6. Regione dell'etichetta presente per i **2356** giochi con `cart_id`; i **563** senza la dichiarano assente (mai inventata)
7. Offline: nessuna risorsa esterna nuova; l'app serve da `file://` e da cache
8. Idempotenza: doppio build → **stesso sha256**; un **solo** bump di `app/sw.js`

---

## 10 · STATO DELLE FASI (aggiornato a ogni chiusura)

| fase | stato | commit | esito misurato |
|---|---|---|---|
| **F0** congelamento | **fatto** | — | 343 test, gate OK, user_version 3 |
| F1a dato nel DB (`nswitch-db`) | da fare | — | — |
| F1b export dei campi regione | da fare | — | — |
| **F2** DEC-3 etichetta + DEC-2 cifra | **fatto** | `14d8437`, `02b8260` | 353 test · cifre di testa non-fisiche **359 → 0** · «eShop Nintendo» **0** stringhe mostrabili · «Deku Deals» in scheda |
| F3 regione dell'etichetta | da fare | — | — |
| F4 scheda della scatola | da fare | — | — |
| F5 minimo di riferimento in lista | da fare | — | — |
| **F6** DEC-1 rimozione confronto | **fatto** | `6a3fd63` | 341 test · campo/confronto/scarto rimossi · storico v2 · cache v20 |
| F7 `--acc` → `--azione` | da fare | — | — |
| F8 build + bump + push | parziale | — | fatto per F2 e F6 (una build e un bump ciascuna) |

### Due scoperte durante F2, da non perdere

**1. `db.py` non verifica che la catena delle migrazioni sia continua.** `versione_attesa()` e'
`len(migrazioni_disponibili())` e `init()` indicizza la lista con `v`: con un buco
(`0001,0002,0003,0005`) il DB a `user_version=3` riceve `migrazioni[3]`, cioe' la **0005** — la
migrazione **sbagliata** — e `user_version` avanza di 1 lo stesso. Silenzioso. La mia `0005`
saltava la `0004` ed e' stata rinumerata a `0004_fonte_deku_deals.sql`. Il test
`test_la_catena_non_ha_buchi` e' la difesa, ma **non copre** il caso `0001..0004` + `0006`
(l'attesa e' `len()`, uguale in entrambi i casi): da irrobustire.

**2. «359 cifre di testa non-fisiche» e' chiuso in F2, non in F5.** DEC-2 ha reso la cifra di testa
un `listino_fisico` o `—`, quindi i 348 giochi con sola statistica e gli 11 con solo listino
digitale mostrano ora `—` (1781 in totale). F5 (il minimo di riferimento in coda) resta da fare,
ma **non** e' cio' che impediva a una statistica di salire in testa.

### Cosa resta aperto dopo F2 (onesto)

- Le cifre di testa non-fisiche sono a 0, ma i **1781 giochi con `—`** sono quasi due terzi del
  catalogo: chi cerca uno di quelli non ha alcuna cifra. E' il residuo piu' grande e riguarda la
  **copertura dei dati** (F1 non lo risolve: la regione non e' un prezzo).
- «Deku Deals» compare in scheda accanto a «Listino cartuccia»: e' la scelta dell'utente
  (DEC-3), ma **non e' ancora stato verificato con lui** che il nome della fonte sia cio' che
  vuole vedere li' — l'alternativa sarebbe mostrare solo la natura anche in scheda.

### F1a, F1b, F2, F3, F6 — CHIUSE (aggiornamento)

| fase | stato | commit | esito |
|---|---|---|---|
| F0 congelamento | fatto | — | 343 test, gate, v3 |
| **F1a** dato nel DB | **fatto** | `6909561` | `uscita_regionale` 9463, join 2355/2355 |
| **F1b** export dei campi | **fatto** | `6909561` | 2356 con regione, 2356 con uscite, 563 dichiarati |
| **F2** DEC-3 + DEC-2 | **fatto** | `14d8437`,`02b8260` | cifre non-fisiche 359→0 |
| **F3** regione dell'etichetta | **fatto** | `6909561`,`bd0bc49` | badge condizionale + scheda «La scatola» |
| F4 scheda della scatola (edizione/publisher/LP) | **parziale** | `bd0bc49` | la sezione «La scatola» esiste con la sola regione |
| F5 minimo di riferimento in lista | da fare | — | — |
| **F6** DEC-1 rimozione confronto | **fatto** | `6a3fd63` | storico v2 |
| **giro 7** griglia dello storico | **fatto** | `70bd4b7` | regressione mia di DEC-1 |
| F7 `--acc` → `--azione` | da fare | — | cosmetico |
| F8 build/bump/push | continuo | — | un bump per ogni fase che cambia l'app |

**Ordine cambiato rispetto al piano, e perche':** il piano dava la `0004` a F1a, ma la `0004` era gia'
stata usata per la fonte Deku (F2). Questa e' quindi la **`0005_uscita_regionale.sql`**. E' anche la
dimostrazione concreta del difetto di `db.py`: con un buco nella catena `init()` applica la migrazione
**sbagliata** in silenzio.

**Cosa resta del piano per F4**: il piano prevedeva edizione, publisher, `numero_lp` e le uscite correlate
nella «scheda della scatola». F3 ne ha fatta la **regione** (la parte che l'utente ha chiesto); i campi
`edizione`/`numero_lp` sono nel payload (`uscite_regionali[].edizione`, `.numero_lp`) e aspettano la loro
presentazione.

**Residuo onesto dopo F3**: `uscite_regionali` viaggia nel payload (**5633 voci, ~1,5 MB su 4,9**) ma la
scheda ne mostra **solo la propria regione**. Le varianti `-JPN`/`-USA` sono nel dato e non a schermo: o
si presentano in F4, o il campo va alleggerito. Non lasciarlo in mezzo.

### F4 — CHIUSA

| | |
|---|---|
| **stato** | fatto, commit `15d23d5` |
| **cosa** | `<details>` «Scheda della scatola»: una riga per **regione** con edizione, data di uscita, tiratura e stato |
| **numeri** | 5633 uscite · 1614 non-«Standard» · 300 con tiratura · 1 annunciata · 12 giochi con rilasci multipli |
| **test** | 16 nuovi, 3 dei quali **eseguono** `bloccoScatola` con Node · 5 controprove, tutte catturate |
| **residuo dichiarato** | **chiuso**: `uscite_regionali` non è più «nel payload ma non a schermo» |

**Tre correzioni al piano, misurate:**
1. i numeri (1136 / 257) erano tarati sull'import **filtrato**: con la fonte intera sono **1614 / 300**;
2. la **data di uscita** non era prevista, ed è necessaria: senza, 24 righe su 12 giochi sono identiche
   a schermo (5533 → 5598 distinte); non erano errori, sono **rilasci diversi** dello stesso codice;
3. `publisher` non si mostra: in 0 righe del payload è presente (dopo il filtro della fonte) e l'editore
   è **già** in scheda — l'avrei mostrato due volte.

**Cosa resta del piano:** F5 (minimo di riferimento in lista), F7 (`--acc` → `--azione`, cosmetico).
F8 è continuo: una build e un bump per ogni fase che cambia l'app (ora `sw.js` **v24**).

### F5 — CHIUSA

| | |
|---|---|
| **stato** | fatto, commit `6c55e86` |
| **cosa** | seconda cifra in coda alla riga: il minimo fra i soli prezzi d'acquisto |
| **numeri** | 1497 con un minimo · 622 con la seconda cifra · 516 accorpati · 359 testa «—» · 0 minimi sopra il listino |
| **test** | 12 nuovi, 6 **eseguono** `minimoAcquistabile` con Node · 5 controprove, tutte catturate |
| **misura a 320px** | voce 65 → **86px** (dopo tre misure), 9 voci per schermo, 0 sbordamenti |

**La correzione che ha richiesto tre misure.** La prima versione faceva crescere la voce a **99px** (da 65),
perché la colonna destra arrivava a **4 righe** di testo (cifra, natura, minimo, natura) e il titolo
scendeva a 135px. Accorciare le etichette non è bastato (invariato); mettere la **natura del minimo in
linea** con la cifra ha portato a 86px. **Verificato che il titolo a 135px NON è una regressione di F5:**
misurato anche con F5 disattivato, era 135px. F5 aggiunge **+18px per voce** e non tocca il titolo.

**Un difetto mio trovato dalla suite:** F5 ha rotto l'helper di `test_cifra_di_testa.py` (il test di DEC-2),
che estrae una **finestra** del sorgente ed esegue con Node: la coda ha cominciato a chiamare
`minimoAcquistabile(g)` e lo script è morto con `ReferenceError`. Corretto estraendo le **dipendenze vere**
(`_definizioni_coda`) invece di inseguire la riga mancante.

**Resta F7** (`--acc` → `--azione`, cosmetico). F8 è continuo: `sw.js` ora **v25**.

### F7 — CHIUSA. Il piano e' FINITO.

| | |
|---|---|
| **stato** | fatto, commit `a5a196d` |
| **cosa** | `--acc` → `--azione`: cambio di NOME, non di colore (`#b3000d` invariato, 6,39:1) |
| **punti toccati** | 7 in `style.css` (definizione + 2 regole + 3 commenti) + **2** test |
| **test** | 3 nuovi di difesa · 2 controprove catturate (rinomina a metà, colore riportato) |

**Due correzioni al piano:** citava **un** test da aggiornare e sono **due**
(`test_ui_revisione.py:150` **e** `test_layout.py:210`); e diceva «l'ultimo lotto prima
della pubblicazione» — premessa **decaduta**, le fasi sostanziali erano già live.

**Il bump serviva**, anche se `--acc` non compare in `index.html`: `style.css` è nella lista
`ASSET` di `sw.js`. Verificato, non dedotto.

---

## 11 · Riassunto: tutte le fasi chiuse

| fase | commit | esito |
|---|---|---|
| F0 congelamento | — | baseline |
| F1a/F1b dato regionale | `6909561` | `uscita_regionale` 9463 · 2356 con regione |
| F2 DEC-3 + DEC-2 | `14d8437`,`02b8260` | cifre di testa non-fisiche 359 → **0** |
| F3 regione dell'etichetta | `bd0bc49` | badge condizionale + sezione «La scatola» |
| F4 scheda della scatola | `15d23d5` | per regione, con la data che distingue i rilasci |
| F5 minimo in lista | `6c55e86` | 622 righe con la seconda cifra, 0 sopra il listino |
| F6 DEC-1 rimozione confronto | `6a3fd63` | storico v2, perdita dichiarata nei test |
| **giro 7** griglia storico | `70bd4b7` | regressione mia di DEC-1 |
| F7 `--acc` → `--azione` | `a5a196d` | ultima abbreviazione opaca rimossa |

**Totale: 392 test, GATE OK, `sw.js` v26, DB `user_version` 5.**

**Aperto, dichiarato, non dimenticato:** i **5003 cart_id** che l'Excel ha e il catalogo no
(varianti USA/JPN/KOR/ASI/CHT/AUS per il 95,6%), con la separazione del foglio **CIAB**
(453 righe di scatole senza cartuccia) da gestire prima di qualunque import; e i **1781
giochi** con cifra di testa «—», che è un fatto di copertura dei dati.

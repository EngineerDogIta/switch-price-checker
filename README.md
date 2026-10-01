# switch-price-checker

Web app offline per verificare se il prezzo di un gioco **Nintendo Switch / Switch 2 fisico** è gonfiato.

Si legge il codice a barre dal retro della scatola con la fotocamera del telefono — o si cerca il titolo —
e l'app risponde subito con *sovrapprezzato*, *in linea* o *affare* rispetto al prezzo di riferimento del
gioco, mostrando accanto a ogni numero la sua fonte e la sua data.

L'app è una singola pagina statica, non richiede server né connessione: dopo la prima apertura funziona
completamente offline.

---

## Come funziona il verdetto

Il confronto avviene con **una sola** grandezza: la **media dei listini** disponibili per quel gioco
(listino eShop digitale e listino cartuccia). Non esiste una scala di priorità che giudichi un gioco
contro un listino e un altro contro un prezzo usato: **il metro è lo stesso per tutti i giochi**.

| Soglia | Valore | Motivazione |
|---|---|---|
| Tolleranza | **±15%** | a ±10%, 341 giochi su 1142 (29,9%) venduti *al prezzo di listino della cartuccia* verrebbero letti "sovrapprezzato"; a ±15% sono 295 (25,8%) |
| Scarto minimo | **5 €** | +15% su un gioco da 20 € sono 3 € di rumore, non un segnale |
| Riferimento incerto | dispersione **> 20%** | quando i due listini divergono molto l'app lo dichiara, invece di fingere precisione |

Le altre quantità (minimo in negozio oggi, usato mediano) vengono mostrate con la loro etichetta ma **non
sono mai usate come riferimento**. Le soglie vivono nella tabella `costante` di `db/catalogo.sqlite`, fuori
dal codice.

---

## Lettura dei codici

| Codice | Comportamento |
|---|---|
| **EAN-13** | è il formato del retro della scatola: cerca il gioco; se non è presente lo dichiara |
| **UPC-A** | è un EAN-13 con lo `0` davanti: viene normalizzato prima della ricerca |
| **QR code** | non è un codice prodotto: se contiene un EAN lo usa, altrimenti mostra il testo e passa alla ricerca per titolo |
| **EAN-8 / UPC-E** | non sono codici di prodotto: l'app lo dichiara invece di indovinare |
| altri formati | dichiarati come non gestiti |

La lettura procede per livelli, dal più economico: indice esatto → frame intero → ritaglio centrale
ingrandito → ricerca per titolo → **foto con ritaglio ×3**. La foto è l'ultima risorsa, non la prima.
La risoluzione **non indovina mai**: se non c'è un EAN, lo dice.

---

## Limiti noti

1. **Il codice a barre copre il 31,5% del catalogo** (919 giochi su 2919). Non esiste, al 2026-09-30, alcun
   dataset aperto che associ un barcode a un gioco: `titledb`, `NX-DB`, `nswdb`, `switchbrew` e No-Intro
   contengono title ID e seriali `LA-H-...` ma **zero EAN**. La ricerca per titolo resta quindi la
   funzione principale; la scansione è una scorciatoia.
2. **Un codice piccolo o sfocato può non essere leggibile su iPhone.** Safari iOS non espone
   `BarcodeDetector`: si usa un decoder WebAssembly locale, con i livelli di ritaglio descritti sopra.
   È una mitigazione, non una garanzia.
3. **Il 49% dei giochi non ha alcun riferimento di prezzo** (1422 su 2919), e il 61% non ha un listino
   (1770 su 2919). Per quelli l'app lo dichiara e non inventa un numero. Dei 211 giochi il cui listino è
   presente in `data/fonti/deku.json` senza entrare nel catalogo, **202 sono assenti dal catalogo**: la fonte
   copre edizioni che non abbiamo, non giochi che abbiamo perso. I 9 rimanenti sono chiusi (vedi sotto).
4. **Il listino eShop è il listino dell'edizione digitale**, non della cartuccia. La media lo combina
   con il listino cartuccia proprio per non dipendere da una sola delle due.
5. **Nessun valore di mercato collezionistico** (PriceCharting, WATA/VGA): l'API è a pagamento.
6. **I dati non sono live**: ogni prezzo riporta la propria `data_lettura`.
7. **`usato_mediano` è pubblicato solo con almeno 3 comparabili**: sotto quella soglia non sarebbe un dato.

---

## Requisiti

- **Python 3.9** o superiore, **solo libreria standard** (nessuna dipendenza da installare)
- Un browser moderno; per la lettura dei codici serve HTTPS (o `localhost`), perché la fotocamera e i
  service worker non sono disponibili su altre origini

---

## Uso

**Consultazione.** Apri `app/index.html` con un doppio clic: funziona anche da `file://`, senza server.
L'app pubblicata online è la stessa pagina servita via HTTPS, condizione necessaria per usare la fotocamera.

**Rigenerazione dei dati.** La fonte di verità è il database `db/catalogo.sqlite`, versionato in git. Il
JSON che la web app consuma è un **derivato**: si genera dal database, non si modifica a mano.

```bash
python3 scripts/db.py init        # applica le migrazioni (idempotente)
python3 scripts/importa.py        # JSON raccolti -> database
python3 scripts/esporta.py        # database -> data/catalogo.json
python3 scripts/build.py          # incorpora il JSON in app/index.html
python3 scripts/verify.py; echo "exit=$?"   # il gate: esce non-zero al primo problema
```

Se le fonti grezze vanno rilette (nuovi prezzi, nuovo censimento), l'ordine è:

```bash
python3 scripts/fetch_nintendo_eu.py    # catalogo Nintendo Europe (Switch 1 + Switch 2)
python3 scripts/fetch_nintendo_us.py    # catalogo Nintendo US, box art
python3 scripts/fetch_barcodes.py       # barcode -> titolo
python3 scripts/fetch_deku.py           # listini dei giochi fisici (leggi README di data/)
python3 scripts/fetch_vinted.py         # statistiche sull'usato

python3 scripts/ingest.py               # unifica le fonti e filtra i giochi fisici
                                        #   -> data/catalogo-grezzo.json (ingresso dell'import)
```

`data/catalogo-grezzo.json` e `data/catalogo.json` **non sono lo stesso file**, ed è deliberato:
`ingest.py` scrive l'ingresso dell'import, `esporta.py` scrive l'uscita che la web app consuma. Se
coincidessero, il primo export renderebbe l'import non riproducibile.

**La build è idempotente:** due esecuzioni consecutive devono produrre lo **stesso** `sha256` di
`app/index.html`.

```bash
python3 scripts/build.py && sha256sum app/index.html
python3 scripts/build.py && sha256sum app/index.html
```

---

## Note sul servizio statico

L'artefatto pubblicato è la cartella `app/`, servita come sito statico. Due dettagli sono necessari e
verificati:

- **`.nojekyll`** nella radice dell'artefatto. GitHub Pages usa Jekyll per default quando la sorgente è un
  branch, e Jekyll ignora i file che iniziano con `_`.
- **`vendor/zxing_reader.wasm`** deve essere servito con `Content-Type: application/wasm`, altrimenti la
  lettura dei codici non parte. I MIME types di GitHub Pages derivano dal progetto `mime-db`, dove `.wasm`
  è registrato; il tipo non è configurabile per singolo file, quindi va verificato a posteriori con
  `scripts/verifica_pages.sh`, che controlla anche il peso dei file e la presenza dell'entry point.

---

## Test

```bash
python3 -m unittest discover -s tests -t . -v
```

La suite copre la normalizzazione dei titoli e delle piattaforme, la validazione EAN-13, il risolutore
dei codici (tutti i formati che il decoder può restituire), il calcolo del riferimento e del verdetto, il
join fra le fonti, le asserzioni del gate e la struttura del template.

---

## Struttura del repository

```
.
├── app/
│   ├── index.html          # artefatto costruito, con i dati incorporati
│   ├── app.js              # ricerca in memoria, verdetto, lettura dei codici
│   ├── template.html       # sorgente del template: si modifica questo, non index.html
│   ├── sw.js               # service worker (precache, funzionamento offline)
│   ├── style.css
│   └── vendor/             # decoder WebAssembly, pinnato a un percorso locale
├── db/
│   ├── catalogo.sqlite     # il database: fonte di verità, versionato
│   ├── schema.sql          # DDL corrente
│   └── migrazioni/         # 0001_baseline.sql, 0002_*.sql, ... applicate in ordine
├── scripts/                # pipeline dei dati (Python 3, solo stdlib)
├── tests/                  # suite di test
├── data/                   # dati di lavoro, rigenerabili (vedi data/README.md)
│   ├── catalogo-grezzo.json   # ingresso dell'import
│   ├── catalogo.json          # uscita per la web app
│   ├── nintendo_eu.json       # fotografia non riproducibile: non si cancella
│   └── fonti/                 # sorgenti storici (deku, cex, vinted, barcode, censimento)
└── .github/workflows/      # pubblicazione su GitHub Pages
```

Solo i **dati** sono incorporati nell'HTML: `app.js` e `style.css` restano file esterni, e `app.js`
**non** è un modulo ES, perché `type="module"` verrebbe bloccato dal CORS su `file://` e l'app
resterebbe muta.

---

## Fonti e licenze dei dati

| Fonte | Endpoint / riferimento | Licenza e note |
|---|---|---|
| Nintendo Europe | `searching.nintendo-europe.com/en/select` | endpoint pubblico, uso personale |
| Nintendo US | indice Algolia `ncom_game_en_us` | chiave pubblica servita dalle pagine ufficiali |
| Rola Games | `rolagames.com/TitleListing.php` | tabella pubblica di rivenditore |
| Open Products Facts | `world.openproductsfacts.org/api/v2` | **ODbL** — attribuzione obbligatoria |
| Deku Deals | catalogo dei prezzi dei giochi fisici | dati raccolti dall'autore del repository |
| CeX | indici Algolia `prod_cex_it`, `prod_cex_uk` | prezzi di rivendita del negozio; l'indice determina la valuta (EUR / GBP) |
| Cambio | `api.frankfurter.app` | tassi di riferimento BCE, dominio pubblico |
| barcode-detector / zxing-wasm | inclusi in `app/vendor/` | Apache-2.0 |

Nintendo, Switch, Switch 2 e i nomi dei giochi sono marchi dei rispettivi proprietari. Questo progetto
non è affiliato né approvato da Nintendo.

## Licenza

Progetto personale, senza licenza esplicita: il codice è consultabile, ma non è concesso in uso. Le
condizioni dei dati seguono quelle delle fonti elencate sopra (in particolare Open Products Facts, ODbL,
richiede l'attribuzione).

# Prezzi Switch

[![Pages](https://img.shields.io/github/actions/workflow/status/EngineerDogIta/switch-price-checker/pages.yml?label=pages&logo=github)](https://github.com/EngineerDogIta/switch-price-checker/actions/workflows/pages.yml)
[![Test](https://img.shields.io/github/actions/workflow/status/EngineerDogIta/switch-price-checker/test.yml?label=test&logo=github)](https://github.com/EngineerDogIta/switch-price-checker/actions/workflows/test.yml)
[![TypeScript](https://img.shields.io/badge/pipeline-TypeScript%20%2F%20Node%2022-3178c6)](pipeline/src/)
[![Offline](https://img.shields.io/badge/offline-first-important)](#)
[![Nintendo Switch](https://img.shields.io/badge/Nintendo-Switch%201%20%2F%202-e60012)](#)
[![Licenza](https://img.shields.io/badge/licenza-GPL%20v3-blue)](LICENSE)
[![Demo](https://img.shields.io/website?url=https%3A%2F%2FEngineerDogIta.github.io%2Fswitch-price-checker%2F&label=demo)](https://EngineerDogIta.github.io/switch-price-checker/)

**Riferimenti di prezzo per i giochi Nintendo Switch e Switch 2 in edizione fisica.**
Da usare in negozio, in fiera o davanti a un annuncio dell'usato: si cerca un gioco e si leggono i
numeri con la loro fonte e la loro data.

Non esprime giudizi e non dà consigli: mostra **quanto costa** e **quanto è stato pagato**, niente
altro.

---

## Cosa fa il sito

Cercando un titolo — o leggendo il codice a barre dal retro della scatola con la fotocamera — l'app
mostra:

- la **cifra di testa** in lista: il listino della cartuccia quando disponibile, oppure il minimo
  acquistabile (usato in negozio o offerta rilevata) esplicitamente etichettato per natura, o `—`
  quando non ci sono prezzi;
- i **prezzi d'acquisto** nella scheda: minimo, **media** e listino della cartuccia, raccolti in un
  blocco *chiesti in negozio* (la media è pesata per tipo di fonte; il listino è una cella a parte,
  non entra nella media);
- i **prezzi di ritiro**: minimo, **media** e massimo di quello che un negozio paga a chi vende
  (permuta, contanti), in un blocco *ritiro dal negozio* allineato a quello d'acquisto;
- la **regione dell'etichetta** stampata sulla confezione (`EUR`, `USA`, `JPN`…), con le varianti
  regionali dello stesso gioco;
- i **dettagli della scatola**: edizione (Standard, Deluxe, Limited…), data di uscita, tiratura
  numerata.

Ogni numero porta con sé **la fonte e il giorno in cui è stato letto**. Quando un dato manca lo
dichiara con un trattino lungo — `—` — invece di inventare una cifra.

## Come si usa

1. **Apri l'app**: <https://EngineerDogIta.github.io/switch-price-checker/>
   Quando sei online scarica sempre l'ultima versione pubblicata su GitHub Pages (*network-first*
   sull'HTML); dopo la prima apertura il Service Worker rende disponibile anche la consultazione
   offline in negozio o in modalità aereo. Si può aggiungere alla schermata Home (Safari:
   *Condividi → Aggiungi a Home*) e si comporta come un'app a sé.
2. **Cerca un gioco** scrivendo una parte del titolo nel campo in alto: la lista si aggiorna mentre
   digiti e ogni riga mostra la cifra di testa e, se presente, il minimo in negozio.
3. **Oppure scansiona**: *Scansiona* apre la fotocamera e legge l'EAN dal retro della scatola. Se il
   codice non è nel catalogo l'app lo dice e propone la ricerca per titolo. *Da una foto* fa lo
   stesso su una foto già scattata — utile quando la lettura dal vivo non aggancia.
4. **Apri una riga** per la scheda completa: i numeri in cima sono due blocchi direzionali — *chiesti
   in negozio* (minimo · media · listino) e *ritiro dal negozio* (minimo · media · massimo). Sotto,
   il dettaglio richiudibile **Fonti e date** conserva la riga di ogni singola fonte, con il suo
   giorno e il numero di rilevazioni. Restano poi la regione dell'etichetta e — richiudibile — la
   scheda della scatola con le varianti regionali.
5. **Le cartucce viste** restano in fondo alla pagina, sul telefono e senza rete: sono l'elenco di
   ciò che hai cercato o scansionato, con la cifra di riferimento.

---

## Limiti dichiarati

- **Il codice a barre copre il 68,5% delle edizioni** (`1996` edizioni su `2914`, con `2864`
  codici EAN-13 in catalogo). La ricerca per titolo resta la via principale, la scansione è una
  scorciatoia.
- **Copertura listino cartuccia**: `1138` edizioni su `2914` (`39,1%`) hanno un `listino_fisico`;
  per le altre la lista ripiega sull'eventuale minimo acquistabile etichettato per natura o su `—`.
- **I dati non sono live**: ogni prezzo riporta la propria `data_lettura` e gli aggiornamenti
  entrano solo tramite pull request revisionate.
- **Su iPhone** Safari non espone `BarcodeDetector`: la lettura usa un decoder WebAssembly incluso
  nell'app (`app/vendor/`). Un codice piccolo o sfocato può non essere leggibile.

---

## Stack

- **App statica**: **HTML, CSS e JavaScript vanilla senza framework**. `app/app.js` è uno script
  classico e **non** un modulo ES: `type="module"` verrebbe bloccato dal CORS su `file://`.
- **Dati canonici a 3 livelli (`Gioco -> Edizione -> Uscita`)**: file JSON sharded per titolo sotto
  `data/giochi/<bucket>/<id>.json`, validati da **Zod** e accompagnati dai rispettivi **JSON
  Schema** in `schema/*.schema.json` per la verifica automatica anche nell'editor web di GitHub.
- **Pipeline TypeScript / Node.js 22 (100% offline)**: genera il payload (`data/catalogo.json`),
  costruisce l'artefatto in `dist/` (con invalidazione automatica della cache del Service Worker
  `dist/sw.js` tramite hash SHA-256 degli asset, strategia *network-first* sull'HTML e *cache-first*
  resiliente sugli asset statici) ed esegue il gate di verifica (`verifica`).
- **Qualità e deploy**: suite **Vitest** (unit, schema, gate, contratti CI) + **Playwright** E2E su
  Chromium (`test.yml`). L'artefatto finale `dist/` viene costruito e pubblicato direttamente su
  GitHub Pages da `.github/workflows/pages.yml` — nessun HTML precompilato da 4,5 MB viene
  committato nel repository.

---

## Sviluppo

Richiede **Node.js >= 22**.

```bash
git clone https://github.com/EngineerDogIta/switch-price-checker.git
cd switch-price-checker

npm ci                                  # installa le dipendenze di sviluppo e validazione
npm run typecheck                       # controllo tipi TypeScript
npm run esporta                         # data/ -> data/catalogo.json (gitignorato)
npm run build                           # data/catalogo.json + app/ -> dist/ (gitignorato)
npm run verifica                        # il gate: valida schema, payload, dist/, WASM e vocabolario
npm test                                # test unitari e di contratto (Vitest)
SE_PREZZI_NO_SANDBOX=1 npm run test:e2e # test E2E nel browser (Playwright)
```

**Consultazione locale.** Dopo `npm run esporta && npm run build`, apri `dist/index.html` con un
doppio clic (funziona anche da `file://`; per la fotocamera servono `https://` o `localhost`).

### Modificare un gioco o un prezzo via Pull Request

Tutte le modifiche ai dati sono **manuali** ed entrano tramite **pull request**: nessun job
automatico riscrive i file. La storia Git (`git log` su `data/giochi/<bucket>/<id>.json`) conserva
lo storico dei prezzi nel tempo.

```bash
# 1. trova il file del gioco (sharded per iniziale in data/giochi/<bucket>/<id>.json)
ls data/giochi/m/*mario-kart*

# 2. modifica il file JSON del gioco (o data/uscite_senza_gioco/uscite.json, o data/riferimenti.json)
#    Ogni prezzo richiede: tipo, valore > 0, valuta ("EUR"|"GBP"|"USD"), fonte (in riferimenti.json) e data_lettura (YYYY-MM-DD).

# 3. rigenera, verifica tutto e apri la pull request
npm run esporta && npm run build && npm run verifica && npm test
SE_PREZZI_NO_SANDBOX=1 npm run test:e2e
```

La build è **idempotente**: due esecuzioni consecutive di `npm run build` producono identico hash
SHA-256 per `dist/index.html` e `dist/sw.js`.

---

## Struttura

```
.
├── app/                         # sorgenti statici del sito (nessun artefatto precompilato)
│   ├── template.html            #   template HTML in cui viene incorporato il payload
│   ├── app.js                   #   ricerca, riferimenti di prezzo, lettura codici a barre
│   ├── style.css
│   ├── sw.js                    #   template service worker (CACHE auto-hashata in dist/sw.js)
│   ├── manifest.webmanifest
│   └── vendor/                  #   decoder barcode (WebAssembly pinnato in locale)
├── data/
│   ├── giochi/<bucket>/<id>.json  # FONTE DI VERITÀ: 2760 giochi (2914 edizioni fisiche)
│   ├── uscite_senza_gioco/      #   3855 uscite regionali ancora scollegate da un gioco
│   ├── riferimenti.json         #   soglie, tassi di cambio BCE, fonti ammesse, categorie
│   └── modifiche/               #   archivio storico delle note di revisione
├── pipeline/
│   ├── src/                     #   pipeline offline TypeScript (schema, esporta, build, verifica)
│   ├── tests/                   #   suite Vitest (normalizzazione, schema, gate, CI)
│   └── e2e/                     #   suite Playwright E2E su browser reale
├── schema/                      # JSON Schema esportati da Zod (*.schema.json)
├── dist/                        # artefatto costruito per GitHub Pages / file:// (gitignorato)
└── .github/workflows/           # test.yml, pages.yml (entrambi in sola lettura sui dati)
```

---

## Fonti dei dati

Il repository **non genera nessun prezzo**: raccoglie informazioni **pubblicamente visibili** da
altre fonti. Ogni cifra mostrata porta con sé la propria fonte e il giorno in cui è stata letta.

### Riferimenti di prezzo (`7870` rilevazioni correnti)

| Fonte | Cosa fornisce | Rilevazioni |
|---|---|---|
| Deku Deals (`deku_deals`) | listino cartuccia, listino digitale, minimo in negozio | 3354 |
| CeX Italia (`cex_it`) | usato in negozio, permuta, acquisto contanti (EUR) | 2922 |
| CeX Regno Unito (`cex_uk`) | usato in negozio, permuta, acquisto contanti (GBP) | 1578 |
| Vinted (`vinted_switch_deals`) | mediana usato fra privati (minimo 3 annunci comparabili) | 15 |
| Segnalazione manuale (`manuale_prezzo`) | prezzo verificato e inserito via PR | 1 |
| `frankfurter.app` | tassi di riferimento BCE (`GBP`, `USD` -> `EUR`) in `riferimenti.json` | 2 |

### Catalogo, uscite regionali e codici a barre

- **2760 giochi unici** e **2914 edizioni fisiche** (`2809` Switch 1, `105` Switch 2).
- **6273 uscite regionali** agganciate alle edizioni + **3855 uscite** in attesa di aggancio
  (`nswitch-db` e cataloghi).
- **2864 codici EAN-13** distribuiti su `1996` edizioni (`68,5%`).
- **Copertine**: linkate ai server Nintendo, non copiate nel repository.

---

## Avvertenze

Questo progetto è e **rimane un esperimento personale**: non è un servizio, non ha finalità
commerciale e non c'è alcun impegno di supporto, aggiornamento o continuità. Può essere modificato,
sospeso o rimosso in qualsiasi momento, senza preavviso.

I dati sono **riferimenti, non quotazioni ufficiali**, forniti **così com'è** e senza garanzia di
esattezza o completezza. L'assenza di un prezzo non significa che il prezzo non esista, e un prezzo
letto in passato può non essere più valido: **verificarne la coerenza, l'attualità e la
corrispondenza col prodotto è interamente a carico di chi usa il sito.**

Prima di qualunque decisione economica — acquisto, vendita, permuta, ritiro — il valore va
**confermato alla fonte indicata**, all'insegna o al venditore: la fonte resta l'unico riferimento
autorevole. Nulla di quanto pubblicato costituisce consulenza finanziaria, stima di mercato o
invito all'acquisto, e ogni decisione presa sulla base di ciò che il sito mostra è una decisione
propria di chi la prende.

Marchi, nomi commerciali e immagini appartengono ai rispettivi titolari e sono citati a scopo
descrittivo. Testo esteso: [`LICENSE-DATI`](LICENSE-DATI).

## Licenza

**Codice e pagina** — GNU GPL v3 o successiva (vedi [`LICENSE`](LICENSE)). Chi riusa questo software
deve pubblicare le proprie modifiche.

**Dati** — non sono opera dell'autore e **non** sono rilasciati sotto GPL: restano dei rispettivi
proprietari, riprodotti come registro personale senza ri-licenziarli. Fanno eccezione quelli con
licenza dichiarata.

| | |
|---|---|
| Codice, pagina, pipeline | GPL v3 o successiva |
| Prezzi (`deku_deals`, `cex_it`, `cex_uk`, `vinted_switch_deals`) | dei rispettivi proprietari |
| Censimento (`nscollectors`, `nswitch_db`) | opera della community |
| Codici a barre Open Products Facts | **ODbL v1.0 — attribuzione obbligatoria** |
| Tassi BCE (`frankfurter.app`) | dominio pubblico |
| Copertine e marchi Nintendo | © Nintendo, tutti i diritti riservati |

Dettaglio fonte per fonte, con le condizioni di ciascuna: [`LICENSE-DATI`](LICENSE-DATI).

Nintendo Switch, Nintendo Switch 2 e i nomi dei giochi sono marchi dei rispettivi proprietari.
Questo progetto non è affiliato né approvato da Nintendo.

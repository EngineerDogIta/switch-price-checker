# Prezzi Switch

[![Pages](https://img.shields.io/github/actions/workflow/status/EngineerDogIta/switch-price-checker/pages.yml?label=pages&logo=github)](https://github.com/EngineerDogIta/switch-price-checker/actions/workflows/pages.yml)
[![Test](https://img.shields.io/badge/tests-427%20passing-brightgreen)](tests/)
[![Dipendenze](https://img.shields.io/badge/dipendenze-nessuna-blue)](scripts/)
[![Offline](https://img.shields.io/badge/offline-first-important)](#)
[![Nintendo Switch](https://img.shields.io/badge/Nintendo-Switch%201%20%2F%202-e60012)](#)
[![Licenza](https://img.shields.io/badge/licenza-GPL%20v3-blue)](LICENSE)
[![Demo](https://img.shields.io/website?url=https%3A%2F%2FEngineerDogIta.github.io%2Fswitch-price-checker%2F&label=demo)](https://EngineerDogIta.github.io/switch-price-checker/)

**Riferimenti di prezzo per i giochi Nintendo Switch e Switch 2 in edizione fisica.**
Da usare in negozio, in fiera o davanti a un annuncio dell'usato: si cerca un gioco e si leggono i numeri
con la loro fonte e la loro data.

Non esprime giudizi e non dà consigli: mostra **quanto costa** e **quanto è stato pagato**, niente altro.

---

## Cosa fa il sito

Cercando un titolo — o leggendo il codice a barre dal retro della scatola con la fotocamera — l'app mostra:

- la **cifra di testa**: il listino della cartuccia, cioè il prezzo nuovo dell'edizione fisica;
- il **minimo per averla**: il prezzo d'acquisto più basso fra quelli raccolti (in offerta, usato);
- i **prezzi di ritiro**: quello che un negozio paga a chi vende (permuta, contanti);
- la **regione dell'etichetta** stampata sulla confezione (`EUR`, `USA`, `JPN`…), con le varianti regionali
  dello stesso gioco;
- i **dettagli della scatola**: edizione (Standard, Deluxe, Limited…), data di uscita, tiratura numerata.

Ogni numero porta con sé **la fonte e il giorno in cui è stato letto**. Quando un dato manca lo dichiara con
un trattino lungo — `—` — invece di inventare una cifra.

## Come si usa

1. **Apri l'app**: <https://EngineerDogIta.github.io/switch-price-checker/>
   Dopo la prima apertura funziona in modalità aereo. Si può aggiungere alla schermata Home (Safari:
   *Condividi → Aggiungi a Home*) e si comporta come un'app a sé.
2. **Cerca un gioco** scrivendo una parte del titolo nel campo in alto: la lista si aggiorna mentre digiti e
   ogni riga mostra già due cifre, il listino e il minimo.
3. **Oppure scansiona**: *Scansiona* apre la fotocamera e legge l'EAN dal retro della scatola. Se il codice
   non è nel catalogo l'app lo dice e propone la ricerca per titolo. *Da una foto* fa lo stesso su una foto
   già scattata — utile quando la lettura dal vivo non aggancia.
4. **Apri una riga** per la scheda completa: i riferimenti divisi fra *chiesti in negozio* e *ritiro dal
   negozio*, la regione dell'etichetta, e — richiudibile — la scheda della scatola con le varianti regionali.
5. **Le cartucce viste** restano in fondo alla pagina, sul telefono e senza rete: sono l'elenco di ciò che hai
   cercato o scansionato, con la cifra di riferimento.

---

## Limiti dichiarati

- **Il codice a barre copre il 29,5% del catalogo** (919 giochi su 3115). Nessun dataset aperto associa un
  EAN a un gioco Nintendo: la ricerca per titolo resta la via principale, la scansione è una scorciatoia.
- **1457 giochi su 3115 hanno un listino fisico**; per gli altri la cifra di testa è `—` e restano leggibili
  le statistiche raccolte. È un fatto di copertura dei dati, non un difetto dell'interfaccia.
- **I dati non sono live**: ogni prezzo riporta la propria `data_lettura`.
- **Ogni gioco porta la sua anagrafica**: la scheda ufficiale (`url_nintendo`, 2283 giochi su 3115),
  da cosa è identificato l'aggancio (`identita_chiave`: codice, EAN, o titolo), la riga di origine
  di un prezzo inserito a mano (196 uscite di Deku) e il valore originale di un `cart_id` che non
  era un codice (47). Un campo assente **non si mostra**, non diventa un trattino.
- **Su iPhone** Safari non espone `BarcodeDetector`: la lettura usa un decoder WebAssembly incluso
  nell'app. Un codice piccolo o sfocato può non essere leggibile.

---

## Stack

Una pagina statica — **HTML, CSS e JavaScript senza framework** — servita da GitHub Pages.
`app/app.js` è un file esterno e **non** è un modulo ES: `type="module"` verrebbe bloccato dal CORS su
`file://` e l'app resterebbe muta.

I dati vivono in **SQLite** (`db/catalogo.sqlite`, versionato): il JSON che il sito consuma è un derivato,
rigenerato dagli script. La pipeline è in **Python 3 con la sola libreria standard**, nessuna dipendenza da
installare.

```
fetch_*.py          raccolgono le fonti            -> data/fonti/*.json
ingest.py           unifica e filtra i fisici        -> data/catalogo-grezzo.json
importa.py          scrive nel database             -> db/catalogo.sqlite   (fonte di verità)
applica_modifiche.py applica le correzioni manuali  -> db/catalogo.sqlite   (in coda a importa)
esporta.py          deriva il payload               -> data/catalogo.json
build.py            incorpora i dati nel template   -> app/index.html       (artefatto pubblicato)
verify.py           il gate: esce non-zero al primo problema
```

---

## Sviluppo

```bash
git clone https://github.com/EngineerDogIta/switch-price-checker.git
cd switch-price-checker

python3 scripts/db.py init        # applica le migrazioni (idempotente)
python3 scripts/esporta.py        # database -> data/catalogo.json
python3 scripts/build.py          # data/catalogo.json -> app/index.html
python3 scripts/verify.py; echo "exit=$?"

python3 -m unittest discover -s tests -t .
```

**I test nel browser** (`tests/test_selenium.py`) guidano l'app vera — aprono `index.html`, digitano,
cliccano e leggono il DOM calcolato — e coprono i percorsi d'uso e la resa a 1200px e a 390px. Sono
**opzionali**: senza Selenium o senza un browser si saltano, e la suite normale resta verde. Per eseguirli
serve un ambiente a parte (Brave o Chrome già installati):

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m unittest tests.test_selenium -v
```

`selenium` è una dipendenza **solo di sviluppo** (`requirements-dev.txt`): non entra in nessun artefatto
e la pipeline resta a sola libreria standard. Un job in `.github/workflows/test.yml` li esegue con il
Chrome del runner.

**Il database è la fonte di verità: il JSON si rigenera, non si modifica a mano.** Le soglie del catalogo
(tolleranza, soglia in euro) vivono nella tabella `costante` del database, fuori dal codice.

### Correggere un gioco

Le correzioni non si fanno sul database binario (che non è revisionabile come diff) ma su un piccolo
file di testo per gioco, in `data/modifiche/<nome>.json`. Il database viene **rigenerato** applicando
quei file *dopo* l'import delle fonti, così l'ultima parola spetta a chi ha corretto:

```bash
python3 scripts/genera_modifica.py --search "mario kart"   # trova l'uid
python3 scripts/genera_modifica.py --uid nsw1:AACCA         # scheletro con i valori correnti
# ... compila 'motivo' e almeno una voce in 'modifiche' ...
python3 scripts/verifica_modifica.py data/modifiche/*.json  # le regole, prima del DB
python3 scripts/applica_modifiche.py                        # applica al database
python3 scripts/stato_db.py                                 # impronta logica del catalogo
```

Ogni modifica dichiara un `motivo`, la `fonte` e la `data_lettura`; i tipi di osservazione, il dominio
dei `cart_id` e la cifra di controllo degli EAN sono verificati **prima** che il valore tocchi il
database. Le fonti delle correzioni manuali (`manuale`, `manuale_prezzo`) arrivano con la migrazione
`0006`. L'applicazione è **idempotente**: applicare due volte gli stessi file dà lo stesso catalogo.

Chi non usa git può compilare la scheda **«Correggi un gioco»** (una Issue Form): aprendo la
issue, `genera-modifica.yml` trasforma le risposte in un overlay e propone da sé la pull request, che
tocca **solo** `data/modifiche/`. Non serve conoscere il JSON.

In una pull request la catena è automatica: `valida-modifiche.yml` applica gli overlay a una copia di
lavoro del database, esegue `health`, rigenera payload e artefatto, fa passare `verify.py` e la suite,
e pubblica un'anteprima. Dopo il merge, `rigenera-db.yml` esegue la stessa catena sul branch `main`,
committa `db/catalogo.sqlite` e `app/index.html` (incrementando `CACHE` in `app/sw.js` solo se
l'artefatto è cambiato) e ripubblica. I file binari **non si modificano mai in una PR**: li scrive solo
il bot, così non si creano conflitti.

La build è **idempotente**: due esecuzioni consecutive producono lo stesso `sha256` di `app/index.html`.
`app/sw.js` va aggiornato nel campo `CACHE` a ogni modifica di `style.css`, `app.js` o dei dati, altrimenti
il telefono continua a servire la versione precedente dalla cache.

**Consultazione locale.** `app/index.html` si apre con un doppio clic e funziona anche da `file://`; per la
fotocamera servono `https://` o `localhost`.

---

## Struttura

```
.
├── app/                  # la pagina pubblicata (artefatto)
│   ├── index.html        #   costruita: contiene i dati incorporati
│   ├── template.html     #   sorgente del template: si modifica questo
│   ├── app.js            #   ricerca, riferimenti di prezzo, lettura dei codici
│   ├── style.css
│   ├── sw.js             #   service worker: precache e funzionamento offline
│   └── vendor/           #   decoder barcode (WebAssembly, pinnato in locale)
├── db/
│   ├── catalogo.sqlite   #   fonte di verità, versionata
│   ├── schema.sql        #   DDL corrente
│   └── migrazioni/       #   0001..0006, applicate in ordine da db.py init
├── scripts/              #   pipeline dei dati (Python 3, sola libreria standard)
├── tests/                #   suite (427 test, di cui 25 nel browser)
├── data/                 #   dati di lavoro, rigenerabili e non versionati
│   └── modifiche/        #   correzioni per-gioco (testo, VERSIONATE)
└── .github/
    ├── workflows/        #   test.yml, valida-modifiche.yml, rigenera-db.yml,
    │                     #   genera-modifica.yml, pages.yml
    ├── ISSUE_TEMPLATE/   #   "Correggi un gioco": la scheda per-elemento
    ├── pull_request_template.md
    └── CODEOWNERS        #   DB, artefatto e modifiche passano da una review
```

---

## Fonti dei dati

Il repository **non genera nessun prezzo**: raccoglie informazioni **pubblicamente visibili** da altre fonti.
Ogni cifra mostrata porta con sé la propria fonte e il giorno in cui è stata letta.

I numeri indicano quante righe la fonte fornisce al catalogo, e servono a mostrare quanto pesa ciascuna —
comprese quelle che pesano poco.

### Riferimenti di prezzo

| Fonte | Cosa fornisce | Righe |
|---|---|---|
| Deku Deals | listino della cartuccia, listino digitale, minimo in negozio | 4116 (1456 + 1186 + 1474) |
| CeX Italia | prezzo di rivendita, permuta, acquisto in contanti | 2263 |
| Vinted | mediana dell'usato fra privati: **un tentativo**, vedi sotto | 15 |
| `api.frankfurter.app` | tassi di riferimento BCE, memorizzati nel database | 2 (USD, GBP) |

### Catalogo e uscite fisiche

| Fonte | Cosa fornisce | Righe |
|---|---|---|
| r/NSCollectors | censimento delle uscite fisiche: titoli, `cart_id`, tirature | 3115 giochi, 323 tirature |
| nswitch-db | varianti regionali: regione, edizione, data di uscita, publisher | 9463 uscite (7366 `cart_id`) |

### Vinted: un tentativo dichiarato

Vinted contribuisce **15 giochi su 3115** (0,5%), e li teniamo come **tentativo documentato**, non come fonte
consolidata. La mediana dell'usato fra privati richiede almeno **3 annunci comparabili**.

Il conto, per intero: da **171 annunci** raccolti, **24 titoli** raggiungono la soglia dei 3 comparabili. Di
questi **18 si agganciano** a un titolo di catalogo e **15 arrivano nel database**. Le due cause del divario
sono diverse:

- **6 titoli non si agganciano affatto**: gli annunci sono scritti a mano dai venditori e arrivano con la coda
  (`Splatoon 2 multi lingua`, `Rayman Legends Definitive` → `Rayman Legends Definitive Edition`);
- **3 si aggancerebbero ma vengono scartati**: l'aggancio delle statistiche Vinted è annidato nel ciclo dei
  titoli Deku, quindi un titolo **senza riga Deku** non viene mai attraversato. È un difetto noto del join,
  non ancora corretto — vale 3 giochi.

Sotto i 3 comparabili il numero **non si pubblica**: due annunci non fanno un mercato.

### Codici a barre

1116 codici in catalogo da tre fonti diverse: **CeX 1061**, **Rola Games 488**, **Open Products Facts 49**
(1598 raccolti, 1116 associati a un titolo).

### Copertine

Sono **linkate** ai server di Nintendo, non copiate nel repository.

## Avvertenze

Questo progetto è e **rimane un esperimento personale**: non è un servizio, non ha finalità commerciale e non
c'è alcun impegno di supporto, aggiornamento o continuità. Può essere modificato, sospeso o rimosso in
qualsiasi momento, senza preavviso.

I dati sono **riferimenti, non quotazioni ufficiali**, forniti **così com'è** e senza garanzia di esattezza o
completezza. L'assenza di un prezzo non significa che il prezzo non esista, e un prezzo letto in passato può
non essere più valido: **verificarne la coerenza, l'attualità e la corrispondenza col prodotto è interamente a
carico di chi usa il sito.**

Prima di qualunque decisione economica — acquisto, vendita, permuta, ritiro — il valore va **confermato alla
fonte indicata**, all'insegna o al venditore: la fonte resta l'unico riferimento autorevole. Nulla di quanto
pubblicato costituisce consulenza finanziaria, stima di mercato o invito all'acquisto, e ogni decisione presa
sulla base di ciò che il sito mostra è una decisione propria di chi la prende.

Marchi, nomi commerciali e immagini appartengono ai rispettivi titolari e sono citati a scopo descrittivo.

Testo esteso: [`LICENSE-DATI`](LICENSE-DATI).

## Licenza

**Codice e pagina** — GNU GPL v3 o successiva (vedi [`LICENSE`](LICENSE)). Chi riusa questo software deve
pubblicare le proprie modifiche.

**Dati** — non sono opera dell'autore e **non** sono rilasciati sotto GPL: restano dei rispettivi
proprietari, riprodotti come registro personale senza ri-licenziarli. Fanno eccezione i pochi con una
licenza dichiarata.

| | |
|---|---|
| Codice, pagina, script | GPL v3 o successiva |
| Prezzi (Deku Deals, CeX, Vinted) | dei rispettivi proprietari |
| Censimento (r/NSCollectors, nswitch-db) | opera della community |
| Codici a barre Open Products Facts (49) | **ODbL v1.0 — attribuzione obbligatoria** |
| Tassi BCE (`frankfurter.app`) | dominio pubblico |
| Copertine e marchi Nintendo | © Nintendo, tutti i diritti riservati |

Dettaglio fonte per fonte, con le condizioni di ciascuna: [`LICENSE-DATI`](LICENSE-DATI).

Nintendo Switch, Nintendo Switch 2 e i nomi dei giochi sono marchi dei rispettivi proprietari. Questo
progetto non è affiliato né approvato da Nintendo.

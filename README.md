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
- i **prezzi d'acquisto**: minimo, **media** e listino della cartuccia, raccolti in un blocco *chiesti in
  negozio* (la media è pesata per tipo di fonte; il listino è una cella a parte, non entra nella media);
- i **prezzi di ritiro**: minimo, **media** e massimo di quello che un negozio paga a chi vende (permuta,
  contanti), in un blocco *ritiro dal negozio* allineato a quello d'acquisto;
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
4. **Apri una riga** per la scheda completa: i numeri in cima sono due blocchi direzionali — *chiesti in
   negozio* (minimo · media · listino) e *ritiro dal negozio* (minimo · media · massimo). Sotto, il dettaglio
   richiudibile **Fonti e date** conserva la riga di ogni singola fonte, con il suo giorno e il numero di
   rilevazioni. Restano poi la regione dell'etichetta e — richiudibile — la scheda della scatola con le
   varianti regionali.
5. **Le cartucce viste** restano in fondo alla pagina, sul telefono e senza rete: sono l'elenco di ciò che hai
   cercato o scansionato, con la cifra di riferimento.

---

## Limiti dichiarati

- **Il codice a barre copre il 68,5% del catalogo** (1996 giochi su 2914) e **113 giochi hanno una scatola
  Nintendo europea**: la cifra alta è fatta in gran parte di EAN di terze parti, e il conteggio europeo è
  quello che decide se la scatola che hai in mano è leggibile. Nessun dataset aperto associa un
  EAN a un gioco Nintendo: la ricerca per titolo resta la via principale, la scansione è una scorciatoia.
- **1138 giochi su 2919 hanno un listino fisico**; per gli altri la cifra di testa è `—` e restano leggibili
  le statistiche raccolte. È un fatto di copertura dei dati, non un difetto dell'interfaccia.
- **I dati non sono live**: ogni prezzo riporta la propria `data_lettura`.
- **L'anagrafica vive nel canonico, non nella pagina**: `url_nintendo` (2283 giochi su 2919) e
  `identita_chiave` stanno in `data/canonico/giochi.json`. Il payload servito porta solo i campi che
  `app.js` disegna: un campo assente **non si mostra**, non diventa un trattino.
- **Su iPhone** Safari non espone `BarcodeDetector`: la lettura usa un decoder WebAssembly incluso
  nell'app. Un codice piccolo o sfocato può non essere leggibile.

---

## Stack

Una pagina statica — **HTML, CSS e JavaScript senza framework** — servita da GitHub Pages.
`app/app.js` è un file esterno e **non** è un modulo ES: `type="module"` verrebbe bloccato dal CORS su
`file://` e l'app resterebbe muta.

I dati vivono in **file JSON versionati** sotto `data/canonico/` — la **fonte di verità** del catalogo,
leggibile e diffabile come qualsiasi altro file di testo. Il JSON che il sito consuma (`data/catalogo.json`)
e la pagina (`app/index.html`) sono **derivati**, ricostruiti dagli script. La pipeline è in **Python 3 con
la sola libreria standard**, nessuna dipendenza da installare.

I domini sono divisi per **ciclo di vita**, così git diffa solo ciò che cambia:

```
data/canonico/giochi.json              anagrafica, 1 oggetto per gioco (ordine uid)
data/canonico/releases.json            TUTTE le uscite regionali (anche le non agganciate)
data/canonico/riferimenti.json         costanti, tassi di cambio, fonti
data/canonico/prezzi/prezzi-YYYY.ndjson  prezzi: log append-only, una riga per evento
data/canonico/prezzi/prezzi_corrente.json  snapshot = fold(log), cache di lettura
```

```
fetch_*.py          raccolgono le fonti            -> data/fonti/*.json
ingest.py           unifica e filtra i fisici        -> data/catalogo-grezzo.json
canonico.py         legge i domini, fonde i prezzi   (la logica condivisa)
esporta_domini.py   rigenera le uscite regionali     -> data/canonico/releases.json
esporta.py          ricostruisce il payload           -> data/catalogo.json
build.py            incorpora i dati nel template     -> app/index.html       (artefatto pubblicato)
verify.py           il gate: esce non-zero al primo problema
```

`releases.json` ha **un solo scrittore**, `scripts/esporta_domini.py`: il dominio è versionato ma
**non si edita a mano**, si rigenera dalla fonte (`data/fonti/nswitch_uscite.json`, prodotto da
`fetch_nswitch.py`).

---

## Sviluppo

```bash
git clone https://github.com/EngineerDogIta/switch-price-checker.git
cd switch-price-checker

python3 scripts/esporta.py        # canonico -> data/catalogo.json
python3 scripts/build.py          # data/catalogo.json -> app/index.html
python3 scripts/verify.py; echo "exit=$?"

python3 -m unittest discover -s tests -t .
```

**Il canonico (`data/canonico/`) è la fonte di verità: il payload si rigenera, non si modifica a mano.**
Le soglie del catalogo (tolleranza, soglia in euro) vivono in `riferimenti.json`, fuori dal codice.
Le modifiche al catalogo sono **manuali**: si apre una pull request, e il diff è il documento (vedi sotto).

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

### Correggere un gioco

Le correzioni sono **manuali** ed è **git** la revisione: si edita il dominio canonico e si apre una
pull request. Nessun generatore propone modifiche al posto tuo: il diff è il documento.

```bash
# 1. trova l'uid del gioco
python3 - <<'PY'
import json
for g in json.load(open("data/canonico/giochi.json")):
    if "mario kart" in g["titolo_norm"]: print(g["uid"], g["titolo"])
PY

# 2. edita il dominio giusto:
#    - anagrafica (editore, data, edizione, cart_id...)  -> data/canonico/giochi.json
#    - una uscita regionale  -> NON a mano: python3 scripts/esporta_domini.py
#      (regenera data/canonico/releases.json da data/fonti/nswitch_uscite.json)
#    - un prezzo                                         -> appendi un evento a
#      data/canonico/prezzi/prezzi-<anno>.ndjson, poi rigenera lo snapshot
#    - soglie / tassi / fonti                            -> data/canonico/riferimenti.json

# 3. rigenera lo snapshot dei prezzi e verifica
python3 - <<'PY'
import sys; sys.path.insert(0, "scripts")
import canonico, json
ev = canonico.leggi_log_prezzi("data/canonico/prezzi")
snap = canonico.fold_prezzi(ev)
canonico.scrivi_atomico("data/canonico/prezzi/prezzi_corrente.json",
    json.dumps(snap, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
PY
python3 scripts/verify.py          # il gate: vincoli di forma e integrità
python3 -m unittest discover -s tests -t .
python3 scripts/esporta.py && python3 scripts/build.py
```

La validazione è in **`scripts/verify.py`** (`verifica_domini`): enum, dominio dei `cart_id`, formato
delle date, cifra di controllo degli EAN, integrità referenziale (nessun figlio senza padre, nessun
prezzo di un gioco inesistente) e la monotonia del log prezzi. Il log è **append-only**: una sostituzione
non cancella l'evento vecchio, lo marca `superato`; il valore corrente è sempre l'ultimo evento per
`(uid, tipo, fonte)`.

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
├── data/
│   ├── canonico/         #   FONTE DI VERITÀ, versionata, curata a mano
│   │   ├── giochi.json   #     anagrafica, 1 oggetto per gioco
│   │   ├── releases.json #     tutte le uscite regionali
│   │   ├── riferimenti.json #  costanti, tassi, fonti
│   │   └── prezzi/       #     log append-only + snapshot corrente
│   └── fonti/            #   dati grezzi delle fonti (rigenerabili, non versionati)
├── scripts/              #   pipeline dei dati (Python 3, sola libreria standard)
├── tests/                #   suite (340 test, di cui alcuni nel browser)
└── .github/
    └── workflows/        #   test.yml, pages.yml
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
| `api.frankfurter.app` | tassi di riferimento BCE, memorizzati nel canonico | 2 (USD, GBP) |

### Catalogo e uscite fisiche

| Fonte | Cosa fornisce | Righe |
|---|---|---|
| r/NSCollectors | censimento delle uscite fisiche: titoli, `cart_id`, tirature | 3115 giochi, 323 tirature |
| nswitch-db | varianti regionali: regione, edizione, data di uscita, publisher | 9463 uscite (7366 `cart_id`) |

### Vinted: un tentativo dichiarato

Vinted contribuisce **15 giochi su 3115** (0,5%), e li teniamo come **tentativo documentato**, non come fonte
consolidata. La mediana dell'usato fra privati richiede almeno **3 annunci comparabili**.

Il conto, per intero: da **171 annunci** raccolti, **24 titoli** raggiungono la soglia dei 3 comparabili. Di
questi **18 si agganciano** a un titolo di catalogo e **15 arrivano nel catalogo**. Le due cause del divario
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

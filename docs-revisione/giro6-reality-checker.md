# Reality Check indipendente — Giro 6 · switch-price-checker

**Agente**: TestingRealityChecker (definizione `.opencode/agents/testing-reality-checker.md`, criterio di default **NEEDS WORK**).
**Oggetto**: commit `e5801f5`, cache `switch-prezzi-v17`, artefatto `app/index.html` (dati inline, aperto da `file://`).
**Metodo**: Brave headless via CDP (`--remote-debugging-port`), `Emulation.setDeviceMetricsOverride`, **misura del testo RENDERIZZATO** con `document.createRange()` **char-by-char** contro il box dell'elemento che clippa davvero (`.prefisso`, `-webkit-line-clamp:2`), più replica in Python/JS del dataset inline (2919 righe) e della logica reale dell'app. Nessun file dell'app modificato.

> **Regola di lettura**: **«PROVATO»** = misura riproducibile (comando + valore). **«IPOTESI»** = ragionamento o dato di dataset, non una misura di comportamento.

> **Autotest dell'instrumento** (obbligatorio, perché la lezione del giro 6 è che lo strumento può mentire): ho creato un `div` con `line-clamp:1` e testo lungo e verificato che la mia misura lo dichiari clipato (`autotest.persi = 28`, `rileva = true`). Le misure sotto sono prese con lo **stesso** codice, quindi non sono un falso negativo.

---

## 0 · Verdetto in una riga

**NEEDS WORK.** Il difetto del **suffisso** — quello che ha richiesto tre giri — **è chiuso per davvero**: su **14 query × 6 larghezze** (320/340/350/360/390/414 px) e su uno sweep di **140 query a 320/340 px** (tutte le 60 coppie di titolo duplicato + le 84 edizioni limitate) **0 collisioni, 0 suffissi persi, 0 sbordamenti, 0 overflow**. Ma **due condizioni che il dossier `giro6.md` dichiara chiuse non lo sono**: la **dichiarazione A2** rende `«lo stesso codice sta su 1 edizioni»` per 3 giochi, e **A3** mostra ancora una **statistica** come cifra di testa per **348 giochi**. Quindi: il difetto centrale è risolto, la certificazione complessiva no.

---

## 1 · Il difetto centrale (suffisso + collisioni) — **SMENTITO: è chiuso** (PROVATO)

### Cosa
Il dossier sostiene: *«sbordati 0 · clipati 0 · invisibili 0 · COLLISIONI 0 · overflow pagina 0»* su 5 query a 320/340/350/360/390 px. Ho esteso il campione e ricostruito la **stringa effettivamente visibile** di ogni riga (non solo "il suffisso esiste").

### Prova (PROVATO)
Misura char-by-char, risultati **caricati** (`#q` valorizzato + evento `input`, `sleep` 520–600 ms):

| larghezza | query | sbordati | suffissi clipati | invisibili | **COLLISIONI** | overflow pagina |
|---|---|---|---|---|---|---|
| 320 | 14 | 0 | 0 | 0 | **0** | 0 |
| 340 | 14 | 0 | 0 | 0 | **0** | 0 |
| 350 | 14 | 0 | 0 | 0 | **0** | 0 |
| 360 | 14 | 0 | 0 | 0 | **0** | 0 |
| 390 | 14 | 0 | 0 | 0 | **0** | 0 |
| 414 | 14 | 0 | 0 | 0 | **0** | 0 |

Query usate: `the legend of heroes`, `trails`, `the`, `collection`, `dragon quest`, `limited`, `limited edition`, `balatro`, `mario`, `zelda`, `the legend of`, `switch`, `legend`, `the legend`.

**Sweep esaustivo** (la prova che conta, non 5 query scelte a mano): a 320 e 340 px, **140 query** = tutti i `titolo_norm` dei 60 gruppi duplicati + i titoli delle 84 edizioni limitate → **0 collisioni** (`coll_sweep.json`).

**Riga per riga a 320 px, query `the legend of heroes`** (testo visibile ricostruito dal Range):

| riga | titolo | prefisso visibile | **suffisso** | prezzo |
|---|---|---|---|---|
| 0 | …Trails beyond the Horizon | `The Legend of Heroes: Trails` | `beyond the Horizon` **intero** | 59,99 € |
| 3 | …Trails of Cold Steel III | `The Legend of Heroes: Trails o` *(troncato)* | **`III`** | 59,99 € |
| 4 | …Trails of Cold Steel IV | `The Legend of Heroes: Trails o` *(troncato)* | **`IV`** | 32,00 € |
| 6 | …Trails through Daybreak II | `The Legend of Heroes: Trails` | **`II`** | 60,99 € |

I suffissi `III`/`IV`/`II` sono tutti interi e su **riga propria**: il difetto del giro 5 («quattro righe identiche, tre prezzi diversi») **non si riproduce**. Screenshot `giro6-rc-320-heroes.png` (testo `III` e `IV` visibili).

### L'unico rilievo sul suffisso: è il **prefisso** a essere clippato, in silenzio (MINORE — cosmetico)
A **320 px**, 3 righe su 14 query hanno il **prefisso** (`.prefisso`, la parte che il CSS dichiara sacrificabile) tagliato **senza `…`**:
- `The Legend of Heroes: Trails of Cold Steel III` → visibile `The Legend of Heroes: Trails of III` (persi 9 caratteri: «Cold Steel»);
- idem `…Daybreak II` (persi 15) e `METAL GEAR SOLID: MASTER COLLECTION Vol.1` → `…MASTER Vol.1` (persi 10).

Non è una collisione (il suffisso, che distingue, resta) e **non contraddice** la dichiarazione del CSS («il prefisso si tronca»). Ma la frase del dossier *«clipati 0»* vale **solo per il suffisso**: il prefisso è clipato 3 volte a 320 px, e **senza alcun segnale di troncamento**. In fiera il titolo si legge monco (`Trails of III`). Minore.

---

## 2 · A2 — riga scelta per barcode e dichiarazione «lo stesso codice sta su N edizioni»

### 2a · La SCELTA è corretta — **PROVATO, chiuso**
Replicando `giocoDaBarcode` sul dataset servito: **1066 EAN**, di cui **50 condivisi** (tutti nsw1↔nsw2, 0 con >2 righe). Delle 50 coppie, **in nessuna entrambe le righe hanno un identificatore** (0/50): sempre una sola porta `cart_id`/`codice_gioco`, e la scelta la preferisce → **50/50 corrette** (0 scelte senza identificatore dove l'alternativa ce l'ha). Le 50 coppie hanno `ancora` **identiche** (0 asimmetrie di prezzo). Con i dati attuali **la scelta non è più sbagliata**: A2-scelta è chiuso.

### 2b · La DICHIARAZIONE è **sbagliata** — **PROVATO, NON chiuso** (GRAVE)
`renderRisultato` (righe 368-371) calcola la frase con **`g.barcode[0]`**, ma decide *se* mostrarla con **`some(e => len>1)`**: due criteri diversi sullo stesso fatto. Per **3 giochi** il primo barcode è singolo ma un **altro** barcode è condiviso → la frase compare col **conteggio del barcode sbagliato**:

| gioco | barcode[0] (len) | codice condiviso (len) | testo RENDERIZZATO in scheda |
|---|---|---|---|
| FINAL FANTASY X/X-2 HD Remaster (`nsw1:ean:0662248922102`) | `0662248922102` (1) | `0662248922126` (2) | `Switch 1 · cartuccia · **lo stesso codice sta su 1 edizioni**` |
| MARVEL Cosmic Invasion (`nsw2:BLVHA`) | `5056635619495` (1) | `5056635620101` (2) | `Switch 2 · cartuccia · **lo stesso codice sta su 1 edizioni**` |
| MIO: Memories in Orbit (`nsw2:ean:0850033668520`) | `0850033668520` (1) | `0850033668544` (2) | `Switch 2 · cartuccia · **lo stesso codice sta su 1 edizioni**` |

La frase **si contraddice da sola**: dichiara che *lo stesso codice* sta su **1** edizione — cioè nega la premessa della frase — mentre il codice condiviso esiste (è il motivo per cui la frase è stata emessa). È la condizione che il dossier dichiara chiusa ("la scheda **dichiara** quando lo stesso codice sta su più edizioni") e che qui produce un **numero falso**.

Per il caso normale (barcode[0] condiviso, 73 giochi) la frase è corretta: `Bluey's Happy Snaps` → `…· lo stesso codice sta su 2 edizioni`. **PROVATO** rendendo le schede reali.

### Severità
**GRAVE.** Non tocca il prezzo (le coppie sono simmetriche), ma è esattamente il difetto che A2 doveva chiudere: l'app **afferma un fatto falso** su un dato reale, con lo stesso vocabolario che dovrebbe servire a non ingannare. Il collezionista che scansiona `0662248922126` legge che quel codice sta su **1** edizione mentre ne sta guardando due.

### Rimedio
Calcolare il conteggio sul **codice condiviso**, non su `barcode[0]`:
`const n = Math.max(...(g.barcode||[]).map(e => (indicePerBarcode.get(e)||[]).length), 0);` e usare `n > 1` **e** `n` nella stessa frase (una sola fonte per la decisione e per il numero). Plurale: `1 edizione` / `N edizioni`.

---

## 3 · A3 — la cifra di testa è sempre un LISTINO? **NO — 348 controesempi** (PROVATO)

### Cosa
Il dossier dichiara: *«Ora il ripiego è un listino, anche digitale, con la sua etichetta; **mai una statistica**»*. La logica reale di `mostraLista` (righe 589-595) è: `ancora` → un `listini[]` (anche digitale) → **`riferimentiPrezzo(g)[0]`**, che per un gioco senza `ancora` e senza `listini` è, per costruzione, una **statistica**.

### Prova (PROVATO)
Replicando la funzione reale sul dataset servito: **348 giochi** hanno come cifra di testa una statistica:

| tipo della cifra di testa | n | nota |
|---|---|---|
| `ancora` (listino) | 1138 | ok |
| `listino_digitale` | 11 | ok (i 11 giochi del giro 5) |
| **`usato_negozio`** («Vendita usato») | **346** | **statistica** |
| **`minimo_negozio_oggi`** («Minimo in offerta») | **2** | **statistica** |
| prezzo di **ritiro** | 0 | la guardia tiene |

**Esempio reso a video** (`1971 Project Helios`, `nsw1:ean:8437015294155`): in lista la cifra grande è **`12,00 €`** con sotto **`CeX Italia`** — nessuna etichetta «Usato in negozio». Il valore 12,00 è la **statistica** `usato_negozio` (dato: 12,00; la statistica `permuta`=8,00, `acquisto_contanti`=6,00). Screenshot `giro6-rc-A3-lista-320.png`. In scheda la stessa riga è etichettata correttamente («Usato in negozio»), ma **in lista no**.

### Nota di correttezza
Il caso del giro 5 (11 giochi col solo listino digitale) **è stato chiuso**: DARQ (listino digitale 24,99, statistica 31,90) ora mostra **24,99 €** in testa. Ma la regola dichiarata («mai una statistica») **non regge** per i 348 giochi che non hanno **alcun** listino: lì il ripiego resta la statistica.

### Severità
**MINORE-GRAVE.** Le 348 cifre sono numeri **veri** con fonte e data; ma sono **statistiche** (per lo più prezzi di usato CeX), non listini, e in lista **senza l'etichetta** che le qualifica. È la stessa «imprecisione dichiarata» che il giro 5 aveva marcato, estesa a un insieme molto più ampio di quanto il dossier lasci intendere. Se la regola è «un listino», va dichiarato cosa si mostra quando un listino **non esiste**; se invece una statistica va bene, l'etichetta deve accompagnarla anche in lista.

Rimedio: in lista, quando la cifra non è un listino, anteporre l'etichetta del tipo (`Usato in negozio · 12,00 €`) come si fa in scheda, oppure tenere il numero in tono tenue.

---

## 4 · Difetti NUOVI introdotti dalle correzioni?

### 4.1 La riga cresce in modo anomalo? **NO** (PROVATO)
Il suffisso su riga propria non introduce crescita patologica. Altezza massima di una riga: **98 px a 390 px**, **115 px a 320 px**. I 115 px esistono **anche senza** span prefisso/suffisso (riga monolitica `Neopets - Mega Mini Games Collection - The Neopian Arcade Odyssey`, 5 righe di testo): la crescita è del **contenuto**, non della correzione. Il `.t-attr` più lungo (60 caratteri: `- Chicken Edition`) va su 3 righe a 320 px, coerente. Nessuna riga sborda.

### 4.2 La ricerca a parole dà risultati sbagliati? **SÌ, per substring** (PROVATO — MINORE)
`corrisponde()` usa `t.includes(w)` **senza confini di parola**. Misurato:
- `art` → **60 risultati**, di cui **54** hanno «art» **solo dentro un'altra parola** (`Airoheart`, `Animal Kart Racer 2`, `Baby Shark`, `Mario Kart`…). Solo **6** hanno «art» come parola intera: il risultato è **rumore** (60 righe per poi non trovare il gioco).
- `quest` → 32, 1 spurio (`Equestrian Training`); `gear` → 13, 1 spurio (`Gearshifters`).
- `"limited edition"` → **10** (tutti legittimi) ma **2 falsi positivi**: `Gear.Club Unlimited 2 - Definitive Edition` e `One Piece…Deluxe Edition` (matchano «…ined **edition**» e «lim**ited**» → «limited» + «edition»!). E **10 < 45** di `limited`: una query **più specifica dà meno risultati** (i 35 con editore «limited» ma senza «edition» vengono persi). Sorpresa per l'utente a caccia in fiera, non risultato inventato.
- **IPOTESI**: quanto questo confonda in negozio non è misurato (non ho un utente reale).

### 4.3 La dichiarazione «lo stesso codice sta su N edizioni» è corretta? **NO** — vedi §2b (3 giochi: «1 edizioni»).

---

## 5 · Casi limite (PROVATO salvo dove indicato)

| caso | prova | esito |
|---|---|---|
| **Senza prezzo** (1422 giochi) | lista: cifra `—`; scheda: `Riferimenti di prezzo` + «Nessun prezzo di riferimento disponibile…»; il campo di confronto **non si disegna** | ✅ corretto, non muto |
| **Edizioni limitate** (84 con flag) | l'`edizione` è mostrata in scheda; in lista si distinguono solo per il badge **S1/S2** | ✅ nessun gruppo con **stessa** `titolo_norm` **e stessa** piattaforma (0) → due edizioni dello stesso titolo non collidono |
| **Listini divergenti** | `ancora_incerta=true` su **0** giochi; le 60 coppie dup hanno `ancora` **identiche** | ✅ nessun caso reale; l'avviso «i listini divergono» è ramo morto (onesto: i dati sono omogenei) |
| **60 coppie di titolo duplicato** | tutte nsw1↔nsw2, `ancora` identiche; `Balatro` reso: `Balatro S1 44,19 €` / `Balatro S2 44,19 €` — distinte da **S1/S2** e prezzo coerente | ✅ il prezzo di un'edizione non appare sull'altra; l'unico discriminante resta il badge **S1/S2** |
| **Test/gate** | `python3 -m unittest discover -s tests -t .` → **342 OK**; `python3 scripts/verify.py` → **GATE OK** (2919 righe, copertura barcode 919/2919) | ✅ coerente col dossier |
| **Live == locale** | `curl` del live: `sha256 = 14c030347ff5b87d102df0aa369e44df5882b2883d366a344866254993c48b1f`, **identico** a `app/index.html`; `sw.js` live = `switch-prezzi-v17` | ✅ pubblicato e live |
| **Offline** | con `Network.emulateNetworkConditions{offline:true}`: ricerca `zelda` → **13 righe**, `GIOCHI` = **2919** caricati, immagini `<img>` in lista **0** | ✅ funziona interamente offline (dati inline) |
| **Primo schermo a freddo** | 68% vuoto (misurato) | ⚠️ **IPOTESI di prodotto** (il dossier lo ammette): non è un difetto di layout |

---

## 6 · PROVATO vs IPOTESI

**PROVATO (misura riproducibile):**
1. Suffisso: 0 perso e **0 collisioni** su 14 query × 6 larghezze **e** su sweep di 140 query a 320/340 px. Difetto del giro 5 **chiuso**.
2. Prefisso clippato **senza `…`** su 3 righe a **320 px** (`.prefisso`, `line-clamp:2`).
3. A2-scelta: **50/50** corrette; ancore simmetriche.
4. A2-dichiarazione: **3 giochi** rendono `«lo stesso codice sta su 1 edizioni»` (autocontraddittorio).
5. A3: **348** giochi con cifra di testa = **statistica** (346 `usato_negozio`, 2 `minimo_negozio_oggi`), 0 ritiri; esempio a video `1971 Project Helios` → `12,00 € · CeX Italia`.
6. Ricerca: `art` → 60 risultati di cui **54 spuri**; `limited edition` → 10 (< 45 di `limited`), con 2 falsi positivi.
7. Altezze riga max 115/98 px; nessuno sbordo; overflow pagina 0.
8. Casi limite senza prezzo / limitate / divergenti / 60 dup: come in tabella.
9. 342 test OK, GATE OK, live byte-identico (sha256), offline 2919 giochi.

**IPOTESI (non misurate):**
- Tastiera iOS `#prezzo` sotto la tastiera — non riproducibile headless.
- Percezione in fiera del badge **S1/S2** come unico discriminante delle righe identiche.
- Quanto la ricerca per substring (`art` → 54 spuri) confonda davvero un utente reale.
- Se le 348 cifre-statistica ingannino il lettore veloce in negozio (il numero è vero; è il contesto).
- Il primo schermo a 68% vuoto: è una **decisione di prodotto**, non un difetto di layout.

---

## 7 · Certificazione

| dimensione | valutazione |
|---|---|
| **Qualità complessiva** | **B / B+** — il difetto centrale (suffisso/collisioni) è chiuso con prova ampia; restano 1 difetto grave (A2-dichiarazione) e 1 imprecisione ampia (A3) |
| **Completezza vs specifica** | ~85% delle condizioni del giro dichiarate chiuse risultano chiuse; A2-dichiarazione e A3 **no** |
| **Production readiness** | **NEEDS WORK** |

### Verdetto: **NEEDS WORK**

**Condizioni residue (con la prova):**

1. **[GRAVE — A2] Dichiarazione «lo stesso codice sta su N edizioni» con conteggio errato.** 3 giochi (`FINAL FANTASY X/X-2 HD Remaster`, `MARVEL Cosmic Invasion`, `MIO: Memories in Orbit`) rendono `«lo stesso codice sta su 1 edizioni»` perché il conteggio usa `barcode[0]` mentre la decisione usa `some(...)`. *Prova*: testo reso dalle schede reali; dataset: `barcode[0]` singolo, altro barcode condiviso (2 righe). *Target verificabile*: per quei 3 giochi la scheda deve dire **`lo stesso codice sta su 2 edizioni`** (o non dirlo affatto), con **un'unica** fonte per decisione e numero.
2. **[MINORE-GRAVE — A3] Cifra di testa = statistica per 348 giochi, senza etichetta in lista.** `1971 Project Helios` mostra in lista `12,00 € · CeX Italia` (statistica `usato_negozio`); il dossier dichiara «mai una statistica». *Prova*: replica della logica reale + dataset (346 `usato_negozio`, 2 `minimo_negozio_oggi`); screenshot. *Target verificabile*: o la cifra è un listino, o porta in lista l'etichetta del tipo come in scheda.
3. **[MINORE — cosmetico] Prefisso clipato senza `…` a 320 px.** 3 righe (`…Trails of Cold Steel III`, `…Trails through Daybreak II`, `METAL GEAR SOLID: MASTER COLLECTION Vol.1`) mostrano il prefisso troncato senza segnale. *Prova*: misura char-by-char, `preTronc=True`, nessun glifo di ellissi. *Target*: aggiungere l'indicazione di troncamento al `.prefisso` (o accorciare), perché in fiera `Trails of III` si legge monco.
4. **[MINORE — facoltativo] Ricerca per substring.** `art` → 60 risultati, 54 spuri; `limited edition` → 10 con 2 falsi positivi. *Prova*: `cercaTitolo`/`testoCercabile` reali. *Target*: match su confini di parola.

**Fuori dalle condizioni (non bloccanti):** il primo schermo a freddo (68% vuoto) è una **decisione di prodotto**; il badge S1/S2 come unico discriminante è una scelta di design con i dati attuali.

**Ciò che va riconosciuto:** il difetto del suffisso — costato tre giri — è **chiuso**, e la misura corretta (Range char-by-char, non `scrollWidth`) ora dice la verità: l'instrumento, autotestato, rileva il clip quando c'è (`.prefisso` a 320 px) e non rileva collisioni quando non ce ne sono. Il merito tecnico c'è; mancano due chiusure.

---

*Report generato dall'agente Reality Check. Evidenze: misure char-by-char via CDP (`/tmp/rc6/*.json`), screenshot `giro6-rc-*.png`, sha256 live==locale. Nessun file dell'app modificato.*

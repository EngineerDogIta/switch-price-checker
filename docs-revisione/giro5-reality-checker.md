# Reality Check indipendente — Giro 5 · switch-price-checker

**Agente**: TestingRealityChecker (definizione `.opencode/agents/testing-reality-checker.md`, criterio di default **NEEDS WORK**).
**Oggetto**: commit `5f470f2`, cache `switch-prezzi-v16`, artefatto `app/index.html` (dati inline, aperto da `file://`).
**Metodo**: Brave headless via CDP (`--remote-debugging-port`), `Emulation.setDeviceMetricsOverride`, misura del **testo realmente renderizzato** con `document.createRange()` char-by-char dentro il box clippato di `-webkit-line-clamp`, più analisi diretta del dataset JSON inline (2919 righe). Nessun file dell'app è stato modificato.

> Regola di lettura: **«PROVATO»** significa che ho una misura riproducibile. **«IPOTESI»** significa che ho un ragionamento o un dato di dataset, non una misura di comportamento.

---

## 0 · Verdetto in una riga

**NEEDS WORK.** La correzione del round 4 non è stata raggiunta: **il difetto del suffisso è ancora vivo e, cosa peggiore, riproduce esattamente il caso istruttivo del dossier.** A 320 px **quattro righe** della ricerca `the legend of heroes` mostrano **lo stesso testo** `"The Legend of Heroes: Trails…"` con **tre prezzi diversi** (59,99 / 75,24 / 60,99 €). Il suffisso che distingue le edizioni *è ancora la prima cosa a sparire*. Le affermazioni del dossier `{".t-attr fuori 0, sotto la cifra 0, invisibili 0", "il suffisso si tronca per ultimo"}` sono **smentite dalla misura**.

---

## 1 · Il difetto centrale: il suffisso delle edizioni sparisce di nuovo (BLOCCANTE)

### Cosa
A 320 px il suffisso (`.t-attr`, la parte che distingue le edizioni) viene **interamente clipato fuori** dalla `line-clamp: 2` del `.riga-titolo`, perché il prefisso (`.prefisso`) non è troncato ma va a capo `overflow-wrap: anywhere`. Righe di titoli diversi renderizzano **lo stesso testo** con **prezzi diversi**.

### Dove
`app/style.css` righe 264-268:
```css
#lista .riga-titolo { flex: 1; min-width: 0; display: -webkit-box;
      -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; line-height: 1.25; }
#lista .riga-titolo .prefisso { min-width: 0; overflow-wrap: anywhere; }
#lista .riga-titolo .t-attr  { font-weight: 650; overflow-wrap: anywhere; }
```
Il prefisso non ha né `flex-shrink` né `text-overflow`: con `overflow-wrap:anywhere` riempie entrambe le righe consentite e il suffisso cade sulla riga 3, che `line-clamp` nasconde. Il commento nel CSS (righe 252-263) dichiara che «il suffisso si tronca per ULTIMO»: **la misura lo smentisce**.

### Prova (PROVATO)
Testo renderizzato misurato char-by-char a **320 px**, query `the legend of heroes` / `trails` (18-22 risultati):

| riga | testo renderizzato (ciò che l'utente legge) | prezzo |
|---|---|---|
| idx 2 | `The Legend of Heroes: Trails` | **59,99 €** |
| idx 4 | `The Legend of Heroes: Trails` | 68,18 € |
| idx 5 | `The Legend of Heroes: Trails` | 59,99 € |
| idx 7 | `The Legend of Heroes: Trails` | **75,24 €** |
| idx 8 | `The Legend of Heroes: Trails` | **60,99 €** |
| idx 0 | `The Legend of Heroes: Trails` | 59,99 € |
| idx 11 | `The Legend of Heroes: Trails` | 59,99 € |
| idx 6 | `The Legend of Heroes: Trails of Cold Steel IV` | 32,00 € ← *distinta per caso* |

Screenshot `docs-revisione/giro5-rc-collisione-320.png` (rendering reale, 2×): quattro righe `"The Legend of Heroes: Trails…"` con 59,99 / 75,24 / 60,99 €. Il suffisso di **Cold Steel IV** è visibile **solo perché il suo prefisso è più corto** (finisce a metà di una riga), non perché la correzione lo preservi.

**Suffissi a visibilità ZERO a 320 px** (misura diretta, non «troncati»):
- `the legend of heroes`: **4 su 17** — `beyond the Horizon` ×2, `III`, ` II`
- `trails`: **4 su 19**; `the`: **3 su 59**; `collection`: **1** (`Vol.1`); `dragon quest`: **1** (`Dark Prince`).

**Soglia**: il difetto scompare netto solo **da 360 px in su**.

| larghezza | collide (testo identico, prezzi diversi) | nota |
|---|---|---|
| 320 | **SÌ** — 4 righe `…Trails`, prezzi 59,99/75,24/60,99 | |
| 340 | **SÌ** — `…Trails through Daybreak` ×2, 75,24 vs 60,99 | |
| 350 | **SÌ** — stesso caso | |
| 360 / 375 / 390 | no | |

### Severità: **BLOCCANTE**
iPhone SE / 8 / mini sono **320 px** di larghezza CSS; in fiera la pagina è in mano, una sola. Mostrare lo stesso titolo con tre prezzi diversi per l'edizione è **l'informazione falsa** che il giro 3 dichiarava chiusa e il giro 5 dichiara «misurata a 320 px… invisibili 0». **La regressione del giro 3 è tornata.**

### Rimedio proposto
Far troncare il **prefisso** e mai il suffisso: `#lista .riga-titolo .prefisso { flex: 0 1 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }` con `.riga-titolo` in `display:flex` a riga singola, **oppure** mantenere due righe ma impedire al prefisso di occuparle entrambe (limite di righe al solo `.prefisso`). In ogni caso: **il test del dossier deve misurare il testo *renderizzato* con il clip**, non solo `scrollWidth > clientWidth` (che l'`overflow-wrap` rende vero sempre e quindi inutile come guardia).

---

## 2 · A1 — il salvataggio nello storico regge in TUTTE le vie? **SÌ (PROVATO)**

Ho esercitato ogni via con i dati veri. L'identità per `id` in `registraStorico` regge.

| via | esito | prova |
|---|---|---|
| Lista → digita → storico | ✅ | Balatro S1: voce `{id:"nsw1:tmp:balatro", prezzo:45}`; poi S2: `{id:"nsw2:tmp:balatro", prezzo:50}` — **id corretti, nessun travaso** |
| Ridisegno lista (cambio query senza chiudere) → riapri | ✅ | Mario Tennis (`nsw1:ALERA`) prezzo 30 → query «mario golf» → Mario Golf (`nsw1:AT9HA`) campo **vuoto**, `prezzoDigitato:null`; storico: Tennis 30, Golf null |
| `#chiudi-scheda` poi riapri **stesso** gioco | ✅ | prezzo **conservato** (campo `30`) — corretto: è lo stesso `id` |
| `#chiudi-scheda` poi gioco **diverso** | ✅ | azzerato |
| «Da una foto» / scansione (`risolviCodice(…, prezzoCorrente())`) | ✅ | gioco aperto con prezzo 30 → scansione di un altro EAN → campo vuoto, `prezzoDigitato:null`. *(Il commento in `resolveCodice` è coerente col comportamento.)* |
| Storico → riapri S1 poi S2 (Balatro) | ✅ | S1 mostra 45, S2 mostra 50 — la voce giusta per `id` |

Nessun percorso trovato in cui il prezzo di un'edizione raggiunga l'altra. **A1: chiuso.**

---

## 3 · A2 — la riga scelta per barcode, sul DATASET servito (PROVATO + IPOTESI)

### Cosa / Prova (PROVATO)
`indicePerBarcode` contiene **1066 EAN**, di cui **50 su più righe**. Ho replicato `giocoDaBarcode` ed esercitato il dataset reale:

- **50/50** collisioni sono **nsw1↔nsw2** con **titoli IDENTICI** (verificato: 0 collisioni con titoli diversi);
- **40/50**: la riga scelta è quella `nsw1` (senza `cart_id`), mentre la riga `nsw2` **scartata** porta il `cart_id` (`LA-H-XXXXX-EUR`) e il `codice_gioco` — cioè **l'identificatore stampato sulla scatola che l'utente ha in mano**;
- **50/50** coppie hanno `ancora`, `listini` e `statistiche` **IDENTICI** (asimmetria di prezzo: **0**).

**Esempio reale (scansione di `0722674550567`)** → si apre `DRAGON BALL: Sparking! ZERO`, riga `nsw1:ean:…`, e la scheda dichiara **«Switch 1 · cartuccia»**. La riga omologa `nsw2:BNFLA` (con `cart_id LA-H-BNFLA-EUR`) è **scartata e non nominata**: `menziona_alternative: false`. Idem `5021290095380` → `CRISIS CORE … REUNION` mostrato come «Switch 1» mentre il codice scatola `LA-H-A6J6A-EUR` è sulla riga Switch 2. Screenshot `docs-revisione/giro5-rc-A2.png`.

### Valutazione (per un collezionista con una scatola Switch 2 in mano)
- **Il PREZZO è protetto**: le coppie sono simmetriche → la cifra mostrata non è falsa. Questo il dossier giustamente concede.
- **La PIATTAFORMA è falsa**: la scheda afferma «Switch 1» per un pezzo che è Switch 2. È un'**etichetta errata su un dato reale**, non un dato inventato — ma per il collezionista è comunque un'informazione sbagliata, e **proprio quella che gli serve** per capire se ha in mano la versione giusta. La scelta (nsw1 a parità di dati) **non è dichiarata in scheda**, che è esattamente ciò che il dossier segnala.

### Severità: **GRAVE** (non bloccante oggi)
Oggi morde solo l'etichetta, mai il numero. Va però detto che la copertura è **lacunosa**: la riga `nsw1` scelta è un **placeholder `nsw1:ean:<EAN>`** (id derivato dal codice), non la riga cartuccia reale `nsw1:<code>`; il collegamento alla riga fisica nsw1 corretta **non è stato fatto a monte**. Se un domani una delle due righe guadagnasse un listino diverso, la scelta per EAN servirebbe il prezzo dell'altra.

### Rimedio proposto
Nella scheda resa da una scansione, quando `indicePerBarcode` ha **>1 riga**, dichiararlo: «EAN letto: questo codice è censito per Switch 1 e Switch 2; riga mostrata: Switch 1». Preferire, a parità di dati, la riga che porta il `cart_id`/`codice_gioco` (è quella con l'identificatore che l'utente ha in mano).

---

## 4 · A3 — 11 giochi `cartuccia:true` con unico listino digitale: informazione FALSA o imprecisa?

### Cosa / Prova (PROVATO)
11 giochi hanno `cartuccia:true` e **solo** un `listino_digitale` (etichetta interna «listino eShop (edizione digitale)»), `ancora = null`. **Mai mostrato il prezzo eShop come cifra di testa.** La cifra di testa è il **più alto riferimento disponibile**, che per tutti gli 11 è `minimo_negozio_oggi`:

| gioco | cifra di testa (lista) | etichetta in scheda |
|---|---|---|
| Forgive Me Father | **53,14 €** | «Minimo in offerta» (eShop Nintendo · 22/09/2026) |
| HOT WHEELS UNLEASHED | 37,95 € | idem |
| Expeditions: A MudRunner | 34,90 € | idem |

Misurato a video (`docs-revisione/giro5-rc-A3.png`): «Minimo in offerta 53,14 € · eShop Nintendo · 22/09/2026». Verificato anche che **nessun** gioco (0 su 2919) ha come riferimento più alto un prezzo di **ritiro** (`permuta`/`acquisto_contanti`): la guardia implicita tiene.

### Valutazione
La cifra **non è falsa**: è un numero reale, con la sua fonte e la sua data, etichettato «Minimo in offerta» (non «listino», non «cartuccia»). Il numero **non è il prezzo della cartuccia eShop** (che esiste, 24,99 €, e resta nel blocco «Listini e statistiche»).

Il rischio è quindi **di contesto, non di verità**: il numero è **grande, in cima alla lista**, e un lettore veloce può prenderlo per il prezzo del gioco. Ma:
- l'etichetta «Minimo in offerta» è **esatta**;
- il listino cartuccia **non esiste** nel dato (il gioco è cartuccia solo nel flag);
- **alternativa peggiore**: mostrare il listino eShop 24,99 € come cifra di testa *mentre* la scheda dice «cartuccia» sarebbe una mescolanza digitale/fisico **più** fuorviante di una statistica dichiarata.

### Severità: **MINORE** — è **imprecisione dichiarata**, non informazione falsa.
Rimedio (facoltativo): nella lista, quando manca il listino fisico, rendere il numero in tono tenue come il «Minimo in offerta» della scheda, per non dargli il peso di un listino.

---

## 5 · Difetti NUOVI introdotti dalle correzioni?

### 5.1 La riga su due righe fa crescere la riga — **PROVATO, non è un difetto**
Il titolo su due righe alza il bottone da **51 a 66-68 px** (misurato: `the` @320 → 51/66/68 px). Non è «crescita anomala»: è il comportamento voluto, e **migliora** il bersaglio tattile (sopra i 44 px HIG). Nessuna riga sborda dalla pagina (`overflow_pagina: 0` a ogni larghezza).

### 5.2 Il `line-clamp` nasconde il titolo — **PROVATO: SÌ, ed è il difetto del §1**
È la stessa cosa vista da un altro angolo: il clamp a 2 righe **nasconde il suffisso**, che è precisamente la parte distintiva. Non è un difetto *nuovo* separato: è la manifestazione del §1.

### 5.3 La ricerca a parole sbaglia risultati — **PROVATO: no**
- `zelda` → 13 risultati, **tutti legittimi** (13 giochi con «zelda» nel titolo; i primi sono Cadence of Hyrule, Game & Watch Zelda, BotW, Echoes of Wisdom). Nessun match spurio via edizione.
- `limited` → 45; `collector` → 49 (attesi 45/49, il dossier li cita e sono confermati).
- L'ordinamento `startsWith(n)` in `cercaTitolo` richiede **la frase intera** come prefisso; `corrisponde()` richiede **tutte** le parole nel testo cercabile. Non ho trovato un titolo che compaia per una parola non presente.
- **Ma**: `limited edition` (frase) scende a **10** risultati, perché l'edizione nel dato è scritta «limited (2500)»: la frase non è quasi mai presente, quindi il ramo `t.includes(frase)` non scatta e la ricerca a 2 parole richiede entrambe → perde i giochi con «limited» senza «edition». Non è un risultato *sbagliato*, è una **sorpresa per l'utente** (una query più specifica che dà meno risultati). Da annotare, non bloccante.

### 5.4 R-H — il riferimento è nominato una volta sola? **PROVATO: sì**
Riga reale: `IL PREZZO CHE HAI IN MANO 45,00 € · −25% · −14,99 € rispetto al listino di 59,99 €`. Il riferimento (`listino`/59,99) è nominale **una volta**; la vecchia ripetizione («−25% sul listino … sul listino di …») è sparita. Screenshot `final-RH`. **Chiuso.**

### 5.5 R7 — il contatore si svuota col campo? **PROVATO: sì**
Campo «the» → `60 di 607` con 60 righe; campo svuotato → conteggio `""` e 0 righe. **Chiuso.**

### 5.6 Bordi e anello di focus — **PROVATO: sì**
Forzando `CSS.forcePseudoState` su `#q`:
- anello `:focus-visible` → `outline: 3px solid #fff` = **17,36:1** su `rgb(20,27,34)` (il dossier dice 17,36);
- bordo `--bordo-forte #647485` → **3,62:1** sul campo, **3,98:1** sulla pagina (≥3:1 WCAG 1.4.11);
- **`:focus` (senza `-visible`) → `outline-style: none`**, corretto: non impone più il rosso 2,42:1.
**Chiusi.**

### 5.7 Overflow / allargamento pagina — **PROVATO: 0**
`document.documentElement.scrollWidth - innerWidth = 0` e `body.scrollWidth - innerWidth = 0` a **320/360/375/390/414/768/1440 px**, con i risultati caricati. `main` = 640 px a 768/1440. Il caso storico «472 px» **non si ripresenta**. **Chiuso.**

---

## 6 · Casi limite

| caso | prova | esito |
|---|---|---|
| **Senza prezzo** (1422 giochi) | lista: cifra «—»; scheda: «Nessun prezzo di riferimento disponibile. Prova a cercare il titolo…»; il campo di confronto **non si disegna** | ✅ corretto e non muto |
| **Edizioni limitate** (84 con flag `edizione_limitata`, 45/49 con limited/collector in testo) | l'`edizione` è mostrata in scheda («Standard, Limited (2000), PX Mission Cover (1000)…»); in lista l'edizione **non è resa** | ⚠️ in lista due edizioni dello stesso titolo restano indistinguibili per testo — rilevante solo se condividono `titolo_norm` (nel dataset **non accade**: 60 gruppi dup sono tutti nsw1↔nsw2) |
| **Listini divergenti** | `ancora_incerta=true` su **0** giochi; **0** giochi con 2+ listini fisici divergenti; 631 hanno fisico≠digitale ma `ancora_dispersione=0.0` (l'ancora è il fisico) | ✅ nessun caso reale; l'avviso «i listini divergono molto» è oggi un ramo morto (codice onesto, dati omogenei) |
| **60 coppie di titolo duplicato** (Balatro S1/S2, Trails beyond the Horizon) | ancore **identiche** in tutte le 60 coppie; `id` distingue (A1 chiuso); in lista si distinguono per il badge **S1/S2** | ✅ il prezzo di un'edizione non appare sull'altra. **Attenzione**: il badge S1/S2 è a **11,5-13 px su fondo scuro** (`.plat-mini`, `--tenue #9aa7b4` su `#141b22` = **~7,2:1**, leggibile) — non un difetto di contrasto, ma è l'**unico** elemento che distingue le due righe identiche |
| **Titoli identici sulla STESSA piattaforma** | **0 gruppi** nel dataset (i 60 dup sono tutti nsw1↔nsw2) | ✅ A1 non morde la lista con i dati attuali |
| **Tastiera iOS** (`.confronta #prezzo` sotto tastiera) | non riproducibile in headless | **IPOTESI** (dossier la marca già come tale) |

---

## 7 · Cosa è PROVATO vs IPOTESI

**PROVATO (misura riproducibile):**
1. Collisione di testo visibile a 320/340/350 px con prezzi diversi (Trails) — **bloccante**.
2. Suffissi a visibilità zero a 320 px (fino a 4 su 17).
3. A1 chiuso in tutte le vie esercitate (lista, ridisegno, chiusura, scansione/foto, storico).
4. A2: 40/50 EAN aprono la riga `nsw1` senza il `cart_id` che sta sulla riga `nsw2` scartata; scheda dice «Switch 1», nessuna menzione di Switch 2; prezzi simmetrici.
5. A3: la cifra di testa è `minimo_negozio_oggi` etichettato «Minimo in offerta», mai il listino eShop; mai un prezzo di ritiro in cima.
6. R-H, R7, focus/bordi, overflow pagina = 0: chiusi.
7. Casi limite senza prezzo / limitate / divergenti come da tabella.

**IPOTESI (non misurate):**
- Tastiera iOS (`#prezzo` sotto la tastiera) — non riproducibile headless.
- Il badge S1/S2 come unico discriminante a 320 px: misurato come colore/contrasto, **non** ho misurato la sua percezione in fiera.
- `limited edition` → 10 risultati: ho verificato il meccanismo nel codice + conteggio dataset, **non** un percorso utente completo.

---

## 8 · Certificazione

| dimensione | valutazione |
|---|---|
| **Giro di revisione** | il difetto del giro 3 è **tornato**; questa è la **3ª volta** che `.t-attr` cambia stato senza chiudersi |
| **Qualità complessiva** | **C / C+** — 6 correzioni su 8 verificate chiuse; 1 bloccante riaperto, 1 grave (A2) |
| **Completezza vs specifica** | ~75% dei difetti del giro dichiarati chiusi risultano davvero chiusi |
| **Production readiness** | **FAILED / NEEDS WORK** |

### Verdetto: **NEEDS WORK**

**Condizioni necessarie prima di un PASS:**
1. **[BLOCCANTE]** Eliminare la collisione di testo del suffisso a **≤350 px**: il prefisso deve troncare, non estendersi su due righe a spese del suffisso. Target verificabile: per `the legend of heroes` e `trails` a 320/340/350 px, **nessun** titolo diverso deve renderizzare lo stesso testo visibile con prezzi diversi.
2. **[Guardia]** Sostituire il test del dossier con una misura del **testo renderizzato** (range char-by-char sotto il clip), non `scrollWidth > clientWidth`, che non distingue più «troncato» da «nascosto».
3. **[GRAVE — A2]** Dichiarare in scheda, quando `indicePerBarcode` ha più righe, che l'EAN è censito per più di una piattaforma e quale riga si sta mostrando; a parità di dati preferire la riga col `cart_id`/`codice_gioco`.

**Fuori dalle condizioni (non bloccanti):** A3 (imprecisione dichiarata), `limited edition` che dà meno risultati di `limited`, e il caso «titoli identici stessa piattaforma» che **con i dati attuali non esiste**.

---

*Report generato dall'agente Reality Check. Evidenze: misure di testo renderizzato via CDP (dataset `app/index.html` da `file://`), screenshot in `docs-revisione/giro5-rc-*.png`. Nessun file dell'app modificato.*

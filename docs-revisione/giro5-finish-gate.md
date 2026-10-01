# UI Finish Gate — switch-price-checker · GIRO 5

**Ruolo:** UI Finish-Gate Reviewer (definizione da `.opencode/agents/design-ui-finish-gate-reviewer.md`).
**Stato valutato:** `app/index.html` (dati inline), cache `switch-prezzi-v16` (`app/sw.js`), commit `5f470f2`.
Parità col live verificata: hash dell'indice scaricato da GitHub Pages = `598322553e04c54c` = hash locale.
**File dell'app modificati:** nessuno.
**Metodo:** Brave headless + CDP (`Emulation.setDeviceMetricsOverride`, `Page.navigate`, 2000–2500 ms).
Misure sul **dataset servito dall'artefatto** (`GIOCHI`, 2919 giochi) **con i risultati caricati**, mai su
fixture, mai a lista vuota. Focus forzato con `CSS.enable` + `DOM.querySelector` + `CSS.forcePseudoState`.
Harness: `~/.hermes/cache/scratch/ui/g5-finish-gate{,-2,-3,-4,-5}.js`; output `fg5{,b,c,d,e}.json`;
screenshot `fg5-*.png`.

---

## Decisione: **HOLD** (NEEDS WORK)

Le **correzioni del giro 5 sono chiuse** (misurate, §4): lo sbordamento del suffisso, A1 nel salvataggio,
R-H, R7, R3, R11, N-4, l'anello di focus e il bordo di `#q`. Il guscio e la lista **hanno carattere** e
**non sono intercambiabili** con un'app di ricerca generica; la gerarchia guida l'occhio sul numero e su
chi lo possiede, in lista e in scheda. E il **primo schermo a freddo non è un difetto**: è una decisione di
prodotto dichiarata, e la dichiaro qui (domanda 3).

Restano **tre condizioni** che impediscono un PASS, tutte riprodotte sul dataset servito: **A2** (per 40/50
EAN condivisi la scansione apre la riga che **non** porta l'identificatore stampato sulla scatola),
**A3** (11 giochi cartuccia con cifra di testa = una **statistica**, non il listino) e il **campo `#prezzo`
che salta in basso di 123 px mentre si digita** (e a 508 px resta tagliato di 36 px). Non sono "nice to have":
ciascuna ha una misura e uno stato d'uso preciso. **Non è un PASS di cortesia, ed è un HOLD corto — tre
condizioni, non sette.**

---

## Lens di prodotto (una riga)

Collezionista di cartucce fisiche, in piedi, una mano, luce forte, pochi secondi davanti al venditore.
Oggetto di prima lettura: **la cartuccia** (titolo + edizione + **che scatola è**) e **il numero con la sua
fonte**. Azione primaria: **avere quel numero in pochi secondi, offline**.

---

## Risposte alle cinque domande

### (1) Guscio e lista hanno carattere, o restano intercambiabili?

**Sì, hanno carattere.** Nessun template di ricerca generico produce le scelte che la lista prende:
- la **cifra di testa è il listino** (non il prezzo più basso): «Mario Tennis Aces 59,99 € eShop Nintendo»;
- la **fonte è nominata sotto il numero**, a 13,12 px (`#lista .cifra .fonte-mini`);
- il **suffisso che distingue le edizioni** («III» / «IV» / «from Zero» / «into Reverie») è in grassetto
  (peso 650) su due righe con `line-clamp` — misurato: «Trails of Cold Steel **III**» e «**IV**» rendono
  testo **diverso** e leggibile (`fg5b.json` → `trails`, `distinti`);
- il **riferimento assente** è `—`, non una parola;
- il **titolo normalizzato** per la ricerca, il tetto «60 di N», i gruppi direzionali in scheda.

Il guscio è sottile (campo + due pulsanti) **per scelta**, non per povertà: è un attrezzo di lookup, e
riempirlo sarebbe "generic filler". Non è un difetto.

### (2) La gerarchia guida l'occhio sul numero e su chi lo possiede, in lista E in scheda?

**In lista: sì.** Cifra 1,08 rem (700) in alto a destra, fonte (400, tenue) sotto, piattaforma `S1`/`S2` a
sinistra della cifra. Screenshot `fg5-trails-390.png`, `fg5-lista-coll-troncamento.png`: l'occhio cade sul
numero, e la fonte dice chi lo possiede.
**In scheda: sì.** Screenshot `fg5-focus-q.png` (scheda Mario Tennis Aces): il blocco «Il prezzo che hai in
mano» con **45,00 €** a 24 px (1,5 rem) domina, «−25%» accanto, e sotto «−14,99 € rispetto al listino di
59,99 €» **nomina il riferimento una volta sola**. L'`h2` resta 1,12 rem: la gerarchia non è ribaltata.
**Non è un difetto.**

### (3) Il primo schermo: 76% vuoto — decisione di prodotto o difetto?

**È la decisione giusta per questa app. Non è un difetto.**

**Formula dichiarata (dichiaro SEMPRE la formula):** `vuoto% = (844 − bottom_max)/844`, dove `bottom_max` è
il bordo inferiore dell'ultimo elemento **visibile e con altezza > 0** dentro `<main>`. Con questa formula a
freddo (storico vuoto), 390×844 (`fg5.json` → `freddo`):
- contenuto fino a **y=266** (l'empty state «Ancora nessuna…») → **578 px vuoti = 68%**;
- misurando **solo gli elementi d'azione** (campo + pulsanti, bottom 165) → **80%**;
- il «76%» del dossier sta **dentro questa banda**: la cifra dipende da cosa si conta come "content", non è
  una misura unica. Il mio 68% è quello onesto (include l'empty state, che è contenuto, non vuoto).

**Argomento (con prova):** il campo `#q` occupa `top 65 → bottom 109` e i due pulsanti `117 → 165`: la
prima schermata **è** il campo di ricerca e le due azioni, con un empty state **utile** che dice cosa
comparirà. Per un'app che si apre **per cercare in fiera**, questa è la decisione corretta, ed è **dichiarata
nel CSS stesso** (`style.css:27-29`: «è il campo di ricerca che domina, ed è giusto — in fiera si apre l'app
per cercare»). Riempire quel vuoto significherebbe inventare contenuto (giochi "in evidenza"?, consigli?),
che viola la regola non negoziabile n.1 (nessun tono superfluo). **Concludo: non è un difetto, è la
decisione.** Il «76%» è un numero reale ma non un rilievo.

### (4) Le condizioni di questo giro (R-H, R7, R3, R11, N-4, i bordi, l'anello, lo sbordamento): chiuse o spostate?

Tutte **chiuse**, con misura mia (§4 per le prove). Nessuna "spostata": ogni valore atteso è riprodotto.

| Condizione | Esito | Prova mia |
|---|---|---|
| Sbordamento suffisso | **CHIUSA** | fuori 0 / sotto cifra 0 / sotto plat 0 / troncati 0 / overflow pagina 0 su `the`@320, `collection`@320, `dragon quest`@320, `trails`@320, `the`@390, `the legend of heroes`@390, `limited`@390 |
| R-H (riga euro ripete) | **CHIUSA** | «45,00 € −25% −14,99 € **rispetto al listino di 59,99 €**» — il riferimento è nominato una volta |
| R7 (contatore stantio) | **CHIUSA** | `the` → «60 di 607»/60 righe; svuoto → conteggio «» e 0 righe |
| R3 (ricerca edizione) | **CHIUSA** | `limited` 45/45 raggiunti, `collector` 49/49, `limited edition` 10/10 |
| R11 (storico senza riferimento) | **CHIUSA** | voce Mario Tennis: «▼ … 45,00 € **−25% (59,99 €)**» |
| N-4 (stira a 1440) | **CHIUSA** | `main` e `#q` = **640 px**, overflow pagina 0 |
| Bordi (N-3 su `#q`) | **CHIUSA** | bordo `#q` `rgb(100,116,133)` = **3,62:1** su campo, 3,98:1 su pagina |
| Anello di focus (N-2) | **CHIUSA** | forzato focus: `#q` e `#prezzo` → `3px solid rgb(255,255,255)` = **17,36:1** |

### (5) Cosa manca

Tre cose, tutte riprodotte (§ Prove). Una di identità/dato (A2), una di onestà del numero di testa (A3), una
di stato responsive (il salto del campo). E una pulizia minore: il **bordo a riposo di `#prezzo`** è
`#26303a` = **1,29:1** (sotto i 3:1 WCAG 1.4.11 per il confine di un input); l'anello di focus lo copre, ma è
asimmetrico rispetto a `#q`, appena portato a 3,62:1. **Non lo metto fra le condizioni di gate**: è cosmetico.

---

## Prove delle condizioni residue (3, tutte verificate sul dataset servito)

### 1. A2 — la scansione di un EAN condiviso apre la riga **senza** l'identificatore della scatola
`app.js:36-45`: `giocoDaBarcode` ordina per `punteggio`, il cui delta sui dati reali è **sempre 0** (le due
righe hanno gli stessi listini/statistiche/ancora), quindi decide il tie-break **`nsw1`**. Ma la riga `nsw1`
è il **placeholder**: `cart_id:null`, nessun codice gioco. L'identificatore stampato sulla scatola è sull'altra.
- **Misura (dataset servito, `fg5.json` → `A2`):** 50 EAN condivisi, **scelta nsw1 = 50/50**, `titoli_diversi
  = 0`, **`scelto_senza_codice_e_altro_con_codice = 40/50`**. Cifre divergenti fra le due righe: **0/50**
  (`A2prezzi`: ancora diverese 0, listini diversi 0, statistiche diverse 0).
- **Misura (scansione reale, `fg5e.json` → `A2scan`):** EAN `5021290095380` = CRISIS CORE. Righe:
  `[nsw1, cart_id:null, codice:null]` + `[nsw2, cart_id:"LA-H-A6J6A-EUR", codice:"A6J6A"]`. L'app apre
  `nsw1` e la scheda dice **«Switch 1 · cartuccia»** — ma `A6J6A` (il codice che l'utente ha in mano) è sulla
  riga **scartata**, e la scheda **non nomina** l'altra edizione (i titoli sono identici, quindi la
  dichiarazione prevista per "titoli diversi" non scatta mai).
- **Severità: bloccante.** Per un attrezzo di lookup l'oggetto di prima lettura è **quale scatola è**: dare
  «Switch 1» per una scatola Switch 2 su **40/50 barcode** è la falla di specificità che questo gate esiste
  per cogliere. Il numero oggi coincide (0/50 divergenti), quindi il danno è **limitato all'identità**, non
  al prezzo — e proprio per questo va dichiarato, non nascosto.
- **Rimedio:** nel `punteggio` dare **peso positivo a `cart_id`/`codice_gioco`** (l'identificatore fisico
  vince sul placeholder) e, quando le due righe differiscono per piattaforma, **nominare l'altra in scheda**.

### 2. A3 — la cifra di testa di una cartuccia è una **statistica**, non il listino
`app.js:576-581`: quando `ancora == null` la testa è `r[0]` (il riferimento più alto), che può essere una
statistica. Sui giochi `cartuccia:true` con **solo listino digitale** non esiste listino fisico → la testa è
`minimo_negozio_oggi`, **etichettata** ma pur sempre una statistica di negozio.
- **Misura (`fg5.json` → `A3`):** **11 giochi**. Esempi: DARQ Ultimate Edition, `listino_digitale 24,99 €`,
  **testa 31,90 €** (minimo_negozio_oggi/eShop); Forgive Me Father 24,99 → **53,14 €**; GetsuFumaDen 24,99 →
  **54,90 €**; Zengeon 19,99 → **27,91 €**. In **tutti e 11** `testa_e_statistica = true`.
- **Misura (resa a schermo, `fg5e.json` → `A3lista`):** riga «DARQ Ultimate Edition S1 **31,90 € eShop
  Nintendo**»; in scheda il numero sta sotto **«Minimo in offerta · eShop Nintendo · 31,90 €»**. Fuori dal
  sottoinsieme "solo digitale", la testa è una statistica per **359** giochi (`quanti_testa_statistica…`).
- **Severità: grave (bounded).** L'etichetta nomina la fonte, quindi non è un numero senza provenienza; ma
  per una **cartuccia fisica** il numero di testa dovrebbe essere il **listino** (digitale, nominato
  digitale), non «minimo in offerta» eShop. 11/2919 = 0,4%: poco diffuso, ma sbaglia l'oggetto.
- **Rimedio:** quando manca il listino fisico, testa = `listino_digitale` **nominato «edizione digitale»**.

### 3. Il campo `#prezzo` salta in basso di 123 px mentre si digita — e a 508 px resta tagliato di 36 px
`app.js:952-962` disegna il blocco esito (`#esito-prezzo`) **solo dopo il primo carattere**
(`if (prezzo == null) return ""`). Il blocco è alto 107 px e sta **sopra** il campo → il campo viene spinto
giù.
- **Misura a freddo della scheda (`fg5d.json` → `shift`):** campo `top 375`, esito h **0**; dopo 1 carattere
  campo `top **498**`, esito h **107** → **salto di +123 px**, identico a 844 e a 508. Non è la tastiera: è
  il layout che cresce.
- **Conseguenza a 508 px** (viewport utile con tastiera iPhone): campo `498 → 544` → **tagliato di 36 px**
  sotto il bordo (`tagliato: 36`); l'esito invece resta intero (`357 → 464`) e il gap esito-campo è 34 px.
- **Severità: grave.** «Il campo è visibile per intero» non regge; il campo che si sta digitando finisce
  sotto la tastiera. **[IPOTESI]** il comportamento esatto dipende da come iOS scrolla al focus — non
  riproducibile su dispositivo reale in headless; ma il **salto di 123 px è misurato** e non dipende da iOS.
- **Rimedio:** riservare lo spazio dell'esito (o montare il blocco già vuoto con altezza nota) così che il
  campo **non si sposti** quando si digita.

---

## Cosa NON regge (dichiarato, per non far girare il ciclo a vuoto)

- **Primo schermo 76% → non bloccante, non difetto.** Formule: 68% (fino all'empty state) / 80% (fino ai
  pulsanti). È la decisione dichiarata del prodotto (§3). Il «76%» dipende dalla formula, non cambia la
  conclusione.
- **Bordo a riposo di `#prezzo` 1,29:1** — cosmetico; l'anello di focus bianco (17,36:1) copre lo stato attivo.
- **Suffisso che "sfuma" a fine riga** (`fg5-trails`: «Nayuta: Boundless Tr») — è `line-clamp`, nessuno
  sbordamento; il suffisso **tronca solo quando non c'è spazio**, come da decisione. Non è un difetto.
- **h2 1,12 rem vs cifra utente 1,5 rem** — la gerarchia regge (misurato, §2).

---

## Keep (decisioni che servono il prodotto, da non riscrivere)

- Il **suffisso dell'edizione in grassetto** su due righe, che distingue le righe simili.
- La **cifra = listino** con la fonte nominata sotto, e `—` per il riferimento assente.
- I gruppi «Chiesti in negozio» / «Ritiro dal negozio» con scarto firmato e forma ▲▼●.
- L'anello di focus bianco 3 px e i bordi `#647485` (3,62:1).
- Il **primo schermo a campo dominante** con l'empty state utile: è la decisione, non un buco.

## Criteri di PASS (dopo le tre condizioni)

1. La scansione di un EAN condiviso apre la riga che porta l'identificatore della scatola (`cart_id`/codice),
   e la scheda nomina l'altra edizione quando la piattaforma differisce.
2. La cifra di testa di un gioco `cartuccia:true` è un **listino** (digitale nominato digitale), mai una
   statistica di negozio.
3. Il campo `#prezzo` non si sposta quando si digita, e a viewport utile 508 px è interamente visibile.

---

*Evidenza: `~/.hermes/cache/scratch/ui/g5-finish-gate{,-2,-3,-4,-5}.js`; `fg5{,b,c,d,e}.json`; screenshot
`fg5-primo-schermo-freddo.png`, `fg5-primo-schermo-390.png`, `fg5-lista-coll-troncamento.png`,
`fg5-trails-390.png`, `fg5-focus-q.png`, `fg5-focus-prezzo.png`, `fg5-tastiera-508.png`,
`fg5-tastiera-508-prezzato.png`, `fg5-shift-508.png`, `fg5-A3-darq.png`, `fg5-A2-scan.png`.*

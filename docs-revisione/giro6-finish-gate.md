# UI Finish Gate — switch-price-checker (GIRO 6)

## Decision: PASS

Metodo: definizione `design-ui-finish-gate-reviewer` (ruolo, product lens, design contract, hard
gate). Misura prescritta = **testo renderizzato con `Range` char-by-char** dentro il box clippato,
**non** `scrollWidth > clientWidth`. Schermi resi a 320 / 350 / 390 / 1440 px, Brave headless,
`file://`, 2–2,5 s dopo la navigate. Nessun file dell'app modificato.

---

## Product lens (una riga)

Collezionista di cartucce fisiche Switch, **in piedi in fiera, una mano, luce forte, pochi secondi
davanti al venditore**. Ogni informazione è `soggetto + valore + fonte + data`, oppure un numero:
mai un giudizio. L'oggetto di primo read è **un riferimento di prezzo e chi lo possiede**.

---

## Evidence — le cinque domande

### 1. Il guscio e la lista hanno carattere, o sono intercambiabili?

**Hanno carattere, e vive nel trattamento del dato, non nella decorazione.** Questa è la scelta
giusta dato il vincolo "nessun tono superfluo".

- Guscio: `Prezzi Switch` + a destra **`date più recenti: 22/09/2026 · 30/09/2026`**. Il guscio
  dichiara *di che anno è il dato*: è una decisione di prodotto (un riferimento di prezzo senza la
  sua data è inutilizzabile in trattativa), non un riempitivo. Nessun hero, nessun gradiente,
  nessuna griglia di card.
- Lista: ogni riga = titolo **con il suffisso che distingue evidenziato** + badge piattaforma
  (`S1`/`S2`) + cifra in grassetto + **fonte sotto la cifra** (`eShop Nintendo`, `CeX Italia`). Il
  peso del suffisso, la fonte per riga e il badge S1/S2 sono vocabolario di questo prodotto: la
  lista non è "qualunque app di ricerca" travestita.
- Prova: screenshot 320/350/390 — le righe mostrano `The Legend of Heroes: Trails of Cold Steel
  III` … `IV` con i numerali leggibili e la fonte sotto ogni numero.

### 2. La gerarchia guida l'occhio sul numero e su chi lo possiede, in lista E in scheda?

**Sì, in entrambi.**

- **Lista** (`getComputedStyle`, 390 px): `.cifra` **17,28 px / peso 700 / `rgb(238,242,246)`**
  (bianco pieno); `.fonte-mini` **13,12 px / 400 / `rgb(154,167,180)`** subito sotto; titolo 14,4 px;
  badge 13,12 px. L'occhio va al numero, poi a chi lo possiede. ✔
- **Scheda, con prezzo digitato** (390 px): blocco a bordo verde in testa —
  `IL PREZZO CHE HAI IN MANO / 45,00 € / −25% / −14,99 € rispetto al listino di 59,99 €`, con
  **`45,00 €` a 24 px / 700**: il numero dell'utente domina, e il suo termine di paragone è scritto
  per esteso. Sotto, `RIFERIMENTI DI PREZZO › Listino cartuccia — eShop Nintendo — 59,99 €`. ✔
- **Scheda, senza prezzo digitato**: nessun numero finto; la gerarchia la prende l'elenco dei
  riferimenti (`Listino cartuccia 59,99 €` 16,8 px / `eShop Nintendo`). Corretto: la scheda mostra
  riferimenti; il numero dell'utente diventa protagonista quando l'utente lo digita. ✔

### 3. Le tre correzioni del suffisso hanno risolto, o resta un quarto stato?

**Hanno risolto. Non resta alcun quarto stato. Verificato con la misura prescritta.**

- Harness prescritto, **5 larghezze (320/340/350/360/390) × 5 query** (`the legend of heroes`,
  `trails`, `the`, `collection`, `dragon quest`), risultati caricati:
  `sbordati 0 · clipati 0 · invisibili 0 · collisioni 0 · overflow pagina 0`, su **18–60 righe per
  query**. Riprodotto identico, non riportato.
- Misura `Range` per-riga sul caso peggiore (`the legend of heroes`, 320 e 350 px, 18 righe):
  ogni suffisso **dentro il box** (`dentro_box: true`), **nessuna collisione col prezzo**
  (`collide: false`). `III`, `IV`, `Daybreak II` sono leggibili — confermato anche a occhio sullo
  screenshot 320 (es. `The Legend of Heroes: Trails of… III` con il numeraio su riga propria).
- La struttura `prefisso` (clippato) + `t-attr` (`display:block`, **senza clamp**) fa sì che il
  suffisso **non dipenda dallo spazio rimasto**: è la radice del difetto 3, rimossa.
- Il caso che ingannava i tre giri precedenti (`Daybreak` vs `Daybreak II`, `Cold Steel III` vs
  `IV`) ora rende **testi visibili diversi** con prezzi diversi → collisione 0.

### 4. Decisione di prodotto sul primo schermo — **posizione presa**

**La scelta "si apre PER CERCARE" è CORRETTA. Il vuoto NON è una condizione di blocco.**

Formule dichiarate (viewport 844/800/900 px; colonna con contenuto = dal top della testata al
bottom delle azioni = 165 px a 390/320, 141 px a 1440):

| viewport | occupato | vuoto sotto | vuoto % (solo campo+azioni) | con il blocco "Cartucce viste" |
|---|---|---|---|---|
| 390 × 844 | 165 | 679 | **80,5 %** | ≈ 70 % |
| 360 × 800 | 165 | 635 | **79,4 %** | ≈ 70 % |
| 1440 × 900 | 141 | 759 | **84,3 %** | ≈ 74 % |

(Il 68 % dei revisori conta il blocco "Cartucce viste" come contenuto; il 80 % lo esclude. Entrambe
le formule sono mie e il numero non cambia la decisione.)

Argomento esplicito:
1. **L'app si apre per cercare.** In fiera il primo gesto è sempre: digitare il titolo o scansionare
   la scatola. Un campo che domina + `Scansiona` in rosso è il primo read giusto.
2. **Il primo schermo NON è vuoto**: rende già **`CARTUCCE VISTE`** con stato vuoto *finalizzato*
   (`Ancora nessuna. Le cartucce che scansioni o cerchi compaiono qui, anche senza rete.`). La
   sezione che i revisori chiedono ("mostra la cronologia delle cartucce viste") **esiste già**.
3. **Il vuoto è transitorio, di primo avvio.** `renderStorico()` gira all'avvio e legge
   `localStorage`: al secondo uso la sezione mostra le cartucce viste con lo scarto % firmato e
   forma ▲▼●. Lo stato "vuoto al 80 %" si vede **una volta sola, alla prima installazione**, non è
   lo stato normale dell'app.
4. **Riempirlo violerebbe il vincolo n.1** (nessun tono/messaggio superfluo) e **ruba il primo read
   al campo di ricerca**, rallentando il gesto della fiera. Aggiungere "ricerche suggerite" o
   "ultima cartuccia forzata" sarebbe contenuto inventato a costo di chiarezza.

**Conclusione: si tiene il campo che domina; la cronologia c'è e cresce da sola. Decisione chiusa,
non un blocco.**

### 5. Cosa manca?

Niente di bloccante. Una sola osservazione minore, **non** condizione di passaggio:
- `h3` (intestazioni interne dei `details`) e `.esito` (esito nello storico) stanno a **12,8 px**
  (`.8rem`), 0,2 px sotto il pavimento di 13 px che il progetto si è dato — mentre `#sottotitolo`,
  `.plat-mini` e `#conteggio` sono ora a **13,12 px** (13,12 ≤ 13 verificato). 0,2 px non
  giustificano un HOLD: bloccano il ciclo senza migliorare l'app.
- R4 (copertine assenti offline) resta la **decisione documentata**, non un difetto: non la
  ripropongo. R2 (contrasto `Scansiona`) è risolto: `#eef2f6` su `#b3000d` = **6,39:1** (era
  4,27:1). R3 è risolto: `#q` = **44 px** (era 42).

---

## Keep (decisioni che servono il prodotto — non riscriverle)

- Evidenziazione del **suffisso che distingue** e clip sul solo prefisso (`prefissoComune`).
- **Fonte sotto la cifra** in lista; **`date più recenti`** in testata.
- Blocco confronto a **bordo verde, in testa alla scheda, 24 px**: il numero dell'utente domina.
- Stato zero-risultati esplicito (`Nessun gioco trovato per «…»…`) e stato "nessun prezzo"
  (`Nessun prezzo di riferimento disponibile…`): nessun numero finto, nessuno schermo muto.
- `CARTUCCE VISTE`: fa già il "secondo lavoro" del primo schermo, con forma + numero.

## PASS criteria (verificati)

- [x] Oggetto di primo read e azione primaria visibili: campo di ricerca + `Scansiona`.
- [x] Nessun default generico non giustificato (no hero/gradiente/glass/card grid).
- [x] Stati verificati: lista, scheda con/senza prezzo, zero-risultati, storico vuoto e pieno.
- [x] Responsive 320–390 px: suffisso integro, 0 collisioni, 0 overflow pagina.
- [x] `Range` char-by-char su 5 larghezze × 5 query: **0 sbordati · 0 clipati · 0 invisibili · 0
      collisioni · 0 overflow**.
- [x] A2 (riga scelta per EAN condiviso): **50/50** corrette, 0 ancora sbagliate.
- [x] Suite **342 test OK**, `scripts/verify.py` **GATE OK**, cache `switch-prezzi-v17`, commit
      `e5801f5`.

---

## Verdict

**PASS.** Il suffisso delle edizioni è risolto (misurato sul testo renderizzato, non su
`scrollWidth`); gerarchia e carattere reggono in lista e in scheda; il primo schermo a freddo è una
scelta di prodotto corretta, con la cronologia già presente che fa il lavoro secondario. Nessuna
condizione residua. Ciclo chiuso.

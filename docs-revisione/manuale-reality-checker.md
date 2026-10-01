# Manuale — Reality Checker: certificazione scettica delle 6 richieste dell'utente

Data: 2026-10-01 · Ruolo: `testing-reality-checker` (`.opencode/agents/testing-reality-checker.md`)
Oggetto: le **richieste** dell'utente (A–F), non un lavoro consegnato.
Stato di default: **NEEDS WORK**. Ogni verdetto qui sotto è sostenuto da una misura riproducibile.

## Metodo e prove

- **Payload servito** (`data/catalogo.json`, 2919 righe) letto e analizzato con Python.
- **Logica dell'app ESEGUITA davvero**: `app/app.js` caricato con uno stub DOM in Node 26
  (harness in `~/.hermes/cache/scratch/sim_storico.mjs`), poi simulate 12 schermate d'uso reale
  (apri gioco → digita prezzo → passa al successivo). Nessuna copia del sorgente: `app.js` è
  valutato così com'è. **I file dell'app NON sono stati modificati.**
- **`~/git/nswitch-db`**: `build/nswitch.db` interrogato (schema, uscite_fisiche, giochi, edizioni,
  regioni, tabelle di supporto).
- **Gate**: `python3 scripts/verify.py` → `GATE OK` (stato di partenza sano; i rilievi sotto sono di
  completezza, non di rottura).

Etichette di prova: **[MISURATO]** = numero da esecuzione reale · **[ESEGUITO]** = codice dell'app
girato nell'harness · **[LETTO]** = riga di sorgente/SQL.

---

## A) «Prezzo del gioco fisico come cifra di testa, eShop non per primo» — **FONDATO (premessa inesatta)**

**Cosa dice l'utente.** Vuole il prezzo della cartuccia in testa; il prezzo eShop è un plus ma non deve
venire per primo.

**Prova.**
- **[ESEGUITO]** Per un gioco con listino fisico, la cifra di testa della lista è `g.ancora` (media dei
  listini **FISICI**) → la fonte resa è `"eShop Nintendo"`. `fonteListino()` (`app.js:897`) preferisce il
  `listino_fisico`.
- **[LETTO]** Il commento in `app.js:595` è esplicito: «La cifra e' il LISTINO (il prezzo che si paga per
  la cartuccia nuova)». Il digitale **non** è la cifra di testa.
- **[MISURATO]** Minecraft: `listino_fisico` 29,90 (deku_deals) · `listino_digitale` 29,99 (deku_deals).
  La cifra mostrata (29,90) è il **fisico**; è solo l'**etichetta della fonte** a dire «eShop Nintendo».

**Verdetto: FONDATO nell'intento, ma la premessa è smentita dalla misura.** La richiesta operativa
«mostrare il prezzo fisico per primo» **è già lo stato attuale**: implementarla alla lettera è un no-op.
Il difetto vero non è «quale prezzo viene mostrato», è **come si nomina la fonte** — materia di C.

**Versione corretta della richiesta.** «La cifra di testa dev'essere un listino di cartuccia e la sua
etichetta non deve nominare un negozio digitale.» (Il resto è C.)

---

## B) «Di quale edizione è questa cartuccia? Europea? Italiana? Spagnola?» — **DA CORREGGERE**

**Prova.**
- **[MISURATO]** `cart_id` nel payload: **2356 / 2919 (80,7%)**. Suffissi: `EUR` 2311 · `EUR1` 33 ·
  `USA` 10 · `EUR2` 1 · `EUR3` 1. **Zero suffissi IT, zero JP.**
- **[MISURATO]** Regione dell'etichetta dei cart_id EU = `EU` **e** `AUS`: il cart_id `LA-H-BLBNA-EUR`
  è archiviato in nswitch-db **sia** sotto `EU` **sia** sotto `AUS`; un cart_id `EUR` condivide la
  copertina tra EU e Australia. **`EUR` = «Unione Europea», non «Italia».**
- **[MISURATO nswitch-db]** La regione `IT` **esiste** nella tabella `regioni` (9 regioni: ASI, AUS,
  CHN, CHT, EU, IT, JP, KOR, US) ma **0 uscite fisiche sono classificate IT** (EU 2905 · US 2498 · JP
  2137 · AUS 1190 · CHT 852 · KOR 713 · ASI 534 · CHN 14 · **IT 0**). Quanti giochi hanno una uscita IT:
  **0**. Solo 3 uscite nominano «ital» nel titolo regionale.
- **[MISURATO]** Il campo `regione_cartuccia` esiste in `db/catalogo.sqlite` (5 valori distinti) ma
  **non è nel payload** servito all'app (`cart_id` sì, `regione_cartuccia` no).

**Verdetto: DA CORREGGERE.** La domanda è legittima, ma la risposta che l'utente si aspetta
(«Italiana?») **non è supportata dai dati**: scrivere «Italiana» per un `cart_id` IT sarebbe falso
(nessun IT esiste) e scriverlo per un EUR sarebbe falso ugualmente (EUR ≠ Italia — la stessa etichetta
copre l'Australia). B, come posto, **creerebbe una seconda incomprensione** invece di risolverne una.

**Versione corretta della richiesta.** «Mostra la REGIONE DELL'ETICHETTA della cartuccia (EU / US / JP /
IT) e dì cosa significa: è la regione stampata sulla confezione, **non** il Paese di vendita. Per
l'edizione usa `edizione` / `regione_edizione` (già popolati: `edizione` 257, `regione_edizione` 625).
La parola «Italiana» non entra finché il dato non la sostiene.»

---

## C) «"eShop Nintendo" è poco intuitivo; "store nintendo"/"store online"…» — **DA CORREGGERE**

**Prova.**
- **[MISURATO]** Giochi con fonte di testa etichettata «eShop Nintendo» (`deku_deals` → `ETICHETTE_FONTE`):
  **1138 con listino FISICO** (etichetta «eShop» su una cifra di cartuccia) + **11 con solo listino
  digitale** (etichetta lì corretta).
- **[MISURATO] La SECONDA via, che l'utente non nomina.** La cifra di testa della lista, per natura:
  | natura della cifra di testa | giochi | % |
  |---|---|---|
  | **nessuna cifra (—)** | 1422 | 48,7% |
  | listino fisico (ok) | 1138 | 39,0% |
  | **statistica `usato_negozio`** | 346 | 11,9% |
  | **listino DIGITALE (unico)** | 11 | 0,4% |
  | **statistica `minimo_negozio_oggi`** | 2 | 0,1% |
  Quindi **359 giochi mostrano come cifra di testa qualcosa che NON è un listino fisico**: 11 un listino
  digitale (es. DARQ 24,99, HOT WHEELS 29,99), **348 una statistica CeX/Vinted**. Per questi, rinominare
  la fonte non basta: la cifra stessa è di natura diversa.

**Verdetto: DA CORREGGERE.** La diagnosi (l'etichetta è fuorviante) è giusta, ma: (1) «Store online»
**reintroduce** l'ambiguità che si vuole togliere — «online» si legge digitale quanto «eShop»; (2) un
semplice rename **non tocca la seconda via**, che è il problema più grande (359 giochi).

**Versione corretta della richiesta.** «L'etichetta della fonte deve descrivere **il tipo di numero**, non
solo lo script che l'ha prodotto: per un `listino_fisico` → «listino cartuccia»; per un
`listino_digitale` → «eShop Nintendo». In più: la cifra di testa dev'essere un lista, e se è una
statistica va **nominata come tale** (es. «usato in negozio»), mai lasciata identica a un listino.»

---

## D) «Rimuoviamo "Hai un prezzo in mano? Confronta…"» — **DANNOSO**

**Cosa si perde rimuovendolo** (dossier: alimenta `bloccoConfronto`, lo storico, `esitoStorico`). **[ESEGUITO]**
Simulazione di un uso reale (12 schermate, un prezzo digitato a ogni apertura):

| | storico completo (campo presente) | storico senza il campo (D) |
|---|---|---|
| voci di storico | 12 | 12 |
| **voci con prezzo digitato** | **12** | **0** |
| **voci con scarto** | **10** | **0** |
| voci con ancora | 10 | 10 |

- **[ESEGUITO]** `esitoStorico(g, null)` → `null`. La forma **▲ sopra ▼ sotto ● uguale** (`app.js:103-132`)
  esiste **solo** col prezzo digitato: senza campo, l'esito è `null` su **12/12** voci.
- **[ESEGUITO]** `bloccoConfronto(g, null)` → **0 caratteri** (blocco muto); `bloccoConfronto(g, 20)` →
  **297 caratteri** (numeri + riferimento nominato).
- **[MISURATO]** Il campo è disegnato solo dove esiste un riferimento: **1497/2919 (51,3%)**. Sui 1422
  giochi senza riferimenti non esiste già — per quelli D non cambia nulla; per la metà con dati, toglie:
  il confronto vivo, lo scarto salvato e la forma. **1492 giochi hanno ≥2 riferimenti**: è lì che il
  campo lavora.
- **[LETTO]** Lo storico salva `prezzo`, `scarto`, `riferimento`, `quando` (`app.js:87-96`) e la scheda
  li ridisegna (`app.js:698-732`). Il campo è **l'unica sorgente** del «prezzo in mano»: rimosso, il
  ramo che lo popola muore e restano solo l'ancora e `null`.

**Verdetto: DANNOSO.** Il rimedio distrugge due funzioni che funzionano (confronto vivo, storico con
scarto e forma) per eliminare un'attrito che è **di etichetta**, non di presenza del campo. In fiera
«una mano, fretta», il confronto è il gesto centrale: toglierlo senza compensazione toglie la ragione
d'uso dello storico. **Il rimedio fa più danno della cura.**

**Versione corretta della richiesta.** «Se il campo è d'intralcio, **non cancellarlo**: resta la sola
sorgente del prezzo in mano. Va reso facoltativo (chiuso dietro un tocco) e la sua etichetta deve
descrivere il metro del confronto. Se invece si decide di rimuoverlo, si rimuovono **insieme** — e lo si
dichiara — il confronto in scheda, il salvataggio in storico e la forma ▲▼●, con la perdita accettata.»

---

## E) «Un prezzo minimo di riferimento, a destra del titolo» — **DA CORREGGERE**

**Prova (il "minimo" è ambiguo, e spesso è il prezzo sbagliato).**
- **[MISURATO] Minimo fra i prezzi di ACQUISTO** (minimo negozio / usato) su 1149 confrontabili:
  - **minimo > listino (fuorviante in alto): 5** — es. DARQ 24,99 → min 25,00; OVERLORD 24,99 → 40,50;
    Prinny NIS Classics 39,99 → 73,89; Zengeon 19,99 → 27,91.
  - minimo == listino: 513 · minimo < listino: 631.
- **[MISURATO] Minimo su TUTTE le statistiche** (incluso ciò che il negozio **paga a te**, ritiro):
  il minimo è un prezzo di **RITIRO** in **752/1497 (50%)** dei giochi. Esempio l'utente: Minecraft —
  listino 29,90; statistiche: `acquisto_contanti 11,00`, `usato_mediano 15,00`, `usato_negozio 22,00`,
  `minimo_negozio_oggi 29,90`, `permuta 14,00`. Il "minimo di riferimento" sarebbe **11,00 €** — la cifra
  che il negozio **paga a te**, il **63% sotto** il prezzo della cartuccia.
- **[VISTO — screenshot 320px** `docs-revisione/giro6-rc-A3-lista-320.png`**]** La riga è già piena:
  `Titolo [S1] 12,00 € / CeX Italia` in larghezza 320px. Una terza cifra non ha spazio: va a capo o
  tronca. E in **questa stessa lista** il troncamento ha già causato un difetto pagato — il suffisso
  dell'edizione che sparisce (`app.js:631-638`; «Trails of Cold Steel III» vs «IV»).

**Verdetto: DA CORREGGERE.** Il desiderio (un riferimento rapido) è ragionevole, ma «il minimo» senza
qualificatore è **fuorviante** in 752 casi su 1497 (è un prezzo di ritiro) e in 5 casi è più alto del
listino. Aggiungerlo crudo a destra del titolo, in 320px, peggiora la riga già densa.

**Versione corretta della richiesta.** «Nella lista, **accanto al listino e solo quando differisce**, mostra
il **minimo in negozio oggi** *nominato* («minimo in negozio»), non un numero nudo; oppure lascia il
minimo nella scheda (dov'è già). Il minimo **non** include i prezzi di ritiro.»

---

## F) «Raccogliere tutti i dati utili per ogni edizione fisica da `~/git/nswitch-db`» — **DA CORREGGERE**

**Prova — cosa è popolato e cosa è NULL in nswitch-db.**
- **[MISURATO] `uscite_fisiche` (10843 righe) — ottimo su questi campi:**
  | campo | popolato | NULL |
  |---|---|---|
  | `cart_id` | 9463 | 1380 |
  | `data_uscita` | 10797 | 46 |
  | `edizione_info` | 10395 | 448 |
  | `verificato_da` | 9448 | 1395 |
  | `id_pub` | 10838 | 5 |
  | `numero_lp` | 672 | 10171 |
  | `id_etichetta` | 672 | 10171 |
  | `altre_info` | 283 | 10560 |
- **[MISURATO] `giochi` (4628 righe) — quasi tutto VUOTO:**
  | campo | popolato | % |
  |---|---|---|
  | `descrizione` | 27 | 0,6% |
  | `giocatori_max_locale` | 27 | 0,6% |
  | `dimensioni_dati_gb` | 25 | 0,5% |
  | `linguaggio_interfaccia` | 27 | 0,6% |
  | `linguistic_voicing` | 27 | 0,6% |
  | `note_general` | 24 | 0,5% |
  `multiplayer_online` / `cross_save` / `cloud_saves` hanno `DEFAULT FALSE`: risultano **non-NULL** ma il
  valore è quasi sempre il default, non un dato.
- **[MISURATO] Tabelle di supporto — copertura su 4628 giochi:** `giochi_funzionalita` 25 (1%) ·
  `giochi_lingue` 5 (0%) · `giochi_pegi` 27 (1%) · `giochi_generi` 27 (1%) · `giochi_publishers` 27 (1%)
  · `giochi_developers` 27 (1%) · `compatibilita_gioco` 25 (1%). `bundles` 2 righe · `dlc` 6 ·
  `contenuti_bundle` 3 · `achievements_statistiche` 6.
- **[MISURATO] Campione casuale di 50 giochi (seed 42)**: su `giochi` **0/50** hanno `descrizione`,
  `giocatori_max_locale`, `dimensioni_dati_gb`, `linguaggio_interfaccia`; **0/50** hanno righe in
  `giochi_funzionalita` / `giochi_lingue` / `giochi_pegi` / `giochi_generi`. (Con Minecraft conferma il
  dossier: `giocatori_max_locale`, `dimensioni_dati_gb`, `linguaggio_interfaccia` = `None`.)
- **[MISURATO] Il codice a barre NON è in nswitch-db.** Nessuna tabella/colonna `barcode`/`ean` sulle
  uscite; l'unica è `edizioni.codice_ean`, popolata su una manciata di righe della tabella `edizioni`
  (28 righe, per lo più seed dimostrativi). I **919 barcode** dell'app vengono da un'altra fonte
  (`scripts/fetch_barcodes.py`), non da questa join.
- **[MISURATO] Regioni: 9 definite, ma `IT` ha 0 righe** (già in B). `stato` = rilasciata/annunciata ·
  `solo_ciab` 151 = 1 (scatola con codice, NON cartuccia) · `edizioni` 28 · `etichette_lp` 16 (SURG, LRG,
  RAG, SLG…).

**Verdetto: DA CORREGGERE.** La fonte è **eccellente** per `cart_id`/HAC, regione dell'etichetta,
edizione, `numero_lp`, `stato`, `publisher` (9463–10838 righe su una base di 10843). È **vuota** su tutto
il resto: `giochi` è popolato all'1% circa, il codice a barre non c'è se non in `edizioni.codice_ean`.
**Non si può promettere un campo che la fonte non ha** (F dice «tutti i dati… il codice a barre sul retro,
varianti per regione, edizioni deluxe»).

**Versione corretta della richiesta.** «Estrarre da nswitch-db **solo i campi con copertura alta** —
`cart_id` (codice HAC), regione dell'etichetta, `edizione`/`edizione_info`, `numero_lp`, `stato`,
`publisher`, `data_uscita` — con un **gate di copertura per campo** (se è NULL per la maggioranza, il
campo non si mostra). Per il codice a barre restare sulla fonte dell'app. Non promettere campi che la
fonte ha NULL.»

---

## Sintesi

| punto | verdetto | prova chiave |
|---|---|---|
| **A** prezzo fisico in testa | **FONDATO** (premessa inesatta) | già lo stato attuale: 29,90 è il `listino_fisico`; il difetto è l'etichetta → C |
| **B** «Europea? Italiana?» | **DA CORREGGERE** | 0 uscite IT; `EUR` = EU, condiviso con AUS → «Italiana» sarebbe falso |
| **C** rinominare «eShop Nintendo» | **DA CORREGGERE** | 1138 etichette «eShop» su cifre fisiche **+ 359 cifre di testa non-fisiche** (11 digitali, 348 statistiche) |
| **D** rimuovere «Hai un prezzo in mano?» | **DANNOSO** | senza campo: storico 12→0 con prezzo, 10→0 con scarto, forma ▲▼● persa su 12/12 |
| **E** minimo a destra del titolo | **DA CORREGGERE** | minimo = prezzo di ritiro nel 50%; 5 casi > listino; riga 320px già piena |
| **F** raccogliere «tutti i dati» | **DA CORREGGERE** | `giochi` popolato ~1%; barcode assente da nswitch-db; campione 50: 0/50 su ogni campo caratteristica |

**Un punto è DANNOSO: D.** Tre richieste (B, C, F) vanno corrette prima di implementarle; una (A) è
fondata ma già soddisfatta e va riallineata a C. Nessun file dell'app è stato modificato.

**Prossimo passo obbligatorio prima di chiudere la revisione**: decidere, insieme, il destino del campo
`#prezzo` (D) e della cifra di testa per i 359 giochi non-fisici (C) — sono la stessa decisione sul
«metro» del prezzo.

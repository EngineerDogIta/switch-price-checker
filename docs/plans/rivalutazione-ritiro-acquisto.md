# Piano — rivalutazione delle sezioni «Acquisto» e «Ritiro dal negozio»

> Consultazione preliminare del team di design gia' svolta (UX Researcher, UI Designer,
> UX Architect, Persona Walkthrough). Le sintesi sono integrate qui sotto come decisioni.
> Lingua: **italiano** in codice, commenti, docstring, test, commit.
>
> **Stato: piano, nessuna riga di codice scritta.** Ogni numero «misurato» viene da
> `data/catalogo.json` (2919 giochi) letto il 2026-10-02.

---

## 1. Cosa chiede l'utente (verbatim, tradotto in requisiti)

- Nelle due sezioni della scheda (**«Chiesti in negozio»** e **«Ritiro dal negozio»**)
  non serve piu' una riga per fonte.
- Per l'**acquisto** servono tre numeri: **minimo, media, listino**.
- Per la **vendita/ritiro** servono tre numeri: **minimo, media, massimo**.
- L'etichetta a schermo e' **«media»** (parola breve), non «media dei prezzi raccolti».
- La **media d'acquisto e' pesata per tipo** (vedi §2); il **listino resta fuori dalla media**
  ed e' solo una cella (e' un prezzo di lancio, non un prezzo pagato oggi — decisione presa
  dopo la consultazione statistica).
- I due blocchi vanno **allineati in colonna quasi a confronto** (stessa griglia di 3 celle,
  cosi' minimo↔minimo, media↔media si leggono sulla stessa verticale).
- **«Non mi e' utile sapere se e' di CeX o meno»**: i nomi delle fonti non devono
  dominare la lettura; i numeri si leggono in fretta.
- Il **grafico dello storico** prezzi verra' **dopo**, in separata sede: qui si lascia
  solo il posto e l'interfaccia pronta.

Vincolo non negoziabile del progetto (README): **ogni numero porta fonte e data**. La
tensione «niente fonti in vista» / «ogni numero ha una fonte» e' il cuore di questo piano.

---

## 2. Mappatura dei dati (misurata su `data/catalogo.json`)

| Blocco | Tipi che entrano | Cosa produce |
|---|---|---|
| **Acquisto** | **media**: `statistiche` `minimo_negozio_oggi`, `usato_negozio`, `usato_mediano` · **cella a parte**: `listini.listino_fisico` | minimo, media (pesata), listino |
| **Ritiro** | `statistiche`: `acquisto_contanti`, `permuta` | minimo, media (pesata), massimo |

- **Listino** = primo `listini[tipo === "listino_fisico"].valore` — **non** `listino_digitale`
  (stessa regola di DEC-2 in `app.js:633` e `test_cifra_di_testa.py`). E' **solo una cella**:
  **non entra nella media** (decisione rivista dopo la consultazione statistica: e' un prezzo
  di lancio, non un prezzo pagato oggi; e' sempre ≥ del minimo, 0 casi sopra su 1138).
- **Media d'acquisto** = **media pesata per tipo** dei valori delle statistiche d'acquisto,
  **deduplicati** (valori uguali contano una volta). Pesi:
  `usato_negozio` **1,5** (prezzo retail realmente pagato, stabile) · `minimo_negozio_oggi`
  **1,0** (e' un minimo: sottostima) · `usato_mediano` **1,0** (gia' una mediana, prezzo
  *chiesto*). Il peso si applica solo ai tipi presenti, poi si normalizza.
- **Media di ritiro** = **media pesata** fra `acquisto_contanti` **1,5** (liquidita' immediata,
  pavimento certo) e `permuta` **1,0** (credito, vale meno del contante); `usato_negozio`
  **non** entra (e' il prezzo a cui il negozio *vende*, non *ritira*).
- **`n` (offerte/annunci/copie) non si usa come peso**: misura cose diverse (offerte eShop ≠
  copie retail ≠ annunci privati) ed e' **0 in 991 righe CeX**. E' solo **confidenza**, mostrata
  nel dettaglio. **Non si somma mai** fra fonti. Ogni fonte conserva il proprio `n`.

### Copertura reale (per dimensionare le cautele)

```
tot giochi 2919
acquisto — n. fonti per gioco: 0 -> 1422 · 1 -> 1080 · 2 -> 406 · 3 -> 11
vendita  — n. fonti per gioco: 0 -> 2166 · 2 -> 753   (mai 1: contanti e permuta stanno in coppia)
listino fisico: 1138
valute miste fra acquisto e vendita: 0
giochi con  vendita_max > acquisto_min: 7   (il caso che confonde la direzione)
```

Conseguenze che il piano deve affrontare:
- **1080 giochi hanno una sola fonte d'acquisto** (di cui **736 solo `minimo_negozio_oggi`**,
  cioe' un minimo di offerte online, non un prezzo): `minimo == media` e la «media» e' una
  copia, non un consenso. Va dichiarato nel dettaglio, non nascosto.
- **406 con due**, **11 con tre**: solo 417 giochi su 2919 hanno una media che aggrega
  piu' di una fonte. La media e' quindi spesso un numero di facciata.
- **Ritiro con 2 valori fissi**: la `media` pesata (contanti 1,5 / permuta 1,0) e' vicina al
  contante — informativo (contanti e permuta sono due forme di ritiro), ma non e' un mercato.
- **Il listino e' sempre ≥ del minimo** (0 casi sopra su 1138): tenerlo fuori dalla media evita
  di gonfiarla verso il prezzo di lancio.

### Le fonti sono dinamiche, la provenienza no (decisione dell'utente)

Gli store cambiano e i prezzi cambiano: l'insieme delle fonti **non e' fisso** (oggi Deku, CeX
e pochi casi Vinted; domani altri). L'aggregazione deve quindi essere **data-driven**: si
guida sui `tipo` e sui valori presenti nel payload, **mai su un elenco cablato di fonti**.
La **provenienza** (fonte + data per ogni numero) e' invece un dato stabile e obbligatorio, e
resta nel dettaglio. In futuro i dati saranno piu' omogenei; per ora la media si fa con quel
poco che c'e', ed e' accettato.

---

## 3. Decisioni di design (sintesi della consultazione preliminare)

**D1 — Due blocchi al posto della tabella per fonte.** La sezione primaria mostra due
riquadri direzionali; le righe per fonte spariscono dalla vista a colpo d'occhio.

**D2 — Titoli direzionali invariati.** Si tengono **«Chiesti in negozio»** e **«Ritiro dal
negozio»** (gia' testati in `test_riferimenti.py:264`): la parola «Ritiro» e' cio' che
impedisce di leggere il massimo di ritiro come un prezzo da pagare — il rischio n. 1
segnalato dal Persona Walkthrough (7 giochi reali hanno `vendita_max > acquisto_min`).
Niente verbi all'imperativo («Quanto paghi»): il vocabolario del progetto e' nominale
(`test_riferimenti.py:163`).

**D3 — Le fonti non si mostrano, ma non si perdono.** I nomi CeX/Deku/Vinted escono dalla
vista principale e vivono in **un solo `<details>` richiudibile condiviso**, sotto i due
blocchi: **«Fonti e date (N)»**, con una riga per ogni metrica → fonte · data · n. E' anche
l'**audit trail della media**: e' li' che i pesi per tipo diventano verificabili (con
l'etichetta della natura di ogni numero). Cosi' il requisito «lettura veloce» e la regola
«mai un numero senza fonte» convivono. **Un dettaglio unico, non uno per blocco**: due
contenitori competerebbero e raddoppierebbero il rumore.

**D4 — Una data per blocco.** Sotto il titolo di ciascun blocco, la/le date dei numeri di
quel blocco (idioma `.date-gruppo` gia' esistente, `app.js:422`). Nel dettaglio condiviso
la fonte+data di ogni singolo numero.

**D5 — Nessun numero «eroe», celle allineate fra i due blocchi.** Nel blocco i tre valori
sono paritari (nessun giudizio implicito) e i due blocchi usano **la stessa griglia di tre
colonne**, cosi' minimo↔minimo, media↔media e il terzo valore si leggono sulla stessa
verticale e il confronto acquisto/vendita e' immediato. L'etichetta della seconda cella e'
**«media»**. Ordine da sinistra: `Minimo · media · Listino` e `Minimo · media · Massimo`.

**D6 — L'accorpamento al 2% (minimo ≈ listino) sparisce.** Con minimo e listino in celle
distinte, la fusione `minimo-in-coda` di `riferimentiPrezzo` (`app.js:1046`) non ha piu'
consumatore. **Perdita dichiarata**: i 516 giochi accorpati oggi mostreranno due celle con lo
stesso numero. E' accettabile perche' le celle hanno etichette diverse e dicono cose diverse
(prezzo pagato vs prezzo di lancio).

**D7 — Assenza = `—`, mai zero, mai una parola al posto di un numero.** Un blocco con zero
valori mostra comunque le sue celle a `—`; un numero presente ma senza fonte/data non esiste
nei dati attuali e non va inventato. Se **entrambi** i blocchi sono vuoti, resta la frase
di stato attuale (`test_ui_revisione.py:380`): «Nessun prezzo di riferimento disponibile…
Prova a cercare il titolo».

**D8 — Il grafico non si progetta adesso.** Si predispone solo l'interfaccia: la funzione di
aggregazione restituisce anche le fonti grezze (`fonti[]`), riutilizzabili da un futuro
`seriePrezzo(uid)`. **Lacuna da verbalizzare**: il payload esportato contiene solo lo
snapshot corrente, **non** lo storico (il log append-only `prezzi-YYYY.ndjson` non entra in
`data/catalogo.json`). Il grafico richiedera' un export dedicato — fuori da questo piano.

---

## 4. Forma dell'interfaccia proposta

```
Riferimenti di prezzo
┌─ Chiesti in negozio ──────────────────────────┐
│ letto il 30/09/2026                            │
│  Minimo      media      Listino                │
│  15,00 €     24,60 €    29,90 €                │
└────────────────────────────────────────────────┘
┌─ Ritiro dal negozio ──────────────────────────┐
│ letto il 30/09/2026                            │
│  Minimo      media      Massimo                │
│  11,00 €     12,50 €    14,00 €                │
└────────────────────────────────────────────────┘
▸ Fonti e date (6)
     Minimo in offerta   Deku Deals · letto il 22/09/2026
     Usato in negozio    CeX Italia · letto il 30/09/2026  (8 offerte)
     …
```

Esempio (Minecraft): statistiche d'acquisto 29,90 (minimo offerta, peso 1,0) · 22,00 (usato
CeX, peso 1,5) · 15,00 (Vinted, peso 1,0) → **media 22,26 €**; minimo 15,00, listino 29,90
(solo cella, fuori dalla media).

- Griglia a **3 colonne** (`repeat(3, 1fr)`) per blocco, con esattamente **3 figli**
  emessi (il test `TestGrigliaStorico` di `test_layout.py` conta i figli: qui si applica lo
  stesso principio per non lasciare colonne orfane). Etichetta sopra, valore sotto,
  `tabular-nums`, valore `nowrap` (a 320px una cella ~90px, «29,90 €» ~45px).
- Classi **nuove solo se emesse** (`TestNessunCssMorto`, `test_layout.py:268`): `.riepilogo`,
  `.riepilogo-celle`, `.riepilogo-cella`, `.riepilogo-etichetta`, `.riepilogo-valore`.
- Il dettaglio **«Fonti e date»** riusa `.prezzi li` / `.lato` / `.meta` esistenti e i
  sotto-titoli «Chiesti in negozio» / «Ritiro dal negozio» per mantenere la direzione.
- L'attuale `<details>` **«Listini e statistiche»** confluisce in «Fonti e date»: un solo
  contenitore richiudibile, non due che competono (indicazione dell'UI Designer). `g.note`
  resta una `.nota`.

---

## 5. Architettura del codice

- Nuova funzione **pura** `riepilogoPrezzi(g)` in `app/app.js`, **dentro i marcatori**
  `=== riferimentiPrezzo: inizio/fine ===` cosi' l'estrattore di `test_riferimenti.py`
  continua a funzionare.
  Firma: `riepilogoPrezzi(g) -> { acquisto, vendita }` dove ogni blocco e':
  ```
  { esiste, direzione, minimo, medio, massimo, listino, valuta,
    fonti: [{ tipo, etichetta, valore, valuta, n, fonte, data_lettura }],
    n_fonti, date, valute_miste }
  ```
- Nuovo renderer sottile `bloccoRiepilogo(g, rie)` chiamato da `renderRisultato`
  (`app.js:349`). `riferimentiPrezzo(g)` puo' essere **riusata internamente** per costruire
  `fonti[]` (mantiene una sola logica di etichette/filtri), oppure sostituita: da decidere in
  Task 1 in base a quanto codice resta condiviso.
- **Nessun cambio alla pipeline** (`scripts/canonico.py`, `scripts/esporta.py`): tutti i
  valori necessari sono gia' nel payload (`listini`, `statistiche` con `fonte`,
  `data_lettura`, `n`, `valuta`). Questa e' una rivalutazione **solo frontend**.
- `mostraLista` **non** chiama `riepilogoPrezzi`: `test_cifra_di_testa.py:169` vieta
  `riferimentiPrezzo(g)` dentro `mostraLista`, e la regola va estesa alla nuova funzione.

---

## 6. Fasi e task

### Fase A — Fondazione (dati + test, UI invariata)

**Task A1 — `riepilogoPrezzi(g)` pura, con test scritti prima.**
- [ ] La funzione filtra `statistiche` per i due insiemi di tipi e legge il `listino_fisico`;
      calcola **minimo** (semplice), **media** (pesata per tipo) e **massimo** (semplice, solo
      ritiro); **il listino NON entra nella media**, e' solo cella; deduplica i valori uguali;
      gestisce valuta mista (sopprime la media e marca `valute_miste`); restituisce `fonti[]`
      con fonte/data/n.
- [ ] **Pesi per tipo** (`usato_negozio` 1,5; `minimo_negozio_oggi` 1,0; `usato_mediano` 1,0;
      `acquisto_contanti` 1,5; `permuta` 1,0), normalizzati sui tipi presenti. **`n` non e' un
      peso**: viaggia solo in `fonti[]` come confidenza.
- [ ] **Guidata dai dati, non da un elenco di fonti**: nessun nome di store cablato
      (`deku_deals`, `cex_it`, `vinted_switch_deals`) nel codice di aggregazione; le fonti si
      scoprono dai `tipo`/`fonte` presenti nel payload.
- [ ] `minimo`/`media`/`massimo`/`listino` sono `null` quando assenti — mai `0`.
- [ ] `listino_digitale` **non** diventa listino e **non** entra nella media.
- [ ] Nuovo `tests/test_riepilogo.py` che **esegue** la funzione con Node (stesso metodo di
      `test_riferimenti.py`): mappatura, fixture nota (verifica del calcolo pesato), verifica
      che il listino NON entri nella media, fonte singola, solo listino, nessuna fonte, valori
      uguali deduplicati, valuta mista, digitale-solo, e il test di mutazione (togliere il
      filtro fisico fa rientrare il digitale).
- **Verifica:** `python3 -m unittest tests.test_riepilogo -v` verde; i test esistenti
  restano verdi (nessuna UI toccata).
- **Dipendenze:** nessuna. **Dimensione:** M (2-3 file).

### Checkpoint A
- [ ] `tests.test_riepilogo`, `tests.test_riferimenti`, `tests.test_cifra_di_testa` verdi.
- [ ] `app/index.html` non ancora ricostruito: la UI non e' cambiata.

### Fase B — Rendering e stile

**Task B1 — `bloccoRiepilogo` + innesto in `renderRisultato`.**
- [ ] La vista primaria mostra i due blocchi; le righe per fonte migrano in un unico
      `<details>` **«Fonti e date (N)»**.
- [ ] Stato vuoto: i due blocchi entrambi vuoti → resta la frase attuale con «Prova a
      cercare il titolo»; un blocco solo vuoto → celle a `—`.
- [ ] Nessun `id`/classe reintroduce il confronto rimosso (`test_riferimenti.py:193`).
- **Verifica:** probe nel browser a 390px e 1200px; screenshot della scheda Minecraft e di un
  gioco senza dati.
- **Dipendenze:** A1. **Dimensione:** M (2-3 file).

**Task B2 — CSS `.riepilogo` e aggiornamento dei test di layout.**
- [ ] Griglia 3 colonne **condivisa dai due blocchi** (stessa verticale per minimo/media/terzo
      valore); 3 figli emessi per blocco; etichetta `.82rem` (`--tenue`), valore ≥`.9rem`
      `tabular-nums`; bersagli/tocchi invariati.
- [ ] Aggiungere le nuove classi all'emettitore e al CSS nello stesso commit (niente CSS morto).
- [ ] Verificare contrasto e leggibilita' con `test_layout.py`.
- **Verifica:** `python3 -m unittest tests.test_layout -v`.
- **Dipendenze:** B1. **Dimensione:** S-M.

### Checkpoint B
- [ ] La scheda mostra i due blocchi e il dettaglio fonti; nessuna regressione visiva a 320px.
- [ ] Revisione umana del layout prima di riscrivere i test «storici».

### Fase C — Adeguamento dei test esistenti (decisioni dichiarate, non test aggiustati)

**Task C1 — Riscrivere i test che descrivevano la tabella per fonte.**
- [x] `test_ui_revisione.py`: il test del «guscio vuoto» adeguato al nuovo guard
      (`if (!quante) return`), con la perdita dichiarata nel docstring.
- [x] `test_cifra_di_testa.py`: la regola «niente aggregazioni in `mostraLista`» estesa a
      `riepilogoPrezzi(g)`.
- [x] `test_riferimenti.py`: **NON riscritto** (deviazione dal piano, dichiarata). Il test
      resta perche' `riferimentiPrezzo` e' stata CONSERVATA ed e' ora il corpo del dettaglio
      «Fonti e date»: i suoi test continuano a sorvegliare la tabella per fonte. La
      riformulazione di P5 esiste in `tests/test_riepilogo.py` (ogni voce di `fonti[]` porta
      fonte+data+n), non duplicata in `test_riferimenti.py`.
- [x] `test_minimo_lista.py`: l'accorpamento al 2% **NON rimosso** (seconda deviazione,
      dichiarata): vive nella RIGA DELLA LISTA (`mostraLista`), che non e' cambiata. Il
      riepilogo di scheda non accorpa piu' (minimo e listino sono due celle), quindi la
      perdita D6 e' reale lato scheda e il test lato lista resta valido.
- **Verifica:** `python3 -m unittest discover -s tests -t .` → **368 test OK** (1 skip
  Selenium), in aggiunta ai 21 di `test_riepilogo.py`.
- **Dipendenze:** B2. **Dimensione:** M (4 file di test).

### Fase D — Chiusura

**Task D1 — rigenerare l'artefatto e il gate.**
- [x] `python3 scripts/esporta.py && python3 scripts/build.py`.
- [x] `CACHE` in `app/sw.js` alzata da `switch-prezzi-v29` a `switch-prezzi-v30`.
- [x] `python3 scripts/verify.py` → **GATE OK**, `exit=0`.
- [x] Suite completa + probe browser (`probe_desktop.js`, `probe_disallineamento.js`) verdi
      dentro la suite.
- **Nota idempotenza.** `build.py` da solo e' idempotente (due run → stesso `sha256`).
      La pipeline completa `esporta.py && build.py` **non** lo e' byte-per-byte perche'
      `esporta.py` timbra `generato` con l'ora corrente (preesistente): le due esecuzioni
      differiscono per quei byte. Le due affermazioni convivono.

### Checkpoint finale
- [x] Tutti i test verdi (368 OK); gate `exit=0`; `build.py` idempotente.
- [x] README aggiornato (descrizione dell'app e passo 4 della guida).
- [x] Revisione indipendente (Evidence Collector, Reality Checker, Code Reviewer, Brand
      Guardian): 3 bloccanti trovati e risolti (cache `sw.js`, README, data mancante sui
      listini), piu' difetti maggiori (intestazione «Listini» vuota su 348 giochi, listino
      duplicato nel dettaglio, valuta mista globale invece che per blocco, arrotondamento in
      centesimi, due test vacui) e minori, tutti chiusi.

---

## 7. Rischi e mitigazioni

| Rischio | Impatto | Mitigazione |
|---|---|---|
| «Media» letto come *valore di mercato* | Alto | Il dettaglio mostra le fonti, gli `n` e il conteggio; 1080 giochi mono-fonte (736 solo minimo-negozio) dichiarano la copertura |
| Inversione acquisto/vendita (max ritiro > min acquisto) | Alto (7 casi reali) | Titoli direzionali «Chiesti/Ritiro» mantenuti; i due blocchi **allineati in colonna** per il confronto; il dettaglio conserva i sotto-titoli |
| Media pesata percepita come "piu' vera" del dovuto | Medio | I pesi sono una scelta editoriale, non una stima: il dettaglio li rende verificabili e la copertura (`n_fonti`) dice quanto la media aggrega davvero |
| `n` usato come peso (falsa precisione) | Medio | Rifiutato: `n` misura unita' diverse ed e' 0 in 991 righe CeX; resta solo confidenza nel dettaglio |
| Aggregazione cablata sulle fonti sbagliate | Medio | Guidata dai `tipo`/valori del payload, non da un elenco di store: le fonti cambiano, l'insieme no |
| Tre cifre identiche con fonte singola che fingono consenso | Medio | `n_fonti` esposto; nel dettaglio «un solo rilevamento» quando `n_fonti < 2` |
| Date diverse fra fonti (22/09 vs 30/09) mediadas | Medio | Una data per blocco; ogni fonte porta la sua data nel dettaglio |
| Perdita di informazione togliendo le righe per fonte | Basso (recuperabile) | Le righe esatte restano nel `<details>` unico condiviso; nessun dato rimosso dal payload |
| Valuta mista nel blocco | Basso (0 casi oggi) | Specchia `media_listini_fisici`: media soppressa, `valute_miste` vera, degrada alle righe per fonte |
| Doppio contenitore richiudibile | Basso | «Listini e statistiche» confluisce in «Fonti e date»; un solo `<details>` |
| Lo storico non e' nel payload | (futuro) | Verbalizzato in D8: il grafico richiedera' un export dedicato |

---

## 8. Decisioni chiuse e domande residue

Decisioni dell'utente (tutte chiuse):
1. Etichetta della cella centrale → **«media»**.
2. Listino nella media → **fuori dalla media, solo cella** (deciso dopo la consultazione:
   e' un prezzo di lancio, sempre ≥ del minimo).
3. Vendita → **min · media · max**, pesata per tipo.
4. Terza cella dell'acquisto → **`Listino`**, blocchi **volutamente asimmetrici**
   (`min · media · listino` vs `min · media · massimo`).
5. Vinted (15 giochi) → **accettato**: media con quel poco che c'e'.
6. Dettaglio fonti → **unico e condiviso «Fonti e date»**.
7. Calcolo → **media pesata per tipo** (1,5 / 1,0), **niente peso per `n`** (solo confidenza).
   Pesi emersi dalla consultazione (general + statistician), da fissare in codice:
   acquisto `usato_negozio` 1,5 · `minimo_negozio_oggi` 1,0 · `usato_mediano` 1,0;
   ritiro `acquisto_contanti` 1,5 · `permuta` 1,0.

Nessuna domanda bloccante residua. Il piano e' eseguibile dalla Fase A.

---

## 9. Fuori scope (da pianificare separatamente)

- **Grafico dello storico prezzi**: richiede l'esportazione della serie dal log append-only
  `data/canonico/prezzi/prezzi-YYYY.ndjson`, oggi non presente in `data/catalogo.json`.
  Il presente piano predispone solo `fonti[]` riutilizzabile.
- **Ritorno del confronto col prezzo in mano** (con NOTA: stand di fiera, nome negozio):
  resta la decisione gia' dichiarata in `app.js:7` e `style.css`, non toccata qui.

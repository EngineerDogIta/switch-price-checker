# Revisione manuale dell'utente — analisi UX + Information Architecture

**Agente**: UX Researcher (definizione `.opencode/agents/design-ux-researcher.md`).
**Metodo**: misura del **testo RENDERIZZATO** dell'app reale (Brave headless via CDP, `file://`, 390×844), replica in Python del dataset inline (2919 righe) e della logica di `app.js`, SQL in sola lettura su `~/git/nswitch-db/build/nswitch.db`. Nessun file dell'app modificato.
**Contesto d'uso assunto**: fiera, **una mano**, **luce forte**, **fretta**, **rete assente**, utente collezionista di **cartucce fisiche**.

> **Regola di lettura**: **«MISURATO»** = valore riproducibile (comando/dataset/screenshot). **«POSIZIONE»** = giudizio di IA fondato sulla misura. **«RIMEDIO»** = cosa cambiare, dove, col vocabolario non prescrittivo del progetto.

---

## 0 · Verdetto in una riga

**I 5 punti dell'utente sono in gran parte giusti nel sintomo e in parte sbagliati nella premessa**: la cifra mostrata per Minecraft **è già il prezzo della cartuccia** (29,90 = `listino_fisico`), a essere fuorviante è solo l'**etichetta della fonte** «eShop Nintendo» applicata a un prezzo fisico. Quindi **A e C sono lo stesso difetto**. B ed E ed F sono richieste **corrette** ma la loro soluzione non è «aggiungere una riga»: è **riorganizzare la gerarchia** della riga di lista e la **provenienza** dei numeri. D è una richiesta che **cambia tre cose insieme** (campo, storico, esito) e va decisa come tale.

| punto | premessa dell'utente | verdetto | severità del difetto attuale |
|---|---|---|---|
| **A** prezzo fisico | inesatta: mostra già il fisico | richiesta giusta, diagnosi sbagliata | grave (etichetta fuorviante) |
| **B** edizione/regione | corretta | richiesta giusta, dato esiste | grave (dato assente in UI) |
| **C** nome della fonte | corretta | richiesta giusta, nome sbagliato | grave (stessa radice di A) |
| **D** rimuovere il campo prezzo | corretta | richiesta accettabile ma con 3 conseguenze | minore (ma va decisa insieme) |
| **E** minimo di riferimento | corretta | richiesta giusta, dato esiste | grave (utile in fiera) |
| **F** dati nswitch-db | troppo ampia | da restringere: pochi campi utili, molti vuoti | grave (promessa non mantenibile) |

---

## A) «Prezzo del gioco fisico, eShop non per primo»

### POSIZIONE
**La premessa è inesatta. MISURATO.** Il payload di Minecraft ha due listini, entrambi fonte `deku_deals`:

| tipo | valore | etichetta nel payload |
|---|---|---|
| `listino_fisico` | **29,90** | «listino cartuccia» |
| `listino_digitale` | 29,99 | «listino eShop (edizione digitale)» |

La cifra **29,90** mostrata in lista è il **`listino_fisico`** (la funzione `fonteListino()` in `app.js` preferisce già il fisico; l'`ancora` è la **media dei listini fisici**). Testo reso confermato dal render reale: `Minecraft · S1 · "29,90 €eShop Nintendo"`. **Non** è il prezzo digitale.

Ciò che l'utente legge — «29,90 € **eShop Nintendo**» — è un **prezzo di cartuccia** con l'etichetta di una **fonte** che suona digitale. La sua conclusione («mi mostra il prezzo digitale») è razionale: **il difetto è l'etichetta, non il numero**. Quindi **A e C sono lo stesso difetto** — confermo la tesi del dossier con una misura mia (render + payload).

### PROVA
- `listino_fisico` = 29,90 per Minecraft (payload); render di lista = `29,90 €` con fonte `eShop Nintendo`.
- **1138 giochi** hanno un `listino_fisico`, **tutti** fonte `deku_deals`; **11** hanno **solo** il digitale; **1770** non hanno alcun listino.
- In **1149/1149** casi con listino, l'etichetta di fonte mostrata è letteralmente **«eShop Nintendo»** — cioè su **tutti** i prezzi di cartuccia del catalogo.
- `fonteListino()` (righe 897-904 di `app.js`) preferisce già il `listino_fisico`: la logica del numero è corretta, la parola accanto no.

### RIMEDIO — la gerarchia di prezzo corretta
**In LISTA** (una cifra, una fonte — riga letta in 10 s con una mano):
- **cifra di testa = `listino_fisico`** (il prezzo della cartuccia nuova che l'utente ha in mente in negozio). È già così: **non va cambiata la cifra, va cambiata la parola**.
- **seconda cifra (coda della riga, vedi E)** = il **minimo acquistabile** (vedi sotto).
- **si toglie**: (1) la parola-fonte «eShop Nintendo» dalla riga di lista; (2) il **`listino_digitale`** dalla testa, dove già non è. La natura del numero deve stare **in testa alla riga**, non la fonte.

**In SCHEDA** (gerarchia per rilevanza d'acquisto):
1. **Listino cartuccia** (fisico) — la riga che l'utente apre per vedere.
2. **Prezzi «chiesti in negozio»** — `Minimo in offerta`, `Usato in negozio` (CeX), `Usato fra privati` (Vinted). (Misurato: `minimo_negozio_oggi` copre 1153 giochi = 39%, `usato_negozio` 757 = 26%, `usato_mediano` 15 = 0,5%.)
3. **Prezzi di «ritiro»** — `Ritiro in permuta`, `Ritiro in contanti` (il negozio paga l'utente).
4. **dettagli richiusi** — `listino_digitale` (29,99) **deve stare qui**, sotto «Listini e statistiche», mai in testa. (Gia' accade: il digitale vive in `bloccoListini()` dentro `<details>`.)

Regola d'oro per la lista: **la cifra di testa non è mai una statistica.** Misurato: **1770 giochi** non hanno alcun listino e mostrano come cifra di testa un **ripiego** (in 359 casi una statistica, 346 `usato_negozio` + 2 `minimo_negozio_oggi`; il resto `—`). Il dossier dichiara «mai una statistica»: **non regge** (conferma la Reality Check del giro 6). Qui la scelta è binaria e va presa: **o** la cifra di testa è sempre un listino (e per 1770 giochi resta vuota/`—`), **o** una statistica è ammessa — ma allora **deve portare la sua etichetta** (`Usato in negozio · 12,00 €`), non solo il nome della fonte.

---

## B) «Di quale edizione si tratta? Europea? Italiana? Spagnola?»

### POSIZIONE
**Richiesta giusta, e il dato esiste già.** Ma la domanda dell'utente **confonde tre cose diverse** — **edizione commerciale** (Standard/Deluxe/Limited), **regione dell'etichetta** (EU/US/JP), **lingua** — e se in UI non si separano, si crea **una seconda incomprensione**. `cart_id` risponde a **«per quale regione è stampata l'etichetta della scatola»**, **non** «dove si vende» e **non** «che lingua c'è dentro».

La prova che **«Italiana» e «Spagnola» non esistono come scatole separate**:

### PROVA (MISURATO su `~/git/nswitch-db/build/nswitch.db` + catalogo)
- **Join `cart_id` = 2355/2355 (100%)** dei nostri giochi che ne hanno uno (2356 giochi con `cart_id`).
- **Suffisso del `cart_id` nei nostri dati**: `EUR` **2311**, `UR1` **33**, `USA` **10**, `UR2/UR3` 2. I suffissi nel DB completo: `EUR` 3481, `JPN` 2554, `USA` 2271, `CHT` 613, `KOR` 226, `ASI` 196…
- **Regione nel DB**: EU 2905, US 2498, JP 2137, AUS 1190, CHT 852, KOR 713, ASI 534, CHN 14, **IT = 0**. **Non esiste una singola uscita fisica con etichetta «IT»**, né «ESP/SPA».
- Un `cart_id` **europeo** (`…-EUR`) è censito **sia per EU sia per AUS** (es. Minecraft: `LA-H-AEUCA-EUR` sta su EU **e** AUS). Cioè il suffisso dice **la regione dell'etichetta**, non il mercato di vendita.
- Il `cart_id` è il **codice prodotto di scatola** (`LA-H-XXXXX-REG`); sul **retro della cartuccia** c'è un timbro **diverso** di 11 caratteri sotto `HAC-008` (es. `AEUCA13Y000`), che **ricomincia con gli stessi 5 caratteri** (`AEUCA`). Quindi il `cart_id` aiuta a **verificare il gioco e la regione**, ma **non è** la stringa stampata sulla cartuccia.

### RIMEDIO — come scrivere la regione senza ingannare
**Regola di denominazione**: si dice **«etichetta europea / nordamericana / giapponese»**, mai «edizione italiana/spagnola»; si dice **della scatola**, mai «venduto in Italia».

**In LISTA**: un badge compatto accanto a `S1/S2`, **`EUR` / `USA` / `JPN`** (il codice regionale, non una bandiera — una bandiera promette una lingua che non è garantita). Tre lettere si leggono con una mano in 2 s e non occupano la colonna del prezzo.

**In SCHEDA** (una riga, sotto la piattaforma):
> `Etichetta europea (EUR) — la regione stampata sulla scatola`

e, per il gioco aperto, **mostrare TUTTE le uscite regionali** già presenti in `nswitch-db` (Minecraft: EU/AUS `…-EUR`, JP/KOR `…-JPN`, US `…-USA`) come **elenco neutro**: sono dati, non indicazioni. Così l'utente **vede** che esiste l'etichetta europea, quella giapponese e quella americana, e capisce da solo cosa ha in mano. La **lingua interna non si promette**: il campo `linguaggio_interfaccia` del DB è popolato **27 su 4628** (0,6%) — non c'è.

**In SCHEDA — l'edizione commerciale** (Standard/Deluxe/Limited) è un altro asse: si mostra dal campo **`edizione_info`** di `nswitch-db` (popolato **10.395/10.843 = 96%**), non dal `cart_id`. Fra i **nostri** `cart_id`, **972** hanno un `edizione_info` non-Standard (Deluxe/Limited/Collectors/T-Rex/Signature…). È il dato che risponde davvero a «di quale edizione si tratta».

---

## C) «Nintendo eShop è poco intuitivo; store Nintendo non va bene»

### POSIZIONE
**Richiesta giusta, diagnosi identica ad A**: il nome della fonte **non dice** cosa l'utente sta guardando e — peggio — **suggerisce il digitale** su un prezzo fisico. La radice: `deku_deals` è un **aggregatore di prezzi** (`fetch_deku.py` legge un «Deku Deals DB» da cui trae `msrp` = digitale e `listino_card` = fisico), **non** l'eShop. Chiamarlo «eShop Nintendo» è **falso** due volte: non è l'eShop, ed è un prezzo di **cartuccia**.

### PROVA
- `fetch_deku.py`: `listini = [r["msrp"], r["listino_card"]]` → **due** listini distinti, digitale e fisico, dalla **stessa** fonte `deku_deals`.
- L'etichetta «eShop Nintendo» è applicata **a tutti i 1138** listini **fisici** del catalogo (render misurato).
- Vincolo n.1 (nessun tono prescrittivo): le alternative **non devono contenere** parole bandite; nessuna può «consigliare».

### RIMEDIO — 3-5 alternative, e la scelta

| alternativa | dice la verità? | suggerisce il digitale? | intuitiva per un collezionista? | tono prescrittivo? |
|---|---|---|---|---|
| **`Deku Deals`** | **sì** (è la vera origine) | no (è un aggregatore, non uno store) | media (nome proprio) | no |
| `Listino cartuccia` | sì (è la natura del numero) | **no** | **alta** | no |
| `Prezzo di listino` | parziale (non dice *di che*) | no | alta | no |
| `eShop Nintendo` (attuale) | **no** | **sì** | alta ma ingannevole | no |
| `Store Nintendo` (proposto dall'utente) | no | **sì** | alta ma ingannevole | no |

**SCELGO: `Deku Deals`** per il **nome della fonte**, con la **natura del numero in testa alla riga**.

**Prova del perché**:
1. È **l'unica delle alternative che nomina la vera origine** del numero (verificabile in `fetch_deku.py`, che legge il DB di Deku Deals): regola P5 del progetto — mai un numero senza la sua provenienza vera.
2. **Non contiene nessuna delle parole** («store», «eShop», «online», «shop», «negozio») che l'utente stesso ha segnalato come capaci di indurre l'errore digitale. Un aggregatore **non è un posto dove compri**, quindi non può essere scambiato né per l'eShop né per una catena.
3. **Non è prescrittivo**: nomina un fatto, non un'azione. Nessuna parola bandita.

**Attenzione a un tranello**: **non** rinominare globalmente `deku_deals → «Listino cartuccia»`. La **stessa** fonte `deku_deals` alimenta anche la statistica `minimo_negozio_oggi` («Minimo in offerta»), che è un prezzo di **negozio**, non un listino: rinominando la mappa globale, quella statistica mentirebbe. La correzione è **di contesto**:
- in **lista**, la coda mostra la **natura** del numero — «cartuccia» per un listino fisico, l'etichetta del tipo per una statistica (`Usato in negozio`, `Minimo in offerta`) — **mai** il nome generico della fonte;
- in **scheda**, la riga di riferimento **già** fa la cosa giusta (`Listino cartuccia · <fonte>`): lì basta che `<fonte>` diventi `Deku Deals`.

Se il committente preferisce il massimo dell'intuitività a costo di rinunciare al nome proprio, la variante è **`Listino cartuccia`** (già presente nel payload come `etichetta`): descrive la **natura** e non è confondibile col digitale. La tengo come **seconda scelta**, non come prima, perché nomina il *tipo* e non la *provenienza*.

---

## D) «Rimuoviamo il campo "Hai un prezzo in mano? Confronta…"»

### POSIZIONE
**Richiesta accettabile**, ma **non è la rimozione di una cosa sola**: il campo `#prezzo` alimenta **tre** funzioni, e vanno decise **insieme**.

### PROVA (MISURATO nel sorgente)
1. `bloccoConfronto()` — lo scarto firmato in **% ed €**.
2. `registraStorico()` / `renderStorico()` — lo **storico** salva il **prezzo digitato** e lo **scarto** (chiave `switch-prezzi:storico:v1`, max 40).
3. `esitoStorico()` — la forma **▲▼●** e il colore d'esito nello storico.

Rimuovendo il solo `<div class="confronta">`, lo storico continua a **mostrare** voci ma non riceve più `prezzo` né `scarto`: le voci nuove restano con `prezzo: null`, `scarto: null`, quindi **senza ▲▼●**, e la legenda in testa («scarto % su listino · ▲ sopra · ▼ sotto · ● uguale») **descrive qualcosa che non c'è più**. Il campo **non è un gadget**: è l'unico ingresso che rende lo storico significativo.

### RIMEDIO (una decisione, non tre)
- **Opzione A (rimozione piena)**: si rimuovono **campo + bloccoConfronto + legenda-esito + il ramo `scarto` dello storico**, e lo storico diventa un **elenco di cartucce viste** (titolo + piattaforma + la cifra di riferimento, senza esito). Coerente, ma si perde la funzione che rende unica l'app in fiera.
- **Opzione B (raccomandata)**: **non si toglie** il gesto, si toglie la **domanda**. Il campo non è l'utente che *inserisce dati*: è l'utente che *verifica una scatola*. In fiera il gesto «ho il prezzo in mano, lo confronto» è **il** gesto. Se pesa, si **declassa** (campo più piccolo, dentro `<details>`), non si elimina, mantenendo storico ed esito.

L'utente ha scritto «non mi interessa più **inserire dati**»: la parola chiave è **inserire dati**, non «confrontare». Prima di rimuovere, vale la pena verificare con lui se l'obiettivo è *non digitare* (→ opzione B) o *non avere la funzione* (→ opzione A). In assenza di risposta, **opzione B**: togliere il gesto che l'app rende unica è la scelta irreversibile.

---

## E) «Un prezzo di riferimento minimo, a destra del titolo»

### POSIZIONE
**Richiesta giusta e molto utile in fiera** — è il «quanto lo pago davvero» accanto al «quanto costa nuovo». **E il dato esiste.** Ma va inserito **senza** affollare una riga che si legge in 10 s con una mano, e **senza** chiamare «minimo» un numero che minimo non è.

### PROVA (MISURATO)
Coda attuale della riga: **la cifra del listino + la fonte** (render: `29,90 €` / `eShop Nintendo`). Nessun minimo in lista.

Dati disponibili per Minecraft: `minimo_negozio_oggi` 29,90 · `usato_negozio` 22,00 · `usato_mediano` 15,00 · `permuta` 14,00 · `acquisto_contanti` 11,00.

Copertura cataloghi: `minimo_negozio_oggi` 1153 (39%) · `usato_negozio` 757 (26%) · `acquisto_contanti`/`permuta` 753 (26%) · `usato_mediano` **15 (0,5%)**. **Almeno un minimo acquistabile: 1497 giochi (51%).** Nessun prezzo: 1422 (49%). Con listino **e** un minimo: **1138**.

**Sottigliezza decisiva**: il «minimo» più basso per Minecraft (15,00) è `usato_mediano` — che è una **mediana** di 16 annunci Vinted, **non un minimo**. Non esiste nei dati un **vero minimo del mercato dell'usato** (Vinted è ridotto a mediana in `fetch_vinted`/`join`). Chiamarlo «minimo» sarebbe impreciso.

### RIMEDIO — la coda della riga, in due livelli
Una **colonna destra a due righe** (la riga resta alta ~85-115 px, ben entro il tetto misurato dalla Reality Check):

```
Minecraft            S1  EUR        29,90 €
                                  cartuccia
                                 15,00 € usato
```

- **riga 1 (cifra di testa, grande)**: `listino_fisico` → **29,90 €**, con sotto, in tono tenue, la **natura** (`cartuccia`), **non la fonte**.
- **riga 2 (cifra di riferimento, piccola)**: il **minimo acquistabile**, con la **sua etichetta di natura**: `15,00 € usato` (o `in offerta` se è `minimo_negozio_oggi`, `usato in negozio` se è CeX).
- **si toglie dalla coda**: il nome della fonte («eShop Nintendo» → va in scheda). Una parola in meno, non una in più.
- **regola del minimo**: minimo fra i riferimenti **acquistabili** = {`minimo_negozio_oggi`, `usato_negozio`, `usato_mediano`}; **`permuta` e `acquisto_contanti` sono esclusi** (sono ciò che il negozio **paga a te**: metterli come «minimo» farebbe leggere 11,00 € per Minecraft, il difetto già pagato in passato nel repo).
- **accorpamento**: se il minimo coincide col listino (come Minecraft, 29,90 = 29,90) **non si mostra una seconda cifra identica**: la riga resta a un solo numero. Il repo ha già la soglia del **2%** in `riferimentiPrezzo` per questo.
- **etichetta onesta**: `usato_mediano` è una mediana → si scrive **`usato`**, mai `minimo`. Se il committente vuole davvero un *minimo* dell'usato, va estratto il minimo Vinted nel pipeline (oggi **non c'è**): è una lacuna di dato, non di UI.

Questo soddisfa **A** (fisico in testa), **C** (natura al posto della fonte) ed **E** (minimo a destra) con **una sola modifica di layout**.

---

## F) «Raccogliere tutti i dati più utili per ogni edizione fisica… l'HAC, il codice a barre, varianti di regione»

### POSIZIONE
**Richiesta troppo ampia.** `nswitch-db` è un **ottimo punto di riferimento per l'IDENTITÀ regionale e di edizione**, **debole per il codice a barre** e **vuoto** per il timbro della cartuccia. Promettere «tutti i dati» significa mostrare **campi NULL** per la quasi totalità dei giochi. Va **ristretta** a pochi campi **popolati e verificabili in fiera**.

### PROVA (MISURATO — popolamento su `nswitch.db`)
**`uscite_fisiche` (10.843 righe) — campi utili in fiera:**

| campo | popolato | giudizio in fiera |
|---|---|---|
| `edizione_info` | **10.395/10.843 (96%)** | **UTILE** — dice l'edizione (Standard/Deluxe/Limited/…) |
| `data_uscita` | 10.797 (99,6%) | utile (contesto) |
| `cart_id` | 9.463 (87%) | **UTILE** — codice prodotto scatola: regione + 5 char del gioco |
| `verificato_da` | 9.448 (87%) | **RUMORE** — credito di curatela interna, non verificabile in fiera |
| `numero_lp` | **672 (6%)** | utile **solo** per i giochi numerati (Limited Run, Super Rare…) |
| `stato` | 320 «annunciata» | utile per segnalare «non ancora uscito» |
| `solo_ciab` | 151 = 1 | **UTILE in negativo** — `1` = scatola con **codice, senza cartuccia**: da **escludere** dal «solo fisici» |
| `titolo_regionale`, `altre_info` | 396 / 283 | marginale / rumore |
| `id_pub` / `publisher` | 10.838 / — | marginale (l'editore è già nel catalogo) |

**Nelle righe JOINte coi NOSTRI `cart_id` (2355):** `edizione_info` presente su **2355** (di cui **972 non-Standard**, cioè Deluxe/Limited/Collectors/…), `numero_lp` solo su **257**.

**Tabelle «caratteristiche» — quasi tutte VUOTE (rumore):**
`edizioni` 28 righe (di cui `codice_ean` **17**) · `prezzi_edizione` **15** · `bundles` 2 · `dlc` 6 · `contenuti_bundle` 3 · `achievements_statistiche` 6 · `compatibilita_gioco` 34 · `generi` 10 / `giochi_generi` 49 · `lingue` 6 / `giochi_lingue` 50 · `pegi_ratings` 5 / `giochi_pegi` 27 · `funzionalita_speciali` 6 / `giochi_funzionalita` 49.

**Colonne `giochi` spesso NULL** (su 4628 giochi): `giocatori_max_locale` **27**, `dimensioni_dati_gb` **25**, `linguaggio_interfaccia` **27**, `descrizione` 27, `id_eshop_global` 27. → **rumore**: non si mostrano.

**I due punti su cui la richiesta dell'utente NON è soddisfacibile così com'è:**
1. **Codice a barre**: `nswitch-db` **non ha un campo barcode sulle uscite fisiche** — l'unico EAN è `edizioni.codice_ean`, popolato **17** volte. I barcode stanno nel **nostro** catalogo (`barcode`, **919/2919 = 31%**), non in `nswitch-db`. Quindi «il codice a barre sul retro» si verifica col **nostro** dato, non con `nswitch-db`.
2. **«l'HAC / il codice sulla cartuccia»**: `HAC-008` è l'identificativo **generico** della scheda Switch (uguale su **tutte** le cartucce), **non** per-gioco. Il codice per-gioco è il **timbro di 11 caratteri** sotto `HAC-008` (es. `AEUCA13Y000`): **non è in nessuno dei due DB**. Il `cart_id` (`LA-H-AEUCA-EUR`) ne condivide i **primi 5 caratteri** (`AEUCA`) → verifica **parziale**, non esatta.

### RIMEDIO — la lista corta dei campi da mostrare (in scheda)
**Mostrare (in scheda, in una sezione «Scheda della scatola»):**
1. **Edizione** — da `edizione_info` (96%): `Standard`, `Deluxe`, `Limited`, `Collectors`… (l'unico campo che risponde davvero a «di quale edizione si tratta»).
2. **Regione dell'etichetta** — dal suffisso del `cart_id` (`EUR`/`USA`/`JPN`), con la dicitura «etichetta …, non dove si vende» (vedi B).
3. **Codice prodotto** — `cart_id` (`LA-H-AEUCA-EUR`): verificabile sullo **spine/retro** della scatola.
4. **Uscite regionali correlate** — le righe di `uscite_fisiche` per quel `cart_id`/gioco (EU/AUS, JP/KOR, US): sono le **varianti di regione** che l'utente chiede.
5. **Numero di tiratura** (`numero_lp`, es. `SuRG #129` / `LRG #054`) — **solo quando presente** (257 dei nostri): per i giochi numerati è oro, altrove non si mostra.
6. **Stato uscita** — `annunciata` quando `stato='annunciata'` (es. `My Universe: 2 in 1 Baby Bundle`).

**Non mostrare (rumore / NULL):** `verificato_da`, `publisher`/`id_pub`, `titolo_regionale`, `altre_info`, `prezzi_edizione`, `edizioni`, generi/lingue/pegi/funzionalità/achievements/bundles/dlc, e le colonne `giochi.giocatori_max_locale`/`dimensioni_dati_gb`/`linguaggio_interfaccia` (≤27/4628).

**Filtro obbligatorio**: escludere le uscite con **`solo_ciab = 1`** (151 nel DB) — sono **code-in-a-box**, senza cartuccia, e violerebbero il vincolo «solo fisici».

**Nota di fattibilità (vincolo n.5)**: il dato nuovo si porta nel DB del progetto e poi in `catalogo.json` via `esporta.py`; `nswitch-db` entra come **fonte di arricchimento** sul collegamento `cart_id` (già al **100%**). Non si scrive nulla nel JSON a mano.

---

## Riepilogo delle posizioni

- **A** — premessa **inesatta** (mostra già il fisico 29,90). Il difetto è l'**etichetta**; **A = C**. Gerarchia: lista = listino fisico in testa; scheda = listino → chiesti in negozio → ritiri → dettagli (digitale solo nei dettagli).
- **B** — **giusto**, dato presente (join `cart_id` 100%). Presentare la **regione dell'etichetta**, non «edizione italiana/spagnola» (IT = 0 uscite, non esiste una scatola IT/ES separata). Badge `EUR/USA/JPN` in lista; «Etichetta europea…» + uscite regionali in scheda; edizione commerciale da `edizione_info`.
- **C** — **giusto**, stessa radice di A. **Scelgo `Deku Deals`** (vera origine, nessuna parola «store/eShop», non prescrittivo). In lista mostrare la **natura** («cartuccia»), non la fonte.
- **D** — **accettabile** ma tocca campo + storico + esito insieme. Raccomando di **declassare** il campo, non eliminarlo (il gesto è il cuore dell'app).
- **E** — **giusto** e utile: seconda cifra in coda = **minimo acquistabile** (esclusi permuta/contanti), con la **sua** etichetta; accorpamento sotto il 2%; mai chiamare «minimo» una mediana.
- **F** — **da restringere**: utili `edizione_info` (96%), `cart_id` (87%), `numero_lp` (6%, solo LP), `stato`; escludere `solo_ciab=1`. **Nessun barcode e nessun timbro cartuccia** in `nswitch-db`: il barcode è nel **nostro** catalogo (919), il codice sotto `HAC-008` non esiste in nessuno dei due DB.

---

*Report UX/IA. Evidenze: render reale via CDP (`ux1.json`, `ux1-1971-scheda.png`), replica dataset (`data/catalogo.json`, 2919 righe), SQL read-only su `nswitch.db`. Nessun file dell'app modificato.*

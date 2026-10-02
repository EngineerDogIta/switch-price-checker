# 2026-10-02 — l'EAN della scatola italiana di Super Smash Bros. Ultimate

**Cosa cambia.** `data/canonico/giochi.json`, riga `nsw1:AAABA`: aggiunto
`0045496422882` all'array `barcode`, che passa da 3 a 4 EAN.

**Perché.** L'utente ha scansionato la propria scatola italiana e ha letto «EAN non è nel
database». Il codice non era in nessuna fonte in casa: verificato con `grep -c` su
`cex.json`, `cex_uk.json`, `barcode.json` e `giochi.json` — **0 occorrenze** in tutti e
quattro. La riga `nsw1:AAABA` ha `cart_id: LA-H-AAABA-EUR` (una scatola EUROPEA) e portava
`0045496422899` (UK), `0045496423872`, `0045496592998`, ma non il codice della scatola in
mano all'utente.

**La fonte è l'utente.** È una modifica MANUALE, e la fonte non è un dataset: è una
fotografia del retro della scatola, fornita dall'utente il 2026-10-02. Sulla confezione si
legge:

| campo stampato | valore |
|---|---|
| codice Nintendo | `HAC-P-AAABA` |
| codice regionale | `TRA-HAC-AAABA-ITA` |
| EAN sotto il simbolo | `0 45496 42288 2` → `0045496422882` |

`ITA` nel codice regionale è l'evidenza che è la scatola **italiana**, non la UK.

**Checksum.** `0045496422882` è un EAN-13 valido (cifra di controllo 2), verificato con
`normalize.ean13_valido`. La sua forma a 12 cifre `045496422882` è una UPC-A valida: è la
stessa conversione `a_ean13()` che l'app applica in scansione, quindi il codice entra nel
catalogo nella stessa forma in cui il decoder lo produrrebbe.

**Perché NON nel canonico ma qui.** Il canonico contiene il DATO; la sua storia sta in
`data/modifiche/`, che il canonico non legge (`AGENTS.md`). Nessun campo di provenienza è
stato aggiunto al canonico, e nessun riferimento alla foto esiste in `app/`: la scheda del
gioco nell'app mostra cifre e date dei PREZZI, non la storia di come è stato aggiunto un
codice. La foto resta in `data/incoming/` (gitignorata) e non è versionata.

**Come si difende dalla rigenerazione.** L'anagrafica si rigenera (`arricchisci.py` scrive
`giochi.json`): un valore che non viene da una fonte in casa si perderebbe in silenzio alla
prima passata. Il test `tests/test_dati.py::test_super_smash_ultimate_ha_i_quattro_ean` è
stato **ribaltato** — prima vincolava l'ASSENZA di questo codice, ora ne difende la
PRESENZA. Il gate `verify.py` non è stato toccato: la copertura è salita di 1 (il codice è
nella riga), e i controlli di forma (P6, checksum) lo accettano.

**Numero, prima e dopo.** EAN nel catalogo 2872 → **2873**; giochi con EAN 2001 → **2001**
(la riga aveva già altri EAN, quindi il conteggio dei giochi non cambia: cambia il numero di
codici che l'app riconosce su quella scatola). Nessun altro gioco toccato: il diff del
canonico è di 2 righe.

**Cosa NON risolve.** La ricerca della fonte automatica (Task 5,
`scripts/ricognizione_ean.py`) non è stata completata per questo codice: le tre fonti
provate rispondono per TITOLO, e portano l'EAN della scatola che vendono, non di quella
dell'utente. Questo record è la fonte per QUESTA scatola, non un metodo che scala: ogni
codice italiano che manca richiede la sua evidenza.

# 2026-10-02 — fusione delle righe gemelle `:ean:` (il gioco compariva due volte)

**Cosa cambia.** Cinque righe con identità EAN rimosse da `data/canonico/giochi.json`; il loro
contenuto spostato sulla riga col codice Nintendo. Il log prezzi è append-only: 9 eventi spostati,
3 sostituiti, 9 marcati `superato`.

**Il difetto.** Cinque giochi comparivano **due volte** nella lista di ricerca:

| riga rimossa | riga sopravvissuta | gioco |
|---|---|---|
| `nsw1:ean:0045496596880` | `nsw1:ARGTA` | Everybody 1-2-Switch! |
| `nsw1:ean:0045496598075` | `nsw1:AS8SA` | Nintendo Switch Sports |
| `nsw1:ean:0045496905736` | `nsw1:AXN7A` | Zelda: Tears of the Kingdom |
| `nsw1:ean:0810023035664` | `nsw1:AW7CA` | Trails of Cold Steel IV |
| `nsw1:ean:0810023037682` | `nsw1:A5ELA` | Trails to Azure |

I due `titolo_norm` **differiscono** (`sports` contro `nintendo switch sports`, `everybody 1 2`
contro `everybody 1 2 switch`): le righe `:ean:` erano nate da un import che aveva tolto la parola
di piattaforma dal titolo, quindi la fusione per titolo di `unisci()` non le aveva mai unite.

**Quale riga sopravvive, e perché.** Quella col **codice Nintendo**: è la chiave esterna
(`LA-H-ARGTA-EUR` sta sulla confezione), è quella che la scansione già sceglieva
(`giocoDaBarcode()` preferisce `cart_id`), ed è **stabile** — `nsw1:<CODICE>` non cambia fra
rigenerazioni mentre `nsw1:ean:<EAN>` dipende da quale EAN è stato trovato per primo.

**Perché non si è cancellata la riga «duplicata».** Non era vuota: portava `boxart`, `url_nintendo`,
EAN che l'altra non aveva, e — nei casi peggiori — **tutti** i prezzi. `Nintendo Switch Sports`
(`nsw1:AS8SA`) aveva **0** eventi di prezzo: tutto il suo prezzo viveva sulla gemella.

**Cosa è stato assorbito** (misurato, `scripts/fondi_righe_gemelle.py`):
3 EAN · 5 `titoli_alt` · 5 boxart · 20 chiavi `extra` (fra cui `url_nintendo`, `fs_id`).
Guadagno visibile: i 5 giochi hanno ora la **copertina** che prima stava solo sulla riga gemella.

**Il log prezzi.** 4 coppie su 5 avevano `(tipo, fonte)` **in collisione** — le stesse tre
rilevazioni CeX lette su due righe. Verificato: i **valori sono sempre uguali**; a volte cambia solo
la data. Il log è append-only, quindi:
- `(tipo,fonte)` solo sulla gemella (i 3 listini Deku) → evento **nuovo** sul sopravvissuto, vecchio
  `superato`: senza, 3 prezzi per gioco sparivano;
- in collisione con la gemella più recente → sostituzione;
- in collisione col sopravvissuto più recente → la gemella si marca `superato`.

**La trappola pagata.** La prima stesura marcava gli eventi con un booleano `superato: true`. La
chiave vera è **`evento: "superato"`** più `archiviato_il`: `fold_prezzi` legge `ev["evento"]`, quindi
il booleano non archiviava nulla e il fold continuava a servire la gemella. **Il gate l'ha preso** —
`prezzi: gioco inesistente 'nsw1:ean:…' (FK violata)` — non un prezzo sbagliato in silenzio. E la
stessa chiave sbagliata era nel test nuovo: corretto anche lì.

**Idempotente.** Rieseguito, lo script non trova più nulla da fondere e lo dichiara. Se `esporta.py`
o `arricchisci.py` rigenerassero le righe `:ean:`, `fondi_righe_gemelle.py` le rifonderebbe.

**Prova.** `tests/test_righe_gemelle.py` (nuovo, 6 test) + `verify.py` stampa e sorveglia il
conteggio (`righe identita'-EAN: 159, di cui 0 duplicano: atteso 0`), provato **facendolo fallire**
(reinserita una gemella → GATE FAIL). End-to-end sull'artefatto: i due titoli compaiono **una volta**
(`nsw1:ARGTA`, `nsw1:AXN7A`) e le scansioni risolvono.

**Numeri.** giochi 2919 → **2914** · righe identità-EAN 164 → **159** · eventi log 7883 → **7895**
(+12; −9 archiviati) · CACHE v34 → **v35** · test 444 → **451**, tutti verdi · GATE OK.
Copertura barcode 68,6% → **68,5%** (il denominatore è calato di 5, i codici sono gli stessi):
il README è stato aggiornato **per misura**.

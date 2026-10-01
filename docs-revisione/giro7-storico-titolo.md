# Giro 7 — il titolo illeggibile nello storico «Cartucce viste»

## Sintomo (utente)

Nel riquadro **Cartucce viste (1)** il titolo «Minecraft» si leggeva una parola per riga —
`M` / `Switch` / `1` / `·` / `01/10/2026` impilati — mentre `29,90 €` restava a destra.

---

## 1. La diagnosi, MISURATA prima di correggere

Diagnosi da verificare: `.storico li button` (app/style.css riga 139) e' una griglia a **tre**
colonne (`10px 1fr auto`); la prima (10px) era la cella del pallino `.esito`, **rimosso** dal
markup di `renderStorico()` con DEC-1 (commit `6a3fd63`). Il markup ora emette **due** figli
(`.chi`, `.destra`), quindi `.chi` finisce nella colonna da 10px, `.destra` prende l'`1fr` e la
terza colonna resta vuota.

Misurato nel DOM vivo (harness `~/.hermes/cache/scratch/ui/misura-storico-ba.js`, Brave headless
via CDP, `getBoundingClientRect()` + `Range.getClientRects()`, viewport 390px e 320px):

| metrica | PRIMA @390px | PRIMA @320px |
|---|---|---|
| `grid-template-columns` | `10px 328px 0px` | `10px 258px 0px` |
| `.chi` larghezza | **10,0 px** | **10,0 px** |
| `.chi` altezza | 81 px | 81 px |
| righe del titolo (Range) | — (testo clipato a 10px) | — |
| **righe della riga `.meta` («Switch 1 · data»)** | **4** | **4** |
| titolo troncato (`scrollWidth 65 > clientWidth 10`) | **sì** | **sì** |
| altezza della voce `<button>` | **109 px** | **109 px** |
| prezzo | 29,90 €, a 12px dal bordo dx | 29,90 €, a 12px dal bordo dx |

**DIAGNOSI CONFERMATA.** Il testo dentro `.chi` non poteva che andare a capo ad ogni token:
`.chi` larga **10px**, la riga `.meta` su **4 righe** con 4 `getClientRects()` distinti
(y = 1576 / 1592 / 1608 / 1624), il titolo clipato con ellissi a 10px (si vedeva solo la prima
lettera). Lo screenshot `/tmp/storico-PRIMA.png` **riproduce esattamente** il sintomo riportato:
`The Legend of Heroes: Trails beyond the Horizon` si legge `T` / `Switch` / `1` / `·` /
`01/10/2026` impilati. La cifra `59,99 €` a destra era nella colonna `1fr` (328px), cioe' la
seconda, non l'ultima: anche la posizione del prezzo era sbagliata, solo meno visibile.

---

## 2. La correzione applicata

**`app/style.css`, riga 139** — tolta la colonna orfana:

```
- .storico li button { width: 100%; display: grid; grid-template-columns: 10px 1fr auto; gap: 10px;
+ .storico li button { width: 100%; display: grid; grid-template-columns: 1fr auto; gap: 10px;
```

**Correzione minima, e bastava.** Con due figli (`.chi`, `.destra`) e due tracce (`1fr auto`) la
mappatura e' corretta: titolo nell'`1fr`, cifra nell'`auto` a destra. Nessun'altra modifica era
necessaria — le regole di `.chi` / `.chi strong` (ellissi, `min-width: 0`, `white-space: nowrap`)
erano gia' giuste e con la larghezza utile ora fanno il loro lavoro. Il CSS non conteneva altre
regole con la vecchia griglia (verificato: la seconda regola `.storico li button` alla riga 199
riguarda solo i bersagli tattili, `padding`/`min-height`).

---

## 3. La rimisura DOPO (stessi strumenti, stesso protocollo)

| metrica | DOPO @390px | DOPO @320px |
|---|---|---|
| `grid-template-columns` | `294,1px 53,9px` | `224,1px 53,9px` |
| `.chi` larghezza | **294,1 px** | **224,1 px** |
| **righe del titolo** («Minecraft») | **1** | **1** |
| **righe della `.meta`** («Switch 1 · data») | **1** | **1** |
| titolo troncato («Minecraft») | no | no |
| altezza della voce | **61 px** (era 109) | 61 px |
| prezzo a destra del titolo | sì (`left > right titolo`) | sì |
| prezzo, distanza dal bordo dx | **2 px** | 2 px |
| `29,90 €` / `59,99 €` | a destra, sulla stessa riga | a destra |

**Titolo LUNGO** («The Legend of Heroes: Trails beyond the Horizon», cercando «the legend of
heroes»): **1 riga** a 390px e a 320px, **troncato con ellissi** (`scrollWidth 330 > clientWidth`
294 / 224) — il troncamento voluto da `.chi strong { text-overflow: ellipsis; white-space:
nowrap }`. Non impilato lettera per lettera. La cifra `59,99 €` resta a destra.

Screenshot `/tmp/storico-FINALE.png`: «The Legend of Heroes: Trails beyond the …» su **una riga**
con `59,99 €` a destra, e «Minecraft / Switch 1 · 01/10/2026 / 29,90 €» su una riga.

---

## 4. Test di regressione (MORDE)

Aggiunta la classe **`TestGrigliaStorico`** in `tests/test_layout.py`. Asserisce che il numero di
**tracce** di `grid-template-columns` di `.storico li button` coincida col numero di **figli
diretti** che `renderStorico()` emette davvero nel `<button data-i>` della voce (conteggio a
profondita', per non contare gli `<span>` annidati `.meta` / `.prezzo`). Confronta il CSS con
l'EMETTITORE, quindi cade sia se qualcuno rimette la colonna orfana, sia se qualcuno cambia i
figli nel markup senza aggiornare la griglia.

**Prova che morde — visto ROSSO, poi VERDE:**

- con la vecchia regola `10px 1fr auto` rimessa temporaneamente:
  `AssertionError: 3 != 2 : .storico li button ha 3 colonne ('10px 1fr auto') ma renderStorico()
  emette 2 figli …` → **FAILED**.
- con la correzione `1fr auto`: `OK` (1 test).

Prima versione del matcher: il regex pigliava il `<button>` di `btn-azzera` (emesso prima della
voce, senza figli) e dava `3 != 0` — rosso per il motivo sbagliato. Corretto ancorando il match al
`<button data-i>`, che identifica la voce della griglia.

---

## 5. Suite e gate

```
python3 scripts/build.py                      # artefatto rigenerato (app/index.html)
python3 -m unittest discover -s tests -t .    # Ran 354 tests — OK
python3 scripts/verify.py                     # GATE OK
```

I conteggi letterali del gate in `app.js` (`const ANCORE` / `const TOLLERANZA` / `TOLLERANZA` /
`SOGLIA_EUR` / `const GIOCHI`) **non sono stati toccati**: la correzione e' solo CSS, nessuna riga
di `app/app.js` e' cambiata.

---

## File toccati

- `app/style.css` — riga 139: `grid-template-columns: 10px 1fr auto` → `1fr auto` (la correzione).
- `tests/test_layout.py` — nuova classe `TestGrigliaStorico` (test di regressione).
- `app/index.html` — rigenerato da `scripts/build.py` (solo il marcatore di rigenerazione).

**NON committato** (lo fa il coordinatore). `app/sw.js` NON bumpato, come richiesto.

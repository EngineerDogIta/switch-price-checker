# Giro 4 → 5 — cosa è cambiato

Il giro 4 ha trovato **due difetti bloccanti che avevo introdotto correggendo**. È il valore del ciclo:
le correzioni vanno verificate, non dichiarate.

## Il caso più istruttivo: due correzioni opposte, e la terza che le tiene insieme

`.t-attr` (il suffisso che distingue le edizioni) ha avuto **tre** stati:

1. **Troncato** (`text-overflow: ellipsis` su tutto il titolo): era la prima cosa a sparire.
   «Trails of Cold Steel III» e «IV» rendevano lo **stesso testo** con prezzi diversi.
2. **Non troncabile** (`display: flex`, `flex: none`): **sbordava** sopra la cifra (21/60 righe a
   320px), **allargava la pagina** a `scrollWidth 472px`, e con `flex` lo spazio finale del prefisso
   veniva scartato («TheAdventure Pals», «TheCub»).
3. **Ora**: il titolo sta su **due righe** con `line-clamp`, e il suffisso si tronca **per ultimo**,
   quando il prefisso è già al minimo.

Misurato a 320/360/390px **con i risultati caricati**: `.t-attr` fuori **0**, sotto la cifra **0**,
invisibili **0**, overflow pagina **0**, spazio preservato («The Adventure Pals»).

## Le altre correzioni di questo giro

| Difetto | Prova prima | Prova dopo |
|---|---|---|
| **A1 residuo (bloccante)**: la guardia copriva l'*apertura*, ma lo **storico** usava ancora `titolo_norm` — due edizioni lo condividono (60 gruppi) | prezzo di Balatro S2 sulla voce di S1 | voce salvata `{id: nsw2:tmp:balatro, prezzo: 45}` |
| **N-2**: la regola `#q:focus` batteva `:focus-visible` e imponeva l'outline rosso **2,42:1** | 2,42:1 | anello bianco **17,36:1** |
| **N-3**: `#q` usava `--bordo` (**1,30:1**), non `--bordo-forte` | 1,30:1 | **3,62:1** / 3,98:1 |
| **R-H**: il riferimento era nominato due volte | «−25% su listino · −14,99 € sul listino di 59,99 €» | «−25% · −14,99 € rispetto al listino di 59,99 €» |
| **R7**: il contatore affermava «60 di 607» col campo svuotato | conteggio stantio | si svuota con la lista |
| **R3**: la ricerca ignorava edizione e tirature | 8 risultati | «limited» → **45/45 attesi**, «collector» → **49/49** |
| **R11**: lo scarto dello storico non mostrava il riferimento | solo «−10%» | «−10% (59,99 €)» |
| **N-4**: a 1440px il campo era 1412px | stirava | `main` a **640px** |

`341 test · gate OK · cache v16 · commit 5f470f2 pubblicato · live verificato`

## Corretto anche a monte

Il push è stato respinto: sul remoto c'era il commit `b74c5b6` (`.github/CODEOWNERS`).
Ho riallineato con `pull --rebase` — quella misura è preservata e il commit nuovo è sopra.

## Restano aperti (onesti, non bloccanti secondo il gate)

- **R-E/primo schermo**: misurato **76% vuoto** a freddo (non il 46% che avevo dichiarato: la mia
  formula era diversa). Ho tolto il margine inutile sopra la testata; **il resto è una decisione di
  prodotto**: a freddo l'app deve far dominare il campo di ricerca, oppure mostrare qualcosa?
- **A2**: la scelta della riga per barcode è ragionevole ma **non esercitata dai dati** (0/50 EAN
  asimmetrici) e **non dichiarata in scheda**. Su 40/50 sceglie la riga `nsw1` mentre `cart_id` e
  codice stanno su quella `nsw2` scartata: la riga scelta **non è quella con l'identificatore che
  l'utente ha in mano**.
- **A3**: per 11 giochi `cartuccia:true` con unico listino digitale la cifra di testa è una
  **statistica** («Minimo in offerta», eShop), non il listino.
- **Tastiera iOS**: a viewport utile 508px il campo `#prezzo` sborda di 36px sotto la tastiera
  (`{IPOTESI}` su dispositivo reale).

## Il tuo compito

Rivaluta. Se una condizione aperta **non regge alla prova**, dillo: un NEEDS WORK con condizioni
irrilevanti blocca il ciclo senza migliorare l'app. Verifica o smentisci, non accettare le
dichiarazioni — ne sono state sbagliate diverse in questo ciclo. Non modificare i file dell'app.

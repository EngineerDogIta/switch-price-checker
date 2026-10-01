# Giro 5 → 6 — tre correzioni per lo stesso difetto, e l'errore di misura che le ha nascoste

## La lezione più importante di tutto il ciclo

Il suffisso che distingue le edizioni (`.t-attr`) ha richiesto **tre** correzioni, e le prime due
sbagliavano **la stessa cosa**: affidare al *troncamento* la decisione di cosa si vede.

| tentativo | cosa succedeva |
|---|---|
| 1. `text-overflow: ellipsis` su tutto il titolo | il suffisso era la **prima** cosa a sparire: «Trails of Cold Steel III» e «IV» rendevano lo stesso testo con prezzi diversi |
| 2. non troncabile (`display:flex`, `flex:none`) | **sbordava** sopra la cifra (21/60 righe a 320px), allargava la pagina a `scrollWidth 472px`, perdeva lo spazio («TheAdventure Pals») |
| 3. `line-clamp:2` sul titolo | a ≤350px il suffisso cadeva sulla **terza riga**, che il clip nascondeva: di nuovo 4 righe con lo stesso testo e **tre** prezzi diversi (59,99 / 75,24 / 60,99) |
| **4. ora** | il suffisso ha una **riga propria e non lo clippa nessuno**: non dipende dallo spazio rimasto. Il clip sta sul **prefisso**, che è la parte sacrificabile |

**E l'errore di misura che ha lasciato passare tre giri:** `scrollWidth > clientWidth` **non rivela** il
difetto 3 — con `overflow-wrap: anywhere` quel confronto non scatta mai. Un suffisso nascosto dal clip
passava per visibile. **Il difetto si misura sul testo RENDERIZZATO** (un `Range` char-by-char dentro il
box clippato), non su una proprietà di scroller.

Misura corretta su **320/340/350/360/390px** e 5 query (`the legend of heroes`, `trails`, `the`,
`collection`, `dragon quest`), con i risultati caricati:

```
sbordati 0 · clipati 0 · invisibili 0 · COLLISIONI 0 · overflow pagina 0
```

## Le altre due condizioni del giro 5

- **A2 (grave)**: la scansione sceglieva la riga per *piattaforma*, ma l'**identificatore della scatola**
  (`cart_id`, stampato sulla confezione) sta sull'altra: 40/50 EAN condivisi aprivano «Switch 1» per una
  scatola **Switch 2**. Ora si preferisce la riga col `cart_id`, e la scheda **dichiara** quando lo stesso
  codice sta su più edizioni. Verificato: **50/50 corrette**.
- **A3**: la cifra di testa era una **statistica** di negozio per 11 giochi («Minimo in offerta»), non un
  listino — DARQ mostrava 31,90 € per un gioco il cui listino è 24,99. Ora il ripiego è un **listino**,
  anche digitale, con la sua etichetta; mai una statistica.

`342 test · gate OK · cache v17 · commit e5801f5 pubblicato · live verificato`

## Corretto a monte, due volte

Il push è stato respinto due volte: sul remoto c'erano i commit `.github/CODEOWNERS` e
`docs/GITHUB_ACTIONS_PLAN.md`. Ho riallineato con `pull --rebase` entrambe le volte — **entrambi
preservati** e il lavoro nuovo sopra. E ho rimosso un file spurio (`clientWidth`, 0 byte) creato da un
mio errore di shell: i backtick in un messaggio di commit avevano fatto eseguire una redirezione.

## Il punto onesto su cui decidere

Resta **una** condizione non chiusa, e non è dell'interfaccia: il **primo schermo a freddo**. Misurato:
**68–80% vuoto**, secondo la formula. Non è un difetto di layout — è una **decisione di prodotto**:
questa app si apre **per cercare**, quindi il campo di ricerca che domina è la scelta giusta, oppure
il primo schermo deve fare altro lavoro (mostrare la cronologia, suggerire le ricerche frequenti)?

Non l'ho deciso io perché è una scelta di prodotto, non di codice.

## Il tuo compito

Rivaluta con la **misura prescritta** (testo renderizzato, non `scrollWidth`). Se una condizione non
regge alla prova, **dillo apertamente**. Se il verdetto è PASS, motivalo. Non modificare i file dell'app.

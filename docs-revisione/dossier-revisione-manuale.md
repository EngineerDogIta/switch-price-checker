# Revisione manuale dell'utente — dossier per il team di esperti

L'utente ha fatto una revisione **a mano**, sull'app pubblicata, e ha dato 5 indicazioni. Le sue
parole sono la specifica; qui c'è il contesto misurato perché il team non parta da ipotesi.

## Verdetto dell'utente sullo stato attuale

> «Tutto quello che è stato applicato fin'ora è stato applicato correttamente e i risultati si
> vedono l'app è davvero fluida e facile da usare.»

Quindi **non è una revisione di riparazione**: è una revisione di **completezza**. L'app funziona;
mancano informazioni e c'è un'etichetta fuorviante.

## I 5 punti dell'utente, verbatim

**A) «mi interessa avere un prezzo fin da subito, ma dovremmo definire una variabile "Prezzo" del
gioco fisico poiché stiamo trattando dei prodotti fisici, avere il prezzo eShop nintendo é un plus
ma non dovrebbe essere mostrato per primo.»**

**B) «Di quale edizione si tratta questa cartuccia? Europea? Italiana? Spagnola?»**

**C) «Nintendo eShop mi sembra un nome un po' poco intuitivo "store nintendo" invece potrebbe
indurre a pensare qualcosa di non digitale, e store online, alternative migliori per questo nome
sono benvenute.»**

**D) «non mi interessa più inserire dati in "Hai un prezzo in mano? Confronta…" rimuoviamolo.»**

**E) «Un prezzo di riferimento minimo, affiancare alla destra della scritta minecraft sarebbe utile
per avere un prezzo minimo di riferimento.»**

**F) «Bisogna mettere in evidenza e raccogliere tutti i dati più utili per ogni edizione fisica e
caratteristiche della cartuccia di una switch […] `~/git/nswitch-db` é un buon punto di riferimento
per estrarre dati completi e caratteristiche utili per verificare per esempio l'HAC il codice sulla
cartuccia, il codice a barre sul retro della scatola, varianti per regione o edizioni deluxe
correlate eccc»**

---

## CONTESTO MISURATO (verificato ora, non ipotesi)

### Su A) — la premessa dell'utente è inesatta, e va detto

Nell'app, cercando «minec», Minecraft mostra:

```
Minecraft                          S1    29,90 €
                                         eShop Nintendo
```

L'utente legge «29,90 € eShop Nintendo» e conclude che gli si mostra il prezzo digitale. **Misurato:
no.** Il payload di Minecraft ha DUE listini:

| tipo | valore | fonte | etichetta |
|---|---|---|---|
| `listino_fisico` | **29,90** | `deku_deals` | «listino cartuccia» |
| `listino_digitale` | 29,99 | `deku_deals` | «listino eShop (edizione digitale)» |

La cifra mostrata (29,90) **è il listino fisico**; è la sua **FONTE** a essere etichettata «eShop
Nintendo» — quella parola, applicata a un prezzo di cartuccia, è ciò che induce l'errore.
**Quindi A e C sono lo stesso difetto:** l'etichetta della fonte fa sembrare digitale un prezzo
fisico. La correzione non è «mostrare un altro prezzo», è **nominare la fonte per quello che è**.

Dato utile: `fonteListino()` in `app.js` esiste già e preferisce il listino FISICO quando c'è.

### Su B) — la risposta esiste già in un altro progetto dell'utente, e si aggancia al 100%

`~/git/nswitch-db` (SQLite, schema v6, già costruito: `build/nswitch.db`) contiene
**10.843 uscite fisiche** con: `cart_id` (es. `LA-H-AEUCA-EUR`), `id_regione`, `edizione_info`,
`numero_lp`, `stato`, `solo_ciab`, `publisher`, `data_uscita`, `verificato_da`.

**Regioni disponibili: `ASI, AUS, CHN, CHT, EU, IT, JP, KOR, US`** — c'è anche `IT`.

Per Minecraft, le uscite sono:

| regione | cart_id | edizione |
|---|---|---|
| AUS, EU | `LA-H-AEUCA-EUR` | Standard |
| JP, KOR | `LA-H-AEUCA-JPN` | Standard |
| US | `LA-H-AEUCA-USA` | Standard |

**La join è perfetta:** `cart_id` in comune **2355 su 2355 (100%)** dei nostri giochi che ne hanno
uno; 2432 su 2919 (83%) anche per titolo normalizzato.

**Attenzione, differenza da non confondere:** il `cart_id` risponde a «per quale REGIONE è
l'etichetta della scatola» (EU / IT / US / JP), non garantisce «venduto in Italia». Va detto qual è
il significato mostrato, o si crea una seconda incomprensione.

### Su E) — il «prezzo minimo di riferimento» esiste già come dato

Nel payload, per Minecraft: `usato_mediano` 15,00 (Vinted, 16 annunci) · `usato_negozio` 22,00
(CeX) · `minimo_negozio_oggi` 29,90 · `acquisto_contanti` 11,00 · `permuta` 14,00.
Nella **lista** però la coda mostra solo la cifra del listino e la fonte. Il «minimo» c'è ma non
in lista.

### Su D) — cosa si perde rimuovendo il campo

Il campo `#prezzo` («Hai un prezzo in mano? Confronta…») alimenta: `bloccoConfronto` (lo scarto
firmato in % ed euro), lo **storico** (che salva il prezzo digitato e lo scarto), e `esitoStorico`
(la forma ▲▼●). Rimuoverlo tocca **tre cose**, non una: vanno decise insieme, o si rompe lo storico.

### Su F) — cosa c'è davvero in nswitch-db, oltre alle uscite

- `uscite_fisiche` 10.843 · `data_change_log` 12.932 · `giochi` 4.628 · `publishers` 477 ·
  `regioni` 9 · `etichette_lp` 16 · `edizioni` 28 · `prezzi_listino` 1.058
- tabelle: `generi`, `lingue`, `pegi_ratings`, `funzionalita_speciali`, `bundles`, `dlc`,
  `compatibilita_gioco`, `achievements_statistiche`
- **campi spesso VUOTI**: per Minecraft `giocatori_max_locale`, `dimensioni_dati_gb`,
  `linguaggio_interfaccia` sono `None`. Non promettere dati che la fonte non ha.

### Vincoli da rispettare (non negoziabili)

1. **Nessun tono prescrittivo.** Vocabolario bandito (test sul sorgente, anche nei commenti):
   `non pagare`, `non spendere`, `conviene`, `affare`, `attenzione`, `meglio`, `evita`,
   `sovrapprezzato`, `non sappiamo`, `sei in linea`, `buon prezzo`, `ottimo`, `consiglio`, `N/D`.
2. **Solo cartucce fisiche.** Il digitale è un dato lecito ma non deve essere la cifra di testa.
3. **Offline-first.** Nessuna risorsa esterna nuova; l'app deve restare usabile in fiera senza rete.
4. **Il gate conta gli usi LETTERALI** di alcune costanti in `app.js`: leggere `scripts/verify.py`
   prima di toccare il file.
5. **`db/` è SQLite versionato con migrazioni; l'app legge `data/catalogo.json`**, generato da
   `esporta.py` dal DB. Un dato nuovo entra nel DB, non nel JSON a mano.

## Il tuo compito

Adotta la definizione dell'agente opencode indicata nel tuo task (leggila dal file: ruolo, metodo,
criteri di severità). **Non modificare i file dell'app**: produci un report. Le correzioni le applica
il coordinatore, per non avere due scrittori su `app.js`.

Per **ogni** rilievo: cosa / dove (file+selettore o schermata) / prova (misura o riga) / severità
(bloccante|grave|minore|cosmetico) con motivazione nel contesto **fiera, una mano, luce forte,
fretta** / rimedio concreto col vocabolario qui sopra.

**Sui 5 punti dell'utente devi prendere posizione, non solo elencare.** Dove la premessa dell'utente
è misurata come inesatta (vedi A), **dillo con la prova**: il team serve a questo, non a confermare.

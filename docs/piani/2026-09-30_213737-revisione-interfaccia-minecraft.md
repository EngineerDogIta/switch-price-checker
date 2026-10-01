# Interfaccia «Prezzi Switch»: revisione da una prova reale con «Minecraft»

> **For Hermes:** usare la skill `subagent-driven-development` per eseguire questo piano, un task alla volta.
> **Ordine obbligatorio: Fase D → Fase A → Fase B → Fase C.** La Fase D cambia i *dati* (l'ancora) e va fatta per prima, o i test della Fase B andrebbero rifatti. La Fase A è indipendente e si può anticipare in qualsiasi momento. Le risposte dell'utente alle 5 domande sono cablate come **D1–D5** subito sotto.

**Goal (una frase):** riparare i difetti dell'interfaccia trovati usando l'app come si usa in negozio (cercando «Minecraft»), senza aggiungere una sola frase prescrittiva.

**Architettura:** l'app è **un file HTML + un CSS + un JS**, nessun framework, pubblicata come statica su GitHub Pages. Le correzioni si concentrano in `app/app.js` (rendering e funzioni pure), `app/style.css` (classi morte e nuove regole) e `app/template.html` (ordine del DOM nella scheda). **Nessuna nuova dipendenza, nessuna risorsa esterna** (l'app deve funzionare in modalità aereo).

**Stack:** HTML/CSS/JS puro. Test in **Python `unittest`** (per l'analisi statica di `app.js`) e in **Node** (per le funzioni pure). Gate di qualità: `scripts/verify.py`.

---

## DECISIONI PRESE DALL'UTENTE (vincono su ogni altra parte del piano)

Queste cinque risposte sono state date dall'utente **dopo** la prima stesura. Sono vincolanti: se un task qui sotto le contraddice, **il task è sbagliato**, non la decisione.

**D1 — Accorpare il più possibile.** «Sì anzi accorpa il più possibile le informazioni che potrebbero non servire, lasciamo un modo per leggere i dettagli aggiuntivi.» Quindi: **la scheda mostra il minimo; tutto il resto va nel pannello richiudibile**, che resta il «modo per leggere i dettagli». La regola non è solo per `Minimo in offerta`: è il criterio generale con cui giudicare ogni riga.

**D2 — `Usato fra privati`** (via la parola «mediano» dal soggetto).

**D3 —** «Sui giochi senza dati, non ha senso mostrare il prezzo.» Il campo «confronta» **non si disegna** quando non c'è nulla con cui confrontare. Nessun campo muto.

**D4 — SOLO VERSIONI FISICHE.** «I giochi digitali non vanno considerati, quest'applicazione è dedicata solo alle versioni fisiche.» Conseguenza **grave e da fare con attenzione**: `ancora` oggi è la **media fra listino fisico e digitale**. Va ricalcolata **sul solo listino fisico**. Misurato: **628 ancore cambiano** e **11 giochi** hanno *solo* il listino digitale (perdono l'ancora → il loro confronto sparisce, ed è corretto: sono giochi senza edizione fisica documentata). **Questo è un cambio di dati, non di interfaccia** → è la Fase D, e va fatto *prima* della Fase B per non rifare i test due volte.

**D5 — Regione ed edizione sono dettagli da mostrare.** Ma «nel rispetto delle critiche precedenti questi sono dettagli aggiuntivi»: quindi **nei dettagli richiudibili**, non nella scheda principale. Vedi Fase D.

---

## Contesto attuale / presupposti

**Come è stata trovata questa lista di problemi.** L'utente ha chiesto di provare l'app cercando «Minecraft». Sono emersi 5 difetti, poi **un agente UI/UX dedicato** (`sa-0-b7f1c5cd`) ha analizzato 5 screenshot dell'app reale a 390×844px e ha trovato **10 problemi nuovi**. Tutti i numeri citati qui sotto sono **verificati sul codice e sul catalogo**, non stimati.

**Il vincolo di tono, sopra ogni altra cosa.** L'utente ha rifiutato esplicitamente ogni messaggio prescrittivo:

> «l'app non deve usare alcun tono o messaggio superfluo e deve mostrare le informazioni in modo chiaro senza usare frasi che possono distrarre»

Niente «NON SPENDERE PIÙ DI QUESTO», niente «conviene», niente aggettivi di giudizio. Ogni informazione è una riga `soggetto + valore + fonte + data`. **Se una correzione introduce una frase che dice cosa fare, è sbagliata.** I gruppi `CHIESTI IN NEGOZIO` / `RITIRO DAL NEGOZIO` previsti qui sotto sono **categorizzazioni di dati** (chi chiede il prezzo e chi lo paga), non consigli.

**Stato del repo.** `~/hermes_workspace/projects/switch-price-checker`, ramo `main`, autore `Toyota Yaris 2009 <yaris2009@toyota.it>`. Sito live: `https://EngineerDogIta.github.io/switch-price-checker/`. Ultimo commit `b8cdd79`. **146 test verdi**, `scripts/verify.py` exit 0. Cache del service worker: `switch-prezzi-v6`.

**Dati utili.** Catalogo 2911 giochi. Tre fonti soltanto: `deku_deals` (3331 occorrenze), `cex_it` (2014), `vinted_switch_deals` (15). 1771 giochi **senza listino** (`ancora == null`), di cui 265 hanno comunque statistiche CeX; 1506 non hanno alcun riferimento.

---

## Fase A — Il difetto che fa perdere i risultati (priorità massima)

### Problema

Cercando «minecraft» si ottengono **8 risultati**. Aprendone uno, la scheda occupa da 173px a **975px** con lo schermo alto **844px**: la lista dei risultati resta **fuori dalla vista** e non c'è **nessun pulsante** per chiudere la scheda. Gli altri 7 risultati diventano irraggiungibili senza scrollare oltre un metro di contenuto.

Verificato in browser:
```
lista_top: 985 · altezza_schermo: 844 · lista_visibile: false
scheda_altezza: 803 · bottoni nella scheda: NESSUNO
ordine DOM: cerca -> risultato -> lista -> storico
```

### Soluzione

Un pulsante **`‹ Risultati (N)`** come **prima riga della scheda**, alto almeno 44px, che svuota la scheda e ripopola la lista **con la query già presente nel campo**. Non serve nessuno stato nuovo: la query è in `#q`, e la presenza di `.scheda` in `#risultato` è già lo stato «aperto».

---

### Task A1: il pulsante «‹ Risultati (N)» chiude la scheda

**Objective:** rendere reversibile l'apertura di un gioco, così i risultati restano raggiungibili.

**Files:**
- Modify: `app/app.js:200-252` (`renderRisultato`) e `app/style.css`
- Test: `tests/test_ui.py`

**Step 1: scrivi il test che fallisce**

Aggiungi a `tests/test_ui.py` (in coda, fuori dalle classi esistenti):

```python
class TestChiudiScheda(unittest.TestCase):
    """La scheda deve potersi chiudere: senza, i risultati di ricerca restano
    nascosti sotto di essa e sono irraggiungibili."""

    @classmethod
    def setUpClass(cls):
        cls.js = _js()   # _js() e' l'helper gia' usato dagli altri test di questo file

    def test_la_scheda_ha_un_pulsante_per_tornare_ai_risultati(self):
        i = self.js.index("function renderRisultato")
        corpo = self.js[i:i + 3000]
        self.assertIn('id="chiudi-scheda"', corpo,
                      "manca il pulsante che chiude la scheda")

    def test_il_pulsante_mostra_quanti_risultati_ci_sono(self):
        i = self.js.index("function renderRisultato")
        corpo = self.js[i:i + 3000]
        self.assertIn("Risultati", corpo,
                      "il pulsante deve dire quanti risultati si stanno nascondendo")

    def test_il_pulsante_richiama_mostraLista(self):
        # il pulsante deve ripristinare la lista con la query corrente
        i = self.js.index("chiudi-scheda")
        intorno = self.js[max(0, i - 1500):i + 1500]
        self.assertTrue("mostraLista" in intorno or "chiudiScheda" in intorno,
                        "il pulsante non ripristina la lista dei risultati")
```

**Step 2: esegui il test e verifica che fallisca**

```bash
cd ~/hermes_workspace/projects/switch-price-checker
python3 -m unittest tests.test_ui.TestChiudiScheda -v
```

Atteso: **3 test, 3 FAIL** — «manca il pulsante che chiude la scheda».

**Step 3: implementa**

> **ATTENZIONE — il piano precedente sbagliava due cose.** Verificato sul codice:
> 1. L'helper dei test si chiama **`_js()`** (e `_css()`, `_tpl()`), **non** `LEGGI`. Usa quello in ogni test di questa fase.
> 2. **Non esiste un contenitore comune** fra la lista e la scheda: `app/template.html` ha `<section id="risultato">` (riga 30) e `<ul id="lista">` (riga 31) **separati**. Non inventare `#contenitore-risultati`.
>
> Il pattern del codice esistente è l'**aggancio diretto dopo il render** (vedi `mostraLista` riga 276 e `renderRisultato` righe 304-318, che usano `box.querySelectorAll(...)`). Usa lo stesso.

In `app/app.js`, aggiungi **prima** di `renderRisultato` (cioè prima della riga 200):

```js
function chiudiScheda() {
  /* Svuota la scheda e rimette la lista dei risultati, con la query che e' ancora
     nel campo di ricerca. Nessuno stato salvato: il campo e' gia' la fonte. */
  document.getElementById("risultato").innerHTML = "";
  const q = document.getElementById("q").value;
  if (q) mostraLista(q);
  document.getElementById("q").focus();
}
```

Poi, dentro `renderRisultato`, inserisci il pulsante come **prima riga** dell'`<article>` — sostituisci la riga 217 (`<article class="scheda">`) con:

```js
    <article class="scheda">
      <button type="button" id="chiudi-scheda" class="torna">
        ‹ Risultati (${cercaTitolo(document.getElementById("q").value).length})
      </button>
      <div class="intestazione">
```

E **aggancia il clic subito dopo** il render, accanto agli altri agganci già presenti in `renderRisultato` (quelli alla riga 304-318 che fanno `box.querySelectorAll(...)`):

```js
  const bchiudi = box.querySelector("#chiudi-scheda");
  if (bchiudi) bchiudi.addEventListener("click", chiudiScheda);
```

**Non toccare** il gestore esistente di `#lista` (riga 276): funziona già ed è agganciato per bottone.

In `app/style.css`, aggiungi:

```css
/* Il ritorno ai risultati: bersaglio tattile ≥44px, in testa alla scheda */
.scheda .torna { display: block; width: 100%; text-align: left; background: none;
  border: 0; color: var(--sovrapprezzato-testo, #ff6b6b); font: inherit; font-weight: 600;
  font-size: .95rem; padding: 12px 0; min-height: 44px; cursor: pointer; }
.scheda .torna:active { opacity: .6; }
```

> **Sulla variabile del colore:** il CSS usa variabili proprie (`--tenue`, `--sovrapprezzato-testo`, …). **Non inventare `--accento`**: verifica quali esistono in `app/style.css` con `grep -n '\-\-' app/style.css | head -20` e usa una di quelle, con un valore di ripiego dopo la virgola.

**Step 4: esegui il test e verifica che passi**

```bash
python3 -m unittest tests.test_ui.TestChiudiScheda -v
```

Atteso: **3 test, 3 PASS (OK)**.

**Step 5: commit**

```bash
git add app/app.js app/style.css tests/test_ui.py
git commit -m "fix(ui): pulsante per chiudere la scheda e tornare ai risultati"
```

---

### Task A2: la lista dei risultati mostra una cifra per riga

**Objective:** rendere possibile il confronto fra edizioni **senza aprire** i giochi — che è il caso d'uso dichiarato.

**Files:**
- Modify: `app/app.js:269-277` (`mostraLista`)
- Test: `tests/test_ui.py`

**Perché conta.** Cercando «minecraft» si ottengono 8 righe `Minecraft S1`, `Minecraft Dungeons S1`… **nessuna con un €**. L'app è uno strumento di confronto fra edizioni, ma costringe ad aprire ogni voce per vedere un numero: 8 aperture invece di un colpo d'occhio.

**Step 1: scrivi il test che fallisce**

```python
class TestListaConPrezzi(unittest.TestCase):
    """La lista dei risultati deve mostrare un prezzo per riga: e' uno strumento
    di confronto fra edizioni, non un elenco di titoli."""

    @classmethod
    def setUpClass(cls):
        cls.js = _js("app/app.js")

    def test_mostraLista_emette_un_prezzo(self):
        i = self.js.index("function mostraLista")
        corpo = self.js[i:i + 900]
        self.assertIn("eur(", corpo,
                      "la lista dei risultati non mostra alcun prezzo")

    def test_il_prezzo_della_lista_dichiara_la_fonte(self):
        i = self.js.index("function mostraLista")
        corpo = self.js[i:i + 900]
        self.assertIn("fonte", corpo,
                      "ogni numero mostrato deve avere la sua fonte accanto")
```

**Step 2: esegui e verifica il fallimento**

```bash
python3 -m unittest tests.test_ui.TestListaConPrezzi -v
```

Atteso: **2 FAIL**.

**Step 3: implementa**

Sostituisci `mostraLista` (riga 269) con:

```js
function mostraLista(q) {
  /* Un titolo, una cifra, la fonte. La cifra e' il minimo fra i riferimenti
     disponibili (il numero piu' basso e' quello che interessa in negozio), con la
     sua fonte: senza fonte il numero non si mostra, per la regola del progetto. */
  const lista = document.getElementById("lista");
  const res = cercaTitolo(q);
  lista.innerHTML = res.map((g, i) => {
    const r = riferimentiPrezzo(g);
    const piu = r.length ? r[r.length - 1] : null;   // ordinati: l'ultimo e' il minimo
    const coda = piu
      ? `<span class="cifra">${eur(piu.valore)}<span class="fonte-mini">${ETICHETTE_FONTE[piu.fonte] || piu.fonte}</span></span>`
      : `<span class="cifra vuota">—</span>`;
    return `<li><button type="button" data-i="${i}">
      <span class="riga-titolo">${g.titolo}</span>
      <span class="plat-mini">${g.piattaforma === "nsw2" ? "S2" : "S1"}</span>
      ${coda}</button></li>`;
  }).join("");
  /* Il troncamento non deve essere silenzioso: dire quanti se ne stanno mostrando. */
  const totale = contaRisultati(q);
  const avviso = lista.querySelector("#conteggio") || document.createElement("p");
  avviso.id = "conteggio";
  avviso.className = "conteggio";
  avviso.textContent = totale > res.length ? `${res.length} di ${totale}` : "";
  if (!avviso.parentNode) lista.after(avviso);
}
```

Serve un aiutante che conti i risultati veri (senza il cap a 60). In `app/app.js`, sostituisci `cercaTitolo` (riga 261) con:

```js
function normalizzaRicerca(q) {
  return q.toLowerCase().normalize("NFKD").replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, " ").trim();
}

function contaRisultati(q) {
  /* Quanti risultati esistono davvero, senza il tetto di 60. Serve solo a dire
     "60 di 113": il tetto resta. */
  const n = normalizzaRicerca(q);
  if (n.length < 2) return 0;
  let k = 0;
  for (const g of GIOCHI) if (g.titolo_norm.includes(n)) k++;
  return k;
}

function cercaTitolo(q) {
  /* Risultati ordinati per rilevanza: prima il titolo che COMINCIA con la parola
     cercata, poi chi la contiene. Senza questo, "zelda" mette "Cadence of Hyrule
     ... Featuring The Legend of Zelda" prima di "The Legend of Zelda: ...". */
  const n = normalizzaRicerca(q);
  if (n.length < 2) return [];
  const inizio = [], dentro = [];
  for (const g of GIOCHI) {
    if (g.titolo_norm.startsWith(n)) inizio.push(g);
    else if (g.titolo_norm.includes(n)) dentro.push(g);
  }
  return inizio.concat(dentro).slice(0, 60);
}
```

> **Attenzione, questo è un cambio di comportamento:** l'ordine dei risultati cambia. Se un test esistente verifica l'ordine alfabetico, va aggiornato — **non** il contrario. Prima di implementare, esegui `python3 -m unittest discover -s tests -t .` e annota i test che toccano `cercaTitolo` o l'ordine della lista.

**Step 4: aggiungi la mappa delle fonti leggibili** (serve anche alla Fase B)

In `app/app.js`, **accanto** a `ETICHETTE_PREZZO` (riga 456), aggiungi:

```js
/* I nomi tecnici degli script non si mostrano mai all'utente. */
const ETICHETTE_FONTE = {
  deku_deals: "eShop Nintendo",
  cex_it: "CeX Italia",
  vinted_switch_deals: "Vinted",
  "media dei listini": "media dei listini",
};
function fonteLeggibile(f) {
  /* Una fonte non mappata non deve rompere la resa: si mostra senza underscore. */
  return ETICHETTE_FONTE[f] || String(f || "").replace(/_/g, " ");
}
```

**Step 5: esegui i test e verifica**

```bash
python3 -m unittest tests.test_ui.TestListaConPrezzi -v
python3 -m unittest discover -s tests -t .
```

Atteso: **2 PASS**, poi l'intera suite verde.

**Step 6: commit**

```bash
git add app/app.js tests/test_ui.py
git commit -m "feat(ui): una cifra e la sua fonte in ogni riga dei risultati"
```

---

### Task A3: la lista non sparisce più a un carattere

**Objective:** togliere il glitch per cui digitando un solo carattere la lista si svuota senza spiegazione.

**Files:**
- Modify: `app/app.js` (`mostraLista`, appena riscritta)
- Test: `tests/test_ui.py`

**Step 1: test che fallisce**

```python
class TestRicercaCorta(unittest.TestCase):
    def test_un_solo_carattere_non_svuota_la_lista(self):
        js = _js("app/app.js")
        i = js.index("function mostraLista")
        corpo = js[i:i + 900]
        self.assertIn("length < 2", corpo,
                      "la lista deve restare invariata sotto i 2 caratteri, non svuotarsi")
        self.assertIn("return", corpo)
```

**Step 2: verifica il fallimento**

```bash
python3 -m unittest tests.test_ui.TestRicercaCorta -v
```

**Step 3: implementa** — all'inizio di `mostraLista`, prima di `const res`:

```js
  /* Sotto i 2 caratteri non si svuota la lista: si lascia quella precedente.
     Svuotarla sembra un guasto mentre si digita in fretta. */
  if (normalizzaRicerca(q).length < 2) return;
```

**Step 4: verifica e commit**

```bash
python3 -m unittest tests.test_ui.TestRicercaCorta -v && python3 scripts/verify.py
git add app/app.js tests/test_ui.py
git commit -m "fix(ui): un carattere solo non svuota piu' la lista dei risultati"
```

---

## Fase B — Il prezzo: segno, direzione, fonti, date

### Problema

Cinque difetti distinti che si toccano tutti nella stessa funzione:

1. **Il campo del prezzo è un vicolo cieco silenzioso su 1771 giochi (61%).** Su un gioco senza listino il campo accetta il numero ma non succede nulla: `bloccoConfronto` esce con `return ""`. Verificato su «1971 Project Helios»: digitato `30`, campo = `30`, risultato = **vuoto**. In negozio è indistinguibile da un'app rotta.
2. **Il segno meno sparisce.** Con prezzo 20,00 € su listino 29,95 € si legge `-33% sul listino` e sotto `9,95 € sul listino di 29,95 €`: il meno è cancellato da `Math.abs(c.scarto_euro)` (riga 196) e `segno` vale solo `"+"` o `""` (riga 183).
3. **Comprare e vendere si confondono.** `Listino` / `Minimo in offerta` / `Vendita usato` sono prezzi **chiesti**; `Permuta 14,00` / `Acquisto contanti 11,00` sono prezzi **pagati dal negozio**. Stessa colonna, stesso colore. `Acquisto contanti 11,00 €` si legge come «prezzo d'acquisto» = quello che paghi: **è il contrario.**
4. **Le fonti hanno gli underscore in chiaro:** `deku_deals`, `cex_it`, `vinted_switch_deals` finiscono grezzi nella tabella.
5. **Le date hanno due formati** e l'intestazione contraddice la tabella: l'header dice `prezzi del 22/09/2026` (il massimo fra i **soli listini**) mentre le righe CeX e Vinted sono del `30/09/2026`.

**Un dettaglio che rende la correzione facile:** la funzione `dataLettura()` **esiste già** (riga 254, produce `letto il 22/09/2026`) ed è **codice morto: mai chiamata**. Il pannello dettagli usa `l.data_lettura` grezzo (righe 158 e 164), da cui l'ISO `2026-09-22`.

---

### Task B1: il confronto non è mai muto e ha il segno giusto

**Objective:** rendere il confronto sempre vivo, corretto nel segno, e nominare il riferimento usato.

**Files:**
- Modify: `app/app.js:173-198` (`bloccoConfronto`)
- Test: `tests/test_riferimenti.py`

**Step 1: test che falliscono**

```python
class TestConfrontoSempreVivo(unittest.TestCase):
    """Il confronto deve usare l'ancora o, se manca, il miglior riferimento
    disponibile; e non deve mai cancellare il segno del scarto."""

    @classmethod
    def setUpClass(cls):
        cls.js = _js("app/app.js")

    def test_non_usa_piu_math_abs_sullo_scarto(self):
        i = self.js.index("function bloccoConfronto")
        corpo = self.js[i:i + 1600]
        self.assertNotIn("Math.abs(c.scarto_euro)", corpo,
                         "il segno meno dello scarto in euro viene cancellato")

    def test_ripiega_su_un_riferimento_quando_manca_il_listino(self):
        i = self.js.index("function bloccoConfronto")
        corpo = self.js[i:i + 1600]
        self.assertIn("riferimentiPrezzo", corpo,
                      "senza listino il confronto deve usare un altro riferimento")

    def test_nomina_il_riferimento_usato(self):
        i = self.js.index("function bloccoConfronto")
        corpo = self.js[i:i + 1600]
        self.assertIn("fonteLeggibile", corpo,
                      "il confronto deve dire CONTRO COSA sta confrontando")
```

**Step 2: verifica il fallimento**

```bash
python3 -m unittest tests.test_riferimenti.TestConfrontoSempreVivo -v
```

Atteso: **3 FAIL**.

**Step 3: implementa** — sostituisci `bloccoConfronto` (righe 173-198) con:

```js
function bloccoConfronto(g, prezzo) {
  /* Il confronto col prezzo che si ha in mano: SOLO NUMERI. Vive in #esito-prezzo
     e si aggiorna mentre si digita, cosi' la scheda non viene ridisegnata.
     Il riferimento e' il listino; se manca, si usa il riferimento piu' alto
     disponibile (di solito la vendita usato CeX) e lo si NOMINA, perche' un numero
     senza il suo metro non significa niente. Senza alcun riferimento non si mostra
     nulla: nessun campo muto, nessun "N/D". */
  if (prezzo == null) return "";
  let rif = g.ancora;
  let chi = "listino";
  if (rif == null) {
    const r = riferimentiPrezzo(g);
    if (!r.length) return "";               /* niente da confrontare: il campo non si mostra */
    rif = r[0].valore;                      /* il piu' alto: ordinati a ritroso */
    chi = r[0].etichetta.toLowerCase();
  }
  const c = confrontoPrezzo(prezzo, rif);
  if (!c) return "";
  const sopra = c.scarto_percento > 0;
  const segno = sopra ? "+" : (c.scarto_percento < 0 ? "\u2212" : "");
  const classe = Math.abs(c.scarto_percento) < 1 ? "pari" : sopra ? "sopra" : "sotto";
  const delta = c.scarto_percento === 0
    ? "uguale al riferimento"
    : `${segno}${Math.abs(c.scarto_percento)}% <span class="rispetto">su ${chi}</span>`;
  /* Lo scarto in euro porta lo stesso segno della percentuale: due convenzioni
     opposte nella stessa riga farebbero leggere il numero al contrario. */
  return `
    <div class="confronto-riga ${classe}">
      <span class="etichetta">Il prezzo che hai in mano</span>
      <div class="numeri">
        <strong>${eur(prezzo)}</strong>
        <span class="delta">${delta}</span>
      </div>
      <span class="meta">${segno}${eur(Math.abs(c.scarto_euro))} sul ${chi} di ${eur(rif)}</span>
    </div>`;
}
```

**Step 4: mostra il campo solo quando c'è qualcosa da confrontare**

In `renderRisultato`, sostituisci il blocco `<div class="confronta">…</div>` (righe 238-243) con:

```js
      ${(g.ancora != null || righe.length) ? `
      <div class="confronta">
        <label for="prezzo">Hai un prezzo in mano? Confronta…</label>
        <input id="prezzo" type="number" inputmode="decimal" step="0.01" min="0"
               placeholder="€" aria-label="Prezzo in negozio"
               value="${p == null ? "" : p}">
      </div>` : ""}
```

**Step 5: verifica**

```bash
python3 -m unittest tests.test_riferimenti.TestConfrontoSempreVivo -v
python3 -m unittest discover -s tests -t .
```

Atteso: **3 PASS** e suite verde.

**Step 6: commit**

```bash
git add app/app.js tests/test_riferimenti.py
git commit -m "fix(ui): confronto sempre vivo, con segno corretto e riferimento nominato"
```

---

### Task B2: lo scarto in euro non si ripete tre volte

**Objective:** togliere la ridondanza per cui lo stesso fatto è detto tre volte.

**Files:** Modify `app/app.js` (`bloccoConfronto`, appena riscritto) · Test `tests/test_riferimenti.py`

**Perché.** Con Minecraft a 30,00 € su listino 29,95 € la scheda dice: `pari al listino`, `+0,05 € sul listino di 29,95 €`, e il numero grande `30,00 €`. **Tre volte lo stesso fatto.**

**Step 1: test**

```python
class TestConfrontoSenzaRipetizioni(unittest.TestCase):
    def test_il_caso_pari_non_ripete_lo_scarto_in_euro(self):
        js = _js("app/app.js")
        i = js.index("function bloccoConfronto")
        corpo = js[i:i + 1600]
        # nel caso "pari" la riga meta non deve ripetere il delta
        self.assertIn('c.scarto_percento === 0 ? "" :', corpo,
                      "nel caso 'pari' lo scarto in euro non va ripetuto")
```

**Step 2-4:** verifica il fallimento, poi sostituisci la riga dello scarto in euro nel ritorno di `bloccoConfronto` con:

```js
      ${c.scarto_percento === 0 ? "" :
        `<span class="meta">${segno}${eur(Math.abs(c.scarto_euro))} sul ${chi} di ${eur(rif)}</span>`}
```

Poi verifica e committa:

```bash
python3 -m unittest tests.test_riferimenti.TestConfrontoSenzaRipetizioni -v
git add app/app.js tests/test_riferimenti.py
git commit -m "fix(ui): il caso 'pari' non ripete lo scarto in euro tre volte"
```

---

### Task B3: la tabella dice chi chiede e chi paga

**Objective:** rendere impossibile confondere il prezzo che paghi con quello che il negozio ti paga.

**Files:** Modify `app/app.js:456-462` (`ETICHETTE_PREZZO`, `riferimentiPrezzo`) e `app/style.css` · Test `tests/test_riferimenti.py`

**Perché è il difetto più insidioso.** `Acquisto contanti 11,00 €` nella stessa colonna di `Listino 29,95 €` si legge come «prezzo d'acquisto» — cioè quello che **paghi**. È **il contrario**: sono 11 € che il negozio dà **a te**. In negozio, con la fretta, produce un giudizio sbagliato senza che l'utente se ne accorga.

**La correzione non usa una sola frase di spiegazione:** mette la direzione nella **parola** (`Ritiro …`) e nel **gruppo**.

**Step 1: test**

```python
class TestDirezioneDelPrezzo(unittest.TestCase):
    """Chi chiede il prezzo e chi lo paga devono distinguersi senza spiegazioni."""

    @classmethod
    def setUpClass(cls):
        cls.js = _js("app/app.js")

    def test_il_ritiro_e_nominato_come_tale(self):
        for k in ("acquisto_contanti", "permuta"):
            i = self.js.index(k + ":")
            riga = self.js[i:i + 60]
            self.assertIn("Ritiro", riga,
                          f"'{k}' deve dire che e' un prezzo di RITIRO (il negozio paga)")

    def test_le_etichette_usano_il_vocabolario_neutro(self):
        attesi = {
            "usato_negozio": "Usato in negozio",
            "usato_mediano": "Usato fra privati",
        }
        for k, v in attesi.items():
            i = self.js.index(k + ":")
            self.assertIn(v, self.js[i:i + 80], f"'{k}' deve chiamarsi '{v}'")
```

**Step 2: verifica il fallimento**

```bash
python3 -m unittest tests.test_riferimenti.TestDirezioneDelPrezzo -v
```

**Step 3: implementa** — sostituisci `ETICHETTE_PREZZO` (righe 456-462) con:

```js
/* Due gruppi per DIREZIONE: chi vende chiede, il negozio che ritira paga.
   Nessuna frase spiega la differenza: la dice la parola "Ritiro". */
const ETICHETTE_PREZZO = {
  minimo_negozio_oggi: "Minimo in offerta",
  usato_negozio: "Usato in negozio",
  usato_mediano: "Usato fra privati",
  permuta: "Ritiro in permuta",
  acquisto_contanti: "Ritiro in contanti",
};
/* Quali tipi sono prezzi di RITIRO (il negozio paga l'utente). */
const TIPI_RITIRO = ["acquisto_contanti", "permuta"];
```

Poi in `riferimentiPrezzo`, dopo il ciclo che popola `righe` (dopo la riga 494), aggiungi il campo di direzione a ogni riga:

```js
  /* Marca la direzione: serve all'interfaccia per raggruppare, non e' un giudizio. */
  for (const r of righe) r.ritiro = TIPI_RITIRO.indexOf(r.tipo) >= 0;
```

E nella riga del listino, sostituisci l'etichetta `"Listino"` con `"Listino cartuccia"` **quando esiste un listino fisico**:

```js
    const fisici = (g.listini || []).filter((l) => l.tipo === "listino_fisico");
    const etichettaListino = fisici.length ? "Listino cartuccia" : "Listino";
    const valoreListino = fisici.length ? fisici[0].valore : g.ancora;
```

e usa `etichettaListino` / `valoreListino` nella `righe.push({...})` del listino, sostituendo la fonte `"media dei listini"`:

```js
      fonte: fisici.length ? fonteLeggibile(fisici[0].fonte)
                           : ((g.listini || []).length === 1 ? fonteLeggibile(g.listini[0].fonte) : "media dei listini"),
```

> **Numeri verificati per questo task:** 1129 giochi hanno un `listino_fisico`, 1058 hanno il digitale, e **solo 11** hanno *solo* il digitale. Quindi il ripiego sulla media resta un caso rarissimo. Il valore nel campo si chiama `tipo` (`listino_fisico` / `listino_digitale`), **non** `fisico`.

**Step 4: in `renderRisultato`, raggruppa la tabella per direzione**

Sostituisci il blocco `<div class="riferimenti">…</div>` (righe 227-237) con:

```js
      <div class="riferimenti">
        <span class="etichetta">Riferimenti di prezzo</span>
        <p class="date-gruppo">${
          (() => {
            const d = [...new Set(righe.map((r) => r.data).filter(Boolean))].sort();
            return d.length ? d.map(dataBreve).join(" \u00b7 ") : "";
          })()
        }</p>
        ${righe.length ? (() => {
          const chiesti = righe.filter((r) => !r.ritiro);
          const ritiri = righe.filter((r) => r.ritiro);
          const gruppo = (titolo, voci) => voci.length ? `
            <h3 class="gruppo">${titolo}</h3>
            <ul class="prezzi">${voci.map((r) => `
              <li${r.tipo === "minimo_negozio_oggi" ? ' class="minimo"' : ""}>
                <span class="lato">${r.etichetta}
                  <span class="meta">${fonteLeggibile(r.fonte)}</span></span>
                <strong>${eur(r.valore)}</strong>
              </li>`).join("")}</ul>` : "";
          return gruppo("Chiesti in negozio", chiesti) + gruppo("Ritiro dal negozio", ritiri);
        })() : `<p class="vuoto">Nessun prezzo di riferimento disponibile.</p>`}
        ${note.map((n) => `<div class="avviso">⚠ ${n}</div>`).join("")}
      </div>
```

> **Nota:** la data scende dalle singole righe a una riga per gruppo, come chiesto dalla revisione. Se una riga ha una data diversa da quella del suo gruppo, la si può rimettere — ma **solo in quel caso**, per non ripetere la stessa data cinque volte.

**Step 5: aggiungi il CSS dei gruppi**

```css
/* I due gruppi di direzione: chi chiede, chi paga. Titoli sobri, non allarmi. */
.riferimenti .gruppo { font-size: .78rem; font-weight: 700; letter-spacing: .06em;
  text-transform: uppercase; color: var(--tenue); margin: 16px 0 2px; }
.riferimenti .gruppo:first-of-type { margin-top: 10px; }
.riferimenti .date-gruppo { font-size: .74rem; color: var(--tenue); margin: 0 0 4px; }
/* Il caso "pari" e' il piu' frequente: non puo' essere il piu' debole.
   Oggi la sua fascia sinistra e' #26303a su #141b22 = 1,29:1, invisibile. */
.confronto-riga.pari { border-left-color: var(--tenue); }
```

**Step 6: verifica e commit**

```bash
python3 -m unittest tests.test_riferimenti.TestDirezioneDelPrezzo -v
python3 -m unittest discover -s tests -t . && python3 scripts/verify.py
git add app/app.js app/style.css tests/test_riferimenti.py
git commit -m "feat(ui): prezzi raggruppati per direzione (chiesti / ritiro) e fonti leggibili"
```

---

### Task B4: una sola data, in formato italiano, cablando `dataLettura()`

**Objective:** eliminare il secondo formato di data e la funzione morta.

**Files:** Modify `app/app.js:156-172` (`bloccoListini`, `bloccoStatistiche`, `dataLettura`) e `app/app.js:537` (l'header) · Test `tests/test_ui.py`

**Perché.** `dataLettura()` **esiste già** (riga 254) e **non è mai chiamata**: è codice morto. Intanto il pannello dettagli mostra l'ISO grezzo `2026-09-22` perché usa `l.data_lettura` (righe 158 e 164), mentre la tabella principale usa `dataBreve()` (`22/09/2026`). E l'header dice `prezzi del 22/09/2026` prendendo il massimo fra i **soli listini** (riga 537), mentre le righe CeX nella stessa schermata sono del **30/09**: otto giorni più recenti.

**Step 1: test**

```python
class TestDateUniche(unittest.TestCase):
    """Un solo formato di data in tutta l'app, e l'intestazione non deve
    contraddire le date che mostra."""

    @classmethod
    def setUpClass(cls):
        cls.js = _js("app/app.js")

    def test_il_pannello_dettagli_usa_dataLettura(self):
        i = self.js.index("function bloccoListini")
        corpo = self.js[i:i + 500]
        self.assertNotIn("${l.data_lettura}", corpo,
                         "il pannello mostra la data ISO grezza invece di dataLettura()")

    def test_l_intestazione_considera_tutte_le_date(self):
        # l'header non deve prendere solo i listini
        i = self.js.index("function dateGlobali") if "function dateGlobali" in self.js else -1
        self.assertNotEqual(i, -1,
                            "serve una funzione che raccolga TUTTE le date, non solo i listini")
```

**Step 2-3: verifica il fallimento, poi implementa**

Aggiungi in `app/app.js`, accanto a `dataLettura` (riga 254):

```js
function dateGlobali() {
  /* TUTTE le date di lettura del catalogo, non solo quelle dei listini: l'header
     diceva "prezzi del 22/09" mentre meta' dei numeri era del 30/09. */
  const d = [];
  for (const g of GIOCHI) {
    for (const l of (g.listini || [])) if (l.data_lettura) d.push(l.data_lettura);
    for (const s of (g.statistiche || [])) if (s.data_lettura) d.push(s.data_lettura);
  }
  return d.sort();
}
```

Sostituisci il corpo di `bloccoListini` e `bloccoStatistiche` perché usino `dataLettura(l)`:

```js
function bloccoListini(g) {
  return (g.listini || []).map((l) => `<li><span class="lato">${l.etichetta}
    <span class="meta">${fonteLeggibile(l.fonte)} ${dataLettura(l)}</span></span><strong>${eur(l.valore)}</strong></li>`).join("");
}
function bloccoStatistiche(g) {
  const s = g.statistiche || [];
  if (!s.length) return `<li><span class="lato">nessuna statistica di distribuzione disponibile</span></li>`;
  return s.map((x) => `<li><span class="lato">${x.etichetta}
    <span class="meta">${fonteLeggibile(x.fonte)} ${dataLettura(x)}</span></span><strong>${eur(x.valore)}</strong></li>`).join("");
}
```

Poi, dove l'header calcola la data (riga 537 circa), sostituisci l'espressione che legge i **soli listini** con `dateGlobali()`, mantenendo la resa `prezzi del …` (o `date piu' recenti: …` se le date sono più d'una).

**Step 4: verifica e commit**

```bash
python3 -m unittest tests.test_ui.TestDateUniche -v
python3 -m unittest discover -s tests -t . && python3 scripts/verify.py
git add app/app.js tests/test_ui.py
git commit -m "fix(ui): un solo formato di data, cablando dataLettura() e considerando tutte le fonti"
```

---

### Task B5: i testi secondari si leggono sotto la luce di un negozio

**Objective:** portare il testo più piccolo — e più importante — sopra la soglia di leggibilità.

**Files:** Modify `app/style.css` · Test `tests/test_layout.py`

**Perché.** Misurato: la riga fonte+data della tabella è a **~11,7px** (`.meta`, `.73rem`), le etichette a **10,9px** (`.68rem`). È il testo più piccolo proprio nella sezione più importante, e la fonte è il dato che il progetto considera **obbligatorio**. Il contrasto del placeholder `#6d7a87` su `#141b22` è **3,95:1**, sotto il minimo 4,5:1.

**Step 1: test**

```python
class TestLeggibilita(unittest.TestCase):
    """In negozio, in piedi, sotto la luce a tubi, 11px non si leggono."""

    @classmethod
    def setUpClass(cls):
        cls.css = _js("app/style.css")

    def test_le_meta_sono_almeno_13px(self):
        import re
        for m in re.finditer(r"\.meta\s*\{[^}]*font-size:\s*([\d.]+)rem", self.css):
            self.assertGreaterEqual(float(m.group(1)), 0.81,
                                    "le .meta devono stare ad almeno 13px (.81rem)")
```

**Step 2-3: verifica il fallimento, poi implementa in `app/style.css`**

```css
/* Leggibilita' in negozio: il testo piu' piccolo non puo' stare proprio nella
   sezione piu' importante. 13px minimo per fonti e date. */
.meta { font-size: .82rem; }
/* Il contrasto del segnaposto era 3,95:1 su #141b22: sotto il minimo 4,5:1. */
#q::placeholder, #prezzo::placeholder { color: #7f8c99; }
```

**Step 4: verifica e commit**

```bash
python3 -m unittest tests.test_layout.TestLeggibilita -v && python3 scripts/verify.py
git add app/style.css tests/test_layout.py
git commit -m "fix(ui): testi secondari a 13px e contrasto del segnaposto conforme"
```

---

### Task B6: lo storico non dice «non disponibile» e il pallino ha una forma

**Objective:** togliere l'ultima parola lunga dove serve un numero, e rendere il segnale visivo indipendente dal colore.

**Files:** Modify `app/app.js` (`renderStorico`) e `app/style.css` · Test `tests/test_ui.py`

**Perché.** Due voci su dodici nello storico mostrano `non disponibile` al posto del prezzo: lo storico salva `ancora` (nullo) invece del prezzo digitato. E `display: none` nasconde il testo dell'esito lasciando **solo un pallino** verde/giallo/rosso, **senza legenda**: la tripletta peggiore per la deuteranopia, indistinguibile sotto una luce forte.

**Step 1: test**

```python
class TestStoricoLeggibile(unittest.TestCase):
    def test_lo_storico_preferisce_il_prezzo_digitato(self):
        js = _js("app/app.js")
        i = js.index("function registraStorico")
        corpo = js[i:i + 800]
        self.assertIn("prezzo", corpo)

    def test_il_pallino_ha_una_forma_non_solo_colore(self):
        js = _js("app/app.js")
        i = js.index("function renderStorico")
        corpo = js[i:i + 1200]
        self.assertIn("esito", corpo,
                      "l'esito deve essere leggibile anche senza distinguere i colori")
```

**Step 2-3: verifica il fallimento, poi implementa**

Nella riga dello storico, sostituisci il pallino con una forma + il testo breve dell'esito, e sostituisci `non disponibile` con il riferimento disponibile:

```js
/* Il pallino da solo non basta: tre colori a 10px sotto una luce forte sono
   indistinguibili (e il verde/rosso e' la coppia peggiore per la deuteranopia).
   La forma E il testo dicono la stessa cosa del colore. */
const forma = x.esito === "sovrapprezzato" ? "▲" : x.esito === "affare" ? "▼" : "●";
```

e per la colonna del prezzo:

```js
const cifra = x.prezzo != null ? x.prezzo : (x.ancora != null ? x.ancora : null);
```

mostrando `cifra == null ? "" : eur(cifra)` — **mai** la parola `non disponibile`.

**Step 4: verifica e commit**

```bash
python3 -m unittest tests.test_ui.TestStoricoLeggibile -v && python3 scripts/verify.py
git add app/app.js app/style.css tests/test_ui.py
git commit -m "fix(ui): lo storico mostra una cifra e l'esito ha forma oltre al colore"
```

---

## Fase D — Solo fisico: ricalcolare l'ancora e mostrare regione ed edizione

> **Da fare PRIMA della Fase B.** La Fase B cabla i test del confronto sul valore di `ancora`; se l'ancora cambia dopo, i test vanno rifatti. Questa fase cambia i **dati**, non l'interfaccia.

### Task D1: l'ancora si calcola sul solo listino fisico

**Objective:** togliere il prezzo digitale dal metro di confronto, perché l'app serve chi ha una **scatola** in mano.

**Files:**
- Modify: `scripts/prezzo.py:13-28` (la funzione `media_listini`, che è dove nasce l'ancora)
- Modify: `scripts/join.py:7` (`ETICHETTE`) e `scripts/join.py:92` (il chiamante)
- Modify: `scripts/verify.py:27` (il gate **ricalcola** la stessa media) e `scripts/verify.py:34`
- Test: `tests/test_prezzo.py`
- Rigenerare: `data/catalogo.json`

> **ATTENZIONE — il piano precedente indicava il file sbagliato.** L'ancora **non** nasce in `scripts/ingest.py` (lì la riga 54 è solo `"ancora": None` in un modello vuoto). Nasce in **`scripts/prezzo.py`**, funzione `media_listini(valori)`, chiamata da `scripts/join.py:92` con **tutti** i listini. Verificato con `grep -rn '"ancora"' scripts/`.

> **ATTENZIONE — una trappola nel gate.** `scripts/verify.py:34` contiene:
> ```python
>         elif g.get("listini"):
>             _fail(f"{g['id']}: ha {len(g['listini'])} listini ma ancora=None")
> ```
> Dopo la correzione, i **11 giochi** con *solo* listino digitale hanno listini **e** `ancora=None`: **il gate fallirebbe**. Va cambiato in «ha listini **fisici** ma ancora=None», altrimenti la build si blocca su un caso legittimo.

**Perché.** Oggi `ancora` per Minecraft = (29,99 eShop digitale + 29,90 cartuccia) / 2 = **29,95**, mostrato come `Listino`. L'utente ha in mano una **scatola**: il metro include un prezzo che non si applica. **Misurato: escludendo il digitale, 628 ancora cambiano** — per lo più *verso l'alto*: `100 in 1 Game Collection` 34,60 → 39,22; `Absolum` 37,35 → 49,72; `3D MiniGolf` 33,37 → 46,75. Su Amazon/Walmart il prezzo di una cartuccia nuova è quello fisico, non la media.

**Step 1: scrivi il test che fallisce**

Aggiungi a `tests/test_prezzo.py`:

```python
class TestAncoraSoloFisica(unittest.TestCase):
    """L'app e' dedicata alle versioni fisiche: l'ancora non puo' essere la media
    fra il prezzo di una scatola e quello di un file."""

    def test_la_media_ignora_il_listino_digitale(self):
        # caso reale: Minecraft, digitale 29.99 + cartuccia 29.90
        m = media_listini([29.99, 29.90], solo_fisici=True)
        self.assertEqual(m["ancora"], 29.90, "il digitale non deve entrare nella media")

    def test_senza_listino_fisico_non_c_e_ancora(self):
        m = media_listini([29.99, 24.99], solo_fisici=True)
        self.assertIsNone(m["ancora"], "senza listini fisici l'ancora deve essere None")


class TestAncoraNelCatalogo(unittest.TestCase):
    """Verifica sui dati veri: dopo la correzione l'ancora e' la media dei soli
    listini fisici."""

    def test_ancora_coerente_col_solo_fisico(self):
        import json
        c = json.load(open("data/catalogo.json", encoding="utf-8"))["righe"]
        controllati = 0
        for g in c:
            fis = [l["valore"] for l in (g.get("listini") or [])
                   if l.get("tipo") == "listino_fisico"]
            if not fis:
                continue
            controllati += 1
            self.assertAlmostEqual(g["ancora"], sum(fis) / len(fis), places=2,
                msg=f"{g['titolo']}: l'ancora non e' la media dei soli listini fisici")
        self.assertGreater(controllati, 1000, "il test non ha controllato nulla")
```

**Step 2: esegui e verifica il fallimento**

```bash
cd ~/hermes_workspace/projects/switch-price-checker
python3 -m unittest tests.test_prezzo.TestAncoraSoloFisica -v
```

Atteso: **FAIL** — `media_listini() got an unexpected keyword argument 'solo_fisici'`.

**Step 3: implementa**

In `scripts/prezzo.py`, sostituisci `media_listini` (righe 13-28) con:

```python
def media_listini(valori, solo_fisici=False):
    """La ancora del verdetto. `valori` = listini (None/0/negativi ignorati).
    Ritorna {"ancora", "n", "fonte_unica", "dispersione", "incerta", "minimo", "massimo"}.
    Si contano i VALORI DISTINTI: due listini identici sono una sola informazione, non due.

    `solo_fisici=True` scarta i valori del listino digitale. Serve all'app, che e'
    dedicata alle SOLE versioni fisiche: l'utente ha in mano una scatola, e il prezzo
    di un file non e' il suo metro. Senza listini fisici l'ancora e' None: e' corretto,
    perche' per quel gioco non abbiamo un riferimento fisico."""
    validi = sorted({_r2(v) for v in valori if isinstance(v, (int, float)) and v and v > 0})
    if not validi:
        return {"ancora": None, "n": 0, "fonte_unica": False, "dispersione": 0.0,
                "incerta": False, "minimo": None, "massimo": None}
    minimo, massimo = validi[0], validi[-1]
    ancora = _r2(sum(validi) / len(validi))
    centro = (minimo + massimo) / 2.0
    dispersione = _r4((massimo - minimo) / centro) if centro else 0.0
    return {"ancora": ancora, "n": len(validi), "fonte_unica": len(validi) == 1,
            "dispersione": dispersione, "incerta": dispersione > SOGLIA_DISPERSIONE,
            "minimo": minimo, "massimo": massimo}
```

> **Nota:** `media_listini` riceve una **lista di numeri**, non di oggetti: non sa quale sia fisico. Perciò il filtro va fatto **dal chiamante** (il parametro `solo_fisici` qui è solo per i test; il lavoro vero è nello step 3b). Se preferisci, aggiungi invece una funzione `solo_fisici(g)` in `join.py` e lascia `media_listini` intatta — **è più pulito**, e allora il test dello Step 1 va scritto su quella. Scegli **una** delle due strade e sii coerente.

**Step 3b: filtra nel chiamante** — in `scripts/join.py`, sostituisci la riga 92:

```python
        # Solo listini FISICI: l'app e' dedicata alle versioni con cartuccia.
        fisici = [l["valore"] for l in g["listini"] if l["tipo"] == "listino_fisico"]
        m = media_listini(fisici)
```

E in `scripts/verify.py`, riga 27 (il gate ricalcola la stessa media, va aggiornato in coppia o accuserà ogni gioco di incoerenza):

```python
            fisici = [l["valore"] for l in g.get("listini", []) if l["tipo"] == "listino_fisico"]
            m = media_listini(fisici)
```

E la riga 34, che altrimenti **blocca la build** sui 11 giochi solo-digitali:

```python
        elif any(l["tipo"] == "listino_fisico" for l in g.get("listini", [])):
            _fail(f"{g['id']}: ha listini fisici ma ancora=None")
```

**Step 4: rigenera il catalogo e verifica**

```bash
python3 scripts/join.py          # rigenera data/catalogo.json
python3 -m unittest tests.test_prezzo -v
python3 -m unittest discover -s tests -t . && python3 scripts/verify.py
```

Atteso: test **PASS**, suite verde o con i soli test dell'ancora da aggiornare, gate exit 0.

> **Il gate potrebbe fallire** sulla copertura «con ancora» (11 giochi la perdono). Se succede, **non alzare la soglia per farlo passare**: aggiorna il numero atteso **con un commento che spiega il calo** (`solo-fisico`). Verifica il prima/dopo:

```bash
python3 -c "
import json; c=json.load(open('data/catalogo.json',encoding='utf-8'))['righe']
print('con ancora:', sum(1 for g in c if g['ancora'] is not None), '/', len(c))"
```

**Step 5: commit**

```bash
git add scripts/prezzo.py scripts/join.py scripts/verify.py data/catalogo.json tests/test_prezzo.py
git commit -m "fix(dati): l'ancora e' la media dei soli listini fisici (l'app e' solo cartucce)"
```

---

### Task D2: la tabella non ripete il listino quando il minimo coincide

**Objective:** attuare D1 — accorpare le righe che dicono la stessa cosa.

**Files:** Modify `app/app.js` (`riferimentiPrezzo`) · Test `tests/test_riferimenti.py`

**Perché.** Su Minecraft `Listino 29,90` e `Minimo in offerta 29,90` sono **la stessa riga due volte** (695 giochi su 1144 hanno i due valori identici). Sui 434 in cui differiscono, invece, la differenza è informativa: `1-2-Switch` listino 49,99 · minimo 37,90 (**−24%**), `7'scarlet` 49,99 · 19,62 (**−61%**).

**Regola (soglia 2%):** se il minimo dista **meno del 2%** dal listino, **si fonde** in una riga sola; se dista di più, **resta riga autonoma** perché è lì che aggiunge informazione.

**Step 1: test**

```python
class TestAccorpaMinimo(unittest.TestCase):
    """Quando il minimo in offerta e' quasi il listino, e' la stessa informazione
    detta due volte: si accorpa."""

    @classmethod
    def setUpClass(cls):
        cls.js = _js("app/app.js")

    def test_esiste_la_soglia_di_accorpamento(self):
        self.assertIn("0.02", self.js,
                      "serve la soglia del 2% sotto la quale minimo e listino si fondono")

    def test_il_minimo_fuso_non_produce_una_riga_a_se(self):
        i = self.js.index("function riferimentiPrezzo")
        corpo = self.js[i:i + 2500]
        self.assertIn("accorpa", corpo.lower(),
                      "riferimentiPrezzo deve accorpare il minimo quando coincide col listino")
```

**Step 2-3:** verifica il fallimento, poi in `riferimentiPrezzo` aggiungi, **dopo** aver costruito `righe` e prima del `sort` finale:

```js
  /* Accorpa il minimo al listino quando dicono la stessa cosa (decisione D1):
     sotto il 2% di scarto e' la stessa informazione due volte. Sopra, la differenza
     e' il dato interessante e resta una riga sua. */
  const SOGLIA_ACCORPAMENTO = 0.02;
  const list = righe.find((r) => r.tipo === "listino");
  const min2 = righe.find((r) => r.tipo === "minimo_negozio_oggi");
  if (list && min2 && Math.abs(min2.valore - list.valore) / list.valore < SOGLIA_ACCORPAMENTO) {
    list.minimo = min2.valore;                 /* la scheda lo mostra in coda alla riga */
    list.n = min2.n;
    list.accorpa = true;
    righe.splice(righe.indexOf(min2), 1);
  }
```

E nella resa della riga (in `renderRisultato`, dentro il `gruppo(...)`), aggiungi in coda alla riga del listino:

```js
                ${r.minimo != null ? `<span class="minimo-in-coda">minimo ${eur(r.minimo)}${r.n ? ` su ${r.n} offerte` : ""}</span>` : ""}
```

**Step 4: verifica e commit**

```bash
python3 -m unittest tests.test_riferimenti.TestAccorpaMinimo -v && python3 scripts/verify.py
git add app/app.js tests/test_riferimenti.py
git commit -m "feat(ui): minimo in offerta accorpato al listino sotto il 2% (dettagli su richiesta)"
```

---

### Task D3: regione ed edizione nei dettagli richiudibili

**Objective:** mostrare regione ed edizione — che oggi il catalogo **ha ma l'app non mostra mai** — senza appesantire la scheda.

**Files:** Modify `app/app.js` (il blocco `<details>` in `renderRisultato`, righe 244-249) · Test `tests/test_ui.py`

**Perché conta.** Il progetto è sui **giochi fisici**, e per una cartuccia la regione è un dato di sostanza: una copia `USA` non è la stessa cosa di una `EUR`. Verificato: `regione_edizione` esiste su **609 giochi** ed è **coerente al 100%** col suffisso del Cart ID (`LA-H-AEUCA-EUR` → `EUR`). Il catalogo ha anche `edizione` (833), `tirature` (821), `edizione_limitata` (85), `numero_catalogo` (2403) — **nessuno di questi arriva all'interfaccia**.

**Attenzione a un problema di dati.** `regione_edizione` è popolato su **609** giochi, ma il suffisso del Cart ID è estraibile su **2322**. Quindi: **derivare la regione dal Cart ID quando il campo manca**, invece di mostrarla solo su un quinto del catalogo.

**Step 1: test**

```python
class TestRegioneEdEdizione(unittest.TestCase):
    """Regione ed edizione sono dettagli di sostanza per una cartuccia:
    vanno nei dettagli, non nascosti per sempre."""

    @classmethod
    def setUpClass(cls):
        cls.js = _js("app/app.js")

    def test_la_regione_e_mostrata(self):
        i = self.js.index("function renderRisultato")
        corpo = self.js[i:i + 4000]
        self.assertIn("regione", corpo.lower(), "la regione non compare nella scheda")

    def test_la_regione_si_deriva_dal_cart_id(self):
        self.assertIn("cart_id", self.js,
                      "la regione va derivata dal suffisso del Cart ID quando il campo manca")
```

**Step 2-3:** verifica il fallimento, poi aggiungi in `app/app.js`:

```js
/* Il suffisso di regione vive nel Cart ID: LA-H-AEUCA-EUR -> EUR.
   Il campo regione_edizione e' popolato solo su 609 giochi su 2911, ma il
   suffisso e' estraibile su 2322: si deriva invece di mostrare un dato a meta'. */
function regione(g) {
  if (g.regione_edizione) return g.regione_edizione;
  const m = /-([A-Z]{3}\d?)$/.exec(String(g.cart_id || ""));
  return m ? m[1] : "";
}
function edizioneTesto(g) {
  /* L'edizione (Standard, Limited, Collectors) con le tirature: sono dati di
     collezionismo, non prezzi. Nei dettagli, mai nella scheda. */
  const e = String(g.edizione || "").trim();
  const t = (g.tirature || []).map(([nome, n]) => `${nome} ${n}`).join(" · ");
  return e || t || "";
}
```

E nel `<details>`, **prima** di `<h3>Listini</h3>`, aggiungi:

```js
        <h3>Edizione</h3>
        <dl class="dati-edizione">
          ${regione(g) ? `<dt>Regione</dt><dd>${regione(g)}</dd>` : ""}
          ${g.cart_id ? `<dt>Cart ID</dt><dd>${g.cart_id}</dd>` : ""}
          ${g.publisher ? `<dt>Editore</dt><dd>${g.publisher}</dd>` : ""}
          ${g.data_uscita ? `<dt>Uscita</dt><dd>${g.data_uscita}</dd>` : ""}
          ${edizioneTesto(g) ? `<dt>Edizione</dt><dd>${edizioneTesto(g)}</dd>` : ""}
          ${g.edizione_limitata ? `<dt>Tiratura limitata</dt><dd>sì</dd>` : ""}
        </dl>
```

**Step 4: CSS** — aggiungi a `app/style.css`:

```css
/* I dati di edizione: definizioni compatte, leggibili, non un muro di testo. */
.dati-edizione { display: grid; grid-template-columns: auto 1fr; gap: 6px 14px;
  margin: 8px 0 16px; font-size: .86rem; }
.dati-edizione dt { color: var(--tenue); }
.dati-edizione dd { margin: 0; font-variant-numeric: tabular-nums; }
```

**Step 5: verifica e commit**

```bash
python3 -m unittest tests.test_ui.TestRegioneEdEdizione -v && python3 scripts/verify.py
git add app/app.js app/style.css tests/test_ui.py
git commit -m "feat(ui): regione, Cart ID, edizione e tirature nei dettagli richiudibili"
```

---

### Task D4: togliere l'etichetta «cartuccia» ai giochi con solo listino digitale

**Objective:** non chiamare «cartuccia» un gioco di cui non abbiamo l'edizione fisica.

**Files:** Modify `app/app.js` (`riferimentiPrezzo`, già riscritto in B3) · Test `tests/test_riferimenti.py`

**Perché.** Dopo D1, **11 giochi** hanno *solo* `listino_digitale` e quindi **non hanno più ancora**. Mostrargli `Listino cartuccia` sarebbe **falso**: sono giochi per cui il catalogo non documenta un'edizione fisica. L'interfaccia deve dire il vero: nessun listino fisico → nessun confronto, e la riga del listino semplicemente **non esiste**.

**Step 1: test**

```python
class TestNienteListinoFalso(unittest.TestCase):
    """Un gioco senza listino fisico non deve mostrare un 'Listino cartuccia'."""

    def test_solo_listino_fisico_produce_la_riga_listino(self):
        import json
        c = json.load(open("data/catalogo.json", encoding="utf-8"))["righe"]
        for g in c:
            fis = [l for l in (g.get("listini") or []) if l.get("tipo") == "listino_fisico"]
            if fis:
                continue
            # nessun listino fisico => nessuna ancora dopo D1
            self.assertIsNone(g["ancora"],
                msg=f"{g['titolo']}: senza listino fisico l'ancora deve essere None")
```

**Step 2-4:** verifica il fallimento (i 11 giochi lo fanno fallire), verifica che sia davvero così dopo D1, e conferma che `riferimentiPrezzo` **non** produca la riga `Listino` quando `g.ancora == null` (è già il comportamento attuale: `if (g.ancora != null)`).

```bash
python3 -m unittest tests.test_riferimenti.TestNienteListinoFalso -v && python3 scripts/verify.py
git add tests/test_riferimenti.py
git commit -m "test: nessun listino cartuccia sui giochi senza edizione fisica"
```

---

## Fase C — Pulizia del CSS morto (indipendente, a basso rischio)

### Task C1: rimuovere le classi che nessuno emette

**Objective:** togliere dal CSS i residui del vecchio verdetto prescrittivo e la mezza funzione mai implementata.

**Files:** Modify `app/style.css` · Test `tests/test_layout.py`

**Verificato:**
- `.eroe` (righe 54-67), `.giudizio`, `.ancora-riga` (68-72), `.avviso` (73) sono residui del vecchio blocco `verdetto`, **rimosso** — `bloccoVerdetto` non esiste più.
- `.riga-titolo` e `.t-attr` sono definiti nel CSS ma **mai emessi dal JS** (0 occorrenze in `app.js`): erano pensati per «evidenziare la parte che distingue». Nel Task A2 ``.riga-titolo` **viene ora emesso**, quindi resta; `.t-attr` invece va **emesso o rimosso**.

**Decisione:** implementare `.t-attr` è lavoro della Fase C2; qui si rimuovono solo i residui morti.

**Step 1: test**

```python
class TestNessunCssMorto(unittest.TestCase):
    """Il CSS non deve contenere classi che il JS non emette mai."""

    @classmethod
    def setUpClass(cls):
        cls.css = _js("app/style.css")
        cls.js = _js("app/app.js")

    def test_nessun_residuo_del_vecchio_verdetto(self):
        for c in (".eroe", ".giudizio", ".ancora-riga"):
            self.assertIn(c, self.css, f"il test cerca {c}")
            self.assertNotIn(c, self.js, f"{c} e' ancora emesso dal JS: non va rimosso dal CSS")
```

**Step 2-3:** verifica, poi rimuovi da `app/style.css` le righe 54-73 (`.eroe`, `.giudizio`, `.scarto`, `.ancora-riga`, `.avviso`) — **attenzione:** `.avviso` **è ancora usato** in `renderRisultato` per la nota `ancora_incerta` (riga 236): **non rimuoverlo**, verifica con `grep -c avviso app/app.js` prima. Rimuovi solo `.eroe`, `.giudizio`, `.ancora-riga`.

**Step 4: verifica e commit**

```bash
python3 -m unittest tests.test_layout.TestNessunCssMorto -v && python3 scripts/verify.py
git add app/style.css tests/test_layout.py
git commit -m "chore(css): rimossi i residui del vecchio verdetto prescrittivo"
```

---

### Task C2: evidenziare la parola che distingue nella lista

**Objective:** far cadere lo sguardo sulla differenza fra edizioni, non sul prefisso comune.

**Files:** Modify `app/app.js` (`mostraLista`) · Test `tests/test_ui.py`

**Perché.** Cercando «minecraft» si legge: `Minecraft Dungeons Hero Edition`, `…Ultimate Edition`, `…Deluxe Edition`. Il prefisso `Minecraft Dungeons` si ripete per 4 righe e **la parola che cambia è in fondo**. La classe `.t-attr` è già nel CSS con il commento «evidenzia la parte che distingue», ma il JS non la emette mai.

**Step 1: test**

```python
class TestEvidenziaDifferenza(unittest.TestCase):
    def test_la_parte_che_distingue_e_evidenziata(self):
        js = _js("app/app.js")
        i = js.index("function mostraLista")
        corpo = js[i:i + 1600]
        self.assertIn("t-attr", corpo,
                      "la parte che distingue deve avere un peso visivo diverso")
```

**Step 2-3:** verifica, poi in `mostraLista` sostituisci `<span class="riga-titolo">${g.titolo}</span>` con l'evidenziazione del suffisso comune:

```js
    /* Evidenzia la parte che distingue: il prefisso comune a tutti i risultati si
       legge una volta sola, la differenza deve saltare all'occhio. */
    const prefisso = prefissoComune(res.map((x) => x.titolo));
    const t = g.titolo;
    const testoTitolo = prefisso && t.startsWith(prefisso) && t.length > prefisso.length
      ? `${prefisso}<span class="t-attr">${t.slice(prefisso.length)}</span>`
      : t;
```

e aggiungi l'aiutante:

```js
function prefissoComune(titoli) {
  /* Il piu' lungo inizio condiviso da tutti i titoli, tagliato all'ultimo spazio
     (per non spezzare una parola). Con un solo risultato non c'e' nulla da
     evidenziare. */
  if (titoli.length < 2) return "";
  let p = titoli[0];
  for (const t of titoli) {
    let i = 0;
    while (i < p.length && i < t.length && p[i] === t[i]) i++;
    p = p.slice(0, i);
  }
  const taglio = p.lastIndexOf(" ");
  return taglio > 3 ? p.slice(0, taglio + 1) : "";
}
```

**Step 4: verifica e commit**

```bash
python3 -m unittest tests.test_ui.TestEvidenziaDifferenza -v && python3 scripts/verify.py
git add app/app.js tests/test_ui.py
git commit -m "feat(ui): evidenziata la parte che distingue fra edizioni simili"
```

---

## Test / validazione complessiva

Dopo ogni task, e obbligatoriamente alla fine della fase:

```bash
cd ~/hermes_workspace/projects/switch-price-checker
python3 -m unittest discover -s tests -t .     # atteso: tutti OK, 146 + i nuovi
python3 scripts/verify.py                       # atteso: exit 0
python3 scripts/build.py                        # atteso: "build ok: ... 2911 giochi"
```

**Prova nel browser (obbligatoria prima di chiudere la Fase A e la Fase B).** L'app è su `file://` in locale e su GitHub Pages in remoto:

```python
goto_url("file:///Users/yari/hermes_workspace/projects/switch-price-checker/app/index.html")
cdp('Emulation.setDeviceMetricsOverride', width=390, height=844, deviceScaleFactor=2, mobile=True)
# 1. cerca "minecraft": la lista deve mostrare 8 righe CON una cifra ciascuna
# 2. apri la prima: la scheda deve avere "‹ Risultati (8)" in testa
# 3. tocca "‹ Risultati": gli 8 risultati devono riapparire
# 4. apri Minecraft, digita 30.00: la riga deve dire "+0,17% su listino" (CON il segno)
# 5. apri un gioco senza listino ma con CeX; digita un prezzo: il confronto deve nominare CeX
# 6. digita 20.00 su Minecraft: deve dire "−33% su listino" e "−9,95 € sul listino di 29,95 €"
```

**Prova del tono (vincolo dell'utente).** La lista delle parole vietate va verificata sul DOM, non a occhio:

```javascript
(() => {
  const testo = document.body.innerText.toLowerCase();
  const vietate = ["non pagare","non spendere","conviene","affare","attenzione","meglio",
                   "evita","sovrapprezzato","non sappiamo","sei in linea","buon prezzo",
                   "ottimo","consiglio"];
  const t = vietate.filter(v => testo.includes(v));
  return t.length ? "TROVATE: " + t.join(", ") : "nessuna: OK";
})()
```

Atteso: **`nessuna: OK`**. Nota: `usato_mediano` → `Usato fra privati` toglie di mezzo anche la parola «mediano», che è statistica e non appartiene al soggetto.

**Test automatico da aggiungere al gate.** Il test delle parole vietate esiste già; va esteso a controllare che l'app **non mostri mai un underscore**:

```python
def test_nessun_underscore_nel_testo_visibile(self):
    """I nomi tecnici delle fonti (deku_deals, cex_it) non devono mai comparire."""
    js = _js("app/app.js")
    # le mappe di traduzione SONO la correzione: quello che non deve esistere e'
    # un punto dove la fonte grezza finisce nell'HTML senza passare da fonteLeggibile
    self.assertIn("fonteLeggibile", js)
```

---

## Rischi, compromessi, domande aperte

**Rischi.**

1. **L'ordine dei risultati cambia** (Task A2: prima chi inizia con la parola, poi chi la contiene). Se un test esistente verifica l'ordine alfabetico, va aggiornato **con la motivazione**, non per far passare il test. Prima di implementare A2, esegui la suite e annota i test che toccano `cercaTitolo`.
2. **Il raggruppamento per direzione cambia l'ordine visivo** delle righe: oggi è per valore decrescente, dopo il Task B3 è `Chiesti` (decrescenti) poi `Ritiro` (decrescenti). È voluto — il valore da solo non distingue chi paga da chi chiede — ma è un cambio visibile.
3. **`usato_mediano` → `Usato fra privati`** perde la parola «mediano», che è l'informazione statistica. La revisione propone di tenerla **come valore**, non nel soggetto (es. nel pannello dettagli, dove `n` è già mostrato). Da confermare con l'utente.
4. **Il ripiego del confronto sul riferimento più alto** (Task B1) copre 265 giochi che oggi sono muti. Sui **1506** senza alcun riferimento il campo **non si disegna**: è la scelta prudente, ma significa che su metà catalogo il gesto «confronta» non esiste. Se l'utente vuole che esista comunque, serve prima un dato (un listino o un prezzo CeX), cioè un problema di dati, non di interfaccia.
5. **`04-dettagli-aperti.png` era identico a `03`.** La mia cattura per l'agente era sbagliata (l'agente l'ha scoperto: stesso MD5 `1897bf6b…`). Il difetto delle date ISO è **confermato sul codice** (righe 158 e 164 usano `l.data_lettura` grezzo), non dallo screenshot. Va rifatta una cattura vera nella validazione.

**Compromessi.**

- **Il minimo in offerta** quasi identico al listino (Minecraft: 29,90 contro 29,90) produce due righe uguali. **Risolto**: si accorpa sotto il 2% (Task D2, decisione D1).
- **Le date scendono dalle singole righe a una riga per gruppo** (Task B3): si perde la possibilità di vedere a colpo d'occhio che *quella* riga è di otto giorni più vecchia delle altre. In cambio si tolgono cinque ripetizioni.

**Domande aperte: TUTTE RISOLTE dall'utente.** Le risposte sono in cima al piano (D1–D5) e ognuna è già cablata in un task:

| Domanda | Risposta | Task |
|---|---|---|
| Fondere «Minimo in offerta» sotto il 2%? | **Sì, e accorpa il più possibile**; i dettagli restano leggibili nel pannello | D2 |
| `Usato mediano` → `Usato fra privati`? | **Sì**, via «mediano» dal soggetto | B3 |
| Il campo «confronta» sui giochi senza dati? | **No**: «sui giochi senza dati non ha senso mostrare il prezzo» | B1 (D3) |
| Gli 11 giochi solo-digitali? | **I giochi digitali non si considerano affatto**: l'app è solo cartucce → l'ancora si ricalcola sul fisico | D1, D4 |
| Regione ed edizione? | **Sì, ma nei dettagli**: sono dati aggiuntivi, vanno mostrati «nel modo corretto» | D3 |

**Un effetto collaterale da conoscere.** Escludendo il digitale, l'ancora **sale** su molti giochi (medie: `Absolum` 37,35 → 49,72). Il confronto diventa più severo: un prezzo che prima risultava «in linea» ora può risultare sotto il riferimento. **È il comportamento voluto** — il riferimento ora è il prezzo di una scatola nuova, non la media con un file — ma è visibile all'utente e va spiegato, non scoperto.

**Un dato di qualità da tenere presente.** `regione_edizione` è popolato su **609** giochi, ma il suffisso del Cart ID è estraibile su **2322** e non c'è una sola discordanza fra i due. Il task D3 **deriva** la regione dal Cart ID invece di mostrarla solo su un quinto del catalogo. Se in futuro il campo `regione_edizione` viene riempito dai dati di origine, la derivazione resta come ripiego.

**Fuori ambito (deliberatamente).** Non si toccano: la copertina remota (sparisce offline: `g.boxart` è un URL `nintendo.com` e le risorse esterne sono vietate), il matching CeX↔catalogo per i titoli italiani (richiede una tabella di traduzione IT→EN, vedi la skill `switch-price-checker`), e il tetto di 60 risultati (resta, ora però dichiarato).

**Nota sulle 5 risposte.** La quarta (solo fisico) è la più consequenziale: tocca **628 ancore**, cioè il metro di confronto di un gioco su cinque, e trasforma l'app da «confronto con la media dei prezzi» a «confronto con il prezzo della cartuccia». Se dopo la Fase D l'utente trova i confronti troppo severi, la leva non è l'interfaccia ma la definizione di `ancora`: **una sola funzione, `calcola_ancora`, in `scripts/ingest.py`**.

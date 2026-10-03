const DATI = JSON.parse(document.getElementById("dati").textContent);
const GIOCHI = DATI.righe;
const ANCORE = DATI.ancore || {};
const TOLLERANZA = ANCORE.tolleranza != null ? ANCORE.tolleranza : 0.15;
const SOGLIA_EUR = ANCORE.soglia_eur != null ? ANCORE.soglia_eur : 5.0;
const FORMATI = ["ean_13", "ean_8", "upc_a", "upc_e", "qr_code"];
/* Il confronto col prezzo che si ha in mano e' stato RIMOSSO — campo, blocco dello
   scarto e salvataggio nello storico. Tornera' in una forma DIVERSa: un prezzo
   associato a una NOTA (lo stand di una fiera, il nome di un negozio), perche' l'app
   deve valere per i NEGOZI FISICI come per le fiere, non solo per le fiere. */
/* Un EAN puo' stare su piu' righe: la stessa scatola e' censita per Switch 1 e per
   Switch 2 (misurato: 50 EAN su piattaforme diverse). Con una Map vince l'ULTIMA
   assegnata, cioe' sempre la riga nsw2, e scansionando un gioco Switch 1 si apriva
   l'edizione Switch 2 — la riga nsw1 era irraggiungibile per scansione.
   Le righe si conservano TUTTE e la scelta si fa con la prova disponibile. */
const indicePerBarcode = new Map();
for (const g of GIOCHI) for (const e of (g.barcode || [])) {
  if (!indicePerBarcode.has(e)) indicePerBarcode.set(e, []);
  indicePerBarcode.get(e).push(g);
}

/* Fra le righe che portano lo stesso EAN si sceglie quella con l'IDENTIFICATORE DELLA
   SCATOLA. Misurato sul dataset: 50 EAN stanno su due righe (sempre nsw1 e nsw2) e in
   40 di quei casi il `cart_id` — l'identificatore stampato sulla confezione che
   l'utente ha in mano — sta sulla riga nsw2, mentre la riga nsw1 e' un segnaposto
   (`nsw1:ean:<EAN>`) senza codice. Scegliendo per piattaforma si apriva «Switch 1» per
   una scatola Switch 2: la piattaforma mostrata era falsa anche se il prezzo era
   simmetrico. Ordine di scelta: cart_id/codice, poi i dati di prezzo, poi nsw1. */
function giocoDaBarcode(ean) {
  const righe = indicePerBarcode.get(ean);
  if (!righe || !righe.length) return null;
  if (righe.length === 1) return righe[0];
  const punteggio = (g) => ((g.cart_id || g.codice_gioco) ? 8 : 0)
    + ((g.listini || []).length ? 4 : 0)
    + ((g.statistiche || []).length ? 2 : 0)
    + (g.ancora != null ? 2 : 0);
  return righe.slice().sort((a, b) => punteggio(b) - punteggio(a)
    || (a.piattaforma === "nsw1" ? -1 : 1) - (b.piattaforma === "nsw1" ? -1 : 1))[0];
}
const indicePerTitolo = new Map();
for (const g of GIOCHI) {
  if (!indicePerTitolo.has(g.titolo_norm)) indicePerTitolo.set(g.titolo_norm, []);
  indicePerTitolo.get(g.titolo_norm).push(g);
}

/* IL GIOCO APERTO NELLA SCHEDA. E' l'unico punto di verita' che tiene allineati i
   TRE racconti della stessa cartuccia: la scheda, la riga marcata nella lista e la
   voce dello storico. Prima la riga marcata era solo «l'ultima cliccata»: aprire una
   voce dello storico di un altro gioco lasciava il segno sulla vecchia riga, e una
   nuova ricerca lasciava in alto la scheda del gioco precedente senza alcun segno in
   lista che la spiegasse (misurato: due «DISALLINEATO? SI» in
   tests/probe_disallineamento.js). L'identita' e' `id`, non `titolo_norm`: due
   edizioni dello stesso gioco condividono il titolo normalizzato. */
let giocoInScheda = null;

/* ---------- storico delle cartucce viste: solo sul telefono, mai in rete ---------- */
const CHIAVE_STORICO = "switch-prezzi:storico:v2";
/* La v1 e' quella scritta fino a oggi: le sue voci portano `prezzo` e `scarto`, campi
   che con la rimozione del confronto non esistono piu'. Si legge UNA volta, si tiene
   solo cio' che la v2 usa, si riscrive in v2 — e la v1 NON si cancella: e' il punto di
   recupero se un domani si volesse ricostruire il prezzo digitato. */
const CHIAVE_STORICO_V1 = "switch-prezzi:storico:v1";
const MAX_STORICO = 40;
function memoriaDisponibile() {
  /* Safari vieta localStorage su file:// e in navigazione privata: senza questa
     prova l'app morirebbe al primo accesso. Se non c'e', si va avanti senza storico. */
  try {
    const p = "switch-prezzi:prova";
    localStorage.setItem(p, "1");
    localStorage.removeItem(p);
    return true;
  } catch (_) { return false; }
}
const CON_MEMORIA = memoriaDisponibile();
function leggiStorico() {
  if (!CON_MEMORIA) return [];
  try {
    const v2 = localStorage.getItem(CHIAVE_STORICO);
    if (v2 != null) {
      const v = JSON.parse(v2);
      return Array.isArray(v) ? v : [];
    }
    /* Prima apertura dopo il cambio di chiave: si migra la v1 IN SOLA LETTURA. Le
       voci vecchie si riducono ai campi che la v2 usa; `prezzo` e `scarto` cadono. */
    const vecchie = JSON.parse(localStorage.getItem(CHIAVE_STORICO_V1) || "[]");
    if (!Array.isArray(vecchie) || !vecchie.length) return [];
    const nuove = vecchie
      .filter((x) => x && x.id != null)
      .map((x) => ({
        id: x.id, titolo: x.titolo, piattaforma: x.piattaforma,
        ancora: x.ancora == null ? null : x.ancora, quando: x.quando,
      }));
    scriviStorico(nuove);
    return nuove;
  } catch (_) { return []; }
}
function scriviStorico(voci) {
  if (!CON_MEMORIA) return;
  try { localStorage.setItem(CHIAVE_STORICO, JSON.stringify(voci)); } catch (_) { /* pieno o vietato */ }
}
function registraStorico(g) {
  /* La voce e' la CARTUCCIA VISTA: identita', titolo, piattaforma, cifra di
     riferimento (il listino della cartuccia, un dato del catalogo) e la data. Il
     prezzo digitato e lo scarto non esistono piu': il confronto e' stato rimosso. */
  if (!CON_MEMORIA || !g) return leggiStorico();
  const voce = {
    id: g.id,
    titolo: g.titolo,
    piattaforma: g.piattaforma,
    ancora: g.ancora,
    quando: new Date().toISOString().slice(0, 10),
  };
  const voci = [voce].concat(leggiStorico().filter((x) => x.id !== g.id)).slice(0, MAX_STORICO);
  scriviStorico(voci);
  return voci;
}

/* ---------- codici ---------- */
function checksumEan13(dodici) {
  let tot = 0;
  for (let i = 0; i < 12; i++) tot += Number(dodici[i]) * (i % 2 === 0 ? 1 : 3);
  return (10 - (tot % 10)) % 10;
}
function ean13Valido(codice) {
  if (!codice || codice.length !== 13 || !/^\d{13}$/.test(codice)) return false;
  return checksumEan13(codice.slice(0, 12)) === Number(codice[12]);
}
function aEan13(codice) {
  if (!codice) return null;
  const c = String(codice).replace(/\D/g, "");
  const c13 = c.length === 12 ? "0" + c : (c.length === 13 ? c : null);
  if (!c13) return null;
  return ean13Valido(c13) ? c13 : null;
}
function normalizzaScansione(grezzo, formato) {
  const g = (grezzo || "").trim();
  const f = (formato || "").toLowerCase();
  const out = { ean: null, formato: f, testo: "", motivo: "" };
  if (!g) { out.motivo = "lettura vuota"; return out; }
  if (f === "ean_13" || f === "upc_a") {
    out.ean = aEan13(g);
    if (!out.ean) { out.motivo = `codice ${f} con cifra di controllo non valida`; out.testo = g; }
    return out;
  }
  if (f === "ean_8") {
    out.testo = g;
    out.motivo = "EAN-8: formato per imballaggi piccoli, non per giochi";
    return out;
  }
  if (f === "upc_e") {
    out.testo = g;
    out.motivo = "UPC-E: formato compresso, non espandibile senza ambiguità. Digita il codice a 12 o 13 cifre";
    return out;
  }
  if (f === "qr_code") {
    out.testo = g;
    const cifre = g.replace(/\D/g, "");
    const e = cifre ? aEan13(cifre) : null;
    if (e) { out.ean = e; out.formato = "qr_contiene_ean"; }
    else { out.formato = "qr_testo"; out.motivo = "QR con testo, non un codice prodotto: si cerca per titolo"; }
    return out;
  }
  out.testo = g;
  out.motivo = `formato ${f} non gestito`;
  return out;
}

/* ---------- risoluzione dei codici ---------- */
function risolviCodice(codiceGrezzo, formato) {
  const r = normalizzaScansione(codiceGrezzo, formato);
  const box = document.getElementById("risultato");
  if (r.ean) {
    const g = giocoDaBarcode(r.ean);
    if (g) { aggiornaScheda(g); return { esito: "trovato", ean: r.ean, gioco: g }; }
    /* La copertura si conta sul DATASET, non si scrive a mano: una cifra fissa
       invecchia e diventa falsa (diceva ~470 su ~2000, misurato 919 su 2919).
       E si dice anche QUANTE sono le scatole europee: la cifra totale e' fatta in gran
       parte di EAN di terze parti (1998 con EAN, ma solo 200 con un codice Nintendo EU),
       ed e' il motivo per cui chi ha in mano una scatola italiana legge un rifiuto. */
    const giochiConEan = GIOCHI.filter((x) => (x.barcode || []).length).length;
    const europee = GIOCHI.filter((x) => (x.barcode || []).some(
      (e) => e.startsWith("0045496") && (e[7] === "2" || e[7] === "4"))).length;
    box.innerHTML = `<p class="vuoto">EAN <strong>${r.ean}</strong> non è nel database.
      I barcode coprono ${giochiConEan} titoli su ${GIOCHI.length}: di questi, ${europee} sono
      scatole Nintendo europee. Scrivi il titolo nella ricerca.</p>`;
    document.getElementById("q").value = "";
    mostraLista("");
    giocoInScheda = null; segna(null);
    return { esito: "ean_ignoto", ean: r.ean };
  }
  if (r.formato === "qr_testo" && r.testo) {
    box.innerHTML = `<p class="vuoto">QR letto: <strong>${r.testo}</strong>. Non è un codice prodotto:
      cerco per titolo.</p>`;
    document.getElementById("q").value = r.testo;
    giocoInScheda = null;
    mostraLista(r.testo);
    return { esito: "qr_testo", testo: r.testo };
  }
  box.innerHTML = `<p class="vuoto">Codice non utilizzabile: ${r.motivo || "formato non riconosciuto"}.</p>`;
  giocoInScheda = null; segna(null);
  return { esito: "non_usabile", motivo: r.motivo };
}

/* ---------- rendering ---------- */
/* `eur(null)` NON restituisce una parola: restituisce il segno neutro che l'app usa
   ovunque per «nessun numero» (—). Prima diceva «non disponibile», che e' una parola
   BANDITA dal vocabolario del progetto e finiva in una cella che deve contenere una
   cifra: `bloccoListini` e `bloccoStatistiche` passano da `importo()`, che su un valore
   nullo ricadeva qui. Oggi nel payload non c'e' alcun valore nullo (0 su 2919, e lo
   schema `osservazione.valore` e' NULL-abile), quindi il percorso non era esercitato —
   ma era raggiungibile, e una parola vietata a schermo e' un difetto anche se raro.
   Un simbolo non e' una parola: non dice niente, che e' esattamente cio' che si sa. */
function eur(v) { return v == null ? "\u2014" : v.toFixed(2).replace(".", ",") + " €"; }

/* L'escape per i valori che NON sono numeri: `caratteristiche` porta testo che arriva
   dall'integrazione esterna (editore, codici, valori liberi). Misurato sul payload: 3
   valori delle caratteristiche contengono `<`, `>` o `&`, e una stringa come
   «Super Mario & Luigi» senza escape si legge male; un valore con `<b>` verrebbe
   interpretato come markup. I numeri non passano da qui: `eur()` produce solo cifre e
   simboli. */
function esc(v) {
  return String(v == null ? "" : v)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/\u0022/g, "&quot;");
}

/* I tassi di cambio, con la loro data. L'app e' OFFLINE-FIRST: il tasso viaggia coi dati
   invece di essere chiesto a un servizio al momento della visualizzazione. In negozio, o
   in aereo, un fetch fallirebbe e il prezzo estero sparirebbe. */
const CAMBI = DATI.cambi || {};

/* Un importo nella sua valuta, con l'equivalente in euro quando esiste un tasso.
   Il numero convertito NON si mostra mai identico a un prezzo in euro: accanto porta il
   cambio usato e il giorno, perche' un importo convertito con un tasso vecchio non e' lo
   stesso numero di uno in euro, e l'utente deve poterlo vedere.
   Senza tasso l'importo RESTA nella sua valuta: un numero estero leggibile non inganna,
   mentre un numero in euro inventato non e' verificabile da nessuno. */
function importo(x, senzaNota) {
  const val = x.valore;
  if (val == null) return eur(null);
  const v = x.valuta || "EUR";
  if (v === "EUR") return eur(val);
  const numerico = val.toFixed(2).replace(".", ",");
  const c = CAMBI[v];
  if (!c || !c.tasso) return numerico + " " + v;
  /* LA DATA DEL CAMBIO E' UNA DATA, NON UNA LETTURA. `dataLettura()` rende «letto il
     30/09/2026», che e' la forma per la data di LETTURA di un prezzo: concatentata a
     «del» produce «del letto il 30/09/2026» — un testo che non vuol dire nulla, e che
     nessun test copriva (il percorso si attiva solo con un prezzo NON in euro, e i
     prezzi in GBP sono arrivati con CeX UK il 2026-10-02).
     `senzaNota` (usato dal riepilogo, dove la stessa nota si ripeterebbe su ogni cella)
     tiene l'importo estero leggibile ma lascia la dichiarazione del tasso UNA VOLTA per
     blocco, invece di ripeterla in ogni cella. Il default resta la nota completa: ogni
     altro consumatore (lista, fonti e date) non cambia. */
  if (senzaNota) return `${eur(val * c.tasso)} <span class="cambio-importo">${numerico} ${v}</span>`;
  const nota = `${numerico} ${v} \u00b7 cambio ${c.tasso.toFixed(4).replace(".", ",")} del ${dataBreve(c.data)}`;
  return `${eur(val * c.tasso)} <span class="cambio-importo">${nota}</span>`;
}

/* La riga UNA per blocco che dichiara il tasso usato dalle celle. Dice la valuta, il
   cambio e il giorno: un importo convertito con un tasso vecchio non e' lo stesso numero
   di uno in euro, e l'utente deve poterlo vedere — senza ripeterlo in ogni cella. */
function notaCambioBlocco(valuta) {
  const c = CAMBI[valuta];
  if (!c || !c.tasso) return "";
  return `<p class="nota cambio-blocco">importi in ${valuta} \u00b7 cambio ${c.tasso.toFixed(4).replace(".", ",")} del ${dataBreve(c.data)}</p>`;
}

function bloccoListini(g) {
  /* La data passa da dataLettura(): l'ISO grezzo `2026-09-22` nell'interfaccia
     era il secondo formato di data, accanto a `22/09/2026`. */
  return (g.listini || []).map((l) => `<li><span class="lato">${l.etichetta}
    <span class="meta">${fonteLeggibile(l.fonte)}${dataLettura(l) ? " · " + dataLettura(l) : ""}</span></span><strong>${importo(l)}</strong></li>`).join("");
}
function bloccoStatistiche(g) {
  const s = g.statistiche || [];
  if (!s.length) return `<li><span class="lato">nessuna statistica di distribuzione disponibile</span></li>`;
  return s.map((x) => `<li><span class="lato">${x.etichetta}
    <span class="meta">${fonteLeggibile(x.fonte)}${dataLettura(x) ? " · " + dataLettura(x) : ""}</span></span><strong>${importo(x)}</strong></li>`).join("");
}

function minimoNegozio(g) {
  /* Il "minimo visto in negozio oggi" e' la statistica che alimenta l'offerta. */
  const s = (g.statistiche || []).find((x) => x.tipo === "minimo_negozio_oggi" && x.valore);
  return s ? { valore: s.valore, n: s.n || 0, fonte: s.fonte, data: s.data_lettura } : null;
}

function bloccoUscite(g) {
  /* LE USCITE REGIONALI: le varianti della stessa cartuccia per REGIONE.
     Stavano in un `<details>` a parte; l'utente ha chiesto che rientrino dentro le
     Caratteristiche («sarebbe bene che rientrassero anche loro dentro Caratteristiche»).
     Resta una SEZIONE — `<h3>` + lista — non un blocco: il contenitore richiudibile e'
     uno solo, e la scheda passa da tre `<details>` a due.

     PERCHE' PER REGIONE E NON UNA RIGA PER GIOCO. L'`edizione` della fonte e' una
     LISTA separata da virgole («Standard, Collectors, Limited») e descrive le varianti
     dello STESSO codice — che sono regionali. Su una riga sola sarebbe una stringa
     lunga (94 casi oltre 40 caratteri) senza dire a quale scatola appartiene; per
     regione dice subito quale confezione ha cosa, che e' la domanda dell'utente.

     E NON DUPLICA `g.edizione`. Il catalogo ha gia' un campo `edizione` (257 giochi) e
     in 264 casi coincide con quello della fonte: mostrare le stesse parole due volte
     nella stessa scheda non aggiunge nulla. Questo blocco parla delle USCITE, non del
     gioco, e ogni riga porta la sua regione — quindi il lettore sa che sono cose diverse
     anche quando la parola e' la stessa.
     `publisher` NON si mostra: l'editore e' gia' nella scheda, come caratteristica
     «Editore» (vedi `caratteristiche_di`), e qui sarebbe una seconda volta.
     */
  const uscite = g.uscite_regionali || [];
  if (!uscite.length) return "";
  /* Una riga per regione: l'`edizione` e' una lista di parole separate da virgola,
     e il punto mediano la rende leggibile a colpo d'occhio. La tiratura (`numero_lp`) c'e' solo per
     300 uscite su 5633 e NON si mostra mai come stringa vuota. */
  const righe = uscite.map((u) => {
    const ed = (u.edizione || "").split(",").map((x) => x.trim()).filter(Boolean).join(" \u00b7 ");
    /* LA DATA DISTINGUE LE RIGHE, e senza di essa due righe diverse sembrano la stessa.
       Misurato: 24 duplicati su 12 giochi (5633 uscite, 5598 distinte per
       regione+edizione+tiratura). Non erano errori: sono RILASCI diversi dello stesso
       codice — DOOM in EU esce il 10/11/2017 e di nuovo il 03/09/2021, Human: Fall Flat
       in EU tre volte (2020, 2022, 2023). Con la data ogni riga e' distinta e il numero
       nell'intestazione non mente; senza, l'app mostrava due volte «EU · Standard» e
       perdeva il fatto che le distingue. E' lo stesso principio del suffisso delle
       edizioni: si mostra cio' che DISTINGUE. */
    const data = u.data_uscita ? `<span class="meta">${dataBreve(u.data_uscita)}</span>` : "";
    const lp = u.numero_lp ? `<span class="meta">tiratura ${u.numero_lp}</span>` : "";
    /* `annunciata` e' un fatto, non un difetto: l'app lo dice. Sui nostri dati e' 1
       uscita su 5633, quindi la riga compare quasi mai — ed e' esattamente il motivo
       per cui va scritta: quando compare, cambia la decisione di chi compra. */
    const stato = u.stato === "annunciata" ? `<span class="meta">annunciata</span>` : "";
    return `<li><span class="lato">${u.regione}
      ${data}${lp}${stato}</span><strong>${ed}</strong></li>`;
  }).join("");
  const quante = uscite.length;
  /* IL NUMERO NELL'INTESTAZIONE DICE QUANTO C'E' DENTRO: senza, un elenco lungo non
     dichiara la propria estensione e il lettore non sa quanto materiale c'e' sotto. */
  return `<h3>Uscite regionali (${quante})</h3><ul class="prezzi">${righe}</ul>`;
}


/* LA SEZIONE «ETICHETTA»: la regione della confezione e il codice stampato su di essa.
   Era una BANDA FISSA sopra il prezzo (104px + 18px di margine) e l'utente l'ha
   spostata dentro le caratteristiche: «non ha senso averlo subito di fronte, se voglio
   approfondire scorro, premo per espandere». Il guadagno misurato e' 122px, che
   riportano il riepilogo SOPRA la piega (era a 853px su 844 di schermo).

   PERCHE' E' UNA SEZIONE FISSA E NON UNA CARATTERISTICA DEL PAYLOAD. `regione_cartuccia`
   e `cart_id` sono derivati dal `cart_id` sulla RIGA esportata, non campi di
   `giochi.json`: metterli fra le caratteristiche significherebbe toccare
   `canonico.caratteristiche_di` (che riceve il gioco, non la riga), il registro delle
   categorie e la whitelist di `build.py`, per ~150 KB di payload. Qui si usano campi
   che il payload porta GIA': nessuna modifica a monte, nessun byte in piu'.
   Il resto delle caratteristiche resta DATA-DRIVEN: questa sezione non tocca quel
   meccanismo, gli sta accanto.

   IL NOME DELLA REGIONE RESTA UNO SOLO: `regioneNome()` (la mappa `REGIONI`), la stessa
   che smentisce «italiana» — `EUR` e' l'UNIONE EUROPEA, che copre anche l'Australia, e
   le uscite di regione IT nella fonte sono 0. La forma del valore e' quella di prima:
   il CODICE a destra (la cosa stampata sulla scatola, verificabile) e il nome leggibile
   sotto l'etichetta. */
function bloccoEtichetta(g) {
  const suff = g.regione_cartuccia || "";
  const nome = regioneNome(suff);
  const righe = [];
  if (nome) {
    righe.push(`<li><span class="lato">Regione dell'etichetta
      <span class="meta">${nome}</span></span><strong>${suff}</strong></li>`);
  } else {
    righe.push(`<li><span class="lato">Regione dell'etichetta
      <span class="meta">il codice stampato sulla confezione non è noto</span></span>
      <strong>\u2014</strong></li>`);
  }
  /* Il `cart_id` INTERO, che e' quello stampato sulla scatola: prende il posto che
     aveva nella banda. `codice_nintendo` NON si ripete qui: e' gia' fra le
     caratteristiche del payload, sotto «Identità». */
  if (g.cart_id) {
    righe.push(rigaCaratteristica("cart_id", g.cart_id));
  }
  return `<h3>Etichetta</h3><ul class="prezzi">${righe.join("")}</ul>`;
}

/* IL RENDER NON CONOSCE I NOMI DEI CAMPI. `DATI.categorie` e' il registro che associa
   ogni chiave a un'etichetta e a una CATEGORIA (ordine incluso); `g.caratteristiche` e'
   una lista di coppie `[chiave, valore]` con il valore GIA' testuale. Cosi' una
   caratteristica nuova introdotta dall'integrazione esterna compare senza toccare questa
   funzione: basta che il registro la classifichi, e se non lo fa finisce in coda sotto
   «Altre informazioni», mai scartata in silenzio (il difetto di `build.py`).
   L'ordine delle categorie e' quello del registro; una categoria sconosciuta va in coda. */
function registroCaratteristiche() { return DATI.categorie || []; }
function etichettaCaratteristica(k) {
  for (const c of registroCaratteristiche()) if (c.chiavi && c.chiavi[k]) return c.chiavi[k];
  /* Chiave sconosciuta: l'etichetta si ricava dalla chiave, in stile italiano — prima
     lettera maiuscola, il resto come e' scritto, MAI abbassato. «peso_scatola» diventa
     «Peso scatola», ma un acronimo nella chiave resta intero: non si può sapere se
     «dlc» o «ITA» siano parole; abbassare tutto trasformerebbe «DLC» in «Dlc» e «EAN»
     in «Ean», cioè distruggerebbe il dato. La minuscola si applica solo alla PRIMA
     lettera delle parole che non sono già tutte maiuscole (acronimi). */
  const t = String(k || "").replace(/_/g, " ").trim();
  if (!t) return "";
  /* Solo la PRIMA parola prende la maiuscola; le altre restano minuscole, SALVO gli
     acronimi (tutte maiuscole, di qualunque lunghezza: «PEGI», «DLC», «A») che restano
     interi. «peso_scatola» -> «Peso scatola», «Tipo A» -> «Tipo A» (non «Tipo a»). */
  return t.split(" ").map((w, i) => {
    if (w === w.toUpperCase() && w !== w.toLowerCase()) return w;
    const basso = w.toLowerCase();
    return i === 0 ? basso.charAt(0).toUpperCase() + basso.slice(1) : basso;
  }).join(" ");
}
function categoriaCaratteristica(k) {
  for (const c of registroCaratteristiche()) if (c.chiavi && c.chiavi[k]) return c.nome;
  return "Altre informazioni";
}
function rigaCaratteristica(k, v) {
  return `<li><span class="lato">${esc(etichettaCaratteristica(k))}</span>` +
    `<strong>${esc(v)}</strong></li>`;
}
/* Raggruppa le voci per categoria, nell'ordine del registro, e le rende in un <details>
   (le caratteristiche sono secondarie rispetto al prezzo: stanno richiudibili, e la
   riga di sintesi dichiara quante sono). Un valore vuoto non entra: `caratteristiche_di`
   a monte lo esclude, e qui si salta per sicurezza.
   IL CONTEGGIO COMPRENDE LE SEZIONI FISSE («Etichetta», «Uscite regionali»): il numero
   dice quanto c'e' dentro PRIMA di aprire, e sotto ci sono anche quelle. Contarle
   altrove — `renderRisultato` le aggiunge — significherebbe che il numero e' calcolato
   in un posto e le voci in un altro: il primo che aggiunge una sezione se ne dimentica,
   ed e' il difetto dell'intestazione che mente sul contenuto. */
function bloccoCaratteristiche(g) {
  const voci = g.caratteristiche || [];
  const per = new Map();
  for (const coppia of voci) {
    if (!coppia || coppia.length < 2 || coppia[1] == null || coppia[1] === "") continue;
    const cat = categoriaCaratteristica(coppia[0]);
    if (!per.has(cat)) per.set(cat, []);
    per.get(cat).push(coppia);
  }
  const nCaratt = [...per.values()].reduce((a, v) => a + v.length, 0);
  /* IL BLOCCO SPARISCE SOLO SE NON C'E' DAVVERO NULLA: nessuna caratteristica, nessun
     codice confezione, nessuna uscita. Se il `cart_id` manca ma le caratteristiche ci
     sono, la sezione «Etichetta» resta e DICHIARA che il codice non e' noto — e' la
     stessa scelta di prima (i 517 senza `cart_id` non hanno una regione da inventare),
     non un guscio vuoto. */
  if (!nCaratt && !g.cart_id && !(g.uscite_regionali || []).length) return "";
  const etichetta = bloccoEtichetta(g);
  const uscite = bloccoUscite(g);
  const ordine = registroCaratteristiche().map((c) => c.nome).filter((n) => per.has(n));
  for (const n of per.keys()) if (ordine.indexOf(n) < 0) ordine.push(n);
  const sezioni = ordine.map((n) =>
    `<h3>${esc(n)}</h3><ul class="prezzi">${per.get(n).map(
      (c) => rigaCaratteristica(c[0], c[1])).join("")}</ul>`).join("");
  /* LE VOCI FISSE VANNO IN TESTA. «Etichetta» sono i codici stampati sulla confezione
     che l'utente ha in mano — la verifica che la riga aperta sia LA SUA scatola: e' il
     primo fatto da potere controllare, e sotto quattro gruppi di caratteristiche non si
     troverebbe. «Uscite regionali» sono elenchi, e stanno in coda come ogni elenco:
     il lettore che cerca un attributo lo incontra prima di doverli scorrere.
     La `<ul>` delle uscite porta la classe `uscite`: distingue le sue righe da quelle
     delle caratteristiche per il `white-space` (misurato: un'edizione fino a 166
     caratteri sborda senza `normal`, e la regola globale `.prezzi li strong` impone
     `nowrap`). */
  const quante = nCaratt + 1 + (g.cart_id ? 1 : 0)          /* regione + eventuale cart_id */
    + (g.uscite_regionali || []).length;
  const usciteConClasse = uscite.replace('<ul class="prezzi">', '<ul class="prezzi uscite">');
  return `<details class="caratteristiche">
    <summary>Caratteristiche (${quante})</summary>
    ${etichetta}${sezioni}${usciteConClasse}
  </details>`;
}

/* Marca UNA sola riga della lista, quella del gioco aperto. `aria-current` e' il modo
   corretto (lo legge anche il lettore di schermo) e non e' una classe CSS nuova, che il
   test del CSS morto vieterebbe. La decisione e' per IDENTITA' (`id`), non per
   `titolo_norm`: due edizioni dello stesso gioco condividono il titolo normalizzato.
   Senza gioco aperto nessuna riga e' marcata: una riga marcata per un gioco chiuso
   sarebbe un secondo disallineamento. */
function segna(gioco) {  const lista = document.getElementById("lista");
  if (!lista) return;
  lista.querySelectorAll('button[aria-current="true"]').forEach((x) => x.removeAttribute("aria-current"));
  if (!gioco) return;
  const b = [...lista.querySelectorAll("button")]
    .find((x) => (lista._giochi || [])[Number(x.dataset.i)] === gioco);
  if (b) b.setAttribute("aria-current", "true");
}

/* Apre o RIPORTA la scheda sul gioco. `registra=false` NON scrive nello storico: serve
   a riaprire una voce senza riscriverla e riordinarle tutte. `allineaLista=true` porta
   la lista nel contesto del gioco (ricerca per titolo) prima di marcarlo: aprendo una
   voce dello storico di un gioco diverso da quelli in lista, la lista mostrerebbe
   zelda mentre la scheda apre Mario — ed e' esattamente il disallineamento misurato
   (CASO A del probe). L'ordine e' quello giusto: prima lo stato, poi la scheda, poi il
   segno in lista (e' `mostraLista` a ridefinire la lista), infine lo storico generato
   dalla stessa apertura — cosi' i tre racconti non possono divergere. */
function aggiornaScheda(g, registra = true, allineaLista = false) {
  giocoInScheda = g;
  if (allineaLista && g) {
    document.getElementById("q").value = g.titolo;
    mostraLista(g.titolo);
  }
  renderRisultato(g, undefined, registra);
  segna(g);
}

function chiudiScheda() {
  /* Svuota la scheda e rimette la lista dei risultati, con la query che e' ancora
     nel campo di ricerca. Serve a non rendere irraggiungibili i risultati: la scheda
     arriva a ~975px con uno schermo alto 844px, e la lista resta sotto il bordo.
     Il gioco aperto si azzera e la riga marcata si spegne INSIEME: nessuna riga
     marcata per una scheda chiusa, nessuna scheda che sopravvive senza segno. */
  document.getElementById("risultato").innerHTML = "";
  giocoInScheda = null;
  segna(null);
  const q = document.getElementById("q").value;
  if (q) mostraLista(q);
  document.getElementById("q").focus();
}

/* IL RIEPILOGO VISIBILE: due blocchi direzionali con tre celle ciascuno.
   In cima i numeri che l'utente legge in negozio; sotto, richiudibile, la tabella
   per fonte con fonte+data+n (la regola del progetto: mai un numero senza
   provenienza). Le due griglie condividono le colonne, cosi' minimo↔minimo e
   media↔media si leggono sulla stessa verticale. La terza cella e' VOLUTAMENTE
   asimmetrica: `Listino` nell'acquisto (chiude col prezzo di lancio), `Massimo` nel
   ritiro (chiude con quanto si puo' ottenere). */
function cellaRiepilogo(etichetta, valore, valuta) {
  /* Nel riepilogo la nota del cambio NON si ripete su ogni cella: la dichiara una volta
     `notaCambioBlocco`. La cella tiene l'importo estero accanto all'euro, cosi' il numero
     resta leggibile senza convertire. */
  const senzaNota = !!(valuta && valuta !== "EUR");
  return `<li class="riepilogo-cella">
    <span class="riepilogo-etichetta">${etichetta}</span>
    <strong class="riepilogo-valore">${importo({ valore: valore, valuta: valuta }, senzaNota)}</strong>
  </li>`;
}
function bloccoRiepilogo(g, rie) {
  const r = rie || riepilogoPrezzi(g);
  const costruisci = (titolo, blocco, terza) => {
    /* Un blocco senza statistiche ma col solo listino resta visibile: il listino e'
       un dato (prezzo di lancio), e mostrarlo con minimo/media a «—» e' onesto. */
    if (!blocco.esiste && blocco.listino == null) return "";
    const date = blocco.date.length
      ? `<p class="date-gruppo">${blocco.date.map(dataBreve).join(" \u00b7 ")}</p>` : "";
    const ultima = terza === "listino"
      ? cellaRiepilogo("Listino", blocco.listino, blocco.listino_valuta)
      : cellaRiepilogo("Massimo", blocco.massimo, blocco.valuta);
    /* UNA sola dichiarazione del tasso per blocco, se le celle sono in valuta estera.
       Le valute del blocco sono omogenee (la media mista non si calcola: `valute_miste`),
       quindi basta la valuta del blocco; il listino ha la sua e si aggiunge se diversa. */
    const valute = new Set([blocco.valuta, blocco.listino_valuta].filter((v) => v && v !== "EUR"));
    const note = [...valute].map(notaCambioBlocco).join("");
    return `<div class="riepilogo-blocco">
      <h3 class="gruppo">${titolo}</h3>${date}
      ${barraPrezzi([
        { etichetta: "Minimo", valore: blocco.minimo, valuta: blocco.valuta },
        { etichetta: "media", valore: blocco.media, valuta: blocco.valuta },
        { etichetta: terza === "listino" ? "Listino" : "Massimo",
          valore: terza === "listino" ? blocco.listino : blocco.massimo, valuta: blocco.valuta }],
        SOGLIA_EUR)}
      <ul class="prezzi riepilogo-celle">
        ${cellaRiepilogo("Minimo", blocco.minimo, blocco.valuta)}
        ${cellaRiepilogo("media", blocco.media, blocco.valuta)}
        ${ultima}
      </ul>${note}
    </div>`;
  };
  const acq = costruisci("Chiesti in negozio", r.acquisto, "listino");
  const ven = costruisci("Ritiro dal negozio", r.vendita, "massimo");
  if (!acq && !ven) return "";
  return `<div class="riepilogo">${acq}${ven}</div>`;
}

function renderRisultato(g, prezzo, registra) {
  const box = document.getElementById("risultato");
  if (!g) {
    box.innerHTML = `<p class="vuoto">Nessun gioco trovato. Prova con un pezzo del titolo
      o leggi il codice dal retro della scatola.</p>`;
    return;
  }
  const note = [];
  if (g.ancora_incerta) note.push("i listini divergono molto: riferimento poco affidabile.");
  /* L'ORDINE DELLA SCHEDA, in una riga: prima QUALE gioco e' (intestazione, col badge
     di regione quando non e' europea), poi il PREZZO — che non e' dentro alcun
     `<details>`, perche' l'app nasce per quello — poi le CARATTERISTICHE (che portano
     dentro «Etichetta» e «Uscite regionali»), e infine «Fonti e date», l'audit trail
     del numero letto per primo. Un blocco fisso «La scatola» stava FRA l'intestazione e
     il prezzo: era l'informazione che l'utente ha chiesto di spostare. */
  box.innerHTML = `
    <article class="scheda">
      <button type="button" id="chiudi-scheda" class="torna">
        ‹ Risultati (${cercaTitolo(document.getElementById("q").value).length})
      </button>
      <div class="intestazione">
        ${g.boxart ? `<img src="${g.boxart}" alt="" loading="eager"
          onload="this.classList.add('caricata')" onerror="this.remove()">` : ""}
        <div class="chi">
          <h2>${g.titolo}</h2>
          <p class="plat">${g.piattaforma === "nsw2" ? "Switch 2" : "Switch 1"}${g.cartuccia ? " · cartuccia" : ""}${
            /* LA REGIONE DELL'ETICHETTA IN TESTA, quando NON e' quella europea.
               Stessa regola del badge in lista: `EUR` e' il suffisso di 2.387 giochi su
               2.397 (99,6%), un'aggiunta identica su ogni riga non distingue niente; i
               non-EUR sono ESATTAMENTE 10, tutti `USA`, e sono quelli che cambiano
               l'acquisto. Misurato: «Switch 1 · cartuccia · Stati Uniti» e' 180px in una
               colonna da 292px a 320px, quindi ci sta anche il nome per intero.
               Serve perche' lo spostamento della banda dentro le Caratteristiche toglie
               alla regione l'unico posto FISSO che aveva: senza questo, per quei 10
               giochi la regione vivrebbe solo dietro un tocco. Il `cart_id` intero
               resta nella sezione «Etichetta», dove si legge per intero. */
            (() => {
              const r = g.regione_cartuccia || "";
              return (r && !r.startsWith("EUR")) ? ` · ${regioneNome(r)}` : "";
            })()}${
            /* Il conteggio e la decisione di mostrarlo devono guardare LO STESSO barcode:
               con `barcode[0]` per contare e `some()` per decidere, 3 giochi rendevano
               «lo stesso codice sta su 1 edizioni», che si contraddice da solo. */
            (() => {
              const condiviso = (g.barcode || []).find((e) => (indicePerBarcode.get(e) || []).length > 1);
              if (!condiviso) return "";
              const n = (indicePerBarcode.get(condiviso) || []).length;
              return ` · lo stesso codice sta su ${n} edizioni`;
            })()}</p>
          ${g.edizione ? `<p class="edizione">${g.edizione}</p>`
            : ((g.tirature || []).length ? `<p class="edizione">${g.tirature.map(
                (t) => `${t[0]} ${t[1]}`).join(", ")}</p>` : "")}
        </div>
      </div>

      <div class="riferimenti">
        <span class="etichetta">Riferimenti di prezzo</span>
        ${(() => {
          /* I numeri in cima: due blocchi direzionali. Le fonti non si nominano qui
             (richiesta dell'utente); vivono nel dettaglio «Fonti e date» sotto. */
          const rie = bloccoRiepilogo(g);
          if (rie) return rie;
          /* Nessuna statistica e nessun listino: la frase di stato offre il passo
             successivo senza PRESUMERE che l'utente non abbia cercato — chi apre questa
             scheda ha gia' cercato o scansionato, quindi «prova a cercare» lo faceva
             dubitare di essere nel posto giusto. Si dice il fatto e l'alternativa. */
          return `<p class="vuoto">Nessun prezzo di riferimento disponibile.${
            (g.barcode || []).length ? " Il codice a barre di questa scatola lo identifica." : ""
          } Un'altra edizione dello stesso titolo può avere la sua riga di prezzo.</p>`;
        })()}
        ${note.map((n) => `<div class="avviso">⚠ ${n}</div>`).join("")}
      </div>
      ${bloccoCaratteristiche(g)}
      ${(() => {
        /* «FONTI E DATE»: il dettaglio richiudibile UNICO. Conserva la tabella per
           fonte di prima (l'audit trail della media): ogni numero con fonte, data e,
           dove c'e', il numero di offerte. E' anche il posto delle righe Listini, che
           non hanno un'altra casa nel riepilogo.
           Il contenitore compare solo se contiene qualcosa (mai un guscio vuoto). */
        const righe = riferimentiPrezzo(g);
        const chiesti = righe.filter((r) => !r.ritiro);
        const ritiri = righe.filter((r) => r.ritiro);
        /* I listini FISICI sono gia' nella riga «Listino cartuccia» di `righe` (che vi
           fonde anche il minimo): qui restano solo gli ALTRI listini, cioe' i digitali,
           che altrimenti non avrebbero casa. Cosi' il prezzo cartuccia non compare due
           volte e il conteggio non lo conta due volte. */
        const altriListini = (g.listini || []).filter((l) => l.tipo !== "listino_fisico");
        /* Le statistiche di un tipo NON mappato in ETICHETTE_PREZZO non entrano in
           `riferimentiPrezzo`: senza questa sezione sparirebbero in silenzio. Oggi i
           5 tipi sono tutti mappati (0 casi), ma un tipo futuro non va perso. */
        const nonMappate = (g.statistiche || [])
          .filter((s) => s.valore != null && !ETICHETTE_PREZZO[s.tipo]);
        const gruppo = (titolo, voci) => {
          if (!voci.length) return "";
          const date = [...new Set(voci.map((r) => r.data).filter(Boolean))].sort();
          const comune = date[date.length - 1] || "";
          return `
          <h3>${titolo}</h3>
          <p class="date-gruppo">${date.map(dataBreve).join(" \u00b7 ")}</p>
          <ul class="prezzi">${voci.map((r) => `
            <li${r.tipo === "minimo_negozio_oggi" ? ' class="minimo"' : ""}>
              <span class="lato">${r.etichetta}
                <span class="meta">${fonteLeggibile(r.fonte)}${r.data && r.data !== comune ? " \u00b7 " + dataBreve(r.data) : ""}</span>
                ${r.minimo != null
                  ? `<span class="minimo-in-coda">minimo ${importo({ valore: r.minimo, valuta: r.minimo_valuta })}${r.n ? ` su ${r.n} ${r.n === 1 ? "rilevazione" : "rilevazioni"}` : ""}</span>`
                  : (r.n ? `<span class="minimo-in-coda">su ${r.n} ${r.n === 1 ? "rilevazione" : "rilevazioni"}</span>` : "")}</span>
              <strong>${importo(r)}</strong>
            </li>`).join("")}</ul>`;
        };
        const quante = righe.length + altriListini.length + nonMappate.length;
        if (!quante) return "";
        return `<details>
          <summary>Fonti e date (${quante})</summary>
          ${gruppo("Chiesti in negozio", chiesti)}${gruppo("Ritiro dal negozio", ritiri)}
          ${altriListini.length ? `<h3>Listini</h3><ul class="prezzi">${bloccoListini({ listini: altriListini })}</ul>` : ""}
          ${nonMappate.length ? `<h3>Altre statistiche</h3><ul class="prezzi">${bloccoStatistiche({ statistiche: nonMappate })}</ul>` : ""}
          ${g.note ? `<p class="nota">${g.note}</p>` : ""}
        </details>`;
      })()}
    </article>`;
  /* Aggancio diretto dopo il render (stesso pattern di mostraLista e renderStorico):
     non esiste un contenitore comune fra la lista e la scheda. */
  const bchiudi = box.querySelector("#chiudi-scheda");
  if (bchiudi) bchiudi.addEventListener("click", chiudiScheda);
  /* Aprire una riga in fondo a una lista scorsa lasciava la scheda fuori schermo:
     misurato con la lista scorsa a 1200px, il titolo finiva a -1479px. L'utente
     toccava e non vedeva nulla, cioe' sembrava che il tocco non avesse funzionato.
     Ma spostare SEMPRE la pagina e' un secondo difetto: aprendo un risultato con la
     scheda gia' visibile la pagina saltava lo stesso (a scrollY 197 da zero,
     verificato). Si sposta SOLO quando serve. */
  const r0 = box.getBoundingClientRect();
  if (r0.top >= window.innerHeight || r0.bottom <= 0) {
    box.scrollIntoView({ block: "start", behavior: "instant" });
  }
  if (registra !== false) renderStorico(registraStorico(g));
}

function dataLettura(s) {
  /* 2026-09-22 -> "letto il 22/09/2026". Un solo formato di data in tutta l'app.
     `data` O `data_lettura`: i listini portano il campo lungo, le righe dei
     riferimenti lo accorciano in `data`. Leggere un campo solo lasciava i listini
     SENZA data nel dettaglio «Fonti e date» (difetto preesistente, ora chiuso). */
  if (!s) return "";
  const d = s.data != null ? s.data : s.data_lettura;
  if (!d) return "";
  const p = String(d).split("-");
  return p.length === 3 ? `letto il ${p[2]}/${p[1]}/${p[0]}` : `letto il ${String(d)}`;
}

function dateGlobali() {
  /* TUTTE le date di lettura del catalogo, non solo quelle dei listini: l'header
     diceva «prezzi del 22/09» mentre meta' dei numeri mostrati era del 30/09 —
     le righe CeX sono otto giorni piu' recenti dei listini. */
  const d = [];
  for (const g of GIOCHI) {
    for (const l of (g.listini || [])) if (l.data_lettura) d.push(l.data_lettura);
    for (const s of (g.statistiche || [])) if (s.data_lettura) d.push(s.data_lettura);
  }
  return d.sort();
}

function normalizzaRicerca(q) {
  return q.toLowerCase().normalize("NFKD").replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, " ").trim();
}

/* Un gioco e' cercabile anche per EDIZIONE e TIRATURA: chi cerca «limited edition» ha
   in mano una Limited, e senza questo la ricerca rispondeva per solo titolo (8
   risultati mentre 32 giochi hanno quell'edizione dichiarata).
   Il testo cercabile si compone una volta: titolo + edizione + tirature. */
function testoCercabile(g) {
  if (g._cerca) return g._cerca;
  const t = [g.titolo_norm, normalizzaRicerca(g.edizione || ""),
             (g.tirature || []).map((x) => normalizzaRicerca(String(x[0]))).join(" ")]
    .filter(Boolean).join(" ");
  g._cerca = t;
  return t;
}

/* La ricerca lavora a PAROLE INTERE, non a pezzi di parola.
   Due correzioni in sequenza, perche' la prima ne aveva creata una seconda:
   - la frase esatta non bastava («limited edition» non trovava «limited (2500)»);
   - il pezzo di parola e' troppo permissivo: «art» dava 60 risultati di cui 54 spuri
     (dentro AiRoheart, Kart, Shark, Party), e in fiera un risultato sbagliato costa
     piu' di un risultato mancante.
   Ogni parola cercata deve comparire come PAROLA (inizio, fine o separatore attorno).
   Le parole corte (<=2) non si cercano: «the» non discrimina e riempirebbe la lista. */
function contieneParola(testo, w) {
  let i = testo.indexOf(w);
  while (i >= 0) {
    const prima = i === 0 ? " " : testo[i - 1];
    const dopo = i + w.length >= testo.length ? " " : testo[i + w.length];
    if (!/[a-z0-9]/.test(prima) && !/[a-z0-9]/.test(dopo)) return true;
    i = testo.indexOf(w, i + 1);
  }
  return false;
}

function corrisponde(g, parole, frase) {
  const t = testoCercabile(g) + " " + (g.piattaforma === "nsw2" ? "switch 2 s2" : "switch 1 s1");
  if (frase.length > 3 && t.includes(frase)) return true;
  return parole.every((w) => (w.length > 2 ? contieneParola(t, w) : true));
}

function contaRisultati(q) {
  /* Quanti risultati esistono davvero, senza il tetto di 60. Serve solo a dire
     "60 di 113": il tetto resta. */
  const n = normalizzaRicerca(q);
  if (n.length < 2) return 0;
  const parole = n.split(" ").filter(Boolean);
  let k = 0;
  for (const g of GIOCHI) if (corrisponde(g, parole, n)) k++;
  return k;
}

function cercaTitolo(q) {
  /* Risultati ordinati per rilevanza: prima il titolo che COMINCIA con la parola
     cercata, poi chi la contiene. Senza questo, "zelda" mette "Cadence of Hyrule
     ... Featuring The Legend of Zelda" prima di "The Legend of Zelda: ...".
     Ogni gruppo conserva l'ordine del catalogo. Il tetto di 60 resta: il
     troncamento lo dichiara mostraLista. */
  const n = normalizzaRicerca(q);
  if (n.length < 2) return [];
  const parole = n.split(" ").filter(Boolean);
  const inizio = [], dentro = [];
  for (const g of GIOCHI) {
    if (g.titolo_norm.startsWith(n)) inizio.push(g);
    else if (corrisponde(g, parole, n)) dentro.push(g);
  }
  return inizio.concat(dentro).slice(0, 60);
}

function prefissoComune(titoli, titolo) {
  /* La parte piu' lunga che `titolo` condivide con ALMENO UN altro risultato:
     quello e' il prefisso che si ripete, cioe' la parte che NON distingue. Tutto
     cio' che resta in coda e' il suffisso che distingue, ed e' quello da mettere
     in risalto: e' la parola che cambia fra un'edizione e l'altra.

     Il taglio cade SEMPRE su un confine di parola (spazio, due punti, trattino):
     spezzare una parola in due farebbe sembrare il titolo scritto male. Se dopo
     il tratto comune la parola continua (Dungeons/Dungeoneer), si arretra
     all'ultimo separatore; se non ce n'e' uno, non c'e' nulla da evidenziare. */
  const SEPARATORI = /[\s:\-\u2013\u2014]/;
  let migliore = "";
  for (const t of titoli) {
    if (t === titolo) continue;
    let i = 0;
    while (i < titolo.length && i < t.length && titolo[i] === t[i]) i++;
    if (i <= migliore.length) continue;
    const confine = (x) => i >= x.length || SEPARATORI.test(x[i]);
    let p;
    if (confine(titolo) && confine(t)) {
      p = titolo.slice(0, i);
    } else {
      let j = -1;
      for (let k = i - 1; k >= 0; k--) if (SEPARATORI.test(titolo[k])) { j = k; break; }
      p = j >= 0 ? titolo.slice(0, j + 1) : "";
    }
    if (p.length > migliore.length) migliore = p;
  }
  return migliore;
}

function mostraLista(q) {
  /* Un titolo, una cifra, la fonte. La cifra e' il minimo fra i riferimenti
     disponibili (il numero piu' basso e' quello che interessa in negozio), con la
     sua fonte: senza fonte il numero non si mostra, per la regola del progetto. */
  const lista = document.getElementById("lista");
  /* Sotto i 2 caratteri non si svuota la lista: si lascia quella precedente.
     Svuotarla sembra un guasto mentre si digita in fretta. */
  if (normalizzaRicerca(q).length < 2) {
    /* Il contatore afferma un conteggio: se il contenuto non lo mostra piu', non puo'
       restare. Il campo si svuota -> lista e conteggio si svuotano insieme, o
       leggerebbe «60 di 607» sopra una lista che non c'e' piu'. */
    lista.innerHTML = "";
    const c1 = document.getElementById("conteggio");
    if (c1) c1.textContent = "";
    return;
  }
  const res = cercaTitolo(q);
  /* Il gioco aperto che non e' piu' fra i risultati si chiude: una scheda in alto
     sara' pure un altro gioco, e la lista non lo mostra (CASO B del probe). */
  if (giocoInScheda && !res.some((x) => x === giocoInScheda)) {
    giocoInScheda = null;
    document.getElementById("risultato").innerHTML = "";
  }
  /* Zero risultati mostravano una lista vuota: indistinguibile da un'app guasta.
     Si dice che non c'e' nulla e si offre il passo successivo. */
  if (!res.length) {
    lista.innerHTML = `<li class="nessun-risultato">Nessun gioco trovato per «${
      String(q).trim().slice(0, 40)}». Prova con una parte del titolo o leggi il codice
      dal retro della scatola.</li>`;
    const c0 = document.getElementById("conteggio");
    if (c0) c0.textContent = "";
    return;
  }
  const titoli = res.map((x) => x.titolo);
  lista.innerHTML = res.map((g, i) => {
    /* LA CIFRA DI TESTA E' SOLO UN LISTINO FISICO (decisione dell'utente).
       La cifra e' il prezzo che si paga per la cartuccia nuova: il metro che l'utente
       ha in mente in negozio.
       NON il minimo fra i riferimenti: il piu' basso e' "Acquisto contanti", cioe'
       quello che il negozio PAGA a te, e mostrarlo faceva leggere 11,00 € per Minecraft
       invece di 29,90 €.
       NON una statistica di negozio: una statistica non e' il prezzo di listino, e come
       cifra di testa inganna.
       NON un listino DIGITALE: e' un prezzo dell'eShop su un gioco di cartuccia, e in
       testa a una lista di prodotti fisici induce a credere che il gioco sia digitale.
       Misurato: cosi' 359 giochi mostravano in testa qualcosa che non e' il prezzo della
       scatola (348 una statistica, 11 un solo listino digitale). Se il listino fisico
       non c'e', la riga mostra «—»: nessun numero passa al posto sbagliato, e il dato
       digitale resta leggibile nella scheda, con la sua etichetta.
       Il campo che distingue e' `tipo`, non `fisico` (che e' None su tutte le righe). */
    const fisico = (g.listini || []).find((l) => l.tipo === "listino_fisico");
    const listino = fisico
      ? { valore: fisico.valore, valuta: fisico.valuta || "EUR",
          natura: "Listino cartuccia" }
      : null;
    /* L'etichetta porta la NATURA del numero, non il nome dello strumento che l'ha
       raccolto (decisione dell'utente): in lista si legge «Listino cartuccia», mai
       «eShop Nintendo» — quella parola, su un prezzo di scatola, e' cio' che ha fatto
       credere all'utente che l'app gli mostrasse il prezzo digitale. La fonte vera
       («Deku Deals») resta nella scheda, dove c'e' spazio e contesto. */
    /* LA SECONDA CIFRA: il minimo acquistabile, in coda alla riga.
       L'utente ha chiesto «un prezzo di riferimento minimo a destra della scritta»:
       e' il secondo numero, non il primo — la cifra di testa resta il listino fisico.
       NON si mostra quando coincide col listino (sotto il 2%): ripetere la stessa
       cifra due volte nella stessa riga non aggiunge nulla, ed e' l'accorpamento che
       l'utente ha chiesto di applicare il piu' possibile.
       E non si mostra quando la testa e' «—»: il minimo sarebbe un numero senza il suo
       termine di confronto, e nella lista non c'e' spazio per nominarlo. */
    const minAcq = minimoAcquistabile(g);
    const mostraMin = minAcq && listino
      && Math.abs(minAcq.valore - listino.valore) >= 0.02 * listino.valore;
    const codaMin = mostraMin
      ? `<span class="minimo-mini">${importo(minAcq)}<span class="natura-mini">${minAcq.etichetta}</span></span>`
      : "";
    const coda = listino
      ? `<span class="cifra">${importo(listino)}<span class="fonte-mini">${listino.natura}</span>${codaMin}</span>`
      : `<span class="cifra vuota">—</span>`;
    /* La parte che distingue resta in coda al titolo e prende un peso diverso:
       cosi' l'occhio cade sulla parola che cambia, non sul prefisso ripetuto. */
    /* Il suffisso che distingue le edizioni NON deve essere troncabile: stava dentro
       il contenitore con `text-overflow: ellipsis` ed era la PRIMA cosa a sparire —
       «Trails of Cold Steel III» e «IV» rendevano lo stesso testo con prezzi diversi.
       Il prefisso si tronca, il suffisso no: due span, il primo flessibile. */
    const comune = prefissoComune(titoli, g.titolo);
    const testoTitolo = comune && g.titolo.length > comune.length
      ? `<span class="prefisso">${comune}</span><span class="t-attr">${g.titolo.slice(comune.length)}</span>`
      : g.titolo;
    /* LA REGIONE IN LISTA SOLO QUANDO E' DIVERSENTE. `EUR` e' il suffisso di 2346
       giochi su 2356 (99,6%): un badge identico su ogni riga non distingue niente, e
       in una lista che si scorre in negozio e' rumore. Si mostra percio' solo la
       regione che SORPRENDE — `USA` (10 giochi) e' quella che cambia l'acquisto.
       La regione europea non resta nascosta: e' scritta in chiaro nella scheda
       («Etichetta europea (EUR)»), dove c'e' spazio per dirla per intero. */
    const suff = g.regione_cartuccia || "";
    const badgeRegione = (suff && !suff.startsWith("EUR"))
      ? `<span class="regione">${suff}</span>` : "";
    return `<li><button type="button" data-i="${i}">
      <span class="riga-titolo">${testoTitolo}</span>
      <span class="plat-mini">${g.piattaforma === "nsw2" ? "S2" : "S1"}${badgeRegione}</span>
      ${coda}</button></li>`;
  }).join("");
  /* Il troncamento non deve essere silenzioso: dire quanti se ne stanno mostrando.
     L'avviso e' un figlio di #lista (non un <p> dentro un <ul>): si cerca dal
     documento, o a ogni ricerca se ne creerebbe uno nuovo. */
  const totale = contaRisultati(q);
  let avviso = document.getElementById("conteggio");
  if (!avviso) {
    avviso = document.createElement("p");
    avviso.id = "conteggio";
    avviso.className = "conteggio";
    lista.after(avviso);
  }
  /* «60 di 607» stava a fondo lista (misurato: top 4076px su un documento alto 4755):
     chi cerca una parola comune poteva credere che il gioco mancasse. Ora sta in cima. */
  avviso.textContent = totale > res.length ? `${res.length} di ${totale}` : "";
  lista.before(avviso);
  /* La lista ricorda QUALI giochi ha disegnato: `segna` ritrova la riga per identita'
     di gioco, non per posizione, e la marca. La riga scelta si VEDE: sul desktop la
     lista sta accanto al dettaglio, e senza un segno non si sa piu' quale gioco sta a
     destra. `aria-current` e' il modo corretto (lo legge anche il lettore di schermo) e
     non e' una classe CSS nuova, che il test del CSS morto vieterebbe. */
  lista._giochi = res;
  segna(giocoInScheda);
  lista.querySelectorAll("button").forEach((b) =>
    b.addEventListener("click", () => aggiornaScheda(res[Number(b.dataset.i)])));
  /* Il troncamento del prefisso va DICHIARATO, non subito: «The Legend of Heroes: Trails
     of Cold Steel III» rendeva «The Legend of Heroes: Trails of III» — 9 caratteri
     persi senza un segno, e sembrava un titolo sbagliato. Si misura dopo il render
     (solo dove c'e' un suffisso, quindi poche righe) e si marca per l'ellissi. */
  lista.querySelectorAll("#lista .riga-titolo").forEach((rt) => {
    const pre = rt.querySelector(".prefisso");
    if (!pre) return;
    if (pre.scrollHeight > pre.clientHeight + 2) rt.classList.add("troncato");
  });
}
/* ---------- storico: disegno ---------- */
function renderStorico(voci) {
  const box = document.getElementById("storico");
  if (!box) return;
  const v = voci || leggiStorico();
  if (!v.length) {
    box.innerHTML = `<div class="storico-testa"><h3>Cartucce viste</h3></div>
      <p class="vuoto">Ancora nessuna. Le cartucce che scansioni o cerchi compaiono qui,
      anche senza rete.</p>`;
    return;
  }
  box.innerHTML = `
    <div class="storico-testa">
      <h3>Cartucce viste (${v.length})</h3>
      <button class="azzera" type="button" id="btn-azzera">azzera</button>
    </div>
    <ul>${v.map((x, i) => {
      /* La cella mostra la cifra di RIFERIMENTO (il listino della cartuccia) o niente:
         il prezzo digitato non esiste piu'. Una cifra o un vuoto, mai una parola al
         posto di un numero. */
      const cifra = x.ancora == null ? null : x.ancora;
      return `
      <li><button type="button" data-i="${i}">
        <span class="chi"><strong>${x.titolo}</strong>
          <span class="meta">${x.piattaforma === "nsw2" ? "Switch 2" : "Switch 1"} \u00b7 ${dataBreve(x.quando)}</span></span>
        <span class="destra"><span class="prezzo">${cifra == null ? "" : eur(cifra)}</span></span>
      </button></li>`;
    }).join("")}</ul>`;
  box.querySelectorAll("ul button").forEach((b) => b.addEventListener("click", () => {
    const voce = v[Number(b.dataset.i)];
    const g = GIOCHI.find((x) => x.id === voce.id);
    /* registra=false: riaprire una voce non deve riscriverla e riordinarle tutte.
       allineaLista=true: la voce di storico e' la stessa cartuccia, e la lista deve
       mostrarla E marcarla, non restare sui risultati della ricerca precedente. */
    if (g) aggiornaScheda(g, false, true);
  }));
  const azz = document.getElementById("btn-azzera");
  if (azz) azz.addEventListener("click", () => {
    if (window.confirm("Cancellare l'elenco delle cartucce viste?")) {
      scriviStorico([]);
      renderStorico([]);
    }
  });
}

/* ---------- scanner ---------- */
let rilevatore = null, stream = null, loopAttivo = false;
async function preparaRilevatore() {
  if (rilevatore) return rilevatore;
  if (typeof BarcodeDetector === "undefined") throw new Error("decoder non caricato (polyfill)");
  try { rilevatore = new BarcodeDetector({ formats: FORMATI }); }
  catch (_) { rilevatore = new BarcodeDetector(); }
  return rilevatore;
}
function ritagliaEIngrandisci(sorgente, fattore = 1.6, quota = 0.6) {
  const w = sorgente.videoWidth || sorgente.naturalWidth || sorgente.width;
  const h = sorgente.videoHeight || sorgente.naturalHeight || sorgente.height;
  if (!w || !h) return null;
  const cw = Math.round(w * quota), ch = Math.round(h * quota);
  const cv = document.createElement("canvas");
  cv.width = Math.round(cw * fattore);
  cv.height = Math.round(ch * fattore);
  const ctx = cv.getContext("2d");
  ctx.imageSmoothingEnabled = true;
  ctx.drawImage(sorgente, Math.round((w - cw) / 2), Math.round((h - ch) / 2), cw, ch, 0, 0, cv.width, cv.height);
  return cv;
}
async function decodifica(sorgente) {
  const det = await preparaRilevatore();
  const codici = await det.detect(sorgente);
  return codici && codici.length ? codici[0] : null;
}
function formatiBarcode() { return FORMATI; }
async function avviaScanner() {
  const dlg = document.getElementById("dlg-scan");
  const video = document.getElementById("video");
  const stato = document.getElementById("stato-scan");
  try {
    await preparaRilevatore();
    stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 } },
    });
    video.srcObject = stream;
    await video.play();
    stato.textContent = "Inquadra il codice sul retro della scatola.";
    dlg.showModal();
    loopAttivo = true;
    requestAnimationFrame(loop);
  } catch (e) {
    document.getElementById("risultato").innerHTML =
      `<p class="vuoto">Fotocamera non disponibile (${e.message}). Serve HTTPS: usa "Da una foto"
       o la ricerca per titolo.</p>`;
  }
}
async function loop() {
  if (!loopAttivo) return;
  const video = document.getElementById("video");
  const stato = document.getElementById("stato-scan");
  let letto = null;
  try {
    letto = await decodifica(video);                                   // livello 2: frame intero
    if (!letto) {
      const ritaglio = ritagliaEIngrandisci(video, 1.6, 0.6);          // livello 3: ritaglio x1.6
      if (ritaglio) letto = await decodifica(ritaglio);
    }
  } catch (_) { /* frame non decodificabile: si riprova */ }
  if (letto) {
    const formato = letto.format || letto.formatString || "";
    chiudiScanner();
    risolviCodice(letto.rawValue != null ? letto.rawValue : letto.rawText, formato);
    return;
  }
  stato.textContent = "Cerco il codice… se è piccolo, usa «Da una foto» e ritaglia.";
  requestAnimationFrame(loop);
}
function chiudiScanner() {
  loopAttivo = false;
  if (stream) { stream.getTracks().forEach((t) => t.stop()); stream = null; }
  const dlg = document.getElementById("dlg-scan");
  if (dlg.open) dlg.close();
}
/* Il dialog si chiude anche con Escape e col gesto di sistema: senza questo, solo il
   pulsante fermava la fotocamera. Escape lasciava lo stream acceso e il loop riarmato
   a vuoto (~36 iterazioni/s), con «Cerco il codice…» ancora a schermo e la batteria
   che scende: in una giornata di fiera e' esattamente cio' che non deve succedere.
   L'evento `close` copre Escape, il gesto e qualunque altra via di chiusura. */
{
  const dlg = document.getElementById("dlg-scan");
  if (dlg) dlg.addEventListener("close", () => {
    if (loopAttivo) { loopAttivo = false;
      if (stream) { stream.getTracks().forEach((t) => t.stop()); stream = null; } }
  });
}

/* ---------- da una foto ---------- */
let immagineFoto = null;
function apriFoto(file) {
  const dlg = document.getElementById("dlg-foto");
  const cv = document.getElementById("canvas-foto");
  const img = new Image();
  img.onload = () => {
    immagineFoto = img;
    const scala = Math.min(1, 1600 / Math.max(img.naturalWidth, img.naturalHeight));
    cv.width = Math.round(img.naturalWidth * scala);
    cv.height = Math.round(img.naturalHeight * scala);
    cv.getContext("2d").drawImage(img, 0, 0, cv.width, cv.height);
    dlg.showModal();
  };
  img.onerror = () => {
    document.getElementById("risultato").innerHTML = `<p class="vuoto">Immagine non leggibile.</p>`;
  };
  img.src = URL.createObjectURL(file);
}
async function scansionaDaImmagine() {
  const cv = document.getElementById("canvas-foto");
  const box = document.getElementById("risultato");
  let letto = null;
  try {
    letto = await decodifica(cv);                                    // livello 5a: foto intera
    if (!letto) {
      const z = ritagliaEIngrandisci(cv, 3, 0.5);                     // livello 5b: centro x3
      if (z) letto = await decodifica(z);
    }
    if (!letto) {
      const z2 = ritagliaEIngrandisci(cv, 3, 1.0);                    // livello 5c: stessa foto x3
      if (z2) letto = await decodifica(z2);
    }
  } catch (e) {
    box.innerHTML = `<p class="vuoto">Lettura dalla foto non riuscita (${e.message}).</p>`;
    return;
  }
  document.getElementById("dlg-foto").close();
  if (!letto) {
    box.innerHTML = `<p class="vuoto">Nessun codice leggibile in questa foto. Prova a riprendere
      il codice più da vicino e dritto, oppure cerca il titolo.</p>`;
    document.getElementById("q").focus();
    return;
  }
  const formato = letto.format || letto.formatString || "";
  risolviCodice(letto.rawValue != null ? letto.rawValue : letto.rawText, formato);
}

/* ---------- riferimenti di prezzo: dati, non indicazioni ---------- */
/* La regola di questa sezione: ogni riga e' soggetto + valore + fonte + data.
   Nessun verbo all'imperativo, nessun aggettivo di giudizio, nessuna frase che
   dica all'utente cosa fare. Se una riga suona come un'indicazione su cosa fare,
   e' un errore. */
/* === riferimentiPrezzo: inizio (testato da tests/test_riferimenti.py) === */
/* I nomi tecnici degli script (deku_deals, cex_it, vinted_switch_deals) non si
   mostrano mai all'utente: la mappa li traduce in un'etichetta leggibile.
   `deku_deals` NON e' «l'eShop Nintendo»: era falso due volte, perche' e' un
   aggregatore di prezzi (non l'eShop) e il prezzo che alimenta qui e' il LISTINO
   CARTUCCIA, non quello digitale. L'utente leggeva «29,90 € eShop Nintendo» e
   concludeva che l'app gli mostrasse il prezzo digitale, mentre 29,90 e' il
   `listino_fisico` (il digitale e' 29,99). La parola «eShop» resta SOLO dove il
   numero e' davvero digitale (`listino eShop (edizione digitale)`). */
const ETICHETTE_FONTE = {
  deku_deals: "Deku Deals",
  cex_it: "CeX Italia",
  cex_uk: "CeX Regno Unito",
  vinted_switch_deals: "Vinted",
  "media dei listini": "media dei listini",
};
function fonteLeggibile(f) {
  /* Una fonte non mappata non deve rompere la resa: si mostra senza underscore. */
  return ETICHETTE_FONTE[f] || String(f || "").replace(/_/g, " ");
}

/* Due gruppi per DIREZIONE: chi vende chiede un prezzo, il negozio che ritira
   paga. Nessuna frase lo spiega: lo dice la parola «Ritiro» (nella riga) e il
   titolo del gruppo. Il vocabolario e' neutro: «Usato fra privati», non
   «Usato mediano» — «mediano» e' statistica e non appartiene al soggetto. */
const ETICHETTE_PREZZO = {
  minimo_negozio_oggi: "Minimo in offerta",
  usato_negozio: "Usato in negozio",
  usato_mediano: "Usato fra privati",
  permuta: "Ritiro in permuta",
  acquisto_contanti: "Ritiro in contanti",
};
/* I tipi che sono prezzi di RITIRO: il negozio paga l'utente, non viceversa. */
const TIPI_RITIRO = ["acquisto_contanti", "permuta"];

/* La REGIONE DELL'ETICHETTA: dove e' stampata la confezione, ricavata dal suffisso
   del `cart_id` (LA-H-<CODICE>-<REGIONE>). E' il codice che c'e' sulla scatola, in
   lettere grandi.
   IL SUFFISSO E' `EUR` PER L'UNIONE EUROPEA, NON PER L'ITALIA. E' il fraintendimento
   piu' probabile — l'utente ha chiesto «di quale edizione si tratta? Italiana?
   Spagnola?» — e va smentito con i nomi: `LA-H-XXXXX-EUR` copre l'UE **e l'Australia**
   (misurato: le uscite AUS hanno quasi sempre lo stesso cart_id delle EU), e le
   uscite di regione IT nella fonte sono **0**. Non esiste una scatola «italiana»
   distinta da una «spagnola»: esiste quella europea.
   Quindi si scrive la REGIONE, mai la nazionalita'. */
const REGIONI = {
  // I suffissi del `cart_id` (tre lettere: EUR / USA / JPN)
  EUR: "Unione Europea", USA: "Stati Uniti", JPN: "Giappone",
  // I codici di regione delle uscite (due o tre lettere: EU / US / JP / AUS / ...)
  EU: "Unione Europea", US: "Stati Uniti", JP: "Giappone", AUS: "Australia",
  KOR: "Corea del Sud", CHT: "Taiwan / Hong Kong", ASI: "Asia", CHN: "Cina",
  IT: "Italia",
};
/* Il suffisso del `cart_id` -> il nome della regione. I suffissi numerati (`EUR1`,
   `EUR2`, `EUR3`) sono varianti dello stesso dominio europeo — la fonte li usa per
   distinguere le uscite quando un codice ha piu' edizioni — e si leggono come `EUR`. */
function regioneNome(suffisso) {
  if (!suffisso) return "";
  const base = String(suffisso).replace(/[0-9]+$/, "");
  return REGIONI[base] || base;
}

function dataBreve(iso) {
  const p = String(iso || "").split("-");
  return p.length === 3 ? `${p[2]}/${p[1]}/${p[0]}` : String(iso || "");
}

/* I tipi di prezzo che si PAGANO per avere la cartuccia. Esclusi `permuta` e
   `acquisto_contanti`: quelli li paga il NEGOZIO a chi vende, non chi compra.
   Usare il minimo su TUTTE le statistiche darebbe un prezzo di RITIRO nel 50% dei
   casi (misurato: 752 giochi su 1497) — per Minecraft 11,00 € invece di 22,00. */
const TIPI_ACQUISTO = ["minimo_negozio_oggi", "usato_negozio", "usato_mediano"];
/* L'etichetta dice la NATURA del numero, e non mente sulla statistica: `usato_mediano`
   e' una MEDIANA, non un minimo, e si scrive «usato». */
/* L'etichetta e' CORTA perche' la riga e' stretta. In lista la colonna destra e' 100px:
   «usato in negozio» (16 caratteri) andava a capo e faceva crescere la voce da 65 a 99px
   (misurato a 320px), dimezzando lo spazio del titolo. La distinzione fra «in negozio» e
   «fra privati» resta nella SCHEDA, dove c'e' spazio per nominarla; in lista basta la
   natura del numero, che e' cio' che serve per decidere se aprirlo. */
const ETICHETTE_MINIMO = {
  minimo_negozio_oggi: "offerta",
  usato_negozio: "usato",
  usato_mediano: "usato",
};
function minimoAcquistabile(g) {
  /* Il minimo fra i prezzi d'ACQUISTO, con la sua natura. `null` quando non c'e':
     la riga non mostra una seconda cifra, e il vuoto non si disegna. */
  const cand = (g.statistiche || []).filter((s) => TIPI_ACQUISTO.indexOf(s.tipo) >= 0 && s.valore != null);
  if (!cand.length) return null;
  const m = cand.reduce((a, b) => (b.valore < a.valore ? b : a));
  return { valore: m.valore, valuta: m.valuta || "EUR", tipo: m.tipo,
           etichetta: ETICHETTE_MINIMO[m.tipo] || m.tipo, fonte: m.fonte || "",
           data_lettura: m.data_lettura || "" };
}

/* === scalaPrezzi: inizio (testato da tests/test_barra.py) === */
/* LA SCALA DEI RIFERIMENTI. Un asse in euro con i riferimenti del blocco (minimo, media,
   listino/massimo): la POSIZIONE e' il dato, e si legge quanto il listino sta sopra
   l'usato. NON e' un giudizio: nessun colore di stato, nessuna soglia "giusto/sbagliato".
   Un gradiente verde/giallo/rosso su un prezzo sarebbe un giudizio travestito da grafico
   (l'app vieta di emetterne, con tre test), ed e' la coppia peggiore per la deuteranopia —
   la lezione dei pallini dello storico, rimossi con DEC-1. Il codice
   del grafico e' FORMA + ETICHETTA, mai il solo colore: misurato, nessuna terna di tinte
   raggiunge 3:1 di contrasto a coppie (la migliore da 2,96). */
const PASSI_SCALA = [1, 2, 5];
const INTERVALLI_MAX_SCALA = 3;
/* Il margine, in per cento dell'asse, fra l'estremo e il bordo: senza, i segni e le
   etichette dei valori estremi toccano il bordo del riquadro. Vale sia per la ZONA sia per
   la larghezza del gruppo unito, cosi' le due regole parlano la stessa lingua —
   disallineare i due margini e' il difetto gia' pagato (etichette in per cento di un
   contenitore che non aveva il margine della barra). */
const PAD_SCALA = 4;
/* Sotto questa escursione RELATIVA la scala non nasce: uno zoom illimitato drammatizzerebbe
   82 centesimi rendendoli una voragine. E' la guardia contro lo zoom DISONESTO: la stessa
   logica della soglia in euro, applicata al rapporto invece che alla differenza. */
const RAPPORTO_MIN_SCALA = 1.15;
/* L'aria minima fra due etichette, in pixel. */
const MARGINE_SCALA = 6;
/* La barra e' larga cosi' a schermo 320px, il caso peggiore MISURATO nel DOM vivo:
   320 - 2*14 (padding di body) - 2*14 (margine della barra) = 264. La fusione decide sul
   testo in CARATTERI, quindi non dipende dalla larghezza; le misure del browser confermano
   le tre larghezze (264, 304, 334). */
const LARGHEZZA_SCALA = 264;

/* Il passo piu' fine della famiglia 1-2-5 che lascia al massimo N intervalli.
   `Math.floor` e NON `Math.ceil`: le tacche restano SOTTO il massimo. */
function passoScala(massimo) {
  if (!(massimo > 0)) return null;
  for (let k = 0; k < 12; k++) {
    for (let i = 0; i < PASSI_SCALA.length; i++) {
      const p = PASSI_SCALA[i] * Math.pow(10, k);
      if (Math.floor(massimo / p) <= INTERVALLI_MAX_SCALA) return p;
    }
  }
  return null;
}

/* DUE VALORI UGUALI SONO UN SEGNO SOLO. Il minimo e la media coincidono quando il blocco
   ha UNA sola fonte: disegnarli entrambi produce un segno doppio che si legge come un
   segno «piu' forte», cioe' un giudizio. Le etichette restano tutte nel riassunto: nessun
   numero si perde. */
function vociDistinte(voci) {
  const out = [];
  for (const x of voci || []) {
    if (!x || typeof x.valore !== "number" || !isFinite(x.valore) || x.valore <= 0) continue;
    if (out.some((y) => y.valore === x.valore && (y.valuta || "EUR") === (x.valuta || "EUR"))) continue;
    out.push(x);
  }
  return out;
}

/* La geometria della scala, o `null` quando non c'e' niente da disegnare. Torna `null` in
   QUATTRO casi, ognuno un fatto misurato, non una preferenza: (1) meno di due valori
   distinti; (2) VALUTE DIVERSE (la posizione di 40 EUR e di 30 GBP sulla stessa retta non
   e' confrontabile: mostrerebbe un ordine falso); (3) escursione sotto la soglia; (4)
   rapporto sotto RAPPORTO_MIN_SCALA. Nessun DOM qui dentro: si puo' eseguire con Node. */
function scalaZoom(voci, soglia) {
  const v = vociDistinte(voci);
  if (v.length < 2) return null;
  if (new Set(v.map((x) => x.valuta || "EUR")).size > 1) return null;
  const valori = v.map((x) => x.valore);
  const massimo = Math.max.apply(null, valori);
  const minimo = Math.min.apply(null, valori);
  if (massimo - minimo < soglia) return null;
  if (massimo / minimo < RAPPORTO_MIN_SCALA) return null;
  const passo = passoScala(massimo);
  if (passo == null) return null;
  const tacche = [];
  for (let i = 0; i * passo <= massimo; i++) tacche.push(Math.round(i * passo * 100) / 100);
  /* I valori dal PIU' ALTO al piu' basso, come le righe di `riferimentiPrezzo`: la stessa
     lettura in tutta la scheda. */
  return { minimo: minimo, massimo: massimo, passo: passo, tacche: tacche,
           voci: v.slice().sort((a, b) => b.valore - a.valore) };
}

/* LA DISPOSIZIONE DELLE ETICHETTE: la matematica del grafico, separata dal DOM e con il
   MISURATORE come parametro — cosi' si prova con Node, senza un browser. Misurato su 1.099
   blocchi reali per 3 larghezze (3.297 disposizioni): zero sbordamenti, zero intersezioni,
   mai piu' di due righe. Le invarianti sono quattro: (A) nessuna etichetta esce dalla barra;
   (B) due etichette sulla STESSA riga non si intersecano; (C) il testo unito non supera la
   barra; (D) ogni valore e' rappresentato una volta sola. */
function disponiEtichette(voci, barraW, misura) {
  const px = voci.map((v) => ({ nome: v.nome, valore: v.valore,
                                testo: v.nome + " " + eur(v.valore), x: v.x }))
                 .sort((a, b) => a.x - b.x);
  const gruppi = [];
  for (const v of px) {
    const g = gruppi[gruppi.length - 1];
    let fuso = false;
    if (g && g.voci.length < 2) {
      /* SI FONDE SOLO SE SERVIREBBE COMUNQUE UNA RIGA IN PIU': cioe' se le due etichette,
         lasciate separate, si toccherebbero. Senza questa condizione si fondeva tutto
         (misurato: 1.099 fusioni su 1.099, tutte le disposizioni su una riga), e un testo
         unito dove non serve e' solo piu' difficile da leggere. */
      const unito = g.testo.replace(/ €$/, "") + " · " + v.testo.replace(/ €$/, "") + " €";
      const w = misura(unito, true);
      const distanza = v.x - g.voci[0].x;
      const soglia = g.w / 2 + misura(v.testo, false) / 2 + MARGINE_SCALA;
      /* E si fonde solo se il testo unito CI STA: tre unite fanno il 117% della barra
         (misurato) e il blocco sfonderebbe. */
      if (distanza < soglia && w <= barraW - 2) {
        g.voci.push(v); g.testo = unito; g.w = w;
        g.centro = (g.voci[0].x + v.x) / 2; fuso = true;
      }
    }
    if (!fuso) gruppi.push({ voci: [v], testo: v.testo, w: misura(v.testo, false), centro: v.x });
  }
  /* L'ANCORAGGIO sposta l'etichetta quanto basta per stare dentro la barra. Misurato:
     centrate, le etichette d'estremo uscivano dal riquadro a 320px. L'etichetta ancorata
     ha `left` sul BORDO che si ancora, non sul centro: è il difetto pagato di recente. */
  for (const g of gruppi) {
    g.sx = g.centro - g.w / 2; g.dx = g.centro + g.w / 2;
    if (g.sx < 1) { g.sx = 1; g.dx = g.sx + g.w; g.anc = "sx"; }
    else if (g.dx > barraW - 1) { g.dx = barraW - 1; g.sx = g.dx - g.w; g.anc = "dx"; }
    else g.anc = "";
  }
  /* LE RIGHE si assegnano DOPO, per INTERSEZIONE e non per vicinanza: due etichette sono
     in conflitto solo se i loro rettangoli si sovrappongono davvero. */
  const righe = [];
  for (const g of gruppi) {
    let r = 0;
    while (righe[r] &&
           righe[r].some((o) => g.sx < o[1] + MARGINE_SCALA && o[0] < g.dx + MARGINE_SCALA)) r++;
    if (!righe[r]) righe[r] = [];
    righe[r].push([g.sx, g.dx]); g.riga = r;
  }
  return { gruppi: gruppi, righe: Math.max(1, righe.length), barraW: barraW };
}

/* LA SCALA, in HTML. Il misuratore e' una SPIA fuori schermo: si misura una volta per
   testo e si rimuove SEMPRE (try/finally) — una spia lasciata nel DOM e' un elemento
   invisibile che nessuno vede. La scala e' `aria-hidden` per la parte grafica; il testo che
   un lettore di schermo legge e' `.visivamente-nascosto`, che nomina ogni riferimento.
   La scala non e' mai l'unico posto dove vive un numero: le tre celle del riepilogo
   restano sotto. */
function barraPrezzi(voci, soglia) {
  const s = scalaZoom(voci, soglia);
  if (!s) return "";
  const larghezza = LARGHEZZA_SCALA;
  const pos = (valore) => PAD_SCALA + (100 - 2 * PAD_SCALA)
    * (valore - s.minimo) / (s.massimo - s.minimo);
  const spia = document.createElement("span");
  spia.className = "scala-misura";
  document.body.appendChild(spia);
  let d;
  try {
    const misura = (t, grassetto) => {
      spia.style.fontWeight = grassetto ? "600" : "400";
      spia.textContent = t;
      return spia.getBoundingClientRect().width;
    };
    const vociPx = s.voci.map((x) => ({ nome: x.etichetta, valore: x.valore,
                                        x: pos(x.valore) / 100 * larghezza }));
    d = disponiEtichette(vociPx, larghezza, misura);
  } finally { spia.remove(); }
  const etichette = d.gruppi.map((g) => {
    const left = g.anc === "sx" ? g.sx : (g.anc === "dx" ? g.dx : g.centro);
    const cls = "scala-eti" + (g.voci.length > 1 ? " unito" : "") + (g.anc ? " " + g.anc : "");
    /* `data-riga` NON e' decorazione: e' il dato che la verifica legge per giudicare le
       intersezioni «a parita' di riga». Dedurre la riga dalla vicinanza in pixel e' il
       difetto gia' pagato: due righe distanti 17px con testo alto 19px risultavano
       sovrapposte (527 falsi allarmi). */
    return `<span class="${cls}" data-riga="${g.riga}"`
      + ` style="left:${Math.round(1000 * left / larghezza) / 10}%`
      + `;bottom:${g.riga * 21}px">${g.testo}</span>`;
  }).join("");
  const segni = s.voci.map((x) => `<span class="scala-segno" style="left:${pos(x.valore)}%"></span>`).join("");
  /* LE TACCHE INTERNE NON DEVONO TOCCARSI. Misurato sulla scala dell'app VERA: con minimo
     38,00 e media 40,08 le due tacche interne distavano ~6px e i NUMERI si stampavano uno
     sopra l'altro («38,0040,08 €»), e l'estremo destro «59,99 €» usciva dal riquadro. Regola:
     una tacca il cui numero si sovrapporrebbe a quello PRECEDENTE perde il numero, non la
     tacca — il segno sul grafico resta, e il numero vive comunque nelle celle sotto e nel
     riassunto. Si conserva la tacca PIU' A SINISTRA (la prima), perche' e' quella che
     ancora la lettura al margine. */
  const interne = s.tacche.filter((t) => t > s.minimo && t < s.massimo);
  const LARGA = 42;   /* px: «123,45 €» a 13px, misurato */
  let ultimo = null;
  const tacche = interne.map((t) => {
    const px = pos(t) / 100 * larghezza;
    const num = ultimo != null && Math.abs(px - ultimo) < LARGA;
    if (!num) ultimo = px;
    return { px: px, testo: t, num: num };
  }).map((t) => `<span class="scala-tacca${t.num ? "" : " senza-numero"}"`
    + ` style="left:${t.px / larghezza * 100}%">${t.num ? "" : eur(t.testo)}</span>`).join("");
  /* GLI ESTREMI sono i due valori DELIMITANTI (minimo e massimo), non le due voci
     estreme: `first-of-type`/`last-of-type` NON funzionano quando i figli hanno classi
     diverse ma lo stesso tipo di elemento (è il difetto misurato), quindi l'ancoraggio si
     dichiara nel markup. */
  const estremi = [`<span class="scala-estremo scala-estremo-sx"`
    + ` style="left:${pos(s.minimo)}%">${eur(s.minimo)}</span>`,
    `<span class="scala-estremo scala-estremo-dx"`
    + ` style="left:${pos(s.massimo)}%">${eur(s.massimo)}</span>`].join("");
  const riassunto = s.voci.map((x) => `${x.etichetta} ${eur(x.valore)}`).join(", ");
  return `<div class="riferimenti-scala">
    <div class="scala-voci" style="height:${18 + (d.righe - 1) * 21}px">${etichette}</div>
    <div class="scala-barra" aria-hidden="true"><span class="scala-zona"
      style="left:${PAD_SCALA}%;right:${PAD_SCALA}%"></span>${segni}</div>
    <div class="scala-tacche" aria-hidden="true">${estremi}${tacche}</div>
    <span class="visivamente-nascosto">${riassunto}</span>
  </div>`;
}
/* === scalaPrezzi: fine === */

/* === riepilogoPrezzi: inizio (testato da tests/test_riepilogo.py) === */
/* IL RIEPILOGO A DUE BLOCCHI. Sostituisce la tabella per fonte con due blocchi
   direzionali: «Chiesti in negozio» (quanto paghi) e «Ritiro dal negozio» (quanto
   ti danno). I nomi degli store non si mostrano: l'utente vuole i numeri in fretta
   (richiesta esplicita), e le fonti restano verificabili nel dettaglio richiudibile.

   PERCHE' LA MEDIA E' PESATA PER TIPO. Le statistiche misurano cose diverse e non
   sono intercambiabili: `usato_negozio` e' un prezzo retail realmente pagato (il
   piu' solido), `minimo_negozio_oggi` e' un MINIMO su N offerte (sottostima),
   `usato_mediano` e' gia' una mediana di annunci privati (prezzo CHIESTO, non
   concluso). Il peso e' una scelta editoriale dichiarata, non una stima: per questo
   vive in una tabella esplicita e nel dettaglio ogni numero resta leggibile.

   PERCHE' `n` NON E' UN PESO. `n` conta unita' diverse — offerte eShop (Deku),
   copie in negozio (CeX), annunci privati (Vinted) — e vale 0 in 991 righe CeX:
   usarlo come peso azzererebbe osservazioni valide. Resta solo confidenza nel
   dettaglio ("su N offerte"), mai aggregato fra fonti.

   PERCHE' IL LISTINO E' FUORI DALLA MEDIA. E' un prezzo di LANCIO (chiesto, non
   pagato oggi) ed e' sempre >= del minimo d'acquisto (misurato: 0 casi sopra su
   1138): dentro la media la gonfierebbe verso il listino. Resta una cella a parte. */
const PESI_PREZZO = {
  /* Acquisto: il prezzo retail pagato pesa piu' del minimo e della mediana. */
  usato_negozio: 1.5,
  minimo_negozio_oggi: 1.0,
  usato_mediano: 1.0,
  /* Ritiro: il contante e' liquidita' immediata, la permuta e' credito (vale meno). */
  acquisto_contanti: 1.5,
  permuta: 1.0,
};
function mediaPesata(fonti) {
  /* Media pesata per tipo, con dedup sul VALORE: due fonti con lo stesso identico
     valore sono una informazione sola (misurato: minimo e listino coincidono in 701
     casi). Fra due pesi sullo stesso valore vince il maggiore. `null` senza valori.
     La somma e' in CENTESIMI INTERI: `Math.round(x*100)` addendo per addendo tiene
     l'arrotondamento del mezzo centesimo di `Math.round(somma*100)` (22,255 non e'
     rappresentabile e arrotonderebbe a 22,25). La chiave tiene il valore vero in un
     oggetto, non lo ricava da una stringa: `"|"` nei dati non puo' rompere lo split. */
  const perValore = new Map();
  for (const f of fonti) {
    const k = f.valuta + "|" + f.valore;
    const w = PESI_PREZZO[f.tipo] != null ? PESI_PREZZO[f.tipo] : 1;
    const cur = perValore.get(k);
    if (!cur) perValore.set(k, { valore: f.valore, w: w });
    else if (w > cur.w) cur.w = w;
  }
  if (!perValore.size) return null;
  let centesimi = 0, pesi = 0;
  for (const { valore, w } of perValore.values()) {
    centesimi += Math.round(valore * 100) * w;
    pesi += w;
  }
  return Math.round(centesimi / pesi) / 100;
}
function riepilogoPrezzi(g) {
  /* I due blocchi direzionali. `esiste` guarda le STATISTICHE: un gioco col solo
     listino non ha un prezzo d'acquisto pagato. Il listino e' comunque una cella. */
  const stat = (g.statistiche || []).filter((s) => s.valore != null);
  const acq = [], rit = [];
  for (const s of stat) {
    if (TIPI_ACQUISTO.indexOf(s.tipo) >= 0) acq.push(s);
    if (TIPI_RITIRO.indexOf(s.tipo) >= 0) rit.push(s);
  }
  const blocco = (voci, conMassimo) => {
    const fonti = voci.map((s) => ({
      tipo: s.tipo, etichetta: ETICHETTE_PREZZO[s.tipo] || String(s.tipo).replace(/_/g, " "),
      valore: s.valore, valuta: s.valuta || "EUR", n: s.n || 0,
      fonte: s.fonte || "", data_lettura: s.data_lettura || "",
    }));
    const valori = fonti.map((f) => f.valore);
    /* La valuta mista e' PER BLOCCO, non globale: un prezzo di ritiro in USD non deve
       azzerare la media d'acquisto, che e' in EUR. Se il blocco e' misto, min/max
       confronterebbero grandezze non omogenee: si sospendono TUTTI gli aggregati e
       restano le sole righe per fonte (con la loro valuta). Oggi 0 casi reali. */
    const miste = new Set(fonti.map((f) => f.valuta)).size > 1;
    return {
      esiste: fonti.length > 0,
      minimo: (valori.length && !miste) ? Math.min.apply(null, valori) : null,
      media: (valori.length && !miste) ? mediaPesata(fonti) : null,
      massimo: (conMassimo && valori.length && !miste) ? Math.max.apply(null, valori) : null,
      listino: null, listino_valuta: "EUR", listino_data: "",
      valuta: fonti.length ? fonti[0].valuta : "EUR",
      fonti, n_fonti: fonti.length,
      date: [...new Set(fonti.map((f) => f.data_lettura).filter(Boolean))].sort(),
      valute_miste: miste,
    };
  };
  const acquisto = blocco(acq, false);
  const vendita = blocco(rit, true);
  /* Il listino e' SOLO una cella del blocco acquisto: mai dentro la media, e
     `listino_digitale` non ne e' un sostituto (l'app e' solo versioni fisiche).
     Formulazione volutamente distinta da `mostraLista`: il test di mutazione di
     `test_cifra_di_testa.py` pretende che il suo frammento sia UNICO nel sorgente. */
  const fis = (g.listini || []).filter((l) => l.tipo === "listino_fisico")[0];
  if (fis) {
    acquisto.listino = fis.valore;
    acquisto.listino_valuta = fis.valuta || "EUR";
    acquisto.listino_data = fis.data_lettura || "";
    /* La data del listino entra nella riga di date del blocco: cosi' la cella
       «Listino» non resta senza il suo giorno quando il gioco ha il solo listino. */
    if (acquisto.listino_data) {
      acquisto.date = [...new Set(acquisto.date.concat(acquisto.listino_data))].sort();
    }
  }
  return { acquisto, vendita };
}
/* === riepilogoPrezzi: fine === */

function riferimentiPrezzo(g) {
  /* Restituisce le righe di riferimento di prezzo, dal valore piu' alto al piu'
     basso. Solo giochi con almeno un riferimento producono righe: se non c'e'
     nulla, si restituisce un elenco vuoto e la scheda lo dice in una riga. */
  const righe = [];
  if (g.ancora != null) {
    /* L'etichetta e la fonte della riga del listino: con un listino FISICO la riga
       e' quella della cartuccia (l'app e' solo versioni fisiche). Il campo che
       distingue e' `tipo`, non `fisico`. */
    const fisici = (g.listini || []).filter((l) => l.tipo === "listino_fisico");
    const date = (g.listini || []).map((l) => l.data_lettura).filter(Boolean).sort();
    righe.push({
      /* L'etichetta dice la NATURA del numero, mai il nome dello strumento che l'ha
         raccolto: «Listino cartuccia» per il prezzo della scatola, «Listino digitale»
         per quello dell'eShop. Un listino senza fisico e senza digitale e' un listino
         generico, e si dice «Listino». */
      etichetta: fisici.length ? "Listino cartuccia"
        : ((g.listini || []).some((l) => l.tipo === "listino_digitale") ? "Listino digitale" : "Listino"),
      valore: fisici.length ? fisici[0].valore : g.ancora,
      valuta: fisici.length ? (fisici[0].valuta || "EUR") : (g.ancora_valuta || "EUR"),
      fonte: fisici.length ? fonteLeggibile(fisici[0].fonte)
        : ((g.listini || []).length === 1 ? fonteLeggibile(g.listini[0].fonte) : "media dei listini"),
      data: date.length ? date[date.length - 1] : "",
      tipo: "listino",
    });
  }
  for (const s of (g.statistiche || [])) {
    if (s.valore == null || !ETICHETTE_PREZZO[s.tipo]) continue;
    righe.push({
      etichetta: ETICHETTE_PREZZO[s.tipo],
      valore: s.valore,
      valuta: s.valuta || "EUR",
      fonte: s.fonte || "",
      data: s.data_lettura || "",
      n: s.n || 0,
      tipo: s.tipo,
    });
  }
  /* Marca la direzione di ogni riga: serve all'interfaccia per raggruppare, non e'
     un giudizio. I prezzi di ritiro non possono finire in cima all'ordinamento. */
  for (const r of righe) r.ritiro = TIPI_RITIRO.indexOf(r.tipo) >= 0;
  /* Accorpa il minimo al listino quando dicono quasi la stessa cosa: sotto il 2%
     di distanza e' la stessa informazione ripetuta (su 695 giochi su 1144 i due
     valori sono IDENTICI), e l'utente ha chiesto di accorpare il piu' possibile
     lasciando un modo per leggere i dettagli. Sopra il 2% la differenza e' il dato
     interessante (1-2-Switch -24%) e resta una riga sua. Il minimo non si perde:
     viaggia in coda alla riga del listino, dove la scheda lo mostra. */
  const SOGLIA_ACCORPAMENTO = 0.02;
  const rigaListino = righe.find((r) => r.tipo === "listino");
  const rigaMinimo = righe.find((r) => r.tipo === "minimo_negozio_oggi");
  if (rigaListino && rigaMinimo && rigaListino.valore > 0
      && Math.abs(rigaMinimo.valore - rigaListino.valore) / rigaListino.valore < SOGLIA_ACCORPAMENTO) {
    rigaListino.minimo = rigaMinimo.valore;
    rigaListino.minimo_valuta = rigaMinimo.valuta || "EUR";
    rigaListino.n = rigaMinimo.n || 0;
    rigaListino.accorpato = true;
    righe.splice(righe.indexOf(rigaMinimo), 1);
  }
  return righe.sort((a, b) => b.valore - a.valore);
}
/* === riferimentiPrezzo: fine === */

/* ---------- avvio ---------- */
document.getElementById("btn-scanner").addEventListener("click", avviaScanner);
document.getElementById("btn-chiudi-scan").addEventListener("click", chiudiScanner);
document.getElementById("btn-foto").addEventListener("click", () => document.getElementById("file-foto").click());
document.getElementById("file-foto").addEventListener("change", (e) => {
  if (e.target.files && e.target.files[0]) apriFoto(e.target.files[0]);
});
document.getElementById("btn-leggi-foto").addEventListener("click", scansionaDaImmagine);
document.getElementById("btn-annulla-foto").addEventListener("click", () =>
  document.getElementById("dlg-foto").close());
document.getElementById("q").addEventListener("input", (e) => mostraLista(e.target.value));
/* la data che conta e' quella dei PREZZI, non quella di generazione del file:
   due date diverse confondono. E non basta la data dei listini: le righe di
   statistiche (CeX) sono piu' recenti, quindi la data massima va presa su TUTTE
   le fonti (dateGlobali). Con piu' di una data non si dice «prezzi del giorno X»:
   quella data sarebbe falsa per meta' delle righe mostrate. */
const _date = dateGlobali();
const dataPrezzi = (() => {
  if (!_date.length) return DATI.generato.slice(0, 10);
  const p = _date[_date.length - 1].split("-");
  return p.length === 3 ? `${p[2]}/${p[1]}/${p[0]}` : _date[_date.length - 1];
})();
const _dateDistinte = [...new Set(_date.map(dataBreve))];
document.getElementById("sottotitolo").textContent = _dateDistinte.length > 1
  ? `date più recenti: ${_dateDistinte.slice(-2).join(" · ")}`
  : `prezzi del ${dataPrezzi}`;
renderStorico();
if (location.protocol.startsWith("http") && "serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("sw.js").catch((e) => console.warn("sw non registrato:", e.message));
  });
}

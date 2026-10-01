const DATI = JSON.parse(document.getElementById("dati").textContent);
const GIOCHI = DATI.righe;
const ANCORE = DATI.ancore || {};
const TOLLERANZA = ANCORE.tolleranza != null ? ANCORE.tolleranza : 0.15;
const SOGLIA_EUR = ANCORE.soglia_eur != null ? ANCORE.soglia_eur : 5.0;
const FORMATI = ["ean_13", "ean_8", "upc_a", "upc_e", "qr_code"];
/* Il prezzo digitato APPARTIENE a un gioco, non alla sessione.
   Era globale e non si azzerava: confrontato un prezzo su una cartuccia, quel numero
   restava nel campo e veniva riportato sulla cartuccia successiva, dove l'app calcolava
   uno scarto su un prezzo che l'utente non aveva inserito li'. In fiera si confrontano
   piu' pezzi uno dopo l'altro: era il gesto piu' frequente a produrre un numero falso.
   Ora il prezzo e' legato all'IDENTITA' del gioco (`id`): cambiando gioco non lo segue.
   E la stessa identita' deve valere nel salvataggio dello storico, non solo
   nell'apertura: con `titolo_norm` il prezzo di Balatro per Switch 2 finiva sulla voce
   di Switch 1, perche' le due edizioni condividono il titolo normalizzato. */
let prezzoDigitato = null;
let prezzoDi = null;              /* a quale gioco appartiene prezzoDigitato */
/* il titolo normalizzato del gioco aperto: serve al confronto mentre si digita */
let giocoCorrente = null;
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

/* ---------- storico delle cartucce viste: solo sul telefono, mai in rete ---------- */
const CHIAVE_STORICO = "switch-prezzi:storico:v1";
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
    const v = JSON.parse(localStorage.getItem(CHIAVE_STORICO) || "[]");
    return Array.isArray(v) ? v : [];
  } catch (_) { return []; }
}
function scriviStorico(voci) {
  if (!CON_MEMORIA) return;
  try { localStorage.setItem(CHIAVE_STORICO, JSON.stringify(voci)); } catch (_) { /* pieno o vietato */ }
}
function registraStorico(g, prezzo) {
  /* La voce salva il prezzo DIGITATO (e l'ancora come ripiego): lo storico ricadeva
     su `eur(null)` — l'etichetta che sostituisce un valore mancante — su 2 voci su 12
     perche' salvava solo l'ancora, che puo' essere nulla. E salva lo scarto percentuale
     FIRMATO rispetto al riferimento usato — un dato, mai un giudizio. */
  if (!CON_MEMORIA || !g) return leggiStorico();
  const e = esitoStorico(g, prezzo);
  const voce = {
    id: g.id,
    titolo: g.titolo,
    piattaforma: g.piattaforma,
    ancora: g.ancora,
    prezzo: prezzo == null ? null : prezzo,
    scarto: e ? e.firmato : null,
    riferimento: e ? e.chi : "",
    quando: new Date().toISOString().slice(0, 10),
  };
  const voci = [voce].concat(leggiStorico().filter((x) => x.id !== g.id)).slice(0, MAX_STORICO);
  scriviStorico(voci);
  return voci;
}

/* ---------- esito dello storico: un numero e una forma, nessun colore da solo ---------- */
const ESITO_FORMA = { sopra: "\u25b2", sotto: "\u25bc", pari: "\u25cf" };
function esitoStorico(g, prezzo) {
  /* L'esito e' lo SCARTO PERCENTUALE FIRMATO rispetto al riferimento, piu' una
     FORMA che non dipende dal colore: tre colori a 10px sotto la luce forte di un
     negozio sono indistinguibili, e il verde/rosso e' la coppia peggiore per la
     deuteranopia. Il riferimento e' il listino; se manca, il piu' alto disponibile,
     nominato. `null` quando non c'e' nulla da confrontare: nessuna parola al posto
     di un numero. */
  if (!g || prezzo == null) return null;
  let rif = g.ancora;
  let chi = "listino";
  if (rif == null) {
    const r = riferimentiPrezzo(g);
    if (!r.length) return null;
    rif = r[0].valore;
    chi = r[0].etichetta.toLowerCase();
  }
  const c = confrontoPrezzo(prezzo, rif);
  if (!c) return null;
  const sopra = c.scarto_percento > 0;
  const verso = c.scarto_percento === 0 ? "pari" : (sopra ? "sopra" : "sotto");
  return {
    verso,
    forma: ESITO_FORMA[verso],
    segno: sopra ? "+" : (c.scarto_percento < 0 ? "\u2212" : ""),
    percento: Math.abs(c.scarto_percento),
    firmato: c.scarto_percento,
    chi,
  };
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
function risolviCodice(codiceGrezzo, formato, prezzo) {
  const r = normalizzaScansione(codiceGrezzo, formato);
  const box = document.getElementById("risultato");
  if (r.ean) {
    const g = giocoDaBarcode(r.ean);
    /* `prezzo` appartiene al gioco aperto PRIMA della scansione: passarlo al gioco
       trovato era un'altra via del difetto A1 (colava sulla cartuccia scansionata). */
    if (g) { renderRisultato(g); return { esito: "trovato", ean: r.ean, gioco: g }; }
    /* La copertura si conta sul DATASET, non si scrive a mano: una cifra fissa
       invecchia e diventa falsa (diceva ~470 su ~2000, misurato 919 su 2919). */
    const giochiConEan = GIOCHI.filter((x) => (x.barcode || []).length).length;
    box.innerHTML = `<p class="vuoto">EAN <strong>${r.ean}</strong> non è nel database.
      I barcode coprono ${giochiConEan} titoli su ${GIOCHI.length}: scrivi il titolo nella ricerca.</p>`;
    document.getElementById("q").value = "";
    mostraLista("");
    return { esito: "ean_ignoto", ean: r.ean };
  }
  if (r.formato === "qr_testo" && r.testo) {
    box.innerHTML = `<p class="vuoto">QR letto: <strong>${r.testo}</strong>. Non è un codice prodotto:
      cerco per titolo.</p>`;
    document.getElementById("q").value = r.testo;
    mostraLista(r.testo);
    return { esito: "qr_testo", testo: r.testo };
  }
  box.innerHTML = `<p class="vuoto">Codice non utilizzabile: ${r.motivo || "formato non riconosciuto"}.</p>`;
  return { esito: "non_usabile", motivo: r.motivo };
}

/* ---------- rendering ---------- */
function eur(v) { return v == null ? "non disponibile" : v.toFixed(2).replace(".", ",") + " €"; }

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
function importo(x) {
  const val = x.valore;
  if (val == null) return eur(null);
  const v = x.valuta || "EUR";
  if (v === "EUR") return eur(val);
  const numerico = val.toFixed(2).replace(".", ",");
  const c = CAMBI[v];
  if (!c || !c.tasso) return numerico + " " + v;
  const nota = `${numerico} ${v} · cambio ${c.tasso.toFixed(4).replace(".", ",")} del ${dataLettura({ data: c.data })}`;
  return `${eur(val * c.tasso)} <span class="cambio-importo">${nota}</span>`;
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

function bloccoConfronto(g, prezzo) {
  /* Il confronto col prezzo che si ha in mano: SOLO NUMERI e il nome del
     riferimento. Vive in #esito-prezzo e si aggiorna da solo mentre si digita, cosi'
     la scheda non viene ridisegnata e il campo non perde il fuoco.
     Il riferimento e' il listino; se manca (1771 giochi su 2911 non ce l'hanno) si
     usa il riferimento piu' alto disponibile e lo si NOMINA: un numero senza il suo
     metro non significa niente, e un campo che accetta il numero senza rispondere e'
     indistinguibile da un'app rotta. Senza alcun riferimento il blocco e' vuoto: la
     decisione D3 dice che il campo non si disegna affatto, mai un campo muto.
     Nessun giudizio: «+25% sul listino» da' il dato; un'etichetta di giudizio
     (il vecchio blocco, rimosso) direbbe cosa pensare. */
  if (prezzo == null) return "";
  let rif = g.ancora;
  let chi = "listino";
  let fonteRif = "";
  if (rif == null) {
    const r = riferimentiPrezzo(g);
    if (!r.length) return "";               /* niente da confrontare: il campo non si mostra */
    rif = r[0].valore;                      /* ordinati a ritroso: il piu' alto */
    chi = r[0].etichetta.toLowerCase();
    /* Il numero del riferimento va nominato CON la sua fonte (regola P5: mai un
       numero senza provenienza), e senza underscore. */
    fonteRif = r[0].fonte ? ` \u00b7 ${fonteLeggibile(r[0].fonte)}` : "";
  }
  const c = confrontoPrezzo(prezzo, rif);
  if (!c) return "";
  const sopra = c.scarto_percento > 0;
  /* Il meno tipografico (U+2212), calcolato UNA volta: percentuale ed euro devono
     portare lo stesso segno, o due convenzioni opposte nella stessa riga fanno
     leggere il numero al contrario. */
  const segno = sopra ? "+" : (c.scarto_percento < 0 ? "\u2212" : "");
  const classe = Math.abs(c.scarto_percento) < 1 ? "pari" : sopra ? "sopra" : "sotto";
  /* Il riferimento si nomina UNA volta, nella riga dello scarto in euro, dove porta
     anche il suo valore: prima compariva due volte («−25% su listino» e poi «sul
     listino di 59,99 €»), cioe' tre volte lo stesso fatto contando la cifra grande. */
  const delta = c.scarto_percento === 0
    ? "uguale al riferimento"
    : `${segno}${Math.abs(c.scarto_percento)}%`;
  /* La magnitudine dello scarto in euro si ricava dal suo segno: qui NON si usa
     Math.abs, che cancellava il meno e faceva leggere «9,90 € sul listino» per
     20,00 € su un listino di 29,90 €. */
  /* UNA SOLA VOLTA IL FATTO. Prima la stessa informazione compariva tre volte —
     «45,00 € · −25% su listino · −14,99 € sul listino di 59,99 €» — dove il
     riferimento (59,99) e lo scarto (−25%) erano gia' detti. Ora si mostra lo SCARTO
     IN EURO, che e' la forma piu' concreta in negozio, e il riferimento si nomina
     UNA volta con la sua fonte. La percentuale resta nel delta sopra. */
  const scartoEuro = c.scarto_euro < 0 ? -c.scarto_euro : c.scarto_euro;
  const rigaEuro = c.scarto_percento === 0 ? "" :
    `<span class="meta">${segno}${eur(scartoEuro)} rispetto al ${chi} di ${eur(rif)}${fonteRif}</span>`;
  return `
    <div class="confronto-riga ${classe}">
      <span class="etichetta">Il prezzo che hai in mano</span>
      <div class="numeri">
        <strong>${eur(prezzo)}</strong>
        <span class="delta">${delta}</span>
      </div>
      ${rigaEuro}
    </div>`;
}

function chiudiScheda() {
  /* Svuota la scheda e rimette la lista dei risultati, con la query che e' ancora
     nel campo di ricerca. Nessuno stato salvato: il campo e' gia' la fonte.
     Serve a non rendere irraggiungibili i risultati: la scheda arriva a ~975px
     con uno schermo alto 844px, e la lista resta sotto il bordo. */
  document.getElementById("risultato").innerHTML = "";
  const q = document.getElementById("q").value;
  if (q) mostraLista(q);
  document.getElementById("q").focus();
}

function renderRisultato(g, prezzo, registra) {
  const box = document.getElementById("risultato");
  if (!g) {
    box.innerHTML = `<p class="vuoto">Nessun gioco trovato. Prova con un pezzo del titolo
      o leggi il codice dal retro della scatola.</p>`;
    return;
  }
  /* L'IDENTITA' E' `id`, NON `titolo_norm`. Con titolo_norm la guardia non chiudeva il
     difetto: due EDIZIONI dello stesso gioco (Balatro per Switch 1 e per Switch 2)
     condividono il titolo normalizzato — 60 gruppi nel catalogo — e il prezzo di una
     colava sull'altra, che lo presentava come un confronto valido.
     E le PROVENIENZE vanno distinte, perche' i gesti sono due e opposti:
       - `prezzo === undefined`  -> l'utente ha APERTO una riga. Se e' lo STESSO gioco
         (riaperto dallo storico) il prezzo e' un dato di quel gioco e si conserva;
         se e' un gioco diverso, si azzera: e' il difetto A1.
       - `prezzo === null`       -> l'utente ha SVUOTATO il campo: azzeramento voluto.
       - altrimenti              -> un prezzo passato dal chiamante per QUEL gioco.
     Prima si azzera, poi si adotta: adottare prima aggira la guardia (verificato). */
  const stesso = (prezzoDi === g.id);
  if (!stesso) { prezzoDigitato = null; prezzoDi = g.id; }
  if (prezzo !== undefined && prezzo !== null) prezzoDigitato = prezzo;
  giocoCorrente = g.id;
  const p = prezzoDigitato;
  const mn = minimoNegozio(g);
  const righe = riferimentiPrezzo(g);
  const note = [];
  if (g.ancora_incerta) note.push("i listini divergono molto: riferimento poco affidabile.");
  /* Ordine deciso nella revisione UI/UX: prima QUALE gioco e', poi il prezzo,
     poi il campo di confronto, e i dettagli restano richiudibili. */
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
      <div id="esito-prezzo">${bloccoConfronto(g, p)}</div>
      ${(g.ancora != null || righe.length) ? `
      <div class="confronta">
        <label for="prezzo">Hai un prezzo in mano? Confronta…</label>
        <input id="prezzo" type="number" inputmode="decimal" step="0.01" min="0"
               placeholder="€" aria-label="Prezzo in negozio"
               value="${p == null ? "" : p}">
      </div>` : ""}

      <div class="riferimenti">
        <span class="etichetta">Riferimenti di prezzo</span>
        ${righe.length ? (() => {
          /* Una data sola per gruppo, non ripetuta su cinque righe. Se una riga ha
             una data diversa dal suo gruppo resta visibile sulla riga: e' li' che
             la differenza e' il dato. */
          const chiesti = righe.filter((r) => !r.ritiro);
          const ritiri = righe.filter((r) => r.ritiro);
          const gruppo = (titolo, voci) => {
            if (!voci.length) return "";
            const date = [...new Set(voci.map((r) => r.data).filter(Boolean))].sort();
            const comune = date[date.length - 1] || "";
            return `
            <h3 class="gruppo">${titolo}</h3>
            <p class="date-gruppo">${date.map(dataBreve).join(" \u00b7 ")}</p>
            <ul class="prezzi">${voci.map((r) => `
              <li${r.tipo === "minimo_negozio_oggi" ? ' class="minimo"' : ""}>
                <span class="lato">${r.etichetta}
                  <span class="meta">${fonteLeggibile(r.fonte)}${r.data && r.data !== comune ? " \u00b7 " + dataBreve(r.data) : ""}</span>
                  ${r.minimo != null ? `<span class="minimo-in-coda">minimo ${importo({ valore: r.minimo, valuta: r.minimo_valuta })}${r.n ? ` su ${r.n} offerte` : ""}</span>` : ""}</span>
                <strong>${importo(r)}</strong>
              </li>`).join("")}</ul>`;
          };
          return gruppo("Chiesti in negozio", chiesti) + gruppo("Ritiro dal negozio", ritiri);
        })() : `<p class="vuoto">Nessun prezzo di riferimento disponibile.${
          (g.barcode || []).length ? " Il codice a barre di questa scatola lo identifica." : ""
        } Prova a cercare il titolo: l'edizione puo' avere un'altra riga.</p>`}
        ${note.map((n) => `<div class="avviso">⚠ ${n}</div>`).join("")}
      </div>
      ${((g.listini || []).length + (g.statistiche || []).length) ? `<details>
        <summary>Listini e statistiche (${(g.listini || []).length + (g.statistiche || []).length})</summary>
        <h3>Listini</h3><ul class="prezzi">${bloccoListini(g)}</ul>
        <h3>Altre statistiche</h3><ul class="prezzi">${bloccoStatistiche(g)}</ul>
        ${g.note ? `<p class="nota">${g.note}</p>` : ""}
      </details>` : ""}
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
  if (registra !== false) renderStorico(registraStorico(g, p));
}

function dataLettura(s) {
  /* 2026-09-22 -> "letto il 22/09/2026". Un solo formato di data in tutta l'app. */
  if (!s || !s.data) return "";
  const p = String(s.data).split("-");
  return p.length === 3 ? `letto il ${p[2]}/${p[1]}/${p[0]}` : `letto il ${String(s.data)}`;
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
    /* La cifra e' il LISTINO (il prezzo che si paga per la cartuccia nuova): e' il
       metro che l'utente ha in mente in negozio. NON il minimo fra i riferimenti:
       il piu' basso e' "Acquisto contanti", cioe' quello che il negozio PAGA a te,
       e mostrarlo come cifra principale faceva leggere 11,00 € per Minecraft invece
       di 29,90 €. Se il listino manca si ripiega sul riferimento piu' alto fra
       quelli disponibili, che e' il prezzo piu' vicino a cio' che si paga. */
    /* La cifra di testa e' un LISTINO. Prima il ripiego era «il riferimento piu' alto»,
       che per 11 giochi con un solo listino digitale e' una STATISTICA di negozio: DARQ
       mostrava 31,90 € («Minimo in offerta» eShop) per un gioco il cui listino e' 24,99.
       Una statistica non e' il prezzo di listino, e come cifra di testa inganna.
       Ordine: ancora -> un listino (anche digitale, con la sua etichetta) -> il
       riferimento piu' alto. Il digitale e' un dato, e l'etichetta lo dichiara. */
    const r = riferimentiPrezzo(g);
    const list = (g.listini || []);
    let listino = g.ancora != null
      ? { valore: g.ancora, valuta: g.ancora_valuta || "EUR", fonte: fonteListino(g) }
      : (list.length
          ? { valore: (list.find((l) => l.tipo === "listino_fisico") || list[0]).valore,
              valuta: (list.find((l) => l.tipo === "listino_fisico") || list[0]).valuta || "EUR",
              fonte: (list.find((l) => l.tipo === "listino_fisico") || list[0]).fonte || "" }
          : (r.length ? r[0] : null));
    /* Quando il ripiego e' una STATISTICA di negozio (non un listino) l'etichetta lo
       dichiara. Prima la riga mostrava «12,00 € · CeX Italia» identica a un listino:
       un numero vero, ma di natura diversa, e il lettore veloce non poteva saperlo.
       Il titolo della riga e' l'unica parola che lo distingue, quindi c'e' sempre. */
    if (listino && !list.length && g.ancora == null && listino.tipo
        && listino.tipo !== "listino" && listino.etichetta) {
      listino = { valore: listino.valore, valuta: listino.valuta || "EUR",
                  fonte: listino.fonte, natura: listino.etichetta };
    }
    const coda = listino
      ? `<span class="cifra">${importo(listino)}<span class="fonte-mini">${
          listino.natura ? listino.natura : fonteLeggibile(listino.fonte)}</span></span>`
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
    return `<li><button type="button" data-i="${i}">
      <span class="riga-titolo">${testoTitolo}</span>
      <span class="plat-mini">${g.piattaforma === "nsw2" ? "S2" : "S1"}</span>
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
  lista.querySelectorAll("button").forEach((b) =>
    /* Nessun prezzo passato: `renderRisultato` tiene lo stato SOLO se e' lo stesso
       gioco, altrimenti azzera. Passare `prezzoCorrente()` era la via del difetto A1. */
    b.addEventListener("click", () => renderRisultato(res[Number(b.dataset.i)])));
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
function prezzoCorrente() {
  /* Il campo #prezzo vive DENTRO la scheda e non esiste prima di aprire un gioco.
     Leggerlo qui dal DOM darebbe un TypeError (null.value) e l'app morirebbe al
     primo clic sulla lista o al primo codice scansionato. Lo stato sopravvive al
     ridisegno della scheda, quindi e' l'unica cosa affidabile da leggere. */
  return prezzoDigitato;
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
      <span class="legenda-esito">scarto % su listino \u00b7 ▲ sopra \u00b7 ▼ sotto \u00b7 ● uguale</span>
      <button class="azzera" type="button" id="btn-azzera">azzera</button>
    </div>
    <ul>${v.map((x, i) => {
      /* La cella del prezzo mostra una CIFRA o niente: la parola lunga che `eur()`
         stampa su null e' un'etichetta dove serve un numero. Il prezzo digitato
         vince sull'ancora; se non c'e' ne' l'uno ne' l'altra la cella resta vuota. */
      const cifra = x.prezzo != null ? x.prezzo : (x.ancora != null ? x.ancora : null);
      /* Lo scarto salvato e' un numero firmato: il verso si ricalcola da esso, cosi'
         le voci vecchie (senza il campo) restano leggibili come «uguale». */
      const sc = x.scarto;
      const e = sc == null ? null
        : { verso: sc === 0 ? "pari" : (sc > 0 ? "sopra" : "sotto"),
            segno: sc > 0 ? "+" : (sc < 0 ? "\u2212" : ""),
            percento: Math.abs(sc), chi: x.riferimento || "listino" };
      /* Il riferimento si NOMINA e si MOSTRA: un confronto senza il suo termine di
         paragone non e' verificabile (nel blocco vivo il numero c'e'). */
      const rifTxt = x.ancora != null ? ` (${eur(x.ancora)})` : "";
      const esitoTesto = !e ? "" : (e.verso === "pari" ? "uguale" : `${e.segno}${e.percento}%${rifTxt}`);
      return `
      <li><button type="button" data-i="${i}">
        <span class="esito ${e ? e.verso : ""}">${e ? ESITO_FORMA[e.verso] : ""}</span>
        <span class="chi"><strong>${x.titolo}</strong>
          <span class="meta">${x.piattaforma === "nsw2" ? "Switch 2" : "Switch 1"} \u00b7 ${dataBreve(x.quando)}</span></span>
        <span class="destra"><span class="prezzo">${cifra == null ? "" : eur(cifra)}</span>
          <span class="esito ${e ? e.verso : ""}">${esitoTesto}${e && e.verso !== "pari" ? ` <span class="rispetto">su ${e.chi}</span>` : ""}</span></span>
      </button></li>`;
    }).join("")}</ul>`;
  box.querySelectorAll("ul button").forEach((b) => b.addEventListener("click", () => {
    const voce = v[Number(b.dataset.i)];
    const g = GIOCHI.find((x) => x.id === voce.id);
    /* registra=false: riaprire una voce non deve riscriverla e riordinarle tutte */
    /* `voce.prezzo` appartiene a QUELLA voce di storico: e' un dato, non uno stato.
       `prezzoCorrente()` invece appartiene al gioco aperto e passarlo a un altro gioco
       e' la stessa eredita' che causava il difetto. Se la voce non ha un prezzo, non
       se ne passa nessuno: il campo nasce vuoto. */
    if (g) renderRisultato(g, voce.prezzo != null ? voce.prezzo : undefined, false);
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
    risolviCodice(letto.rawValue != null ? letto.rawValue : letto.rawText, formato, prezzoCorrente());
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
  risolviCodice(letto.rawValue != null ? letto.rawValue : letto.rawText, formato, prezzoCorrente());
}

/* ---------- riferimenti di prezzo: dati, non indicazioni ---------- */
/* La regola di questa sezione: ogni riga e' soggetto + valore + fonte + data.
   Nessun verbo all'imperativo, nessun aggettivo di giudizio, nessuna frase che
   dica all'utente cosa fare. Se una riga suona come un'indicazione su cosa fare,
   e' un errore. */
/* === riferimentiPrezzo: inizio (testato da tests/test_riferimenti.py) === */
/* I nomi tecnici degli script (deku_deals, cex_it, vinted_switch_deals) non si
   mostrano mai all'utente: la mappa li traduce in un'etichetta leggibile. */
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
function fonteListino(g) {
  /* La fonte del listino, per la cifra nella lista dei risultati. Preferisce il
     listino FISICO (l'app e' solo cartucce); se manca, la prima fonte disponibile. */
  const lista = g.listini || [];
  const fis = lista.filter((l) => l.tipo === "listino_fisico");
  if (fis.length) return fis[0].fonte || "";
  return lista.length === 1 ? (lista[0].fonte || "") : "media dei listini";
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

function dataBreve(iso) {
  const p = String(iso || "").split("-");
  return p.length === 3 ? `${p[2]}/${p[1]}/${p[0]}` : String(iso || "");
}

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
      etichetta: fisici.length ? "Listino cartuccia" : "Listino",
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

/* === confrontoPrezzo: inizio === */
function confrontoPrezzo(prezzo, riferimento) {
  /* Il confronto fra il prezzo digitato e un riferimento. Restituisce NUMERI:
     la formulazione sta nell'interfaccia, e resta neutra. */
  if (prezzo == null || riferimento == null || riferimento <= 0) return null;
  return {
    scarto_euro: prezzo - riferimento,
    scarto_percento: Math.round((prezzo / riferimento - 1) * 100),
  };
}
/* === confrontoPrezzo: fine === */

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
/* #prezzo vive dentro la scheda, che viene ridisegnata a ogni apertura: si usa la
   delega su #risultato e si aggiorna SOLO il blocco del confronto, altrimenti il
   campo perderebbe il fuoco a ogni cifra digitata. */
document.getElementById("risultato").addEventListener("input", (e) => {
  if (!e.target || e.target.id !== "prezzo") return;
  const v = parseFloat(String(e.target.value).replace(",", "."));
  prezzoDigitato = Number.isFinite(v) ? v : null;
  const g = GIOCHI.find((x) => x.id === giocoCorrente);
  const esito = document.getElementById("esito-prezzo");
  if (g && esito) esito.innerHTML = bloccoConfronto(g, prezzoDigitato);
  /* La voce di storico va aggiornata QUI. Registrandola solo all'apertura salvava
     prezzo:null (il campo e' vuoto quando la scheda nasce): lo storico mostrava
     l'ancora al posto del prezzo digitato e lo scarto firmato non veniva mai scritto. */
  if (g) renderStorico(registraStorico(g, prezzoDigitato));
});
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

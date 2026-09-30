const DATI = JSON.parse(document.getElementById("dati").textContent);
const GIOCHI = DATI.righe;
const ANCORE = DATI.ancore || {};
const TOLLERANZA = ANCORE.tolleranza != null ? ANCORE.tolleranza : 0.15;
const SOGLIA_EUR = ANCORE.soglia_eur != null ? ANCORE.soglia_eur : 5.0;
const FORMATI = ["ean_13", "ean_8", "upc_a", "upc_e", "qr_code"];
const indicePerBarcode = new Map();
for (const g of GIOCHI) for (const e of (g.barcode || [])) indicePerBarcode.set(e, g);
const indicePerTitolo = new Map();
for (const g of GIOCHI) {
  if (!indicePerTitolo.has(g.titolo_norm)) indicePerTitolo.set(g.titolo_norm, []);
  indicePerTitolo.get(g.titolo_norm).push(g);
}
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
function verdetto(prezzo, ancora, ancoraIncerta, ancoraDispersione) {
  if (prezzo == null || ancora == null || ancora <= 0)
    return { codice: "dato_mancante", testo: "riferimento non disponibile", avviso: "" };
  const r = prezzo / ancora;
  const scarto = Math.abs(prezzo - ancora);
  const avviso = ancoraIncerta
    ? `i due listini divergono del ${Math.round((ancoraDispersione || 0) * 100)}%: riferimento poco affidabile`
    : "";
  const fuori = scarto >= SOGLIA_EUR;
  if (fuori && r > 1 + TOLLERANZA)
    return { codice: "sovrapprezzato", testo: `SOVRAPPREZZATO: +${Math.round((r - 1) * 100)}% rispetto alla media dei listini`, avviso };
  if (fuori && r < 1 - TOLLERANZA)
    return { codice: "affare", testo: `affare: -${Math.round((1 - r) * 100)}% rispetto alla media dei listini`, avviso };
  return { codice: "in_linea", testo: "in linea con la media dei listini", avviso };
}
function risolviCodice(codiceGrezzo, formato, prezzo) {
  const r = normalizzaScansione(codiceGrezzo, formato);
  const box = document.getElementById("risultato");
  if (r.ean) {
    const g = indicePerBarcode.get(r.ean);
    if (g) { renderRisultato(g, prezzo); return { esito: "trovato", ean: r.ean, gioco: g }; }
    box.innerHTML = `<p class="vuoto">EAN <strong>${r.ean}</strong> non è nel database.
      I barcode coprono ~470 titoli su ~2000: scrivi il titolo nella ricerca.</p>`;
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
function eur(v) { return v == null ? "non disponibile" : v.toFixed(2).replace(".", ",") + " €"; }
function bloccoListini(g) {
  return (g.listini || []).map((l) => `<li><span>${l.etichetta}</span><strong>${eur(l.valore)}</strong>
    <span class="meta">${l.fonte} · ${l.data_lettura}</span></li>`).join("");
}
function bloccoStatistiche(g) {
  const s = g.statistiche || [];
  if (!s.length) return `<li class="meta">nessuna statistica di distribuzione disponibile</li>`;
  return s.map((x) => `<li><span>${x.etichetta}</span><strong>${eur(x.valore)}</strong>
    <span class="meta">${x.fonte} · ${x.data_lettura}</span></li>`).join("");
}
function renderRisultato(g, prezzo) {
  const box = document.getElementById("risultato");
  if (!g) {
    box.innerHTML = `<p class="vuoto">Nessun gioco trovato. Prova con un pezzo del titolo
      o leggi il codice dal retro della scatola.</p>`;
    return;
  }
  const v = verdetto(prezzo, g.ancora, g.ancora_incerta, g.ancora_dispersione);
  const fonteAncora = g.ancora_n_listini === 1
    ? `media su 1 solo listino (${g.listini[0] ? g.listini[0].etichetta : "—"})`
    : `media di ${g.ancora_n_listini} listini`;
  box.innerHTML = `
    <article class="scheda ${v.codice}">
      ${g.boxart ? `<img src="${g.boxart}" alt="" loading="lazy" onerror="this.style.display='none'">` : ""}
      <div class="testi">
        <h2>${g.titolo}</h2>
        <p class="plat">${g.piattaforma === "nsw2" ? "Switch 2" : "Switch"}${g.cartuccia ? " · cartuccia" : ""}
          ${g.ancora_incerta ? " · riferimento incerto" : ""}</p>
        <p class="verdetto">${v.testo}</p>
        ${v.avviso ? `<p class="avviso">${v.avviso}</p>` : ""}
        <p class="rif">ancora: <strong>${eur(g.ancora)}</strong> — ${fonteAncora}</p>
        <h3>Listini</h3><ul class="prezzi">${bloccoListini(g)}</ul>
        <h3>Altre statistiche</h3><ul class="prezzi">${bloccoStatistiche(g)}</ul>
        ${g.note ? `<p class="nota">${g.note}</p>` : ""}
      </div>
    </article>`;
  box.scrollIntoView({ block: "start", behavior: "smooth" });
}
function cercaTitolo(q) {
  const n = q.toLowerCase().normalize("NFKD").replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, " ").trim();
  if (n.length < 2) return [];
  const out = [];
  for (const g of GIOCHI) if (g.titolo_norm.includes(n)) out.push(g);
  return out.slice(0, 60);
}
function mostraLista(q) {
  const lista = document.getElementById("lista");
  const res = cercaTitolo(q);
  lista.innerHTML = res.map((g, i) =>
    `<li><button type="button" data-i="${i}">${g.titolo}
      <span class="plat-mini">${g.piattaforma === "nsw2" ? "S2" : "S1"}</span></button></li>`).join("");
  lista.querySelectorAll("button").forEach((b) =>
    b.addEventListener("click", () => renderRisultato(res[Number(b.dataset.i)], prezzoCorrente())));
}
function prezzoCorrente() {
  const v = parseFloat(document.getElementById("prezzo").value.replace(",", "."));
  return Number.isFinite(v) ? v : null;
}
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
document.getElementById("prezzo").addEventListener("input", () => {
  const q = document.getElementById("q").value;
  if (q) mostraLista(q);
});
document.getElementById("sottotitolo").textContent =
  `${GIOCHI.length} giochi fisici · Switch 1 e 2 · ${Math.round(TOLLERANZA * 100)}% di tolleranza · dati al ${DATI.generato.slice(0, 10)}`;
if (location.protocol.startsWith("http") && "serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("sw.js").catch((e) => console.warn("sw non registrato:", e.message));
  });
}

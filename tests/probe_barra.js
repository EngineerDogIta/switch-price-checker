// tests/probe_barra.js — misura la scala sulla pagina VERA, a 320/360/390px, DUE volte.
// Regole CSS si ispezionano, il LAYOUT lo decide il browser. Il difetto da impedire e'
// quello gia' pagato tre volte: un elemento che sborda o si sovrappone a schermo stretto.
// E la misura si ripete due volte: se il secondo giro cambia i numeri, la disposizione non
// e' idempotente (era il difetto: 0 collisioni a 320px, 883 a 390px).
const http = require("http");
const { spawn } = require("child_process");
const net = require("net");
const path = require("path");
const BRAVE = "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser";
const APP = path.resolve(__dirname, "..", "app", "index.html");
/* IL FILE DELLE PORTE: la porta si SCEGLIE una volta per esecuzione e si scrive qui, cosi'
   le tre istanze di Brave (320/360/390) non collidono con se stesse ne' con i due probe
   fratelli che la suite lancia in serie. La collisione di `--remote-debugging-port` e' il
   difetto documentato dal progetto: «una misura su un'istanza browser stantia produce un
   difetto inventato». La cartella di lavoro e' unica per esecuzione e viene rimossa in coda. */
const DIR_LAVORO = "/tmp/prezzi-probe-barra-" + process.pid;
const FILE_PORTA = path.join(DIR_LAVORO, "porta");
const fs = require("fs");
let PORT = 0;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const get = (u) => new Promise((res, rej) =>
  http.get(u, (r) => { let d = ""; r.on("data", (c) => d += c); r.on("end", () => res(JSON.parse(d))); })
    .on("error", rej));

/* Una porta LIBERA, scelta dal sistema: nessun browser stantio la occupa, perche' non
   esiste finche' non la apriamo noi. */
function portaAperta() {
  return new Promise((res, rej) => {
    const s = net.createServer();
    s.on("error", rej);
    s.listen(0, "127.0.0.1", () => { const p = s.address().port; s.close(() => res(p)); });
  });
}

/* Il primo endpoint di debug utile: `/json/version` conferma che il browser e' VIVO e
   nostro, e `webSocketDebuggerUrl` e' la connessione al BROWSER (non a una pagina
   vecchia). Aspetta con un tetto, invece di un `sleep` fisso: su una macchina carica
   2500ms non bastano, e un endpoint morto significa misurare il nulla. */
async function browserPronto(porta, timeoutMs) {
  const t0 = Date.now();
  for (;;) {
    try { const v = await get(`http://127.0.0.1:${porta}/json/version`); if (v && v.webSocketDebuggerUrl) return v; }
    catch (_) { /* non ancora */ }
    if (Date.now() - t0 > timeoutMs) return null;
    await sleep(250);
  }
}

/* Una pagina NUOVA e vuota, poi si NAVIGA: cosi' si misura SEMPRE la pagina che abbiamo
   aperto noi, mai una scheda stantia rimasta da un'esecuzione precedente. */
async function paginaNuova(send, app) {
  const t = await send("Target.createTarget", { url: "about:blank" });
  const tId = t.targetId;
  const att = await send("Target.attachToTarget", { targetId: tId, flatten: true });
  const sess = att.sessionId;
  await send("Page.enable", {}, sess);
  await send("Runtime.enable", {}, sess);
  await send("Page.navigate", { url: app }, sess);
  await sleep(700);
  return { targetId: tId, sess: sess };
}

const CONTROLLA = `(() => {
  /* Le invarianti sul DOM vivo. Il conflitto si giudica sulla STESSA RIGA: la vicinanza in
     pixel confondeva due righe diverse che si sfiorano (527 falsi allarmi misurati). */
  const scale = [...document.querySelectorAll(".riferimenti-scala")];
  let fuori = 0, intersezioni = 0, pxFuori = 0, righeMax = 1, nomi = [];
  let taccheSovrapposte = 0, taccheTagliate = 0, taccheVisibili = 0;
  for (const sc of scale) {
    const barra = sc.querySelector(".scala-barra").getBoundingClientRect();
    const eti = [...sc.querySelectorAll(".scala-eti")];
    righeMax = Math.max(righeMax, Math.max(1, ...eti.map((e) => (parseInt(e.dataset.riga, 10) || 0) + 1)));
    for (const e of eti) {
      const b = e.getBoundingClientRect();
      if (b.left < barra.left - 0.5) { fuori++; pxFuori = Math.max(pxFuori, barra.left - b.left); }
      if (b.right > barra.right + 0.5) { fuori++; pxFuori = Math.max(pxFuori, b.right - barra.right); }
      nomi.push(e.textContent);
    }
    for (let i = 0; i < eti.length; i++) for (let j = i + 1; j < eti.length; j++) {
      const a = eti[i].getBoundingClientRect(), z = eti[j].getBoundingClientRect();
      if (eti[i].dataset.riga !== eti[j].dataset.riga) continue;
      if (z.left < a.right - 0.5 && a.left < z.right - 0.5) intersezioni++;
    }
    /* LA RIGA DELLE TACCHE. Il difetto che il probe NON vedeva (trovato guardando lo
       screenshot dell'app vera): due tacche interne vicine stampavano i numeri uno sopra
       l'altro («38,0040,08 €»), e l'estremo destro usciva dal riquadro. Le tacche senza
       numero hanno font-size 0: si misurano solo quelle CHE HANNO un numero. */
    const riga = sc.querySelector(".scala-tacche").getBoundingClientRect();
    const vis = [...sc.querySelectorAll(".scala-tacca, .scala-estremo")]
      .filter((e) => e.getBoundingClientRect().width > 0);
    taccheVisibili += vis.length;
    for (const e of vis) {
      const b = e.getBoundingClientRect();
      if (b.left < riga.left - 0.5 || b.right > riga.right + 0.5) taccheTagliate++;
    }
    for (let i = 1; i < vis.length; i++) {
      const a = vis[i - 1].getBoundingClientRect(), z = vis[i].getBoundingClientRect();
      if (z.left < a.right - 0.5) taccheSovrapposte++;
    }
  }
  const t = document.querySelector(".scala-eti");
  return { scale: scale.length, fuori, intersezioni, pxFuori: Math.round(pxFuori), righeMax,
           taccheSovrapposte, taccheTagliate, taccheVisibili,
           overflow: document.documentElement.scrollWidth - innerWidth,
           fontPx: t ? parseFloat(getComputedStyle(t).fontSize) : 0,
           aria: document.querySelectorAll('.riferimenti-scala [aria-hidden="true"]').length,
           nascosto: (document.querySelector(".riferimenti-scala .visivamente-nascosto") || {}).textContent || "",
           scheda: document.querySelectorAll(".scheda").length, nomi: nomi.slice(0, 12) };
})()`;

async function misura(larghezza, porta) {
  /* Cartella utente DEDICATA e unica per (esecuzione, larghezza): nessuna istanza
     riusa il profilo di un'altra, e il profilo muore con la cartella. */
  const profilo = path.join(DIR_LAVORO, "brave-" + larghezza);
  const brave = spawn(BRAVE, ["--headless=new", `--remote-debugging-port=${porta}`,
    `--user-data-dir=${profilo}`, "--no-first-run", "--disable-gpu",
    `--window-size=${larghezza},900`, "about:blank"], { stdio: "ignore" });
  const ver = await browserPronto(porta, 15000);
  if (!ver) { brave.kill("SIGKILL"); throw new Error("Brave non si e' aperto sulla porta " + porta); }
  /* Connessione alla RADICE del browser: da li' si apre una pagina nuova e si naviga. */
  const ws = new WebSocket(ver.webSocketDebuggerUrl);
  let id = 0; const pend = new Map();
  const send = (m, p = {}, sessionId) => new Promise((r) => {
    const i = ++id; pend.set(i, r);
    const msg = { id: i, method: m, params: p };
    if (sessionId) msg.sessionId = sessionId;
    ws.send(JSON.stringify(msg));
  });
  ws.addEventListener("message", (e) => {
    const d = JSON.parse(e.data);
    if (d.id && pend.has(d.id)) { pend.get(d.id)(d.result || {}); pend.delete(d.id); }
  });
  await new Promise((r) => ws.addEventListener("open", r));
  const pag = await paginaNuova(send, "file://" + APP);
  const ev = async (js) => (await send("Runtime.evaluate",
    { expression: js, returnByValue: true, awaitPromise: true }, pag.sess)).result.value;
  await send("Emulation.setDeviceMetricsOverride",
    { width: larghezza, height: 900, deviceScaleFactor: 2, mobile: true }, pag.sess);
  await sleep(200);
  /* Si cerca un gioco che di sicuro ha la scala: TRIANGLE STRATEGY (minimo 38,00 e media
     40,08 ravvicinati) e' il caso che l'utente ha segnalato, e il probe lo NOMINA. */
  await ev(`document.getElementById("q").value = "triangle";
            document.getElementById("q").dispatchEvent(new Event("input"));`);
  await sleep(300);
  const quanti = await ev(`(document.querySelectorAll("#lista button") || []).length`);
  let out = null;
  for (let i = 0; i < Math.min(quanti, 6) && !out; i++) {
    await ev(`document.querySelectorAll("#lista button")[${i}].click();`);
    await sleep(250);
    const r = await ev(CONTROLLA);
    if (r.scale > 0) out = r;
  }
  if (!out) out = await ev(CONTROLLA);
  /* SECONDO GIRO SULLO STESSO DOM: se i numeri cambiano, la disposizione non e' idempotente. */
  const bis = await ev(CONTROLLA);
  ws.close(); brave.kill("SIGKILL");
  try { fs.rmSync(profilo, { recursive: true, force: true }); } catch (_) { /* best effort */ }
  await sleep(300);
  return { primo: out, bis: bis };
}

(async () => {
  fs.mkdirSync(DIR_LAVORO, { recursive: true });
  PORT = await portaAperta();
  fs.writeFileSync(FILE_PORTA, String(PORT));
  let ko = 0;
  let usciti = 0;
  for (const w of [320, 360, 390]) {
    let r;
    try { r = await misura(w, PORT); }
    catch (e) { console.log(`  NO  ${w}px: ${e.message}`); ko++; continue; }
    const { primo: o, bis } = r;
    if (o.scale === 0 || o.scheda !== 1) {
      /* NIENTE MISURA: non e' un verde e non e' un rosso di layout. Dirlo come tale. */
      console.log(`  NO  ${w}px: nessuna scala sulla pagina (scheda=${o.scheda} scala=${o.scale})`);
      ko++; continue;
    }
    usciti++;
    const identico = JSON.stringify([o.fuori, o.intersezioni, o.righeMax, o.taccheSovrapposte]) ===
                     JSON.stringify([bis.fuori, bis.intersezioni, bis.righeMax, bis.taccheSovrapposte]);
    const esiti = {
      "la scheda e' aperta": o.scheda === 1,
      "la scala c'e'": o.scale > 0,
      "nessuna etichetta fuori dalla barra": o.fuori === 0,
      "nessuna etichetta sovrapposta sulla stessa riga": o.intersezioni === 0,
      "nessuna pagina che scorre di lato": o.overflow === 0,
      "mai piu' di due righe": o.righeMax <= 2,
      "la disposizione e' idempotente": identico,
      "etichette a 13px": o.fontPx >= 12.8,
      /* DUE aree per scala (barra + tacche); la barra puo' avvicendarsi su piu' schede
         aperte nella stessa pagina, quindi si conta per scala, non in assoluto. */
      "due aree aria-hidden per scala": o.aria === 2 * o.scale,
      "il riassunto nascosto ha del testo": o.nascosto.length > 0,
      /* Il difetto trovato guardando lo screenshot, non dal probe: i numeri delle tacche
         stampati uno sopra l'altro. Ora e' un controllo, cosi' non puo' tornare. */
      "nessun numero di tacca sovrapposto": o.taccheSovrapposte === 0,
      "nessun numero di tacca tagliato dal bordo": o.taccheTagliate === 0,
      "almeno due numeri di tacca": o.taccheVisibili >= 2,
    };
    for (const [k, v] of Object.entries(esiti)) {
      if (!v) ko++;
      console.log(`  ${v ? "OK  " : "NO  "} ${w}px: ${k}`);
    }
    console.log(`        scala=${o.scale} fuori=${o.fuori} intersezioni=${o.intersezioni} righe=${o.righeMax} pxFuori=${o.pxFuori} overflow=${o.overflow}`);
    console.log(`        tacche: visibili=${o.taccheVisibili} sovrapposte=${o.taccheSovrapposte} tagliate=${o.taccheTagliate}`);
    console.log(`        etichette: ${JSON.stringify(o.nomi)}`);
  }
  /* Il probe e' una MISURA: se non ha misurato niente, non e' un successo. */
  if (usciti === 0) { console.log("PROBE NON HA MISURATO NIENTE"); ko++; }
  console.log(ko === 0 ? "PROBE OK" : `PROBE: ${ko} problemi`);
  try { fs.rmSync(DIR_LAVORO, { recursive: true, force: true }); } catch (_) { /* best effort */ }
  process.exit(ko === 0 ? 0 : 1);
})();

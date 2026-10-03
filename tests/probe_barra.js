// tests/probe_barra.js — misura la scala sulla pagina VERA, a 320/360/390px, DUE volte.
// Regole CSS si ispezionano, il LAYOUT lo decide il browser. Il difetto da impedire e'
// quello gia' pagato tre volte: un elemento che sborda o si sovrappone a schermo stretto.
// E la misura si ripete due volte: se il secondo giro cambia i numeri, la disposizione non
// e' idempotente (era il difetto: 0 collisioni a 320px, 883 a 390px).
const http = require("http");
const { spawn } = require("child_process");
const path = require("path");
const BRAVE = "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser";
const APP = path.resolve(__dirname, "..", "app", "index.html");
const PORT = 9560 + (process.pid % 90);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const get = (u) => new Promise((res, rej) =>
  http.get(u, (r) => { let d = ""; r.on("data", (c) => d += c); r.on("end", () => res(JSON.parse(d))); })
    .on("error", rej));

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

async function misura(larghezza) {
  const brave = spawn(BRAVE, ["--headless=new", `--remote-debugging-port=${PORT}`,
    `--user-data-dir=/tmp/brave-scala-${process.pid}-${larghezza}`, "--no-first-run",
    "--disable-gpu", `--window-size=${larghezza},900`, `file://${APP}`], { stdio: "ignore" });
  await sleep(2500);
  const tabs = await get(`http://127.0.0.1:${PORT}/json`);
  const ws = new WebSocket(tabs.find((x) => x.type === "page").webSocketDebuggerUrl);
  let id = 0; const pend = new Map();
  const send = (m, p = {}) => new Promise((r) => {
    const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method: m, params: p }));
  });
  ws.addEventListener("message", (e) => {
    const d = JSON.parse(e.data);
    if (d.id && pend.has(d.id)) { pend.get(d.id)(d.result); pend.delete(d.id); }
  });
  await new Promise((r) => ws.addEventListener("open", r));
  await send("Runtime.enable");
  await send("Emulation.setDeviceMetricsOverride",
    { width: larghezza, height: 900, deviceScaleFactor: 2, mobile: true });
  const ev = async (js) => (await send("Runtime.evaluate",
    { expression: js, returnByValue: true, awaitPromise: true })).result.value;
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
  await sleep(300);
  return { primo: out, bis: bis };
}

(async () => {
  let ko = 0;
  for (const w of [320, 360, 390]) {
    const { primo: o, bis } = await misura(w);
    const identico = JSON.stringify([o.fuori, o.intersezioni, o.righeMax]) ===
                     JSON.stringify([bis.fuori, bis.intersezioni, bis.righeMax]);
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
         stampati uno sopra l'altro. Ora è un controllo, così non può tornare. */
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
  console.log(ko === 0 ? "PROBE OK" : `PROBE: ${ko} problemi`);
  process.exit(ko === 0 ? 0 : 1);
})();

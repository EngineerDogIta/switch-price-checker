// Misura reale: a 1200px la lista e il dettaglio sono DUE COLONNE; a 390px sono
// impilati. Non si guarda il CSS: si guardano i rettangoli che il browser calcola.
//
// Questo probe copre un buco DICHIARATO dei test statici: togliendo `segna(b)` dal
// listener del click, la suite resta verde. Qui si pretende che dopo il click ci sia
// ESATTAMENTE UNA riga marcata con aria-current.
const http = require("http");
const { spawn } = require("child_process");
const path = require("path");
const BRAVE = "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser";
const APP = path.resolve(__dirname, "..", "app", "index.html");
const PORT = 9477 + (process.pid % 50);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const get = (u) => new Promise((res, rej) =>
  http.get(u, (r) => { let d = ""; r.on("data", (c) => d += c); r.on("end", () => res(JSON.parse(d))); })
    .on("error", rej));

async function misura(larghezza, altezza) {
  const profilo = `/tmp/brave-desk-${process.pid}-${larghezza}`;
  const brave = spawn(BRAVE, ["--headless=new", `--remote-debugging-port=${PORT}`,
    `--user-data-dir=${profilo}`, "--no-first-run", "--disable-gpu",
    `--window-size=${larghezza},${altezza}`, `file://${APP}`], { stdio: "ignore" });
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
  const esprimi = async (js) => (await send("Runtime.evaluate",
    { expression: js, returnByValue: true, awaitPromise: true })).result.value;

  await esprimi(`document.getElementById("q").value = "mario";
                 document.getElementById("q").dispatchEvent(new Event("input"));`);
  await sleep(250);
  await esprimi(`document.querySelector("#lista button").click();`);
  await sleep(250);
  // NON si puo' restituire direttamente il DOMRect: le sue proprieta' stanno sul
  // prototipo e CDP con returnByValue le serializza come {}. Si copiano su un oggetto
  // letterale, che attraversa il confine come numeri veri.
  // La lista deve restare SOTTO IL CAMPO, non sotto la scheda: se la scheda (alta
  // ~900px) gonfia la riga 1 della griglia, la colonna sinistra finisce nella riga 2
  // e per vedere i risultati bisogna scorrere di ~870px. `lista.top < dett.bottom`
  // significa che la lista COMINCIA mentre la scheda e' ancora a schermo, cioe' le due
  // colonne stanno davvero una accanto all'altra.
  const out = await esprimi(`(() => {
    const r = (s) => { const b = document.querySelector(s).getBoundingClientRect();
                       return { left: b.left, right: b.right, top: b.top, bottom: b.bottom }; };
    return { lista: r("#lista"), dett: r("#risultato"), cerca: r("#cerca"),
             marcatii: document.querySelectorAll('#lista button[aria-current="true"]').length,
             n: document.querySelectorAll("#lista button").length };
  })()`);
  ws.close(); brave.kill("SIGKILL");
  await sleep(400);
  return out;
}

(async () => {
  const d = await misura(1200, 900);
  const m = await misura(390, 844);
  const esiti = {
    "1200: due colonne (lista a sinistra)": d.lista.right <= d.dett.left + 1,
    "1200: dettaglio allineato in alto": Math.abs(d.dett.top - d.cerca.top) < 24,
    "1200: una sola riga marcata": d.marcatii === 1,
    "1200: la lista ha righe": d.n > 0,
    // Il difetto della colonna sinistra vuota: la scheda alta gonfiava la riga 1 della
    // griglia e la lista finiva SOTTO la scheda (misurato: lista.top 918px contro
    // scheda.top 41px). La lista deve partire accanto al campo, non oltre la scheda.
    "1200: la lista parte sotto il campo, non sotto la scheda":
      d.lista.top <= d.cerca.bottom + 120,
    "1200: la lista comincia mentre la scheda e' a schermo":
      d.lista.top < d.dett.bottom,
    "390: impilati (dettaglio sopra la lista)": m.dett.bottom <= m.lista.top + 1,
  };
  let ko = 0;
  for (const [k, v] of Object.entries(esiti)) {
    if (!v) ko++;
    console.log(`  ${v ? "OK  " : "NO  "} ${k}`);
    if (k.startsWith("1200")) console.log(`        lista.right=${d.lista.right.toFixed(0)} dett.left=${d.dett.left.toFixed(0)} dett.top=${d.dett.top.toFixed(0)} cerca.top=${d.cerca.top.toFixed(0)}`);
    else console.log(`        dett.bottom=${m.dett.bottom.toFixed(0)} lista.top=${m.lista.top.toFixed(0)}`);
  }
  console.log(ko === 0 ? "PROBE OK" : `PROBE: ${ko} problemi`);
  process.exit(ko === 0 ? 0 : 1);
})();

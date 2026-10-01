// Misura del DISALLINEAMENTO fra gioco aperto nella scheda, riga marcata nella lista
// e voce dello storico. Read-only: apre la pagina, simula gesti, legge il DOM.
const http = require("http");
const { spawn } = require("child_process");
const path = require("path");
const BRAVE = "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser";
const APP = path.resolve(__dirname, "..", "app", "index.html");
const PORT = 9501 + (process.pid % 40);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const get = (u) => new Promise((res, rej) =>
  http.get(u, (r) => { let d = ""; r.on("data", (c) => d += c); r.on("end", () => res(JSON.parse(d))); })
    .on("error", rej));

(async () => {
  const brave = spawn(BRAVE, ["--headless=new", `--remote-debugging-port=${PORT}`,
    `--user-data-dir=/tmp/brave-disall-${process.pid}`, "--no-first-run", "--disable-gpu",
    "--window-size=1200,900", `file://${APP}`], { stdio: "ignore" });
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
  const ev = async (js) => (await send("Runtime.evaluate",
    { expression: js, returnByValue: true, awaitPromise: true })).result.value;

  const cerca = async (q) => { await ev(`document.getElementById("q").value=${JSON.stringify(q)};document.getElementById("q").dispatchEvent(new Event("input"));`); await sleep(300); };
  const stato = () => ev(`(() => {
    const marcata = document.querySelector('#lista button[aria-current="true"]');
    return {
      scheda: (document.querySelector("#risultato h2")||{}).textContent || "(nessuna scheda)",
      rigaMarcata: marcata ? marcata.querySelector(".riga-titolo").textContent.trim() : "(nessuno)",
      nMarcate: document.querySelectorAll('#lista button[aria-current="true"]').length,
      primoRisultato: (document.querySelector("#lista button .riga-titolo")||{}).textContent || "(nessuna lista)",
      nStorico: document.querySelectorAll("#storico ul button").length,
    };
  })()`);

  // CASO A: apro dalla lista, poi apro una voce DIVERSA dallo storico.
  // Due ricerche servono a popolare lo storico con DUE voci distinte.
  await cerca("mario");
  await ev(`document.querySelectorAll("#lista button")[0].click();`);
  await sleep(300);
  const a1 = await stato();
  await cerca("zelda");
  await ev(`document.querySelectorAll("#lista button")[0].click();`);
  await sleep(300);
  const a2 = await stato();
  // ora clicco la voce di storico del PRIMO gioco (Mario), mentre la lista mostra zelda
  const nSto = (await stato()).nStorico;
  const idxMario = await ev(`(() => { const b=[...document.querySelectorAll("#storico ul button")]; return b.findIndex(x=>/Mario Golf/.test(x.textContent)); })()`);
  await ev(`document.querySelectorAll("#storico ul button")[${'${idxMario}'}].click();`.replace("${idxMario}", String(idxMario)));
  await sleep(300);
  const a3 = await stato();

  // CASO B: scheda aperta, poi nuova ricerca
  await cerca("zelda");
  const b1 = await stato();

  ws.close(); brave.kill("SIGKILL");
  await sleep(300);

  const riga = (k, v) => console.log(`  ${k.padEnd(34)} ${v}`);
  console.log("== CASO A: lista -> storico ==");
  riga("A1 scheda (dopo click lista)", a1.scheda);
  riga("A1 riga marcata in lista", a1.rigaMarcata);
  riga("A2 scheda (2a ricerca, zelda)", a2.scheda);
  riga("A2 riga marcata in lista", a2.rigaMarcata);
  riga("A3 scheda (click voce storico Mario)", a3.scheda);
  riga("A3 riga marcata in lista", a3.rigaMarcata);
  riga("A3 righe marcate (n)", a3.nMarcate);
  riga("A3 lista mostra risultati di", "(zelda)");
  riga("DISALLINEATO?", a3.scheda !== a3.rigaMarcata ? "SI" : "no");
  console.log("== CASO B: scheda aperta -> nuova ricerca ==");
  riga("B primo risultato in lista", b1.primoRisultato);
  riga("B scheda ancora aperta", b1.scheda);
  riga("B righe marcate (n)", b1.nMarcate);
  riga("DISALLINEATO?", b1.scheda !== b1.primoRisultato && b1.scheda !== "(nessuna scheda)" ? "SI" : "no");
  process.exit(0);
})();

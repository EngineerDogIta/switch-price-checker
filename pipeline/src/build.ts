import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { leggiJson, scriviAtomico } from "./lib/io.js";
import { PayloadAppSchema } from "./schema/payload.js";

export interface OpzioniBuild {
  radiceRepo: string;
  percorsoPayload?: string;
  dirAppSorgente?: string;
  percorsoAppJs?: string;
  dirOut?: string;
}

export interface RisultatoBuild {
  dirOut: string;
  percorsoHtml: string;
  percorsoSw: string;
  cacheName: string;
  byteHtml: number;
  byteTotali: number;
  righe: number;
}

const ASSET_VENDOR = [
  "barcode-detector-polyfill.min.js",
  "zxing_reader.wasm",
  "icona-192.png",
  "icona-512.png",
] as const;

export function sostituisciObbligatorio(
  testo: string,
  pattern: string,
  valore: string,
  descrizione: string,
): string {
  if (!testo.includes(pattern)) {
    throw new Error(`segnaposto non trovato (${descrizione}): la sostituzione fallirebbe in silenzio`);
  }
  return testo.replace(pattern, () => valore);
}

/**
 * Calcola l'hash deterministico sui contenuti reali degli asset costruiti
 * per invalidare automaticamente la cache del Service Worker a ogni build diversa.
 */
export function calcolaHashAsset(contenutiOrdinati: Array<[string, Buffer]>): string {
  const hash = createHash("sha256");
  for (const [nome, buf] of contenutiOrdinati.sort((a, b) => a[0].localeCompare(b[0]))) {
    hash.update(nome);
    hash.update("\0");
    hash.update(buf);
    hash.update("\0");
  }
  return hash.digest("hex").slice(0, 8);
}

export function costruisciApp(opz: OpzioniBuild): RisultatoBuild {
  const radice = opz.radiceRepo;
  const percorsoPayload =
    opz.percorsoPayload ?? path.join(radice, "data", "v2", "catalogo.json");
  const dirApp = opz.dirAppSorgente ?? path.join(radice, "app");
  const percorsoTemplate = path.join(dirApp, "template.html");
  const percorsoAppJs =
    opz.percorsoAppJs ?? path.join(radice, "pipeline", "app", "app.js");
  const dirOut = opz.dirOut ?? path.join(radice, "dist");

  if (!fs.existsSync(percorsoPayload)) {
    throw new Error(`${percorsoPayload} assente: esegui prima 'esporta'`);
  }
  if (!fs.existsSync(percorsoTemplate)) {
    throw new Error(`${percorsoTemplate} assente`);
  }
  if (!fs.existsSync(percorsoAppJs)) {
    throw new Error(`${percorsoAppJs} assente`);
  }

  const cat = PayloadAppSchema.parse(leggiJson(percorsoPayload));
  const datiCompatti = JSON.stringify({
    generato: cat.generato,
    soglie: cat.soglie,
    cambi: cat.cambi,
    categorie: cat.categorie,
    righe: cat.righe,
  });
  if (datiCompatti.includes("</script>")) {
    throw new Error("il payload contiene '</script>': romperebbe l'HTML incorporato");
  }

  const tpl = fs.readFileSync(percorsoTemplate, "utf8");
  const htmlOut = sostituisciObbligatorio(tpl, "__DATI__", datiCompatti, "payload dati");

  fs.mkdirSync(path.join(dirOut, "vendor"), { recursive: true });
  const percorsoHtml = path.join(dirOut, "index.html");
  scriviAtomico(percorsoHtml, htmlOut);

  const daCopiare: Array<[string, string]> = [
    [percorsoAppJs, path.join(dirOut, "app.js")],
    [path.join(dirApp, "style.css"), path.join(dirOut, "style.css")],
    [path.join(dirApp, "manifest.webmanifest"), path.join(dirOut, "manifest.webmanifest")],
  ];
  for (const [src, dst] of daCopiare) {
    scriviAtomico(dst, fs.readFileSync(src, "utf8"));
  }
  scriviAtomico(path.join(dirOut, ".nojekyll"), "");

  for (const v of ASSET_VENDOR) {
    const src = path.join(dirApp, "vendor", v);
    const dst = path.join(dirOut, "vendor", v);
    if (fs.existsSync(src)) {
      fs.copyFileSync(src, dst);
    }
  }

  // Raccoglie i byte degli asset serviti per il calcolo dell'hash cache SW e dei limiti Pages
  const bufferPerHash: Array<[string, Buffer]> = [];
  const fileServiti = [
    "index.html",
    "app.js",
    "style.css",
    "manifest.webmanifest",
    ...ASSET_VENDOR.map((v) => path.join("vendor", v)),
  ];
  let byteTotali = 0;
  for (const rel of fileServiti) {
    const full = path.join(dirOut, rel);
    if (!fs.existsSync(full)) continue;
    const buf = fs.readFileSync(full);
    byteTotali += buf.length;
    if (buf.length >= 100 * 1024 * 1024) {
      throw new Error(`${rel} supera 100 MiB (${buf.length} byte): GitHub Pages lo bloccherebbe`);
    }
    bufferPerHash.push([rel.replace(/\\/g, "/"), buf]);
  }
  if (byteTotali >= 1024 * 1024 * 1024) {
    throw new Error(`sito totale oltre 1 GB (${byteTotali} byte)`);
  }

  const hash8 = calcolaHashAsset(bufferPerHash);
  const cacheName = `switch-prezzi-${hash8}`;
  const swTemplate = fs.readFileSync(path.join(dirApp, "sw.js"), "utf8");
  const swOut = swTemplate.replace(/const CACHE = "[^"]+";/, `const CACHE = "${cacheName}";`);
  if (!swOut.includes(`const CACHE = "${cacheName}";`)) {
    throw new Error("impossibile aggiornare CACHE in sw.js");
  }
  const percorsoSw = path.join(dirOut, "sw.js");
  scriviAtomico(percorsoSw, swOut);

  console.log(
    `build v2 ok: ${Buffer.byteLength(htmlOut, "utf8").toLocaleString("en-US")} byte HTML, ` +
      `${cat.righe.length} righe, cache=${cacheName} (${(byteTotali / 1048576).toFixed(2)} MB) -> ${dirOut}`,
  );
  return {
    dirOut,
    percorsoHtml,
    percorsoSw,
    cacheName,
    byteHtml: Buffer.byteLength(htmlOut, "utf8"),
    byteTotali,
    righe: cat.righe.length,
  };
}

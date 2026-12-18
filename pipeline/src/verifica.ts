import fs from "node:fs";
import path from "node:path";
import { calcolaHashAsset } from "./build.js";
import { applicaCorrezioni } from "./correzioni.js";
import { generaJsonSchema } from "./esporta-json-schema.js";
import {
  elencaFileJsonRicorsivo,
  leggiCorrezioniGrezze,
  leggiGiochiShardedGrezzi,
  leggiJson,
} from "./lib/io.js";
import { bucketDi } from "./lib/normalizza.js";
import {
  trovaFrasiVietateNelTesto,
  trovaParoleVietateNelSorgente,
} from "./lib/vocabolario.js";
import {
  CorrezioneGiocoSchema,
  type Gioco,
  GiocoSchema,
  PayloadAppSchema,
  RiferimentiSchema,
  UsciteSenzaGiocoFileSchema,
} from "./schema/index.js";

export interface OpzioniVerifica {
  radiceRepo: string;
  dirV2?: string;
  dirOut?: string;
  percorsoAppJs?: string;
  percorsoTemplate?: string;
  dirSchema?: string;
  verificaSchemaSync?: boolean;
}

function fallisci(msg: string): never {
  throw new Error(`GATE FAIL: ${msg}`);
}

/** Verifica integrita' dei domini canonici, schema JSON, payload, artefatto HTML, WASM e vocabolario. */
export function eseguiVerifica(opz: OpzioniVerifica): {
  giochi: number;
  edizioni: number;
  righePayload: number;
  correzioni: number;
} {
  const radice = opz.radiceRepo;
  const dirV2 = opz.dirV2 ?? path.join(radice, "data", "v2");
  const dirOut = opz.dirOut ?? path.join(radice, "dist");
  const percorsoAppJs =
    opz.percorsoAppJs ?? path.join(radice, "pipeline", "app", "app.js");
  const percorsoTemplate =
    opz.percorsoTemplate ?? path.join(radice, "app", "template.html");
  const dirSchema = opz.dirSchema ?? path.join(radice, "schema");

  // 1. Verifica riferimenti.json
  const pathRif = path.join(dirV2, "riferimenti.json");
  if (!fs.existsSync(pathRif)) fallisci(`manca ${pathRif}`);
  const rifParsed = RiferimentiSchema.safeParse(leggiJson(pathRif));
  if (!rifParsed.success) fallisci(`riferimenti.json non valido: ${rifParsed.error.message}`);
  const rif = rifParsed.data;
  const fontiValide = new Set(Object.keys(rif.fonti));

  // 2. Verifica giochi sharded (data/v2/giochi/<bucket>/<id>.json)
  const dirGiochi = path.join(dirV2, "giochi");
  const filesGiochi = leggiGiochiShardedGrezzi(dirGiochi);
  const giochiValidi: Gioco[] = [];
  const idGiochi = new Set<string>();
  let totEdizioni = 0;

  for (const f of filesGiochi) {
    const parsed = GiocoSchema.safeParse(f.dato);
    if (!parsed.success) {
      fallisci(`${f.percorso}: schema gioco non valido: ${parsed.error.message}`);
    }
    const g = parsed.data;
    if (f.nomeFileSenzaEst !== g.id) {
      fallisci(`${f.percorso}: nome file '${f.nomeFileSenzaEst}' diverso da id '${g.id}'`);
    }
    if (f.bucketAtteso !== bucketDi(g.id)) {
      fallisci(`${f.percorso}: bucket '${f.bucketAtteso}' atteso '${bucketDi(g.id)}'`);
    }
    if (idGiochi.has(g.id)) {
      fallisci(`id gioco duplicato '${g.id}'`);
    }
    idGiochi.add(g.id);

    for (const ed of g.edizioni) {
      totEdizioni++;
      for (const p of ed.prezzi) {
        if (!fontiValide.has(p.fonte)) {
          fallisci(`${g.id}/${ed.id}: fonte prezzo sconosciuta '${p.fonte}'`);
        }
      }
      for (const u of ed.uscite) {
        if (!fontiValide.has(u.fonte)) {
          fallisci(`${g.id}/${ed.id}/${u.id}: fonte uscita sconosciuta '${u.fonte}'`);
        }
        for (const p of u.prezzi) {
          if (!fontiValide.has(p.fonte)) {
            fallisci(`${g.id}/${ed.id}/${u.id}: fonte prezzo sconosciuta '${p.fonte}'`);
          }
        }
      }
    }
    giochiValidi.push(g);
  }

  // 3. Verifica uscite_senza_gioco
  for (const p of elencaFileJsonRicorsivo(path.join(dirV2, "uscite_senza_gioco"))) {
    const parsed = UsciteSenzaGiocoFileSchema.safeParse(leggiJson(p));
    if (!parsed.success) {
      fallisci(`${p}: schema uscite_senza_gioco non valido: ${parsed.error.message}`);
    }
    for (const u of parsed.data.uscite) {
      if (!fontiValide.has(u.fonte)) {
        fallisci(`${p}: fonte sconosciuta '${u.fonte}'`);
      }
    }
  }

  // 4. Verifica correzioni manuali + fusione con giochi base
  const correzioni = leggiCorrezioniGrezze(path.join(dirV2, "correzioni"));
  for (const c of correzioni) {
    const parsed = CorrezioneGiocoSchema.safeParse(c.dato);
    if (!parsed.success) {
      fallisci(`${c.percorso}: schema correzione non valido: ${parsed.error.message}`);
    }
  }
  const giochiFusi = applicaCorrezioni(
    giochiValidi,
    correzioni.map((c) => c.dato),
  );
  const edizioniAttese = giochiFusi.reduce((acc, g) => acc + g.edizioni.length, 0);

  // 5. Verifica allineamento schema/*.schema.json
  if (opz.verificaSchemaSync !== false) {
    for (const def of generaJsonSchema()) {
      const p = path.join(dirSchema, def.nomeFile);
      if (!fs.existsSync(p)) fallisci(`manca ${p}: esegui 'npm run schema'`);
      const attuale = fs.readFileSync(p, "utf8");
      if (attuale !== def.contenuto) {
        fallisci(`${p} non allineato con gli schema Zod: esegui 'npm run schema'`);
      }
    }
  }

  // 6. Verifica payload data/v2/catalogo.json
  const pathCatalogo = path.join(dirV2, "catalogo.json");
  if (!fs.existsSync(pathCatalogo)) fallisci(`manca ${pathCatalogo}: esegui 'npm run esporta'`);
  const catParsed = PayloadAppSchema.safeParse(leggiJson(pathCatalogo));
  if (!catParsed.success) fallisci(`catalogo.json non valido: ${catParsed.error.message}`);
  const cat = catParsed.data;
  if (cat.righe.length !== edizioniAttese) {
    fallisci(
      `catalogo.json ha ${cat.righe.length} righe, ma dai domini fusi risultano ${edizioniAttese} edizioni`,
    );
  }
  for (const r of cat.righe) {
    for (const l of r.listini) {
      const v = trovaFrasiVietateNelTesto(l.etichetta);
      if (v.length) fallisci(`${r.id}: frase vietata in etichetta listino: ${v.join(", ")}`);
    }
    for (const s of r.statistiche) {
      const v = trovaFrasiVietateNelTesto(s.etichetta);
      if (v.length) fallisci(`${r.id}: frase vietata in etichetta statistica: ${v.join(", ")}`);
    }
  }

  // 7. Verifica artefatto costruito in dist/
  const pathHtml = path.join(dirOut, "index.html");
  if (!fs.existsSync(pathHtml)) fallisci(`manca ${pathHtml}: esegui 'npm run build'`);
  const html = fs.readFileSync(pathHtml, "utf8");
  const matchDati = /<script id="dati" type="application\/json">([\s\S]*?)<\/script>/.exec(html);
  if (!matchDati?.[1]) fallisci("HTML: blocco <script id=\"dati\"> mancante");
  const datiHtml = JSON.parse(matchDati[1]) as { righe?: unknown[] };
  if ((datiHtml.righe?.length ?? -1) !== cat.righe.length) {
    fallisci(
      `HTML: ${datiHtml.righe?.length ?? 0} righe incorporate, attese ${cat.righe.length}`,
    );
  }
  const iPoly = html.indexOf("barcode-detector-polyfill.min.js");
  const iApp = html.indexOf("app.js");
  if (iPoly === -1 || iApp === -1 || iPoly > iApp) {
    fallisci("HTML: il polyfill barcode non precede app.js");
  }
  if (/<script[^>]+src=["']app\.js["'][^>]*type=["']module["']/.test(html)) {
    fallisci('HTML: app.js caricato come type="module" (si romperebbe su file://)');
  }

  // 8. Verifica vendor WASM locale
  const pathPolyfill = path.join(dirOut, "vendor", "barcode-detector-polyfill.min.js");
  const pathWasm = path.join(dirOut, "vendor", "zxing_reader.wasm");
  if (!fs.existsSync(pathPolyfill) || !fs.existsSync(pathWasm)) {
    fallisci("vendor assente in dist/vendor/");
  }
  const polySrc = fs.readFileSync(pathPolyfill, "utf8");
  if (!polySrc.includes("switch-price-checker: wasm locale")) {
    fallisci("vendor: manca il pin del percorso wasm locale");
  }
  if (!polySrc.includes("zxing_reader.wasm") || !polySrc.includes("prepareZXingModule")) {
    fallisci("vendor: manca prepareZXingModule/zxing_reader.wasm nel pin");
  }
  const dimWasm = fs.statSync(pathWasm).size;
  if (dimWasm < 1_000_000) {
    fallisci(`vendor: zxing_reader.wasm troppo piccolo (${dimWasm} byte)`);
  }

  // 9. Verifica hash CACHE in dist/sw.js
  const pathSw = path.join(dirOut, "sw.js");
  if (!fs.existsSync(pathSw)) fallisci(`manca ${pathSw}`);
  const swSrc = fs.readFileSync(pathSw, "utf8");
  const mCache = /const CACHE = "switch-prezzi-([a-f0-9]{8})";/.exec(swSrc);
  if (!mCache?.[1]) fallisci("dist/sw.js senza hash CACHE auto-generato");
  const assetPerHash = [
    "index.html",
    "app.js",
    "style.css",
    "manifest.webmanifest",
    "vendor/barcode-detector-polyfill.min.js",
    "vendor/zxing_reader.wasm",
    "vendor/icona-192.png",
    "vendor/icona-512.png",
  ]
    .filter((rel) => fs.existsSync(path.join(dirOut, rel)))
    .map((rel): [string, Buffer] => [rel, fs.readFileSync(path.join(dirOut, rel))]);
  const hashAtteso = calcolaHashAsset(assetPerHash);
  if (mCache[1] !== hashAtteso) {
    fallisci(`dist/sw.js CACHE (${mCache[1]}) non corrisponde agli asset (${hashAtteso})`);
  }

  // 10. Verifica vocabolario non giudicante su app.js e template.html
  const appJsSrc = fs.readFileSync(percorsoAppJs, "utf8");
  const vietateApp = trovaParoleVietateNelSorgente(appJsSrc);
  if (vietateApp.length > 0) {
    fallisci(`pipeline/app/app.js contiene parole vietate: ${vietateApp.join(", ")}`);
  }
  if (fs.existsSync(percorsoTemplate)) {
    const tplSrc = fs.readFileSync(percorsoTemplate, "utf8");
    const vietateTpl = trovaFrasiVietateNelTesto(tplSrc);
    if (vietateTpl.length > 0) {
      fallisci(`app/template.html contiene frasi vietate: ${vietateTpl.join(", ")}`);
    }
  }

  console.log(
    `GATE OK (${giochiValidi.length} giochi · ${totEdizioni} edizioni · ` +
      `${correzioni.length} correzioni · ${cat.righe.length} righe payload)`,
  );
  return {
    giochi: giochiValidi.length,
    edizioni: totEdizioni,
    righePayload: cat.righe.length,
    correzioni: correzioni.length,
  };
}

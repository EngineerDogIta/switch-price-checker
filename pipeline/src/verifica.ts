import fs from "node:fs";
import path from "node:path";
import { calcolaHashAsset } from "./build.js";
import { generaJsonSchema } from "./esporta-json-schema.js";
import {
  elencaFileJsonRicorsivo,
  leggiGiochiShardedGrezzi,
  leggiJson,
} from "./lib/io.js";
import { bucketDi } from "./lib/normalizza.js";
import {
  trovaFrasiVietateNelTesto,
  trovaParoleVietateNelSorgente,
} from "./lib/vocabolario.js";
import {
  type Gioco,
  GiocoSchema,
  PayloadAppSchema,
  RiferimentiSchema,
  UsciteSenzaGiocoFileSchema,
} from "./schema/index.js";

export interface OpzioniVerifica {
  radiceRepo: string;
  dirDati?: string;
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
} {
  const radice = opz.radiceRepo;
  const dirDati = opz.dirDati ?? path.join(radice, "data");
  const dirOut = opz.dirOut ?? path.join(radice, "dist");
  const percorsoAppJs =
    opz.percorsoAppJs ?? path.join(radice, "app", "app.js");
  const percorsoTemplate =
    opz.percorsoTemplate ?? path.join(radice, "app", "template.html");
  const dirSchema = opz.dirSchema ?? path.join(radice, "schema");

  // 1. Verifica riferimenti.json
  const pathRif = path.join(dirDati, "riferimenti.json");
  if (!fs.existsSync(pathRif)) fallisci(`manca ${pathRif}`);
  const rifParsed = RiferimentiSchema.safeParse(leggiJson(pathRif));
  if (!rifParsed.success) fallisci(`riferimenti.json non valido: ${rifParsed.error.message}`);
  const rif = rifParsed.data;
  if (rif.$schema !== undefined && rif.$schema !== "../schema/riferimenti.schema.json") {
    fallisci(`riferimenti.json: $schema '${rif.$schema}' atteso '../schema/riferimenti.schema.json'`);
  }
  const fontiValide = new Set(Object.keys(rif.fonti));

  // 2. Verifica giochi sharded (data/giochi/<bucket>/<id>.json)
  const dirGiochi = path.join(dirDati, "giochi");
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
    if (g.$schema !== undefined && g.$schema !== "../../../schema/gioco.schema.json") {
      fallisci(`${f.percorso}: $schema '${g.$schema}' atteso '../../../schema/gioco.schema.json'`);
    }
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
  for (const p of elencaFileJsonRicorsivo(path.join(dirDati, "uscite_senza_gioco"))) {
    const parsed = UsciteSenzaGiocoFileSchema.safeParse(leggiJson(p));
    if (!parsed.success) {
      fallisci(`${p}: schema uscite_senza_gioco non valido: ${parsed.error.message}`);
    }
    if (
      parsed.data.$schema !== undefined &&
      parsed.data.$schema !== "../../schema/uscite-senza-gioco.schema.json"
    ) {
      fallisci(
        `${p}: $schema '${parsed.data.$schema}' atteso '../../schema/uscite-senza-gioco.schema.json'`,
      );
    }
    const idUscite = new Set<string>();
    for (const u of parsed.data.uscite) {
      if (idUscite.has(u.id)) {
        fallisci(`${p}: id uscita duplicato '${u.id}'`);
      }
      idUscite.add(u.id);
      if (!fontiValide.has(u.fonte)) {
        fallisci(`${p}: fonte sconosciuta '${u.fonte}'`);
      }
    }
  }

  // 4. Verifica allineamento schema/*.schema.json e assenza di schema obsoleti
  if (opz.verificaSchemaSync !== false) {
    const definiti = generaJsonSchema();
    const attesi = new Set(definiti.map((d) => d.nomeFile));
    for (const def of definiti) {
      const p = path.join(dirSchema, def.nomeFile);
      if (!fs.existsSync(p)) fallisci(`manca ${p}: esegui 'npm run schema'`);
      const attuale = fs.readFileSync(p, "utf8");
      if (attuale !== def.contenuto) {
        fallisci(`${p} non allineato con gli schema Zod: esegui 'npm run schema'`);
      }
    }
    if (fs.existsSync(dirSchema)) {
      for (const file of fs.readdirSync(dirSchema)) {
        if (file.endsWith(".schema.json") && !attesi.has(file)) {
          fallisci(`${path.join(dirSchema, file)}: file schema obsoleto non previsto da Zod`);
        }
      }
    }
  }

  // 5. Verifica payload data/catalogo.json
  const pathCatalogo = path.join(dirDati, "catalogo.json");
  if (!fs.existsSync(pathCatalogo)) fallisci(`manca ${pathCatalogo}: esegui 'npm run esporta'`);
  const catParsed = PayloadAppSchema.safeParse(leggiJson(pathCatalogo));
  if (!catParsed.success) fallisci(`catalogo.json non valido: ${catParsed.error.message}`);
  const cat = catParsed.data;
  if (cat.righe.length !== totEdizioni) {
    fallisci(
      `catalogo.json ha ${cat.righe.length} righe, ma dai domini canonici risultano ${totEdizioni} edizioni`,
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
    fallisci(`app/app.js contiene parole vietate: ${vietateApp.join(", ")}`);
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
      `${cat.righe.length} righe payload)`,
  );
  return {
    giochi: giochiValidi.length,
    edizioni: totEdizioni,
    righePayload: cat.righe.length,
  };
}

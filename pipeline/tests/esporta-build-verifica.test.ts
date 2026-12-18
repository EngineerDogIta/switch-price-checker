import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { costruisciApp } from "../src/build.js";
import { costruisciPayload } from "../src/esporta.js";
import { RADICE_REPO } from "../src/esporta-json-schema.js";
import { leggiJson, scriviJsonCanonico } from "../src/lib/io.js";
import { senzaCommenti, trovaParoleVietateNelSorgente } from "../src/lib/vocabolario.js";
import { type Gioco, type Riferimenti, RiferimentiSchema } from "../src/schema/index.js";
import { eseguiVerifica } from "../src/verifica.js";

function caricaRiferimentiBase(): Riferimenti {
  return RiferimentiSchema.parse(
    leggiJson(path.join(RADICE_REPO, "data", "riferimenti.json")),
  );
}

function giocoMultiValuta(): Gioco {
  return {
    $schema: "../../../schema/gioco.schema.json",
    id: "metroid-prime-remastered",
    titolo: "Metroid Prime Remastered",
    titolo_norm: "metroid prime remastered",
    titoli_alt: [],
    editore: "Nintendo",
    edizioni: [
      {
        id: "nsw1-standard",
        piattaforma: "nsw1",
        edizione_limitata: false,
        tirature: [],
        codice_nintendo: "A8PUA",
        prezzi: [
          {
            tipo: "listino_fisico",
            valore: 39.99,
            valuta: "EUR",
            fonte: "manuale_prezzo",
            data_lettura: "2026-12-18",
          },
        ],
        uscite: [
          {
            id: "eu-standard",
            regione: "EU",
            cart_id: "LA-H-A8PUA-EUR",
            stato: "rilasciata",
            supporto: "cartuccia",
            barcode: ["0045496478759"],
            prezzi: [
              {
                tipo: "usato_negozio",
                valore: 32,
                valuta: "EUR",
                fonte: "cex_it",
                data_lettura: "2026-12-18",
              },
            ],
            fonte: "nswitch_db",
            data_lettura: "2026-12-18",
          },
          {
            id: "uk-standard",
            regione: "UK",
            stato: "rilasciata",
            supporto: "cartuccia",
            barcode: ["0045496478759"],
            prezzi: [
              {
                tipo: "usato_negozio",
                valore: 28,
                valuta: "GBP",
                fonte: "cex_uk",
                data_lettura: "2026-12-18",
              },
              {
                tipo: "acquisto_contanti",
                valore: 15,
                valuta: "GBP",
                fonte: "cex_uk",
                data_lettura: "2026-12-18",
              },
            ],
            fonte: "cex_uk",
            data_lettura: "2026-12-18",
          },
        ],
      },
    ],
  };
}

describe("Esportazione, build idempotente, gate e vocabolario", () => {
  it("esporta roll-up prezzi dando precedenza EUR su GBP per lo stesso tipo", () => {
    const rif = caricaRiferimentiBase();
    const payload = costruisciPayload([giocoMultiValuta()], rif, new Date("2026-12-18T10:00:00Z"));
    expect(payload.righe).toHaveLength(1);
    const r = payload.righe[0]!;
    // usato_negozio ha EUR (cex_it): scarta il GBP (cex_uk) sullo stesso tipo
    const usati = r.statistiche.filter((s) => s.tipo === "usato_negozio");
    expect(usati).toHaveLength(1);
    expect(usati[0]?.valuta).toBe("EUR");
    expect(usati[0]?.valore).toBe(32);
    // acquisto_contanti ha solo GBP (cex_uk): mantenuto con la sua valuta
    const contanti = r.statistiche.find((s) => s.tipo === "acquisto_contanti");
    expect(contanti?.valuta).toBe("GBP");
    expect(contanti?.valore).toBe(15);
  });

  it("build e' idempotente, supera eseguiVerifica e rifiuta $schema o SW manomessi", () => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "spc-build-"));
    try {
      const dirDati = path.join(tmp, "data");
      const dirOut = path.join(tmp, "dist");
      const rif = caricaRiferimentiBase();
      const gioco = giocoMultiValuta();
      scriviJsonCanonico(path.join(dirDati, "riferimenti.json"), rif);
      scriviJsonCanonico(path.join(dirDati, "giochi", "m", `${gioco.id}.json`), gioco);
      scriviJsonCanonico(path.join(dirDati, "uscite_senza_gioco", "uscite.json"), {
        $schema: "../../schema/uscite-senza-gioco.schema.json",
        uscite: [],
      });

      const payload = costruisciPayload([gioco], rif, new Date("2026-12-18T10:00:00Z"));
      scriviJsonCanonico(path.join(dirDati, "catalogo.json"), payload, 1);

      const b1 = costruisciApp({
        radiceRepo: RADICE_REPO,
        percorsoPayload: path.join(dirDati, "catalogo.json"),
        dirOut,
      });
      const h1Html = createHash("sha256").update(fs.readFileSync(b1.percorsoHtml)).digest("hex");
      const h1Sw = createHash("sha256").update(fs.readFileSync(b1.percorsoSw)).digest("hex");

      const b2 = costruisciApp({
        radiceRepo: RADICE_REPO,
        percorsoPayload: path.join(dirDati, "catalogo.json"),
        dirOut,
      });
      const h2Html = createHash("sha256").update(fs.readFileSync(b2.percorsoHtml)).digest("hex");
      const h2Sw = createHash("sha256").update(fs.readFileSync(b2.percorsoSw)).digest("hex");

      expect(h1Html).toBe(h2Html);
      expect(h1Sw).toBe(h2Sw);

      const esito = eseguiVerifica({ radiceRepo: RADICE_REPO, dirDati, dirOut });
      expect(esito.giochi).toBe(1);
      expect(esito.righePayload).toBe(1);

      // Verifica che una manomissione di dist/sw.js faccia fallire il gate
      const swOriginale = fs.readFileSync(b2.percorsoSw, "utf8");
      fs.writeFileSync(b2.percorsoSw, 'const CACHE = "switch-prezzi-00000000";\n', "utf8");
      expect(() => eseguiVerifica({ radiceRepo: RADICE_REPO, dirDati, dirOut })).toThrow(/GATE FAIL/);
      fs.writeFileSync(b2.percorsoSw, swOriginale, "utf8");

      // Verifica che un percorso $schema errato faccia fallire il gate
      const giocoSchemaErrato = { ...gioco, $schema: "../../../../schema/gioco.schema.json" };
      scriviJsonCanonico(path.join(dirDati, "giochi", "m", `${gioco.id}.json`), giocoSchemaErrato);
      expect(() => eseguiVerifica({ radiceRepo: RADICE_REPO, dirDati, dirOut })).toThrow(/GATE FAIL/);
    } finally {
      fs.rmSync(tmp, { recursive: true, force: true });
    }
  });

  it("rifiuta payload contenenti '</script>'", () => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "spc-xss-"));
    try {
      const cat = {
        generato: "2026-12-18T10:00:00",
        data_lettura: "2026-12-18",
        soglie: { soglia_eur: 5, soglia_dispersione: 0.2, min_comparabili_usato: 3 },
        cambi: {},
        categorie: [],
        righe: [
          {
            id: "x__nsw1",
            id_gioco: "x",
            id_edizione: "nsw1",
            titolo: "</script><script>alert(1)",
            titolo_norm: "x",
            piattaforma: "nsw1",
            cartuccia: true,
            publisher: "",
            data_uscita: "",
            boxart: null,
            barcode: [],
            listini: [],
            statistiche: [],
            listino_incerto: false,
            note: "",
            cart_id: null,
            codice_gioco: null,
            numero_catalogo: null,
            edizione: null,
            edizione_limitata: false,
            regione_edizione: null,
            tirature: [],
            regione_cartuccia: null,
            uscite_regionali: [],
            caratteristiche: [],
          },
        ],
      };
      const pathCat = path.join(tmp, "catalogo.json");
      fs.writeFileSync(pathCat, JSON.stringify(cat), "utf8");
      expect(() =>
        costruisciApp({
          radiceRepo: RADICE_REPO,
          percorsoPayload: pathCat,
          dirOut: path.join(tmp, "dist"),
        }),
      ).toThrow(/<\/script>/);
    } finally {
      fs.rmSync(tmp, { recursive: true, force: true });
    }
  });

  it("app/app.js rispetta il vocabolario non giudicante e senzaCommenti preserva template annidati", () => {
    const js = fs.readFileSync(path.join(RADICE_REPO, "app", "app.js"), "utf8");
    expect(trovaParoleVietateNelSorgente(js)).toEqual([]);
    const campione = "const a = `ciao ${x ? `<b>// non commento</b>` : ''}`;\n// commento con conviene\nconst b = 1;";
    const pulito = senzaCommenti(campione);
    expect(pulito).toContain("// non commento");
    expect(pulito).not.toContain("conviene");
  });

  it("dist/sw.js dichiara asset esistenti, strategia network-first su HTML e cache resiliente", () => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "spc-sw-"));
    try {
      const dirDati = path.join(tmp, "data");
      const dirOut = path.join(tmp, "dist");
      const rif = caricaRiferimentiBase();
      const gioco = giocoMultiValuta();
      const payload = costruisciPayload([gioco], rif, new Date("2026-12-18T10:00:00Z"));
      scriviJsonCanonico(path.join(dirDati, "catalogo.json"), payload, 1);

      const built = costruisciApp({
        radiceRepo: RADICE_REPO,
        percorsoPayload: path.join(dirDati, "catalogo.json"),
        dirOut,
      });

      const swSrc = fs.readFileSync(built.percorsoSw, "utf8");
      expect(trovaParoleVietateNelSorgente(swSrc)).toEqual([]);
      expect(swSrc).toContain("./vendor/icona-512.png");
      expect(swSrc).toContain("Promise.allSettled");
      expect(swSrc).toContain('e.request.mode === "navigate"');
      expect(swSrc).toContain("fetch(e.request)");
      expect(swSrc).toContain(".catch(() =>");

      const dichiarati = [...new Set(swSrc.match(/"\.\/[^"]*"/g) ?? [])].map((lit) =>
        lit.slice(1, -1),
      );
      expect(dichiarati.length).toBeGreaterThanOrEqual(8);
      for (const entry of dichiarati) {
        const rel = entry === "./" ? "index.html" : entry.slice(2);
        expect(fs.existsSync(path.join(dirOut, rel)), `asset SW mancante in dist/: ${entry}`).toBe(
          true,
        );
      }
    } finally {
      fs.rmSync(tmp, { recursive: true, force: true });
    }
  });
});

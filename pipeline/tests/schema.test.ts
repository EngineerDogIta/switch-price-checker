import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { generaJsonSchema, RADICE_REPO } from "../src/esporta-json-schema.js";
import {
  GiocoSchema,
  PayloadAppSchema,
  RiferimentiSchema,
  UsciteSenzaGiocoFileSchema,
} from "../src/schema/index.js";

function giocoValidoBase() {
  return {
    id: "mario-kart-8-deluxe",
    titolo: "Mario Kart 8 Deluxe",
    titolo_norm: "mario kart 8 deluxe",
    titoli_alt: [],
    editore: "Nintendo",
    edizioni: [
      {
        id: "nsw1-standard",
        piattaforma: "nsw1" as const,
        edizione_limitata: false,
        tirature: [],
        codice_nintendo: "AABPA",
        prezzi: [
          {
            tipo: "listino_fisico" as const,
            valore: 59.99,
            valuta: "EUR" as const,
            fonte: "manuale_prezzo",
            data_lettura: "2026-10-02",
          },
        ],
        uscite: [
          {
            id: "eu-standard",
            regione: "EU" as const,
            cart_id: "LA-H-AABPA-EUR",
            stato: "rilasciata" as const,
            supporto: "cartuccia" as const,
            barcode: ["0045496420260"],
            prezzi: [
              {
                tipo: "usato_negozio" as const,
                valore: 48,
                valuta: "EUR" as const,
                fonte: "cex_it",
                data_lettura: "2026-10-02",
              },
            ],
            fonte: "nswitch_db",
            data_lettura: "2026-10-02",
          },
        ],
      },
    ],
  };
}

describe("Contratti Zod a 3 livelli e JSON Schema esportati", () => {
  it("accetta un Gioco valido e rifiuta barcode, supporto o medie Vinted invalidi", () => {
    expect(GiocoSchema.safeParse(giocoValidoBase()).success).toBe(true);

    const badEan = giocoValidoBase();
    badEan.edizioni[0]!.uscite[0]!.barcode = ["0045496420269"];
    expect(GiocoSchema.safeParse(badEan).success).toBe(false);

    const badSupporto = giocoValidoBase() as unknown as {
      edizioni: Array<{ uscite: Array<{ supporto: string }> }>;
    };
    badSupporto.edizioni[0]!.uscite[0]!.supporto = "digitale";
    expect(GiocoSchema.safeParse(badSupporto).success).toBe(false);

    const badVinted = giocoValidoBase();
    badVinted.edizioni[0]!.prezzi.push({
      tipo: "usato_mediano" as unknown as "listino_fisico",
      valore: 25,
      valuta: "EUR",
      fonte: "vinted_switch_deals",
      data_lettura: "2026-10-02",
      n: 2,
    } as never);
    expect(GiocoSchema.safeParse(badVinted).success).toBe(false);
  });

  it("rifiuta id edizione o uscita duplicati e chiavi extra non previste", () => {
    const dupEd = giocoValidoBase();
    dupEd.edizioni.push(structuredClone(dupEd.edizioni[0]!));
    expect(GiocoSchema.safeParse(dupEd).success).toBe(false);

    const extraCampo = { ...giocoValidoBase(), campo_ignoto: true };
    expect(GiocoSchema.safeParse(extraCampo).success).toBe(false);
  });

  it("valida RiferimentiSchema, UsciteSenzaGiocoFileSchema e PayloadAppSchema", () => {
    const rif = JSON.parse(
      fs.readFileSync(path.join(RADICE_REPO, "data", "v2", "riferimenti.json"), "utf8"),
    );
    expect(RiferimentiSchema.safeParse(rif).success).toBe(true);

    const usg = UsciteSenzaGiocoFileSchema.safeParse({
      uscite: [
        {
          id: "us-la-h-test-usa",
          regione: "US",
          cart_id: "LA-H-TESTA-USA",
          stato: "rilasciata",
          supporto: "cartuccia",
          barcode: [],
          prezzi: [],
          fonte: "nswitch_db",
          data_lettura: "2026-10-02",
        },
      ],
    });
    expect(usg.success).toBe(true);

    const payloadOk = PayloadAppSchema.safeParse({
      generato: "2026-12-18T10:00:00",
      data_lettura: "2026-12-18",
      soglie: { soglia_eur: 5, soglia_dispersione: 0.2, min_comparabili_usato: 3 },
      cambi: {},
      categorie: [{ nome: "Identità", chiavi: { editore: "Editore" } }],
      righe: [],
    });
    expect(payloadOk.success).toBe(true);
  });

  it("mantiene schema/*.schema.json allineati byte per byte con Zod senza file obsoleti", () => {
    const dirSchema = path.join(RADICE_REPO, "schema");
    const definiti = generaJsonSchema();
    const attesi = new Set(definiti.map((d) => d.nomeFile));
    const presenti = fs.readdirSync(dirSchema).filter((f) => f.endsWith(".schema.json"));
    expect(presenti.sort()).toEqual([...attesi].sort());

    for (const def of definiti) {
      const p = path.join(dirSchema, def.nomeFile);
      expect(fs.readFileSync(p, "utf8")).toBe(def.contenuto);
    }
  });
});

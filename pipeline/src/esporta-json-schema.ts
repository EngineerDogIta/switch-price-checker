import path from "node:path";
import { fileURLToPath } from "node:url";
import { z } from "zod";
import { scriviAtomico } from "./lib/io.js";
import {
  CorrezioneGiocoSchema,
  GiocoSchema,
  RiferimentiSchema,
  UsciteSenzaGiocoFileSchema,
} from "./schema/index.js";

const DIR_CORRENTE = path.dirname(fileURLToPath(import.meta.url));
export const RADICE_REPO = path.resolve(DIR_CORRENTE, "..", "..");

export interface DefinizioneJsonSchema {
  nomeFile: string;
  contenuto: string;
}

/** Genera i 4 JSON Schema canonici dalle definizioni Zod (deterministico). */
export function generaJsonSchema(): DefinizioneJsonSchema[] {
  const voci: Array<[string, z.ZodType]> = [
    ["gioco.schema.json", GiocoSchema],
    ["correzione.schema.json", CorrezioneGiocoSchema],
    ["riferimenti.schema.json", RiferimentiSchema],
    ["uscite-senza-gioco.schema.json", UsciteSenzaGiocoFileSchema],
  ];

  return voci.map(([nomeFile, schema]) => {
    const obj = z.toJSONSchema(schema, { unrepresentable: "any" });
    return {
      nomeFile,
      contenuto: JSON.stringify(obj, null, 2) + "\n",
    };
  });
}

export function scriviJsonSchema(dirSchema = path.join(RADICE_REPO, "schema")): string[] {
  const definiti = generaJsonSchema();
  const percorsi: string[] = [];
  for (const def of definiti) {
    const dest = path.join(dirSchema, def.nomeFile);
    scriviAtomico(dest, def.contenuto);
    percorsi.push(dest);
  }
  return percorsi;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const scritti = scriviJsonSchema();
  for (const p of scritti) {
    console.log(`schema scritto: ${path.relative(RADICE_REPO, p)}`);
  }
}

import path from "node:path";
import { scriviJsonCanonico } from "../lib/io.js";
import { adattatoreBarcode } from "./barcode.js";
import { adattatoreCambi } from "./cambi.js";
import { adattatoreCex } from "./cex.js";
import { adattatoreNintendoEu } from "./nintendo-eu.js";
import { adattatoreNintendoUs } from "./nintendo-us.js";
import type { AdattatoreFonte } from "./tipi.js";

export const ADATTATORI_FONTI: Record<string, AdattatoreFonte<unknown>> = {
  cex: adattatoreCex,
  nintendo_eu: adattatoreNintendoEu,
  nintendo_us: adattatoreNintendoUs,
  barcode: adattatoreBarcode,
  cambi: adattatoreCambi,
};

export function risolviAdattatori(selezione = "tutte"): AdattatoreFonte<unknown>[] {
  const pulita = selezione.trim().toLowerCase();
  if (!pulita || pulita === "tutte") {
    return Object.values(ADATTATORI_FONTI);
  }
  const chiavi = pulita.split(",").map((s) => s.trim()).filter(Boolean);
  const scelti: AdattatoreFonte<unknown>[] = [];
  for (const k of chiavi) {
    const adattatore = ADATTATORI_FONTI[k];
    if (!adattatore) {
      throw new Error(
        `Fonte sconosciuta '${k}'. Valori ammessi: tutte, ${Object.keys(ADATTATORI_FONTI).join(", ")}`,
      );
    }
    scelti.push(adattatore);
  }
  return scelti;
}

export async function scaricaFonti(
  dirFonti: string,
  selezione = "tutte",
): Promise<string[]> {
  const adattatori = risolviAdattatori(selezione);
  const scritti: string[] = [];
  for (const adattatore of adattatori) {
    console.log(`Scaricamento fonte: ${adattatore.id} (${adattatore.nome})...`);
    const risultati = await adattatore.scarica();
    for (const [nomeOutput, payload] of Object.entries(risultati)) {
      const dest = path.join(dirFonti, `${nomeOutput}.json`);
      scriviJsonCanonico(dest, payload, 1);
      scritti.push(dest);
      console.log(`  scritto ${dest}: ${payload.righe.length} righe`);
    }
  }
  return scritti;
}

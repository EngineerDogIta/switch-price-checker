import path from "node:path";
import { fileURLToPath } from "node:url";
import { costruisciApp } from "./build.js";
import { esportaCatalogoSuDisco } from "./esporta.js";
import { scaricaFonti } from "./fonti/registro.js";
import { eseguiRiconciliazioneSuDisco } from "./riconcilia.js";
import { eseguiVerifica } from "./verifica.js";

const DIR_CORRENTE = path.dirname(fileURLToPath(import.meta.url));
export const RADICE_REPO = path.resolve(DIR_CORRENTE, "..", "..");
export const DIR_V2 = path.join(RADICE_REPO, "data", "v2");

function leggiOpzioneFonti(args: string[]): string {
  const idx = args.indexOf("--fonti");
  if (idx >= 0 && args[idx + 1]) return args[idx + 1]!;
  return "tutte";
}

async function main(): Promise<void> {
  const [, , comando, ...args] = process.argv;
  const fonti = leggiOpzioneFonti(args);
  const dirFonti = path.join(DIR_V2, "fonti");

  switch (comando) {
    case "scarica":
      await scaricaFonti(dirFonti, fonti);
      break;
    case "riconcilia":
      eseguiRiconciliazioneSuDisco(DIR_V2);
      break;
    case "aggiorna":
      await scaricaFonti(dirFonti, fonti);
      eseguiRiconciliazioneSuDisco(DIR_V2);
      break;
    case "esporta":
      esportaCatalogoSuDisco(DIR_V2);
      break;
    case "build":
      costruisciApp({ radiceRepo: RADICE_REPO });
      break;
    case "verifica":
      eseguiVerifica({ radiceRepo: RADICE_REPO });
      break;
    default:
      console.error(
        "Uso: tsx pipeline/src/cli.ts <scarica|riconcilia|aggiorna|esporta|build|verifica> [--fonti tutte|cex,nintendo_eu,...]",
      );
      process.exitCode = 1;
  }
}

main().catch((err) => {
  console.error(err instanceof Error ? err.message : String(err));
  process.exit(1);
});

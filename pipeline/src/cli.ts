import path from "node:path";
import { fileURLToPath } from "node:url";
import { costruisciApp } from "./build.js";
import { esportaCatalogoSuDisco } from "./esporta.js";
import { eseguiVerifica } from "./verifica.js";

const DIR_CORRENTE = path.dirname(fileURLToPath(import.meta.url));
export const RADICE_REPO = path.resolve(DIR_CORRENTE, "..", "..");
export const DIR_DATI = path.join(RADICE_REPO, "data");

async function main(): Promise<void> {
  const [, , comando] = process.argv;

  switch (comando) {
    case "esporta":
      esportaCatalogoSuDisco(DIR_DATI);
      break;
    case "build":
      costruisciApp({ radiceRepo: RADICE_REPO });
      break;
    case "verifica":
      eseguiVerifica({ radiceRepo: RADICE_REPO });
      break;
    default:
      console.error("Uso: tsx pipeline/src/cli.ts <esporta|build|verifica>");
      process.exitCode = 1;
  }
}

main().catch((err) => {
  console.error(err instanceof Error ? err.message : String(err));
  process.exit(1);
});

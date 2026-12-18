import path from "node:path";
import { fileURLToPath } from "node:url";
import { costruisciApp } from "./build.js";
import { esportaCatalogoSuDisco } from "./esporta.js";
import { eseguiMigrazioneSuDisco } from "./migra-canonico.js";
import { eseguiVerifica } from "./verifica.js";

const DIR_CORRENTE = path.dirname(fileURLToPath(import.meta.url));
export const RADICE_REPO = path.resolve(DIR_CORRENTE, "..", "..");
export const DIR_CANONICO = path.join(RADICE_REPO, "data", "canonico");
export const DIR_V2 = path.join(RADICE_REPO, "data", "v2");

async function main(): Promise<void> {
  const [, , comando] = process.argv;

  switch (comando) {
    case "migra-canonico":
      eseguiMigrazioneSuDisco(DIR_CANONICO, DIR_V2);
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
        "Uso: tsx pipeline/src/cli.ts <migra-canonico|esporta|build|verifica>",
      );
      process.exitCode = 1;
  }
}

main().catch((err) => {
  console.error(err instanceof Error ? err.message : String(err));
  process.exit(1);
});

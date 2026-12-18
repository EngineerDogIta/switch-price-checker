import fs from "node:fs";
import path from "node:path";
import { bucketDi } from "./normalizza.js";
import type { Gioco } from "../schema/gioco.js";
import type { CorrezioneGioco } from "../schema/correzione.js";

/**
 * Scrittura atomica tramite file temporaneo nella stessa directory e `renameSync`.
 * Impedisce che un'interruzione lasci un JSON o un artefatto HTML troncato.
 */
export function scriviAtomico(percorso: string, contenuto: string): void {
  const dir = path.dirname(percorso);
  fs.mkdirSync(dir, { recursive: true });
  const tmp = path.join(
    dir,
    `.${path.basename(percorso)}.${process.pid}.${Date.now()}.tmp`,
  );
  try {
    const fd = fs.openSync(tmp, "w", 0o644);
    try {
      fs.writeFileSync(fd, contenuto, "utf8");
    } finally {
      fs.closeSync(fd);
    }
    fs.renameSync(tmp, percorso);
  } finally {
    if (fs.existsSync(tmp)) {
      try {
        fs.unlinkSync(tmp);
      } catch {
        // Ignora errori residui di pulizia
      }
    }
  }
}

export function leggiJson<T = unknown>(percorso: string): T {
  const testo = fs.readFileSync(percorso, "utf8");
  return JSON.parse(testo) as T;
}

export function scriviJsonCanonico(percorso: string, dato: unknown, indent = 2): void {
  const contenuto = JSON.stringify(dato, null, indent) + "\n";
  scriviAtomico(percorso, contenuto);
}

/** Elenca ricorsivamente tutti i file `.json` in una cartella, ordinati per percorso relativo. */
export function elencaFileJsonRicorsivo(dir: string): string[] {
  if (!fs.existsSync(dir)) return [];
  const risultati: string[] = [];
  const visita = (corrente: string): void => {
    const voci = fs.readdirSync(corrente, { withFileTypes: true }).sort((a, b) =>
      a.name.localeCompare(b.name),
    );
    for (const voce of voci) {
      if (voce.name.startsWith(".")) continue;
      const pieno = path.join(corrente, voce.name);
      if (voce.isDirectory()) {
        visita(pieno);
      } else if (voce.isFile() && voce.name.endsWith(".json")) {
        risultati.push(pieno);
      }
    }
  };
  visita(dir);
  return risultati;
}

export interface FileGiocoCaricato {
  percorso: string;
  bucketAtteso: string;
  nomeFileSenzaEst: string;
  dato: unknown;
}

/** Legge tutti i file gioco sharded sotto `data/v2/giochi/<bucket>/<id>.json`. */
export function leggiGiochiShardedGrezzi(dirGiochi: string): FileGiocoCaricato[] {
  return elencaFileJsonRicorsivo(dirGiochi).map((percorso) => {
    const rel = path.relative(dirGiochi, percorso);
    const parti = rel.split(path.sep);
    const bucket = parti.length === 2 ? (parti[0] ?? "") : "";
    const nomeFileSenzaEst = path.basename(percorso, ".json");
    return {
      percorso,
      bucketAtteso: bucket,
      nomeFileSenzaEst,
      dato: leggiJson(percorso),
    };
  });
}

/**
 * Scrive l'intero catalogo sharded per gioco (`<dirGiochi>/<bucket>/<id>.json`) e
 * rimuove i file obsoleti non piu' presenti nella riconciliazione completa.
 */
export function scriviGiochiSharded(
  dirGiochi: string,
  giochi: Gioco[],
  rimuoviObsoleti = true,
): { scritti: number; rimossi: number } {
  fs.mkdirSync(dirGiochi, { recursive: true });
  const attesi = new Set<string>();
  let scritti = 0;

  for (const g of giochi) {
    const bucket = bucketDi(g.id);
    const dest = path.join(dirGiochi, bucket, `${g.id}.json`);
    attesi.add(path.resolve(dest));
    const nuovoTesto = JSON.stringify(g, null, 2) + "\n";
    const esistente = fs.existsSync(dest) ? fs.readFileSync(dest, "utf8") : null;
    if (esistente !== nuovoTesto) {
      scriviAtomico(dest, nuovoTesto);
      scritti++;
    }
  }

  let rimossi = 0;
  if (rimuoviObsoleti) {
    for (const fileEsistente of elencaFileJsonRicorsivo(dirGiochi)) {
      if (!attesi.has(path.resolve(fileEsistente))) {
        fs.unlinkSync(fileEsistente);
        rimossi++;
      }
    }
    // Rimuove eventuali directory bucket rimaste vuote
    for (const voce of fs.readdirSync(dirGiochi, { withFileTypes: true })) {
      if (voce.isDirectory()) {
        const sub = path.join(dirGiochi, voce.name);
        if (fs.readdirSync(sub).length === 0) {
          fs.rmdirSync(sub);
        }
      }
    }
  }

  return { scritti, rimossi };
}

/** Legge tutte le correzioni manuali sotto `data/v2/correzioni/`. */
export function leggiCorrezioniGrezze(dirCorrezioni: string): Array<{
  percorso: string;
  dato: CorrezioneGioco;
}> {
  return elencaFileJsonRicorsivo(dirCorrezioni).map((percorso) => ({
    percorso,
    dato: leggiJson<CorrezioneGioco>(percorso),
  }));
}

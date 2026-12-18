import { createHash } from "node:crypto";

/**
 * Normalizzazione di titoli, piattaforme, codici a barre, cart_id ed esclusioni CIAB.
 * UNICA implementazione condivisa tra adattatori, riconciliatore, esportatore e gate.
 */

const MARCHI_REGISTRATI = /[™®©]/g;

/** Rumore di piattaforma e mercato rimosso dal confronto titoli (MAI parole di edizione). */
const RUMORE_PIATTAFORMA =
  /(\bNSW2\b|\bNSW\b|\bNintendo\s+Switch\s*2\b|\bNintendo\s+Switch\b|\bSwitch\s*2\b|\bSwitch\b|\bPS[45]\b|\bXBSX\b|\bPS3\b|\(LATAM\)|\bLATAM\b)/gi;

const RUMORE_CHIAVE_PIATTAFORMA: RegExp[] = [
  /\bfor\s+nintendo\s+switch\s*2\b/gi,
  /\bfor\s+nintendo\s+switch\b/gi,
  /\bnintendo\s+switch\s*2\s+edition\b/gi,
  /\bnintendo\s+switch\s+edition\b/gi,
  /\bswitch\s*2\s+edition\b/gi,
  /\bswitch\s+edition\b/gi,
  /\bnintendo\s+switch\s*2\b/gi,
  /\bnintendo\s+switch\b/gi,
  /\bswitch\s*2\b/gi,
  /\bswitch\b/gi,
];

const SUFFISSI_PIATTAFORMA: Array<[RegExp, "nsw1" | "nsw2"]> = [
  [/\bNSW2\b|\bSWITCH\s*2\b|\bNINTENDO\s+SWITCH\s*2\b/i, "nsw2"],
  [/\bNSW\b|\bSWITCH\b(?!\s*2)|\bNINTENDO\s+SWITCH\b(?!\s*2)/i, "nsw1"],
];

const PATTERN_CIAB =
  /\b(?:code\s+in\s+(?:a\s+|the\s+)?box|ciab|download\s+code|codice\s+(?:download|in\s+scatola)|solo\s+codice|digital\s+code|no\s+cartridge)\b/i;

/**
 * Suffissi di edizione usati solo per raggruppare varianti sotto lo stesso `Gioco.id`,
 * mantenendo comunque ogni edizione come `Edizione` separata.
 */
const SUFFISSO_EDIZIONE =
  /(?:\s*[:\-–]\s*((?:[A-Za-z0-9'’]+\s+){0,3}(?:Edition|Ed\.?))|\s+((?:Collector'?s?|Limited|Deluxe|Ultimate|Special|Premium|Gold|Complete|Definitive|Anniversary|Hero|Day\s+One|Steelbook|GotY|Game\s+of\s+the\s+Year)\s+(?:Edition|Ed\.?)))\s*$/i;

function soloAscii(testo: string): string {
  return testo
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "");
}

/** Chiave di confronto titoli: toglie marchi registrati prima di NFKD, piattaforma e punteggiatura. */
export function normalizzaTitolo(titolo: string | null | undefined): string {
  if (!titolo) return "";
  // ™ ® © vanno rimossi PRIMA di NFKD: NFKD trasforma ™ in "TM" ("pokemontm").
  const senzaMarchi = String(titolo).replace(MARCHI_REGISTRATI, " ");
  const ascii = soloAscii(senzaMarchi);
  const senzaRumore = ascii.replace(RUMORE_PIATTAFORMA, " ");
  return senzaRumore
    .replace(/[^0-9a-zA-Z]+/g, " ")
    .trim()
    .toLowerCase()
    .replace(/\s+/g, " ");
}

/** Normalizzazione leggera senza rimozione parole di piattaforma: utile per slug leggibili. */
export function slugDaTesto(testo: string): string {
  const ascii = soloAscii(String(testo).replace(MARCHI_REGISTRATI, " "));
  return ascii
    .replace(/[^0-9a-zA-Z]+/g, "-")
    .replace(/-+/g, "-")
    .replace(/^-|-$/g, "")
    .toLowerCase();
}

/** Produce sempre uno slug valido secondo `SlugSchema`, con fallback hash deterministico. */
export function slugGioco(titolo: string): string {
  const pulito = normalizzaTitolo(titolo).replace(/\s+/g, "-");
  if (/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(pulito)) {
    return pulito;
  }
  const fallback = slugDaTesto(titolo);
  if (/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(fallback)) {
    return fallback;
  }
  const digest = createHash("sha256").update(String(titolo)).digest("hex").slice(0, 8);
  return `gioco-${digest}`;
}

/** Bucket alfabetico (`a`..`z` o `0-9`) per lo sharding per-gioco. */
export function bucketDi(slug: string): string {
  const primo = slug.charAt(0).toLowerCase();
  return /^[a-z]$/.test(primo) ? primo : "0-9";
}

/**
 * Separa il titolo base del gioco dall'eventuale suffisso di edizione SKU
 * (es. "Minecraft Dungeons: Hero Edition" -> base "Minecraft Dungeons", edizione "Hero Edition").
 */
export function separaTitoloEdizione(titoloGrezzo: string): {
  titoloPulito: string;
  titoloBase: string;
  edizione?: string;
  slugBase: string;
  slugEdizione: string;
} {
  const titoloPulito = String(titoloGrezzo)
    .replace(MARCHI_REGISTRATI, "")
    .replace(
      /\s*[-–]?\s*\b(?:for\s+)?(?:Nintendo\s+Switch\s*2|Nintendo\s+Switch|Switch\s*2|Switch|NSW2|NSW)\b\s*$/i,
      "",
    )
    .replace(/\s+/g, " ")
    .trim();

  const sorgente = titoloPulito || String(titoloGrezzo).trim();
  const match = SUFFISSO_EDIZIONE.exec(sorgente);
  if (match) {
    const edRaw = (match[1] ?? match[2] ?? "").trim();
    const baseRaw = sorgente.slice(0, match.index).replace(/[:\-–\s]+$/, "").trim();
    if (baseRaw && normalizzaTitolo(baseRaw).length >= 2) {
      const slugEd = slugDaTesto(edRaw) || "edizione";
      return {
        titoloPulito: sorgente,
        titoloBase: baseRaw,
        edizione: edRaw,
        slugBase: slugGioco(baseRaw),
        slugEdizione: slugEd,
      };
    }
  }
  return {
    titoloPulito: sorgente,
    titoloBase: sorgente,
    slugBase: slugGioco(sorgente),
    slugEdizione: "standard",
  };
}

/** Normalizza la piattaforma da stringa grezza (`nsw1` | `nsw2` | `non-mappato-<slug>`). */
export function normalizzaPiattaforma(raw: string | null | undefined): string {
  if (!raw) return "non-mappato-";
  for (const [pattern, canonico] of SUFFISSI_PIATTAFORMA) {
    if (pattern.test(raw)) return canonico;
  }
  return "non-mappato-" + slugDaTesto(raw).slice(0, 30);
}

/** Chiave che rimuove differenze di scrittura della piattaforma, MAI le parole di edizione. */
export function chiavePiattaforma(titoloNorm: string): string {
  let n = titoloNorm.replace(/\b(tm|r)\b/g, " ");
  for (const p of RUMORE_CHIAVE_PIATTAFORMA) {
    n = n.replace(p, " ");
  }
  return n
    .replace(/[^a-z0-9]+/g, " ")
    .trim()
    .replace(/\s+/g, " ");
}

/** Due chiavi di scrittura per il titolo: [compatto senza spazi, parole ordinate]. */
export function chiaveScrittura(titoloNorm: string): [string, string] {
  const compatto = titoloNorm.replace(/[^a-z0-9]+/g, "");
  const ordinato = titoloNorm
    .split(/\s+/)
    .filter(Boolean)
    .sort()
    .join(" ");
  return [compatto, ordinato];
}

/** Chiave titolo base (rimuove articoli iniziali/finali `the`/`a`/`an`), usata solo con match UNICO. */
export function chiaveTitoloBase(titoloNorm: string): string {
  const parole = titoloNorm.split(/\s+/).filter(Boolean);
  if (parole.length > 0 && (parole[0] === "the" || parole[0] === "a" || parole[0] === "an")) {
    parole.shift();
  }
  const ultima = parole[parole.length - 1];
  if (parole.length > 0 && (ultima === "the" || ultima === "a" || ultima === "an")) {
    parole.pop();
  }
  return parole.sort().join(" ");
}

/** Cifra di controllo EAN-13 per le prime 12 cifre (pesi 1, 3 alternati). */
export function checksumEan13(dodici: string): number {
  if (dodici.length !== 12 || !/^\d{12}$/.test(dodici)) {
    throw new Error("servono 12 cifre numeriche per calcolare il checksum EAN-13");
  }
  let somma = 0;
  for (let i = 0; i < 12; i++) {
    const cifra = Number(dodici.charAt(i));
    somma += cifra * (i % 2 === 0 ? 1 : 3);
  }
  return (10 - (somma % 10)) % 10;
}

/** True solo per EAN-13 di 13 cifre con cifra di controllo valida. */
export function ean13Valido(codice: unknown): boolean {
  if (typeof codice !== "string") return false;
  const pulito = codice.trim();
  if (!/^\d{13}$/.test(pulito)) return false;
  return checksumEan13(pulito.slice(0, 12)) === Number(pulito.charAt(12));
}

/** Converte UPC-A (12 cifre -> prefisso '0') o EAN-13 valido in EAN-13; null se invalido. */
export function aEan13(codice: unknown): string | null {
  if (typeof codice !== "string" && typeof codice !== "number") return null;
  const cifre = String(codice).replace(/\D/g, "");
  const c13 = cifre.length === 12 ? "0" + cifre : cifre.length === 13 ? cifre : null;
  if (!c13) return null;
  return ean13Valido(c13) ? c13 : null;
}

/** Valida la forma di un `cart_id`: 3+ parti separate da `-`, niente `/`, suffisso `[A-Z]{3}[0-9]?`. */
export function cartIdValido(cid: unknown): boolean {
  if (typeof cid !== "string" || !cid || cid.includes("/")) return false;
  const parti = cid.split("-");
  if (parti.length < 3) return false;
  const regione = parti[parti.length - 1] ?? "";
  return /^[A-Z]{3}[0-9]?$/.test(regione);
}

/** `'LA-H-AEUCA-EUR' -> 'LA-H-AEUCA'`. */
export function codiceBaseCartId(cid: string | null | undefined): string | null {
  if (!cid || !cid.includes("-")) return null;
  const idx = cid.lastIndexOf("-");
  return idx > 0 ? cid.slice(0, idx) : null;
}

/**
 * Estrae il codice gioco Nintendo a 4-6 caratteri dai `product_code_txt` di Nintendo EU
 * (es. `["HACPAABPA", "HACMAABPA"]` -> `"AABPA"`), dando precedenza ai codici fisici (`HACP`/`BEEP`).
 */
export function estraiCodiceNintendo(codici: unknown): string | undefined {
  if (!Array.isArray(codici)) return undefined;
  const puliti = codici
    .map((c) => String(c ?? "").trim().toUpperCase())
    .filter((c) => /^(?:HAC|BEE)[A-Z][A-Z0-9]{4,6}$/.test(c));
  if (!puliti.length) return undefined;
  const preferito = puliti.find((c) => c.startsWith("HACP") || c.startsWith("BEEP")) ?? puliti[0];
  return preferito ? preferito.slice(4) : undefined;
}

/** Rileva articoli Code-in-a-Box / solo codice digitale da escludere dal catalogo fisico. */
export function eCodiceInScatola(titolo: string, noteExtra = ""): boolean {
  return PATTERN_CIAB.test(titolo) || (noteExtra ? PATTERN_CIAB.test(noteExtra) : false);
}

/** Normalizza stringhe URL provenienti da feed (es. `//` o `/en-gb/...` di Nintendo EU). */
export function normalizzaUrlHttp(
  url: unknown,
  prefissoRelativo = "https://www.nintendo.com",
): string | undefined {
  if (typeof url !== "string") return undefined;
  const s = url.trim();
  if (!s) return undefined;
  let completo = s;
  if (s.startsWith("//")) {
    completo = "https:" + s;
  } else if (s.startsWith("/")) {
    completo = prefissoRelativo.replace(/\/$/, "") + s;
  }
  try {
    const parsed = new URL(completo);
    return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed.toString() : undefined;
  } catch {
    return undefined;
  }
}

/** Converte `DD/MM/YYYY` o timestamp ISO (`YYYY-MM-DDTHH:mm:ssZ`) in ISO `YYYY-MM-DD`. */
export function normalizzaDataIso(valore: unknown): string | undefined {
  if (typeof valore !== "string") return undefined;
  const s = valore.trim();
  if (!s) return undefined;
  const isoMatch = /^(\d{4}(?:-\d{2}(?:-\d{2})?)?)(?:T.*)?$/.exec(s);
  if (isoMatch?.[1]) return isoMatch[1];
  const itMatch = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(s);
  if (itMatch) {
    return `${itMatch[3]}-${itMatch[2]}-${itMatch[1]}`;
  }
  return undefined;
}

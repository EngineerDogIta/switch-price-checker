/**
 * Regole non negoziabili sul vocabolario neutro dell'app (portato da tests/comuni.py).
 *
 * - `FRASI_VIETATE_NEL_TESTO`: applicata al testo visibile all'utente (template, etichette).
 * - `PAROLE_VIETATE_NEL_SORGENTE`: applicata al sorgente JS/CSS dell'app (commenti inclusi).
 */

export const FRASI_VIETATE_NEL_TESTO = [
  "non pagare",
  "non spendere",
  "conviene",
  "affare",
  "attenzione",
  "meglio",
  "evita",
  "sovrapprezzato",
  "fino a",
  "non sappiamo",
  "sei in linea",
  "buon prezzo",
  "ottimo",
  "consiglio",
  "n/d",
] as const;

export const PAROLE_VIETATE_NEL_SORGENTE = [
  "non pagare",
  "non spendere",
  "conviene",
  "affare",
  "attenzione",
  "meglio",
  "evita",
  "sovrapprezzato",
  "non sappiamo",
  "sei in linea",
  "buon prezzo",
  "ottimo",
  "consiglio",
] as const;

/**
 * Rimuove i commenti JS rispettando stringhe e template literal annidati
 * (porting fedele di `senza_commenti()` in tests/comuni.py).
 */
export function senzaCommenti(src: string): string {
  const out: string[] = [];
  const stack: Array<"tpl" | "brace"> = [];
  let i = 0;
  const n = src.length;

  while (i < n) {
    const top = stack[stack.length - 1];
    const dentroTemplate = top === "tpl";
    const dentroInterp = top === "brace";
    const c = src.charAt(i);

    if (dentroTemplate) {
      if (c === "\\" && i + 1 < n) {
        out.push(c, src.charAt(i + 1));
        i += 2;
        continue;
      }
      if (c === "`") {
        out.push(c);
        stack.pop();
        i++;
        continue;
      }
      if (c === "$" && i + 1 < n && src.charAt(i + 1) === "{") {
        out.push("${");
        stack.push("brace");
        i += 2;
        continue;
      }
      out.push(c);
      i++;
      continue;
    }

    if (dentroInterp) {
      if (c === "{") {
        out.push(c);
        stack.push("brace");
        i++;
        continue;
      }
      if (c === "}") {
        out.push(c);
        stack.pop();
        i++;
        continue;
      }
      if (c === "`") {
        out.push(c);
        stack.push("tpl");
        i++;
        continue;
      }
      if (c === '"' || c === "'") {
        const q = c;
        out.push(c);
        i++;
        while (i < n) {
          if (src.charAt(i) === "\\" && i + 1 < n) {
            out.push(src.charAt(i), src.charAt(i + 1));
            i += 2;
            continue;
          }
          const ch = src.charAt(i);
          out.push(ch);
          i++;
          if (ch === q) break;
        }
        continue;
      }
      if (c === "/" && i + 1 < n && src.charAt(i + 1) === "/") {
        const j = src.indexOf("\n", i);
        i = j < 0 ? n : j;
        continue;
      }
      if (c === "/" && i + 1 < n && src.charAt(i + 1) === "*") {
        const j = src.indexOf("*/", i + 2);
        i = j < 0 ? n : j + 2;
        continue;
      }
      out.push(c);
      i++;
      continue;
    }

    if (c === "/" && i + 1 < n && src.charAt(i + 1) === "*") {
      const j = src.indexOf("*/", i + 2);
      i = j < 0 ? n : j + 2;
      continue;
    }
    if (c === "/" && i + 1 < n && src.charAt(i + 1) === "/") {
      const j = src.indexOf("\n", i);
      i = j < 0 ? n : j;
      continue;
    }
    if (c === '"' || c === "'") {
      const q = c;
      out.push(c);
      i++;
      while (i < n) {
        if (src.charAt(i) === "\\" && i + 1 < n) {
          out.push(src.charAt(i), src.charAt(i + 1));
          i += 2;
          continue;
        }
        const ch = src.charAt(i);
        out.push(ch);
        i++;
        if (ch === q) break;
      }
      continue;
    }
    if (c === "`") {
      out.push(c);
      stack.push("tpl");
      i++;
      continue;
    }
    out.push(c);
    i++;
  }

  return out.join("");
}

export function trovaParoleVietateNelSorgente(testo: string): string[] {
  const lower = testo.toLowerCase();
  return PAROLE_VIETATE_NEL_SORGENTE.filter((p) => lower.includes(p));
}

export function trovaFrasiVietateNelTesto(testo: string): string[] {
  const lower = testo.toLowerCase();
  return FRASI_VIETATE_NEL_TESTO.filter((f) => lower.includes(f));
}

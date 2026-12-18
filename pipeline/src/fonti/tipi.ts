export type CategoriaFonte = "prezzi" | "catalogo" | "barcode" | "cambi";

export interface DatiFonte<TRiga = unknown> {
  fonte: string;
  data_lettura: string;
  valuta?: "EUR" | "GBP" | "USD";
  righe: TRiga[];
}

export interface OpzioniScarica {
  oggi?: string;
  timeoutMs?: number;
}

export interface AdattatoreFonte<TRiga = unknown> {
  id: string;
  nome: string;
  categoria: CategoriaFonte;
  scarica(opzioni?: OpzioniScarica): Promise<Record<string, DatiFonte<TRiga>>>;
}

export interface OpzioniHttp {
  tentativi?: number;
  timeoutMs?: number;
  attesaBaseMs?: number;
}

export function oggiIso(): string {
  return new Date().toISOString().slice(0, 10);
}

/** Esegue una richiesta HTTP restituendo testo con retry esponenziale. */
export async function httpTesto(
  url: string,
  init: RequestInit = {},
  opz: OpzioniHttp = {},
): Promise<string> {
  const tentativi = opz.tentativi ?? 3;
  const timeoutMs = opz.timeoutMs ?? 45_000;
  const attesaBaseMs = opz.attesaBaseMs ?? 1_500;
  let ultimoErrore: unknown;

  for (let i = 0; i < tentativi; i++) {
    try {
      const resp = await fetch(url, {
        ...init,
        signal: AbortSignal.timeout(timeoutMs),
      });
      if (!resp.ok) {
        throw new Error(`HTTP ${resp.status} ${resp.statusText} su ${url}`);
      }
      return await resp.text();
    } catch (err) {
      ultimoErrore = err;
      if (i < tentativi - 1) {
        await new Promise((r) => setTimeout(r, attesaBaseMs * (i + 1)));
      }
    }
  }
  throw ultimoErrore;
}

/** Esegue una richiesta HTTP restituendo JSON tipizzato con retry esponenziale. */
export async function httpJson<T = unknown>(
  url: string,
  init: RequestInit = {},
  opz: OpzioniHttp = {},
): Promise<T> {
  const testo = await httpTesto(url, init, opz);
  return JSON.parse(testo) as T;
}

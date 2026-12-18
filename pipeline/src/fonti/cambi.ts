import { type AdattatoreFonte, type DatiFonte, httpJson, oggiIso } from "./tipi.js";

export const URL_CAMBI = "https://api.frankfurter.dev/v1/latest";
export const FONTE_CAMBI = "frankfurter.dev (tassi di riferimento BCE)";
const VALUTE_ESTERE = ["GBP", "USD"] as const;

export interface RispostaFrankfurter {
  base?: string;
  date?: string;
  rates?: Record<string, number>;
}

export interface RigaCambio {
  valuta: string;
  base: "EUR";
  tasso: number;
  data_lettura: string;
  fonte: string;
}

/** Converte `1 EUR = X valuta` in `tasso = EUR per 1 unita' estera` arrotondato a 6 decimali. */
export function parseRispostaFrankfurter(
  d: RispostaFrankfurter,
  oggi = oggiIso(),
): RigaCambio[] {
  const dataLettura = d.date && /^\d{4}-\d{2}-\d{2}$/.test(d.date) ? d.date : oggi;
  const rates = d.rates ?? {};
  const righe: RigaCambio[] = [];
  for (const valuta of VALUTE_ESTERE) {
    const eurPerEstera = rates[valuta];
    if (typeof eurPerEstera !== "number" || !Number.isFinite(eurPerEstera) || eurPerEstera <= 0) {
      continue;
    }
    righe.push({
      valuta,
      base: "EUR",
      tasso: Math.round((1 / eurPerEstera) * 1_000_000) / 1_000_000,
      data_lettura: dataLettura,
      fonte: FONTE_CAMBI,
    });
  }
  return righe;
}

export const adattatoreCambi: AdattatoreFonte<RigaCambio> = {
  id: "cambi",
  nome: "Tassi di riferimento BCE (Frankfurter)",
  categoria: "cambi",
  async scarica(opzioni = {}): Promise<Record<string, DatiFonte<RigaCambio>>> {
    const oggi = opzioni.oggi ?? oggiIso();
    const url = `${URL_CAMBI}?from=EUR&to=${VALUTE_ESTERE.join(",")}`;
    const d = await httpJson<RispostaFrankfurter>(
      url,
      { headers: { "User-Agent": "switch-price-checker/2.0 (uso personale)" } },
      { timeoutMs: opzioni.timeoutMs ?? 30_000 },
    );
    const righe = parseRispostaFrankfurter(d, oggi);
    for (const r of righe) {
      console.log(`  cambio ${r.valuta} -> EUR: ${r.tasso.toFixed(6)} (${r.data_lettura})`);
    }
    return {
      cambi: {
        fonte: FONTE_CAMBI,
        data_lettura: righe[0]?.data_lettura ?? oggi,
        righe,
      },
    };
  },
};

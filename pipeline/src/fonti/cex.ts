import { aEan13, ean13Valido, eCodiceInScatola, normalizzaTitolo } from "../lib/normalizza.js";
import type { Piattaforma, Valuta } from "../schema/comuni.js";
import { type AdattatoreFonte, type DatiFonte, httpJson, oggiIso } from "./tipi.js";

export interface ConfigMercatoCex {
  mercato: "it" | "uk";
  indice: string;
  categorie: string[];
  valuta: Valuta;
  origine: string;
  fonte: string;
}

export const MERCATI_CEX: Record<"it" | "uk", ConfigMercatoCex> = {
  it: {
    mercato: "it",
    indice: "prod_cex_it",
    categorie: ["Switch Software", "Switch 2 Software"],
    valuta: "EUR",
    origine: "IT",
    fonte: "cex_it",
  },
  uk: {
    mercato: "uk",
    indice: "prod_cex_uk",
    categorie: ["Switch Games", "Switch 2 Games"],
    valuta: "GBP",
    origine: "UK",
    fonte: "cex_uk",
  },
};

const URL_ALGOLIA = "https://search.webuy.io/1/indexes/*/queries";
const APP_ALGOLIA = "LNNFEEWZVA";
const KEY_ALGOLIA = "bf79f2b6699e60a18ae330a1248b452c";
export const MAX_HIT_CEX = 1000;
export const TS_MAX_CEX = 1_000_000_000_000;

export interface HitCex {
  boxId?: string;
  boxName?: string;
  categoryFriendlyName?: string;
  origin?: string;
  sellPrice?: unknown;
  cashPriceCalculated?: unknown;
  exchangePriceCalculated?: unknown;
  priceLastChanged_timestamp?: unknown;
  stores?: unknown[];
}

export interface RispostaAlgoliaCex {
  results?: Array<{
    nbHits?: number;
    hits?: HitCex[];
  }>;
}

export interface RigaCex {
  ean: string;
  titolo: string;
  titolo_norm: string;
  categoria: string;
  piattaforma: Piattaforma;
  origine: string;
  valuta: Valuta;
  prezzo_vendita: number | null;
  prezzo_contanti: number | null;
  prezzo_permuta: number | null;
  negozi: number;
  fonte: string;
  data_lettura: string;
}

function numeroPrezzo(v: unknown): number | null {
  if (v === null || v === undefined || v === "" || v === 0) return null;
  const n = Number(v);
  return Number.isFinite(n) && n > 0 ? Math.round(n * 100) / 100 : null;
}

function timestampDi(h: HitCex): number {
  const n = Number(h.priceLastChanged_timestamp ?? 0);
  return Number.isFinite(n) ? Math.trunc(n) : 0;
}

export async function chiediAlgoliaCex(
  indice: string,
  categoria: string,
  filtro?: string,
  timeoutMs = 90_000,
): Promise<{ nbHits: number; hits: HitCex[] }> {
  const r0: Record<string, unknown> = {
    indexName: indice,
    query: "",
    hitsPerPage: MAX_HIT_CEX,
    facetFilters: [[`categoryFriendlyName:${categoria}`]],
    attributesToRetrieve: ["*"],
  };
  if (filtro) {
    r0.filters = filtro;
  }
  const payload = await httpJson<RispostaAlgoliaCex>(
    URL_ALGOLIA,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Algolia-Application-Id": APP_ALGOLIA,
        "X-Algolia-API-Key": KEY_ALGOLIA,
        "User-Agent": "Mozilla/5.0",
      },
      body: JSON.stringify({ requests: [r0] }),
    },
    { timeoutMs },
  );
  const primo = payload.results?.[0];
  if (!primo) return { nbHits: 0, hits: [] };
  const hits = primo.hits ?? [];
  return {
    nbHits: primo.nbHits ?? hits.length,
    hits,
  };
}

/**
 * Scarica tutti i prodotti di una categoria CeX partizionando ricorsivamente su
 * `priceLastChanged_timestamp` (Algolia tronca le foglie sopra 1000 hit e blocca page > 0).
 */
export async function scaricaCategoriaCex(
  indice: string,
  categoria: string,
  chiediFn: (
    indice: string,
    categoria: string,
    filtro?: string,
  ) => Promise<{ nbHits: number; hits: HitCex[] }> = chiediAlgoliaCex,
  profonditaMax = 14,
): Promise<HitCex[]> {
  const perBox = new Map<string, HitCex>();

  const rec = async (lo: number, hi: number, profondita: number): Promise<void> => {
    let filtro = `priceLastChanged_timestamp>=${lo}`;
    if (hi < TS_MAX_CEX) {
      filtro += ` AND priceLastChanged_timestamp<${hi}`;
    }
    const { nbHits, hits } = await chiediFn(indice, categoria, filtro);
    if (nbHits <= MAX_HIT_CEX || profondita >= profonditaMax) {
      if (nbHits > MAX_HIT_CEX && profondita >= profonditaMax) {
        console.warn(
          `    ATTENZIONE: profondita' massima su ${indice}/${categoria} [${lo},${hi}): ${nbHits} hit`,
        );
      }
      for (const h of hits) {
        if (h.boxId) perBox.set(h.boxId, h);
      }
      return;
    }
    const ts = hits.map(timestampDi).sort((a, b) => a - b);
    let mezzo = ts.length > 0 ? (ts[Math.floor(ts.length / 2)] ?? Math.floor((lo + hi) / 2)) : Math.floor((lo + hi) / 2);
    if (mezzo <= lo) {
      mezzo = lo + 1;
    }
    if (mezzo >= hi) {
      for (const h of hits) {
        if (h.boxId) perBox.set(h.boxId, h);
      }
      return;
    }
    await rec(lo, mezzo, profondita + 1);
    await rec(mezzo, hi, profondita + 1);
  };

  await rec(0, TS_MAX_CEX, 0);
  return [...perBox.values()];
}

/** Trasforma gli hit grezzi Algolia in righe CeX validate (EAN-13 e nessuna scatola CIAB). */
export function righeDaHitsCex(
  hits: HitCex[],
  mercato: "it" | "uk",
  oggi = oggiIso(),
): RigaCex[] {
  const conf = MERCATI_CEX[mercato];
  const righe: RigaCex[] = [];
  for (const h of hits) {
    const ean = aEan13(h.boxId ?? "");
    const titolo = String(h.boxName ?? "").trim();
    if (!titolo || !ean || !ean13Valido(ean)) continue;
    if (eCodiceInScatola(titolo)) continue;
    const categoria = String(h.categoryFriendlyName ?? "");
    righe.push({
      ean,
      titolo,
      titolo_norm: normalizzaTitolo(titolo),
      categoria,
      piattaforma: categoria.includes("Switch 2") ? "nsw2" : "nsw1",
      origine: String(h.origin || conf.origine),
      valuta: conf.valuta,
      prezzo_vendita: numeroPrezzo(h.sellPrice),
      prezzo_contanti: numeroPrezzo(h.cashPriceCalculated),
      prezzo_permuta: numeroPrezzo(h.exchangePriceCalculated),
      negozi: Array.isArray(h.stores) ? h.stores.length : 0,
      fonte: conf.fonte,
      data_lettura: oggi,
    });
  }
  return righe;
}

export const adattatoreCex: AdattatoreFonte<RigaCex> = {
  id: "cex",
  nome: "CeX Italia e Regno Unito (Algolia)",
  categoria: "prezzi",
  async scarica(opzioni = {}): Promise<Record<string, DatiFonte<RigaCex>>> {
    const oggi = opzioni.oggi ?? oggiIso();
    const out: Record<string, DatiFonte<RigaCex>> = {};
    for (const mercato of ["it", "uk"] as const) {
      const conf = MERCATI_CEX[mercato];
      const perBox = new Map<string, HitCex>();
      for (const categoria of conf.categorie) {
        const hits = await scaricaCategoriaCex(conf.indice, categoria, (idx, cat, flt) =>
          chiediAlgoliaCex(idx, cat, flt, opzioni.timeoutMs),
        );
        console.log(`  ${conf.indice}/${categoria}: ${hits.length} prodotti`);
        for (const h of hits) {
          if (h.boxId) perBox.set(h.boxId, h);
        }
      }
      const righe = righeDaHitsCex([...perBox.values()], mercato, oggi);
      out[conf.fonte] = {
        fonte: conf.fonte,
        valuta: conf.valuta,
        data_lettura: oggi,
        righe,
      };
    }
    return out;
  },
};

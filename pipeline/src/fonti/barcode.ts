import {
  aEan13,
  eCodiceInScatola,
  normalizzaPiattaforma,
  normalizzaTitolo,
} from "../lib/normalizza.js";
import type { Piattaforma } from "../schema/comuni.js";
import { type AdattatoreFonte, type DatiFonte, httpJson, httpTesto, oggiIso } from "./tipi.js";

export const URL_ROLA = "https://www.rolagames.com/TitleListing.php";
export const URL_OPF = "https://world.openproductsfacts.org/api/v2/search";

const RIGA_ROLA_RE = /<a href="\/(\d{8,14})\.php"[^>]*>(.*?)<\/a>\s*\((\d{8,14})\)/gsi;
const CODA_PIATTAFORMA_RE =
  /[\s\-–]*\b(?:NSW2|NSW|Nintendo\s+Switch\s*2|Nintendo\s+Switch)\b[\s\-–]*$/i;

export interface RigaBarcode {
  ean: string;
  titolo: string;
  titolo_norm: string;
  piattaforma: Piattaforma | "da_risolvere";
  fonte: "rolagames" | "openproductsfacts";
  fonte_url: string;
  data_lettura: string;
}

function decodificaHtmlBase(testo: string): string {
  return testo
    .replace(/&#x([0-9a-f]+);/gi, (_, hex) => String.fromCodePoint(parseInt(hex, 16)))
    .replace(/&#(\d+);/g, (_, dec) => String.fromCodePoint(parseInt(dec, 10)))
    .replace(/&amp;/g, "&")
    .replace(/&quot;/g, '"')
    .replace(/&#0?39;|&apos;/g, "'")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&nbsp;/g, " ");
}

/** Estrae `(ean13, titoloPulito, piattaforma)` dalla pagina Rola Games scartando CIAB e non-Switch. */
export function estraiRola(
  paginaHtml: string,
): Array<{ ean: string; titolo: string; piattaforma: Piattaforma }> {
  const out: Array<{ ean: string; titolo: string; piattaforma: Piattaforma }> = [];
  for (const match of paginaHtml.matchAll(RIGA_ROLA_RE)) {
    const rawTitolo = match[2] ?? "";
    const rawBarcode = match[3] ?? "";
    const titolo = decodificaHtmlBase(rawTitolo.replace(/<[^>]+>/g, " "))
      .replace(/\s+/g, " ")
      .trim();
    const plat = normalizzaPiattaforma(titolo);
    if (plat !== "nsw1" && plat !== "nsw2") continue;
    if (eCodiceInScatola(titolo)) continue;
    const ean = aEan13(rawBarcode);
    if (!ean) continue;
    const pulito = titolo.replace(CODA_PIATTAFORMA_RE, "").replace(/[\s\-–]+$/, "").trim();
    if (!pulito) continue;
    out.push({ ean, titolo: pulito, piattaforma: plat });
  }
  return out;
}

export interface RispostaOpf {
  count?: number;
  products?: Array<{
    code?: string;
    product_name?: string;
  }>;
}

export function parseOpf(
  payload: RispostaOpf,
  oggi = oggiIso(),
): RigaBarcode[] {
  const out: RigaBarcode[] = [];
  for (const prod of payload.products ?? []) {
    const ean = aEan13(prod.code ?? "");
    const nome = String(prod.product_name ?? "").trim();
    if (!ean || !nome || eCodiceInScatola(nome)) continue;
    out.push({
      ean,
      titolo: nome,
      titolo_norm: normalizzaTitolo(nome),
      piattaforma: "da_risolvere",
      fonte: "openproductsfacts",
      fonte_url: URL_OPF,
      data_lettura: oggi,
    });
  }
  return out;
}

export const adattatoreBarcode: AdattatoreFonte<RigaBarcode> = {
  id: "barcode",
  nome: "Rola Games e Open Products Facts (EAN-13)",
  categoria: "barcode",
  async scarica(opzioni = {}): Promise<Record<string, DatiFonte<RigaBarcode>>> {
    const oggi = opzioni.oggi ?? oggiIso();
    const visti = new Set<string>();
    const righeRola: RigaBarcode[] = [];

    const htmlRola = await httpTesto(
      URL_ROLA,
      { headers: { "User-Agent": "switch-price-checker/2.0 (uso personale)" } },
      { timeoutMs: opzioni.timeoutMs ?? 60_000 },
    );
    for (const item of estraiRola(htmlRola)) {
      if (visti.has(item.ean)) continue;
      visti.add(item.ean);
      righeRola.push({
        ean: item.ean,
        titolo: item.titolo,
        titolo_norm: normalizzaTitolo(item.titolo),
        piattaforma: item.piattaforma,
        fonte: "rolagames",
        fonte_url: URL_ROLA,
        data_lettura: oggi,
      });
    }

    const righeOpf: RigaBarcode[] = [];
    const pageSize = 100;
    for (let page = 1; page <= 6; page++) {
      const qs = new URLSearchParams({
        brands_tags: "nintendo",
        page_size: String(pageSize),
        page: String(page),
        fields: "code,product_name,brands",
      });
      try {
        const d = await httpJson<RispostaOpf>(
          `${URL_OPF}?${qs.toString()}`,
          { headers: { "User-Agent": "switch-price-checker/2.0 (uso personale)" } },
          { timeoutMs: opzioni.timeoutMs ?? 30_000 },
        );
        for (const r of parseOpf(d, oggi)) {
          if (visti.has(r.ean)) continue;
          visti.add(r.ean);
          righeOpf.push(r);
        }
        if (page * pageSize >= (d.count ?? 0)) break;
      } catch (err) {
        console.warn(`  OPF pagina ${page} saltata: ${String(err)}`);
        break;
      }
    }

    console.log(`  barcode: Rola Games ${righeRola.length}, Open Products Facts ${righeOpf.length}`);
    return {
      rolagames: { fonte: "rolagames", data_lettura: oggi, righe: righeRola },
      openproductsfacts: { fonte: "openproductsfacts", data_lettura: oggi, righe: righeOpf },
    };
  },
};

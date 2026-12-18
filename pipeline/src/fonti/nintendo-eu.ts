import {
  eCodiceInScatola,
  estraiCodiceNintendo,
  normalizzaDataIso,
  normalizzaTitolo,
  normalizzaUrlHttp,
  slugGioco,
} from "../lib/normalizza.js";
import type { Piattaforma } from "../schema/comuni.js";
import { type AdattatoreFonte, type DatiFonte, httpJson, oggiIso } from "./tipi.js";

const URL_EU = "https://searching.nintendo-europe.com/en/select";
const CAMPI_EU = [
  "title",
  "system_names_txt",
  "playable_on_txt",
  "system_type",
  "physical_version_b",
  "digital_version_b",
  "image_url_sq_s",
  "publisher",
  "pretty_date_s",
  "date_from",
  "product_code_txt",
  "url",
  "fs_id",
].join(",");

export interface DocNintendoEu {
  title?: string;
  system_names_txt?: string[];
  playable_on_txt?: string[];
  system_type?: string[];
  physical_version_b?: boolean;
  digital_version_b?: boolean;
  image_url_sq_s?: string;
  publisher?: string;
  pretty_date_s?: string;
  date_from?: string;
  product_code_txt?: string[];
  url?: string;
  fs_id?: string;
}

export interface RispostaSolrEu {
  response?: {
    numFound?: number;
    docs?: DocNintendoEu[];
  };
}

export interface RigaNintendoEu {
  id: string;
  titolo: string;
  titolo_norm: string;
  piattaforma: Piattaforma | string;
  cartuccia: boolean;
  physical_version_b: boolean;
  digital_version_b: boolean;
  ciab: boolean;
  codice_nintendo?: string;
  boxart?: string;
  publisher?: string;
  data_uscita?: string;
  url_nintendo?: string;
  fs_id?: string;
  data_lettura: string;
}

export function costruisciQueryNintendoEu(start = 0, rows = 500, soloFisici = true): string {
  const coppie: Array<[string, string]> = [
    ["q", "*"],
    ["fq", 'type:"game"'],
    ["fq", 'playable_on_txt:("hac" OR "bee")'],
  ];
  if (soloFisici) {
    coppie.push(["fq", "physical_version_b:true"]);
  }
  coppie.push(
    ["rows", String(rows)],
    ["start", String(start)],
    ["wt", "json"],
    ["fl", CAMPI_EU],
  );
  const params = new URLSearchParams(coppie);
  return `${URL_EU}?${params.toString()}`;
}

export function piattaformaDaDocEu(doc: DocNintendoEu): string {
  const blob = [
    ...(doc.playable_on_txt ?? []),
    ...(doc.system_type ?? []),
  ].join(" ");
  const flat = blob.replace(/_/g, "");
  if (blob.includes("bee") || flat.includes("nintendoswitch2")) return "nsw2";
  if (blob.includes("hac") || flat.includes("nintendoswitch")) return "nsw1";
  return "non-mappato-" + slugGioco(blob).slice(0, 30);
}

export function parseDocNintendoEu(
  doc: DocNintendoEu,
  oggi = oggiIso(),
): RigaNintendoEu | null {
  const titolo = String(doc.title ?? "").trim();
  if (!titolo) return null;
  const piattaforma = piattaformaDaDocEu(doc);
  const types = (doc.system_type ?? []).join(" ").toLowerCase();
  const titoloNorm = normalizzaTitolo(titolo);
  const cartuccia =
    types.includes("gamecard") ||
    types.includes("cartridg") ||
    Boolean(doc.physical_version_b);
  const codice = estraiCodiceNintendo(doc.product_code_txt);
  const dataUscita =
    normalizzaDataIso(doc.date_from) ?? normalizzaDataIso(doc.pretty_date_s);
  const publisher = String(doc.publisher ?? "").trim() || undefined;
  const boxart = normalizzaUrlHttp(doc.image_url_sq_s);
  const urlNintendo = normalizzaUrlHttp(doc.url);

  return {
    id: `${piattaforma}:${titoloNorm.replace(/\s+/g, "-")}`,
    titolo,
    titolo_norm: titoloNorm,
    piattaforma,
    cartuccia,
    physical_version_b: Boolean(doc.physical_version_b),
    digital_version_b: Boolean(doc.digital_version_b),
    ciab: eCodiceInScatola(titolo),
    ...(codice ? { codice_nintendo: codice } : {}),
    ...(boxart ? { boxart } : {}),
    ...(publisher ? { publisher } : {}),
    ...(dataUscita ? { data_uscita: dataUscita } : {}),
    ...(urlNintendo ? { url_nintendo: urlNintendo } : {}),
    ...(doc.fs_id ? { fs_id: String(doc.fs_id) } : {}),
    data_lettura: oggi,
  };
}

export const adattatoreNintendoEu: AdattatoreFonte<RigaNintendoEu> = {
  id: "nintendo_eu",
  nome: "Catalogo Nintendo Europe (Solr)",
  categoria: "catalogo",
  async scarica(opzioni = {}): Promise<Record<string, DatiFonte<RigaNintendoEu>>> {
    const oggi = opzioni.oggi ?? oggiIso();
    const rows = 500;
    const maxPagine = 60;
    const righe: RigaNintendoEu[] = [];
    let start = 0;

    for (let pagina = 0; pagina < maxPagine; pagina++) {
      if (pagina > 0) {
        await new Promise((r) => setTimeout(r, 300));
      }
      const url = costruisciQueryNintendoEu(start, rows, true);
      const d = await httpJson<RispostaSolrEu>(
        url,
        { headers: { "User-Agent": "Mozilla/5.0" } },
        { timeoutMs: opzioni.timeoutMs ?? 45_000 },
      );
      const docs = d.response?.docs ?? [];
      const numFound = d.response?.numFound ?? 0;
      for (const doc of docs) {
        const parsed = parseDocNintendoEu(doc, oggi);
        if (parsed) righe.push(parsed);
      }
      console.log(`  nintendo_eu pagina ${pagina}: ${start} -> ${start + docs.length} (su ${numFound})`);
      start += docs.length;
      if (docs.length === 0 || start >= numFound) break;
    }

    return {
      nintendo_eu: {
        fonte: "nintendo_eu",
        data_lettura: oggi,
        righe,
      },
    };
  },
};

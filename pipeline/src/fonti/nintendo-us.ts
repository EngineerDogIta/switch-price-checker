import {
  eCodiceInScatola,
  normalizzaDataIso,
  normalizzaTitolo,
  normalizzaUrlHttp,
} from "../lib/normalizza.js";
import type { Piattaforma } from "../schema/comuni.js";
import { type AdattatoreFonte, type DatiFonte, httpJson, oggiIso } from "./tipi.js";

const URL_US = "https://u3b6gr4ua3-dsn.algolia.net/1/indexes/ncom_game_en_us/query";
const HEADERS_US = {
  "X-Algolia-API-Key": "c4da8be7fd29f0f5bfa42920b0a99dc7",
  "X-Algolia-Application-Id": "U3B6GR4UA3",
  "Content-Type": "application/json",
  "User-Agent": "Mozilla/5.0",
};

export interface HitNintendoUs {
  objectID?: string;
  title?: string;
  platform?: string;
  horizontalHeaderImage?: string;
  slug?: string;
  publishers?: string[];
  genres?: string[];
  releaseDateDisplay?: string;
}

export interface RispostaAlgoliaUs {
  nbHits?: number;
  nbPages?: number;
  hits?: HitNintendoUs[];
}

export interface RigaNintendoUs {
  id: string;
  titolo: string;
  titolo_norm: string;
  piattaforma: Piattaforma;
  ciab: boolean;
  boxart?: string;
  publisher?: string;
  data_uscita?: string;
  url_nintendo?: string;
  object_id?: string;
  fonte: "nintendo_us";
  data_lettura: string;
}

export function parseHitNintendoUs(
  hit: HitNintendoUs,
  oggi = oggiIso(),
): RigaNintendoUs | null {
  const titolo = String(hit.title ?? "").trim();
  if (!titolo) return null;
  const platRaw = String(hit.platform ?? "").toLowerCase();
  const piattaforma: Piattaforma = platRaw.includes("switch 2") ? "nsw2" : "nsw1";
  const titoloNorm = normalizzaTitolo(titolo);
  const boxart = normalizzaUrlHttp(hit.horizontalHeaderImage);
  const slug = String(hit.slug ?? "").trim();
  const urlNintendo = slug
    ? normalizzaUrlHttp(`https://www.nintendo.com/us/store/products/${slug.replace(/^\/+/, "")}`)
    : undefined;
  const publisher = (hit.publishers ?? []).map((p) => String(p).trim()).find(Boolean);
  const dataUscita = normalizzaDataIso(hit.releaseDateDisplay);

  return {
    id: `${piattaforma}:${titoloNorm.replace(/\s+/g, "-")}`,
    titolo,
    titolo_norm: titoloNorm,
    piattaforma,
    ciab: eCodiceInScatola(titolo),
    ...(boxart ? { boxart } : {}),
    ...(publisher ? { publisher } : {}),
    ...(dataUscita ? { data_uscita: dataUscita } : {}),
    ...(urlNintendo ? { url_nintendo: urlNintendo } : {}),
    ...(hit.objectID ? { object_id: String(hit.objectID) } : {}),
    fonte: "nintendo_us",
    data_lettura: oggi,
  };
}

export const adattatoreNintendoUs: AdattatoreFonte<RigaNintendoUs> = {
  id: "nintendo_us",
  nome: "Catalogo Nintendo US (Algolia)",
  categoria: "catalogo",
  async scarica(opzioni = {}): Promise<Record<string, DatiFonte<RigaNintendoUs>>> {
    const oggi = opzioni.oggi ?? oggiIso();
    const hitsPerPage = 250;
    const maxPagine = 40;
    const perChiave = new Map<string, RigaNintendoUs>();

    for (const nomePiattaforma of ["Nintendo Switch", "Nintendo Switch 2"]) {
      const filtro = encodeURIComponent(JSON.stringify([[`platform:${nomePiattaforma}`]]));
      let nbPages = 1;
      for (let pagina = 0; pagina < Math.min(maxPagine, nbPages); pagina++) {
        const d = await httpJson<RispostaAlgoliaUs>(
          URL_US,
          {
            method: "POST",
            headers: HEADERS_US,
            body: JSON.stringify({
              params: `query=&hitsPerPage=${hitsPerPage}&page=${pagina}&facetFilters=${filtro}`,
            }),
          },
          { timeoutMs: opzioni.timeoutMs ?? 45_000 },
        );
        nbPages = d.nbPages ?? 0;
        const hits = d.hits ?? [];
        if (pagina === 0) {
          console.log(`  nintendo_us (${nomePiattaforma}): nbHits=${d.nbHits ?? 0} nbPages=${nbPages}`);
        }
        for (const h of hits) {
          const parsed = parseHitNintendoUs(h, oggi);
          if (parsed) {
            const chiave = parsed.object_id ?? parsed.id;
            perChiave.set(chiave, parsed);
          }
        }
        if (hits.length === 0) break;
      }
    }

    return {
      nintendo_us: {
        fonte: "nintendo_us",
        data_lettura: oggi,
        righe: [...perChiave.values()],
      },
    };
  },
};

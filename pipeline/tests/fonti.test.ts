import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { RADICE_REPO } from "../src/esporta-json-schema.js";
import { estraiRola, parseOpf } from "../src/fonti/barcode.js";
import { parseRispostaFrankfurter } from "../src/fonti/cambi.js";
import {
  type HitCex,
  righeDaHitsCex,
  scaricaCategoriaCex,
} from "../src/fonti/cex.js";
import {
  costruisciQueryNintendoEu,
  type DocNintendoEu,
  parseDocNintendoEu,
} from "../src/fonti/nintendo-eu.js";
import { parseHitNintendoUs } from "../src/fonti/nintendo-us.js";

const DIR_FIXTURES = path.join(RADICE_REPO, "tests", "fixtures");

describe("Adattatori fonti (test offline su fixture)", () => {
  it("CeX: trasforma cex_sample.json normalizzando UPC-A, zero->null e filtrando CIAB", () => {
    const campione = JSON.parse(
      fs.readFileSync(path.join(DIR_FIXTURES, "cex_sample.json"), "utf8"),
    ) as { results: Array<{ hits: HitCex[] }> };
    const hits = [
      ...(campione.results[0]?.hits ?? []),
      {
        boxId: "045496420260",
        boxName: "Fortnite: Code in a Box",
        categoryFriendlyName: "Switch Software",
        sellPrice: 19,
      },
    ];
    const righe = righeDaHitsCex(hits, "it", "2026-12-18");
    expect(righe.some((r) => r.titolo.includes("Code in a Box"))).toBe(false);
    const mk8 = righe.find((r) => r.titolo === "Mario Kart 8 Deluxe");
    expect(mk8?.ean).toBe("0045496420260");
    expect(mk8?.valuta).toBe("EUR");
    expect(mk8?.prezzo_vendita).toBe(48);
  });

  it("CeX: partiziona ricorsivamente quando nbHits > 1000 e rispetta profonditaMax", async () => {
    const hitsSintetici: HitCex[] = Array.from({ length: 1200 }, (_, i) => ({
      boxId: String(45496420000 + i).padStart(12, "0"),
      boxName: `Gioco ${i}`,
      priceLastChanged_timestamp: 1000 + i * 10,
    }));
    // Usa hit con intervalli filtrabili
    const chiamate: string[] = [];
    const mockChiedi = async (_idx: string, _cat: string, filtro = "") => {
      chiamate.push(filtro);
      const mLo = /timestamp>=(\d+)/.exec(filtro);
      const mHi = /timestamp<(\d+)/.exec(filtro);
      const lo = Number(mLo?.[1] ?? 0);
      const hi = Number(mHi?.[1] ?? Number.MAX_SAFE_INTEGER);
      const dentro = hitsSintetici.filter((h) => {
        const ts = Number(h.priceLastChanged_timestamp);
        return ts >= lo && ts < hi;
      });
      return { nbHits: dentro.length, hits: dentro.slice(0, 1000) };
    };
    const raccolti = await scaricaCategoriaCex("prod_cex_it", "Switch Software", mockChiedi, 6);
    expect(raccolti.length).toBe(1200);
    expect(chiamate.length).toBeGreaterThan(1);
  });

  it("Nintendo EU: parsing su nintendo_eu_sample.json e filtro physical_version_b", () => {
    const d = JSON.parse(
      fs.readFileSync(path.join(DIR_FIXTURES, "nintendo_eu_sample.json"), "utf8"),
    ) as { response: { docs: DocNintendoEu[] } };
    const parsed = d.response.docs
      .map((doc) => parseDocNintendoEu(doc, "2026-12-18"))
      .filter((x) => x !== null);
    expect(parsed.length).toBe(3);
    expect(parsed[0]?.titolo).toBe("Skylanders Imaginators");
    expect(parsed[0]?.physical_version_b).toBe(true);
    expect(parsed[0]?.data_uscita).toBe("2017-03-03");
    expect(parsed[1]?.physical_version_b).toBe(false);

    const conCodice = parseDocNintendoEu(
      {
        title: "Mario Kart 8 Deluxe",
        playable_on_txt: ["HAC"],
        physical_version_b: true,
        product_code_txt: ["HACPAABPA"],
        date_from: "2017-04-28T00:00:00Z",
      },
      "2026-12-18",
    );
    expect(conCodice?.codice_nintendo).toBe("AABPA");
    expect(costruisciQueryNintendoEu(0, 500, true)).toContain("physical_version_b%3Atrue");
  });

  it("Nintendo US: parsing hit Switch 1 e Switch 2", () => {
    const h = parseHitNintendoUs(
      {
        objectID: "abc",
        title: "Sonic X Shadow Generations",
        platform: "Nintendo Switch 2",
        publishers: ["SEGA"],
        slug: "sonic-x-shadow-generations-switch-2",
        releaseDateDisplay: "2025-06-05",
      },
      "2026-12-18",
    );
    expect(h?.piattaforma).toBe("nsw2");
    expect(h?.publisher).toBe("SEGA");
    expect(h?.url_nintendo).toContain("nintendo.com/us/store/products/");
  });

  it("Rola Games e Open Products Facts: estrae EAN-13 fisici Switch 1 e 2", () => {
    const html = fs.readFileSync(path.join(DIR_FIXTURES, "rola_sample.html"), "utf8");
    const righe = estraiRola(html);
    expect(righe.length).toBeGreaterThan(400);
    expect(righe.some((r) => r.piattaforma === "nsw2")).toBe(true);

    const opf = parseOpf(
      {
        count: 2,
        products: [
          { code: "045496420260", product_name: "Mario Kart 8 Deluxe" },
          { code: "123", product_name: "Invalido" },
        ],
      },
      "2026-12-18",
    );
    expect(opf).toHaveLength(1);
    expect(opf[0]?.ean).toBe("0045496420260");
  });

  it("Frankfurter: calcola il tasso inverso EUR per 1 unita' estera", () => {
    const cambi = parseRispostaFrankfurter(
      { base: "EUR", date: "2026-12-17", rates: { GBP: 0.85, USD: 1.1 } },
      "2026-12-18",
    );
    const gbp = cambi.find((c) => c.valuta === "GBP");
    expect(gbp?.tasso).toBe(1.176471);
    expect(gbp?.data_lettura).toBe("2026-12-17");
  });
});

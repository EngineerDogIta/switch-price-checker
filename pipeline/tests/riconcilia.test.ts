import { describe, expect, it } from "vitest";
import { riconciliaFonti, riferimentiPredefiniti } from "../src/riconcilia.js";

describe("Riconciliazione a 3 livelli e regole anti-collisione", () => {
  it("raggruppa Switch 1 e Switch 2 nello stesso Gioco con Edizioni distinte", () => {
    const res = riconciliaFonti({
      cexIt: [
        {
          ean: "0045496420260",
          titolo: "Sonic X Shadow Generations",
          titolo_norm: "sonic x shadow generations",
          categoria: "Switch Software",
          piattaforma: "nsw1",
          origine: "IT",
          valuta: "EUR",
          prezzo_vendita: 35,
          prezzo_contanti: 15,
          prezzo_permuta: 21,
          negozi: 5,
          fonte: "cex_it",
          data_lettura: "2026-12-18",
        },
        {
          ean: "0045496420611",
          titolo: "Sonic X Shadow Generations",
          titolo_norm: "sonic x shadow generations",
          categoria: "Switch 2 Software",
          piattaforma: "nsw2",
          origine: "IT",
          valuta: "EUR",
          prezzo_vendita: 45,
          prezzo_contanti: 20,
          prezzo_permuta: 28,
          negozi: 3,
          fonte: "cex_it",
          data_lettura: "2026-12-18",
        },
      ],
      cexUk: [],
      rola: [],
      opf: [],
      nintendoEu: [],
      nintendoUs: [],
      cambi: [],
      riferimentiBase: riferimentiPredefiniti("2026-12-18"),
      oggi: "2026-12-18",
    });

    expect(res.giochi).toHaveLength(1);
    expect(res.giochi[0]?.id).toBe("sonic-x-shadow-generations");
    expect(res.giochi[0]?.edizioni).toHaveLength(2);
    expect(res.giochi[0]?.edizioni.map((e) => e.piattaforma)).toEqual(["nsw1", "nsw2"]);
  });

  it("non fonde MAI due edizioni diverse e mantiene i rispettivi prezzi e barcode", () => {
    const res = riconciliaFonti({
      cexIt: [
        {
          ean: "0045496420260",
          titolo: "9 R.I.P.",
          titolo_norm: "9 r i p",
          categoria: "Switch Software",
          piattaforma: "nsw1",
          origine: "IT",
          valuta: "EUR",
          prezzo_vendita: 30,
          prezzo_contanti: 12,
          prezzo_permuta: 18,
          negozi: 2,
          fonte: "cex_it",
          data_lettura: "2026-12-18",
        },
        {
          ean: "0045496420611",
          titolo: "9 R.I.P.: Limited Edition",
          titolo_norm: "9 r i p limited edition",
          categoria: "Switch Software",
          piattaforma: "nsw1",
          origine: "IT",
          valuta: "EUR",
          prezzo_vendita: 65,
          prezzo_contanti: 28,
          prezzo_permuta: 40,
          negozi: 1,
          fonte: "cex_it",
          data_lettura: "2026-12-18",
        },
      ],
      cexUk: [],
      rola: [],
      opf: [],
      nintendoEu: [],
      nintendoUs: [],
      cambi: [],
      riferimentiBase: riferimentiPredefiniti("2026-12-18"),
      oggi: "2026-12-18",
    });

    expect(res.giochi).toHaveLength(1);
    expect(res.giochi[0]?.edizioni).toHaveLength(2);
    const std = res.giochi[0]?.edizioni.find((e) => e.id === "nsw1-standard");
    const lim = res.giochi[0]?.edizioni.find((e) => e.id === "nsw1-limited-edition");
    expect(std?.uscite[0]?.prezzi.find((p) => p.tipo === "usato_negozio")?.valore).toBe(30);
    expect(lim?.uscite[0]?.prezzi.find((p) => p.tipo === "usato_negozio")?.valore).toBe(65);
    expect(lim?.edizione_limitata).toBe(true);
  });

  it("arricchisce su match unico (The X <-> X, The) e salta i match ambigui segnalandoli nel rapporto", () => {
    const res = riconciliaFonti({
      cexIt: [
        {
          ean: "0045496420260",
          titolo: "Witcher 3: Wild Hunt, The",
          titolo_norm: "witcher 3 wild hunt the",
          categoria: "Switch Software",
          piattaforma: "nsw1",
          origine: "IT",
          valuta: "EUR",
          prezzo_vendita: 28,
          prezzo_contanti: 12,
          prezzo_permuta: 17,
          negozi: 4,
          fonte: "cex_it",
          data_lettura: "2026-12-18",
        },
        // Due edizioni con articolo diverso che creano ambiguita' su chiaveTitoloBase
        {
          ean: "0045496420048",
          titolo: "The Outer Worlds",
          titolo_norm: "the outer worlds",
          categoria: "Switch Software",
          piattaforma: "nsw1",
          origine: "IT",
          valuta: "EUR",
          prezzo_vendita: 25,
          prezzo_contanti: 10,
          prezzo_permuta: 15,
          negozi: 1,
          fonte: "cex_it",
          data_lettura: "2026-12-18",
        },
        {
          ean: "0045496425463",
          titolo: "Outer Worlds, The",
          titolo_norm: "outer worlds the",
          categoria: "Switch Software",
          piattaforma: "nsw1",
          origine: "IT",
          valuta: "EUR",
          prezzo_vendita: 26,
          prezzo_contanti: 11,
          prezzo_permuta: 16,
          negozi: 1,
          fonte: "cex_it",
          data_lettura: "2026-12-18",
        },
      ],
      cexUk: [],
      rola: [
        {
          ean: "0045496478759",
          titolo: "Outer Worlds",
          titolo_norm: "outer worlds",
          piattaforma: "nsw1",
          fonte: "rolagames",
          fonte_url: "https://www.rolagames.com/TitleListing.php",
          data_lettura: "2026-12-18",
        },
      ],
      opf: [],
      nintendoEu: [
        {
          id: "nsw1:the-witcher-3-wild-hunt",
          titolo: "The Witcher 3: Wild Hunt",
          titolo_norm: "the witcher 3 wild hunt",
          piattaforma: "nsw1",
          cartuccia: true,
          physical_version_b: true,
          digital_version_b: true,
          ciab: false,
          codice_nintendo: "AURVA",
          publisher: "CD PROJEKT",
          data_uscita: "2019-10-15",
          data_lettura: "2026-12-18",
        },
      ],
      nintendoUs: [],
      cambi: [],
      riferimentiBase: riferimentiPredefiniti("2026-12-18"),
      oggi: "2026-12-18",
    });

    const witcher = res.giochi.find((g) => g.edizioni[0]?.codice_nintendo === "AURVA");
    expect(witcher).toBeDefined();
    expect(witcher?.edizioni[0]?.uscite.some((u) => u.id === "eu-nintendo")).toBe(true);
    expect(res.statistiche.saltatiAmbigui.length).toBe(1);
    expect(res.rapportoMarkdown).toContain("Outer Worlds");
  });
});

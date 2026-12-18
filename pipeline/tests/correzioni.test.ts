import { describe, expect, it } from "vitest";
import { applicaCorrezioni } from "../src/correzioni.js";
import type { CorrezioneGioco, Gioco } from "../src/schema/index.js";

const GIOCO_BASE: Gioco = {
  id: "mario-kart-8-deluxe",
  titolo: "Mario Kart 8 Deluxe",
  titolo_norm: "mario kart 8 deluxe",
  titoli_alt: [],
  editore: "Nintendo",
  edizioni: [
    {
      id: "nsw1-standard",
      piattaforma: "nsw1",
      edizione_limitata: false,
      tirature: [],
      prezzi: [],
      uscite: [
        {
          id: "it-cex",
          regione: "EU",
          stato: "rilasciata",
          supporto: "cartuccia",
          barcode: ["0045496420260"],
          prezzi: [
            {
              tipo: "usato_negozio",
              valore: 48,
              valuta: "EUR",
              fonte: "cex_it",
              data_lettura: "2026-12-18",
            },
          ],
          fonte: "cex_it",
          data_lettura: "2026-12-18",
        },
      ],
    },
  ],
};

describe("Layer separato correzioni manuali (data/v2/correzioni/)", () => {
  it("aggiunge listino_fisico manuale, cart_id ed EAN aggiuntivi senza mutare il gioco base", () => {
    const corr: CorrezioneGioco = {
      id: "mario-kart-8-deluxe",
      edizioni: [
        {
          id: "nsw1-standard",
          prezzi: [
            {
              tipo: "listino_fisico",
              valore: 59.99,
              valuta: "EUR",
              fonte: "manuale_prezzo",
              data_lettura: "2026-12-18",
            },
          ],
          uscite: [
            {
              id: "it-cex",
              cart_id: "LA-H-AABPA-EUR",
              barcode: ["0045496420611"],
            },
          ],
        },
      ],
    };

    const fusi = applicaCorrezioni([GIOCO_BASE], [corr]);
    expect(GIOCO_BASE.edizioni[0]?.prezzi).toHaveLength(0);
    const ed = fusi[0]?.edizioni[0];
    expect(ed?.prezzi).toHaveLength(1);
    expect(ed?.prezzi[0]?.valore).toBe(59.99);
    expect(ed?.uscite[0]?.cart_id).toBe("LA-H-AABPA-EUR");
    expect(ed?.uscite[0]?.barcode).toEqual(["0045496420260", "0045496420611"]);
  });

  it("supporta tombstone rimuovi_prezzi, rimuovi_barcode e creazione nuovo_gioco", () => {
    const corrRimozione: CorrezioneGioco = {
      id: "mario-kart-8-deluxe",
      edizioni: [
        {
          id: "nsw1-standard",
          uscite: [
            {
              id: "it-cex",
              rimuovi_prezzi: [{ tipo: "usato_negozio", fonte: "cex_it" }],
              rimuovi_barcode: ["0045496420260"],
            },
          ],
        },
      ],
    };
    const corrNuovo: CorrezioneGioco = {
      id: "gioco-raro",
      nuovo_gioco: true,
      titolo: "Gioco Raro",
      titolo_norm: "gioco raro",
      edizioni: [
        {
          id: "nsw1-limited",
          piattaforma: "nsw1",
          edizione: "Limited",
          edizione_limitata: true,
          uscite: [
            {
              id: "eu-manuale",
              regione: "EU",
              supporto: "cartuccia",
              cart_id: "LA-H-RAROA-EUR",
              fonte: "manuale",
              data_lettura: "2026-12-18",
            },
          ],
        },
      ],
    };

    const fusi = applicaCorrezioni([GIOCO_BASE], [corrRimozione, corrNuovo]);
    expect(fusi).toHaveLength(2);
    const mk8 = fusi.find((g) => g.id === "mario-kart-8-deluxe");
    expect(mk8?.edizioni[0]?.uscite[0]?.prezzi).toHaveLength(0);
    expect(mk8?.edizioni[0]?.uscite[0]?.barcode).toHaveLength(0);
  });

  it("rifiuta una correzione orfana senza nuovo_gioco: true", () => {
    expect(() =>
      applicaCorrezioni([GIOCO_BASE], [{ id: "inesistente", titolo: "X" }]),
    ).toThrow(/inesistente/);
  });
});

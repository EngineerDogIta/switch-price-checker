import path from "node:path";
import { describe, expect, it } from "vitest";
import { RADICE_REPO } from "../src/esporta-json-schema.js";
import { leggiJson } from "../src/lib/io.js";
import {
  type GiocoCanonicoLegacy,
  type InputMigrazioneCanonico,
  migraDaCanonico,
  type PrezzoCorrenteLegacy,
  type ReleaseCanonicaLegacy,
  type RiferimentiLegacy,
} from "../src/migra-canonico.js";

function riferimentiBaseMock(): RiferimentiLegacy {
  return {
    cambio: {
      GBP: {
        base: "EUR",
        tasso: 1.170097,
        data_lettura: "2026-09-30",
        fonte: "frankfurter.app (tassi di riferimento BCE)",
      },
      USD: {
        base: "EUR",
        tasso: 0.880669,
        data_lettura: "2026-09-30",
        fonte: "frankfurter.app (tassi di riferimento BCE)",
      },
    },
    costante: {
      soglia_eur: "5.0",
      soglia_dispersione: "0.2",
      min_comparabili_usato: "3",
    },
    fonte: {
      cataloghi: { nome: "Cataloghi", tipo: "catalogo", url: null, licenza: null },
      cex_it: { nome: "CeX Italia", tipo: "statistica", url: "https://it.webuy.com/", licenza: null },
      deku_deals: {
        nome: "deku_deals",
        tipo: "listino",
        url: "https://www.dekudeals.com/",
        licenza: null,
      },
      nswitch_db: {
        nome: "nswitch-db",
        tipo: "catalogo",
        url: null,
        licenza: "dati curati dal repository dell'utente",
      },
      vinted_switch_deals: {
        nome: "Vinted",
        tipo: "statistica",
        url: "https://www.vinted.it/",
        licenza: null,
      },
    },
  };
}

describe("Migrazione offline data/canonico/ -> data/v2/", () => {
  it("normalizza n=0 su prezzi CeX, preserva n>=3 su usato_mediano, rimuove titoli_alt duplicati e sintetizza uscite senza cart_id", () => {
    const input: InputMigrazioneCanonico = {
      giochi: [
        {
          uid: "nsw1:AABPA",
          titolo: "Mario Kart 8 Deluxe",
          titolo_norm: "mario kart 8 deluxe",
          titoli_alt: ["mario kart 8 deluxe", "mk8dx"],
          piattaforma: "nsw1",
          supporto: "cartuccia",
          editore: "",
          data_uscita: "2017-04-28",
          codice_nintendo: "AABPA",
          cart_id: "LA-H-AABPA-EUR",
          edizione_limitata: 1,
          barcode: ["0045496420260"],
        },
        {
          uid: "nsw1:ean:0010086770100",
          titolo: "Sonic Mania",
          titolo_norm: "sonic mania",
          titoli_alt: ["sonic mania"],
          piattaforma: "nsw1",
          supporto: "cartuccia",
          editore: "SEGA",
          data_uscita: "2017-08-15",
          cart_id: null,
          edizione_limitata: 0,
          barcode: ["0010086770100"],
        },
      ],
      releases: [
        {
          cart_id: "LA-H-AABPA-EUR",
          regione: "EU",
          edizione: "Standard",
          stato: "rilasciata",
          supporto: "Cartuccia fisica",
          data_uscita: "2017-04-28",
          publisher: "Nintendo",
          chiave_naturale: "rel-eu",
          fonte: "nswitch_db",
          data_lettura: "2026-10-02",
        },
        {
          cart_id: "LA-H-ORFAN-USA",
          regione: "US",
          edizione: "Standard",
          stato: "rilasciata",
          supporto: "Cartuccia fisica",
          data_uscita: "2020-05-01",
          publisher: "Test",
          chiave_naturale: "rel-orfan",
          fonte: "nswitch_db",
          data_lettura: "2026-10-02",
        },
      ],
      prezziCorrente: {
        "nsw1:AABPA": [
          {
            tipo: "usato_negozio",
            valore: 40,
            valuta: "EUR",
            fonte: "cex_it",
            data_lettura: "2026-10-02",
            n: 0,
          },
          {
            tipo: "usato_mediano",
            valore: 32,
            valuta: "EUR",
            fonte: "vinted_switch_deals",
            data_lettura: "2026-10-02",
            n: 4,
          },
          {
            tipo: "minimo_negozio_oggi",
            valore: 44.99,
            valuta: "EUR",
            fonte: "deku_deals",
            data_lettura: "2026-10-02",
            n: 2,
          },
        ],
      },
      riferimenti: riferimentiBaseMock(),
    };

    const res1 = migraDaCanonico(input);
    const res2 = migraDaCanonico(input);
    expect(JSON.stringify(res1)).toBe(JSON.stringify(res2));

    const mario = res1.giochi.find((g) => g.id === "mario-kart-8-deluxe")!;
    expect(mario.editore).toBeUndefined();
    expect(mario.titoli_alt).toEqual(["mk8dx"]);
    const edMario = mario.edizioni[0]!;
    expect(edMario.edizione_limitata).toBe(true);
    expect(edMario.prezzi.find((p) => p.tipo === "usato_negozio")?.n).toBeUndefined();
    expect(edMario.prezzi.find((p) => p.tipo === "usato_mediano")?.n).toBe(4);
    expect(edMario.prezzi.find((p) => p.tipo === "minimo_negozio_oggi")?.n).toBe(2);

    const sonic = res1.giochi.find((g) => g.id === "sonic-mania")!;
    expect(sonic.titoli_alt).toEqual([]);
    expect(sonic.edizioni[0]!.edizione_limitata).toBe(false);
    expect(sonic.edizioni[0]!.uscite).toEqual([
      {
        id: "eu-catalogo",
        regione: "EU",
        stato: "rilasciata",
        supporto: "cartuccia",
        data_uscita: "2017-08-15",
        editore: "SEGA",
        barcode: ["0010086770100"],
        prezzi: [],
        fonte: "cataloghi",
        data_lettura: "2026-10-02",
      },
    ]);

    expect(res1.usciteSenzaGioco.uscite).toHaveLength(1);
    expect(res1.usciteSenzaGioco.uscite[0]?.cart_id).toBe("LA-H-ORFAN-USA");
  });

  it("separa le release per revisione su cart_id con base condivisa senza perdere uscite", () => {
    const input: InputMigrazioneCanonico = {
      giochi: [
        {
          uid: "nsw1:A2APB",
          titolo: "DRAGON BALL Z: KAKAROT",
          titolo_norm: "dragon ball z kakarot",
          piattaforma: "nsw1",
          supporto: "cartuccia",
          codice_nintendo: "A2APB",
          cart_id: "LA-H-A2APB-EUR",
          barcode: ["3391892014983"],
        },
        {
          uid: "nsw1:A2APB:2025-07-18",
          titolo: "Dragon Ball Z: Kakarot - Daima Edition",
          titolo_norm: "dragon ball z kakarot daima edition",
          piattaforma: "nsw1",
          supporto: "cartuccia",
          codice_nintendo: "A2APB",
          cart_id: "LA-H-A2APB-EUR1",
          barcode: ["3391892035803"],
        },
      ],
      releases: [
        {
          cart_id: "LA-H-A2APB-EUR",
          regione: "EU",
          stato: "rilasciata",
          supporto: "Cartuccia fisica",
          chiave_naturale: "k1",
          fonte: "nswitch_db",
          data_lettura: "2026-10-02",
        },
        {
          cart_id: "LA-H-A2APB-USA",
          regione: "US",
          stato: "rilasciata",
          supporto: "Cartuccia fisica",
          chiave_naturale: "k2",
          fonte: "nswitch_db",
          data_lettura: "2026-10-02",
        },
        {
          cart_id: "LA-H-A2APB-EUR1",
          regione: "EU",
          stato: "rilasciata",
          supporto: "Cartuccia fisica",
          chiave_naturale: "k3",
          fonte: "nswitch_db",
          data_lettura: "2026-10-02",
        },
      ],
      prezziCorrente: {},
      riferimenti: riferimentiBaseMock(),
    };

    const res = migraDaCanonico(input);
    const std = res.giochi.flatMap((g) => g.edizioni).find((e) =>
      e.uscite.some((u) => u.barcode.includes("3391892014983")),
    )!;
    const daima = res.giochi.flatMap((g) => g.edizioni).find((e) =>
      e.uscite.some((u) => u.barcode.includes("3391892035803")),
    )!;
    expect(std.uscite.map((u) => u.cart_id).sort()).toEqual(["LA-H-A2APB-EUR", "LA-H-A2APB-USA"]);
    expect(daima.uscite.map((u) => u.cart_id)).toEqual(["LA-H-A2APB-EUR1"]);
    expect(res.usciteSenzaGioco.uscite).toHaveLength(0);
  });

  it("migra l'intero data/canonico/ reale preservando tutte le 2914 edizioni, 3855 uscite orfane e 7870 prezzi", () => {
    const dirCanonico = path.join(RADICE_REPO, "data", "canonico");
    const res = migraDaCanonico({
      giochi: leggiJson<GiocoCanonicoLegacy[]>(path.join(dirCanonico, "giochi.json")),
      releases: leggiJson<ReleaseCanonicaLegacy[]>(path.join(dirCanonico, "releases.json")),
      prezziCorrente: leggiJson<Record<string, PrezzoCorrenteLegacy[]>>(
        path.join(dirCanonico, "prezzi", "prezzi_corrente.json"),
      ),
      riferimenti: leggiJson<RiferimentiLegacy>(path.join(dirCanonico, "riferimenti.json")),
    });

    expect(res.statistiche.edizioni).toBe(2914);
    expect(res.statistiche.usciteSenzaGioco).toBe(3855);
    expect(res.statistiche.prezzi).toBe(7870);
    expect(res.statistiche.giochi).toBeGreaterThan(2500);
  });
});

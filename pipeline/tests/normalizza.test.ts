import { describe, expect, it } from "vitest";
import {
  aEan13,
  bucketDi,
  cartIdValido,
  checksumEan13,
  chiavePiattaforma,
  chiaveScrittura,
  chiaveTitoloBase,
  codiceBaseCartId,
  ean13Valido,
  eCodiceInScatola,
  estraiCodiceNintendo,
  normalizzaDataIso,
  normalizzaPiattaforma,
  normalizzaTitolo,
  normalizzaUrlHttp,
  separaTitoloEdizione,
  slugGioco,
} from "../src/lib/normalizza.js";

describe("normalizzaTitolo e chiavi di confronto", () => {
  it("rimuove marchi registrati PRIMA di NFKD evitando suffissi 'tm'", () => {
    expect(normalizzaTitolo("Pokémon™ Violet")).toBe("pokemon violet");
    expect(normalizzaTitolo("Super Mario Odyssey®")).toBe("super mario odyssey");
  });

  it("rimuove rumore piattaforma ma preserva sempre le parole di edizione", () => {
    expect(normalizzaTitolo("Dungeons 4 - Nintendo Switch")).toBe("dungeons 4");
    expect(normalizzaTitolo("9 R.I.P. Limited Edition (NSW)")).toBe("9 r i p limited edition");
    expect(normalizzaTitolo("Sonic X Shadow Generations NSW2")).toBe(
      "sonic x shadow generations",
    );
  });

  it("chiavePiattaforma, chiaveScrittura e chiaveTitoloBase gestiscono varianti reali", () => {
    expect(chiavePiattaforma("dungeons 4 nintendo switch edition")).toBe("dungeons 4");
    expect(chiaveScrittura("the witcher 3 wild hunt")[1]).toBe(
      chiaveScrittura("witcher 3 wild hunt the")[1],
    );
    expect(chiaveTitoloBase("legend of zelda tears of the kingdom the")).toBe(
      chiaveTitoloBase("legend of zelda tears of the kingdom"),
    );
  });
});

describe("slug, bucket e separazione titolo/edizione", () => {
  it("genera slug e bucket deterministici con fallback per titoli non ASCII", () => {
    expect(slugGioco("Sonic X Shadow Generations")).toBe("sonic-x-shadow-generations");
    expect(bucketDi("sonic-x-shadow-generations")).toBe("s");
    expect(bucketDi("1-2-switch")).toBe("0-9");
    const nonAscii = slugGioco("ドラゴンクエスト");
    expect(nonAscii).toMatch(/^gioco-[a-f0-9]{8}$/);
  });

  it("separa le edizioni SKU dal titolo base senza perdere le varianti", () => {
    const base = separaTitoloEdizione("Minecraft Dungeons");
    const hero = separaTitoloEdizione("Minecraft Dungeons: Hero Edition");
    const mk8 = separaTitoloEdizione("Mario Kart 8 Deluxe");
    expect(base.slugBase).toBe("minecraft-dungeons");
    expect(base.slugEdizione).toBe("standard");
    expect(hero.slugBase).toBe("minecraft-dungeons");
    expect(hero.edizione).toBe("Hero Edition");
    expect(hero.slugEdizione).toBe("hero-edition");
    expect(mk8.slugBase).toBe("mario-kart-8-deluxe");
  });

  it("normalizzaPiattaforma mappa NSW/NSW2 e segnala gli ignoti senza indovinare", () => {
    expect(normalizzaPiattaforma("Mario NSW")).toBe("nsw1");
    expect(normalizzaPiattaforma("Metroid NSW2")).toBe("nsw2");
    expect(normalizzaPiattaforma("PlayStation 5")).toBe("non-mappato-playstation-5");
  });
});

describe("EAN-13, cart_id, codici Nintendo, URL, date e CIAB", () => {
  it("valida checksum EAN-13 e converte UPC-A a 12 cifre", () => {
    expect(checksumEan13("004549642026")).toBe(0);
    expect(ean13Valido("0045496420260")).toBe(true);
    expect(ean13Valido("0045496420269")).toBe(false);
    expect(aEan13("045496420260")).toBe("0045496420260");
    expect(aEan13("12345")).toBeNull();
  });

  it("valida cart_id a 3 o 4 parti e rifiuta celle con '/'", () => {
    expect(cartIdValido("LA-H-AEUCA-EUR")).toBe(true);
    expect(cartIdValido("LA-H-ATPDA-EUR1")).toBe(true);
    expect(cartIdValido("LA&H-BDWKB-USA")).toBe(true);
    expect(cartIdValido("LA-H-ATPDA-EUR / LA-H-ATPDC-EUR")).toBe(false);
    expect(codiceBaseCartId("LA-H-AEUCA-EUR")).toBe("LA-H-AEUCA");
  });

  it("estrae codice Nintendo da product_code_txt e filtra Code-in-a-Box", () => {
    expect(estraiCodiceNintendo(["HACMAABPA", "HACPAABPA"])).toBe("AABPA");
    expect(eCodiceInScatola("Fortnite: Code in a Box")).toBe(true);
    expect(eCodiceInScatola("Overwatch (CIAB)")).toBe(true);
    expect(eCodiceInScatola("Mario Kart 8 Deluxe")).toBe(false);
  });

  it("normalizza URL HTTP e date ISO", () => {
    expect(normalizzaUrlHttp("/en-gb/Games/Mario.html")).toBe(
      "https://www.nintendo.com/en-gb/Games/Mario.html",
    );
    expect(normalizzaUrlHttp("//media.nintendo.com/a.jpg")).toBe("https://media.nintendo.com/a.jpg");
    expect(normalizzaDataIso("2017-04-28T00:00:00Z")).toBe("2017-04-28");
    expect(normalizzaDataIso("28/04/2017")).toBe("2017-04-28");
    expect(normalizzaDataIso("TBD")).toBeUndefined();
  });
});

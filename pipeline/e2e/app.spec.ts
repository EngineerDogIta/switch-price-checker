import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { costruisciApp } from "../src/build.js";
import { costruisciPayload } from "../src/esporta.js";
import { RADICE_REPO } from "../src/esporta-json-schema.js";
import { leggiJson, scriviJsonCanonico } from "../src/lib/io.js";
import { FRASI_VIETATE_NEL_TESTO } from "../src/lib/vocabolario.js";
import { type Gioco, RiferimentiSchema } from "../src/schema/index.js";

let dirTmp = "";
let urlFixtureHtml = "";
const urlDistRepoHtml = "file://" + path.join(RADICE_REPO, "dist", "index.html");

function creaCatalogoFixture(): Gioco[] {
  const giochi: Gioco[] = [
    {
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
          codice_nintendo: "AABPA",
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
              id: "eu-standard",
              regione: "EU",
              cart_id: "LA-H-AABPA-EUR",
              edizione: "Standard",
              stato: "rilasciata",
              supporto: "cartuccia",
              data_uscita: "2017-04-28",
              barcode: ["0045496420260"],
              prezzi: [
                {
                  tipo: "usato_negozio",
                  valore: 42,
                  valuta: "EUR",
                  fonte: "cex_it",
                  data_lettura: "2026-12-18",
                },
                {
                  tipo: "acquisto_contanti",
                  valore: 22,
                  valuta: "EUR",
                  fonte: "cex_it",
                  data_lettura: "2026-12-18",
                },
                {
                  tipo: "permuta",
                  valore: 30,
                  valuta: "EUR",
                  fonte: "cex_it",
                  data_lettura: "2026-12-18",
                },
              ],
              fonte: "nswitch_db",
              data_lettura: "2026-12-18",
            },
          ],
        },
      ],
    },
    {
      id: "zelda-solo-usato",
      titolo: "Zelda Solo Usato",
      titolo_norm: "zelda solo usato",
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
              id: "eu-standard",
              regione: "EU",
              cart_id: "LA-H-ZELDA-EUR",
              stato: "rilasciata",
              supporto: "cartuccia",
              barcode: ["0045496478759"],
              prezzi: [
                {
                  tipo: "usato_negozio",
                  valore: 38,
                  valuta: "EUR",
                  fonte: "cex_it",
                  data_lettura: "2026-12-18",
                },
              ],
              fonte: "nswitch_db",
              data_lettura: "2026-12-18",
            },
          ],
        },
      ],
    },
    {
      id: "project-helios-vuoto",
      titolo: "1971 Project Helios",
      titolo_norm: "1971 project helios",
      titoli_alt: [],
      editore: "Recotechnology",
      edizioni: [
        {
          id: "nsw1-standard",
          piattaforma: "nsw1",
          edizione_limitata: false,
          tirature: [],
          prezzi: [],
          uscite: [
            {
              id: "eu-catalogo",
              regione: "EU",
              stato: "rilasciata",
              supporto: "cartuccia",
              barcode: [],
              prezzi: [],
              fonte: "cataloghi",
              data_lettura: "2026-12-18",
            },
          ],
        },
      ],
    },
    {
      id: "minecraft-dungeons",
      titolo: "Minecraft Dungeons",
      titolo_norm: "minecraft dungeons",
      titoli_alt: [],
      editore: "Mojang",
      edizioni: [
        {
          id: "nsw1-hero-edition",
          piattaforma: "nsw1",
          titolo: "Minecraft Dungeons Hero Edition",
          edizione: "Hero Edition",
          edizione_limitata: false,
          tirature: [],
          prezzi: [
            {
              tipo: "listino_fisico",
              valore: 29.9,
              valuta: "EUR",
              fonte: "manuale_prezzo",
              data_lettura: "2026-12-18",
            },
          ],
          uscite: [
            {
              id: "eu-standard",
              regione: "EU",
              cart_id: "LA-H-MCDHE-EUR",
              stato: "rilasciata",
              supporto: "cartuccia",
              barcode: ["0045496420611"],
              prezzi: [],
              fonte: "nswitch_db",
              data_lettura: "2026-12-18",
            },
          ],
        },
        {
          id: "nsw1-ultimate-edition",
          piattaforma: "nsw1",
          titolo: "Minecraft Dungeons Ultimate Edition",
          edizione: "Ultimate Edition",
          edizione_limitata: false,
          tirature: [],
          prezzi: [
            {
              tipo: "listino_fisico",
              valore: 39.99,
              valuta: "EUR",
              fonte: "manuale_prezzo",
              data_lettura: "2026-12-18",
            },
          ],
          uscite: [
            {
              id: "eu-standard",
              regione: "EU",
              cart_id: "LA-H-MCDUE-EUR",
              stato: "rilasciata",
              supporto: "cartuccia",
              barcode: ["0045496425463"],
              prezzi: [],
              fonte: "nswitch_db",
              data_lettura: "2026-12-18",
            },
          ],
        },
      ],
    },
    {
      id: "adam-wolfe",
      titolo: "Adam Wolfe",
      titolo_norm: "adam wolfe",
      titoli_alt: [],
      editore: "Mad Head Games",
      edizioni: [
        {
          id: "nsw1-standard",
          piattaforma: "nsw1",
          edizione_limitata: false,
          tirature: [],
          prezzi: [],
          uscite: [
            {
              id: "us-standard",
              regione: "US",
              cart_id: "LA-H-ADAMA-USA",
              stato: "rilasciata",
              supporto: "cartuccia",
              barcode: ["0045496420048"],
              prezzi: [],
              fonte: "nswitch_db",
              data_lettura: "2026-12-18",
            },
          ],
        },
      ],
    },
  ];

  // 65 giochi "World ..." per verificare il tetto a 60 righe con contatore "60 di N"
  for (let i = 1; i <= 65; i++) {
    giochi.push({
      id: `world-test-${i}`,
      titolo: `World Test ${i}`,
      titolo_norm: `world test ${i}`,
      titoli_alt: [],
      edizioni: [
        {
          id: "nsw1-standard",
          piattaforma: "nsw1",
          edizione_limitata: false,
          tirature: [],
          prezzi: [],
          uscite: [
            {
              id: "eu-catalogo",
              regione: "EU",
              stato: "rilasciata",
              supporto: "cartuccia",
              barcode: [],
              prezzi: [],
              fonte: "cataloghi",
              data_lettura: "2026-12-18",
            },
          ],
        },
      ],
    });
  }

  return giochi;
}

test.beforeAll(() => {
  dirTmp = fs.mkdtempSync(path.join(os.tmpdir(), "spc-e2e-"));
  const rif = RiferimentiSchema.parse(
    leggiJson(path.join(RADICE_REPO, "data", "riferimenti.json")),
  );
  const payload = costruisciPayload(
    creaCatalogoFixture(),
    rif,
    new Date("2026-12-18T10:00:00Z"),
  );
  const pathCat = path.join(dirTmp, "catalogo.json");
  scriviJsonCanonico(pathCat, payload, 1);
  const built = costruisciApp({
    radiceRepo: RADICE_REPO,
    percorsoPayload: pathCat,
    dirOut: path.join(dirTmp, "dist"),
  });
  urlFixtureHtml = "file://" + built.percorsoHtml;
});

test.afterAll(() => {
  if (dirTmp) fs.rmSync(dirTmp, { recursive: true, force: true });
});

async function apriApp(page: import("@playwright/test").Page, w = 1200, h = 900) {
  await page.setViewportSize({ width: w, height: h });
  await page.goto(urlFixtureHtml);
  await page.evaluate(() => {
    try {
      localStorage.clear();
    } catch {
      // ignora se vietato
    }
    // @ts-expect-error funzione globale definita in app.js
    if (typeof renderStorico === "function") renderStorico([]);
  });
}

async function cerca(page: import("@playwright/test").Page, testo: string) {
  const q = page.locator("#q");
  await q.fill(testo);
  await page.waitForTimeout(100);
}

test.describe("Ricerca e fallback prezzi in lista", () => {
  test("mostra listino cartuccia quando presente, fallback usato quando assente, e — senza prezzi", async ({
    page,
  }) => {
    await apriApp(page, 1200, 900);

    // 1. Con listino_fisico + usato_negozio
    await cerca(page, "mario kart");
    const rigaMario = page.locator("#lista button").first();
    await expect(rigaMario.locator(".riga-titolo")).toContainText("Mario Kart 8 Deluxe");
    await expect(rigaMario.locator(".cifra")).toContainText("59,99 €");
    await expect(rigaMario.locator(".fonte-mini")).toContainText("Listino cartuccia");
    await expect(rigaMario.locator(".minimo-mini")).toContainText("42,00 €");

    // 2. Senza listino_fisico ma con CeX usato_negozio -> fallback chiaramente etichettato "usato"
    await cerca(page, "zelda solo usato");
    const rigaZelda = page.locator("#lista button").first();
    await expect(rigaZelda.locator(".cifra")).toContainText("38,00 €");
    await expect(rigaZelda.locator(".fonte-mini")).toContainText("usato");
    await expect(rigaZelda.locator(".cifra")).not.toContainText("Listino");

    // 3. Senza nessun prezzo -> trattino lungo neutro senza lettere
    await cerca(page, "1971 project helios");
    const vuota = page.locator("#lista .cifra.vuota").first();
    const testoVuota = (await vuota.innerText()).trim();
    expect(testoVuota.charCodeAt(0)).toBe(8212);
    expect(testoVuota).not.toMatch(/[A-Za-z]/);
    await expect(vuota.locator(".fonte-mini")).toHaveCount(0);
  });

  test("sotto i 2 caratteri svuota lista e contatore; zero risultati dichiara il vuoto", async ({
    page,
  }) => {
    await apriApp(page, 390, 844);
    await cerca(page, "mario");
    expect(await page.locator("#lista button").count()).toBeGreaterThan(0);

    await cerca(page, "m");
    await expect(page.locator("#lista button")).toHaveCount(0);
    await expect(page.locator("#conteggio")).toHaveText("");

    await cerca(page, "zzzqqq");
    await expect(page.locator("#lista .nessun-risultato")).toContainText("Nessun gioco trovato");
    await expect(page.locator("#conteggio")).toHaveText("");
  });

  test("troncamento dichiarato a 60 righe sopra la lista", async ({ page }) => {
    await apriApp(page, 1200, 900);
    await cerca(page, "world");
    await expect(page.locator("#lista button")).toHaveCount(60);
    await expect(page.locator("#conteggio")).toHaveText(/^60 di \d+$/);
    const nextId = await page.evaluate(() => document.getElementById("conteggio")?.nextElementSibling?.id);
    expect(nextId).toBe("lista");
  });
});

test.describe("Scheda, storico e allineamento", () => {
  test("apertura, chiusura, reset ricerca e storico mantengono il segno allineato e date italiane", async ({
    page,
  }) => {
    await apriApp(page, 1200, 900);
    await cerca(page, "mario");
    await page.locator("#lista button").first().click();

    await expect(page.locator("#chiudi-scheda")).toBeVisible();
    await expect(page.locator('#lista button[aria-current="true"]')).toHaveCount(1);
    const bordo = await page
      .locator('#lista button[aria-current="true"]')
      .first()
      .evaluate((el) => getComputedStyle(el).borderTopColor);
    expect(bordo).toBe("rgb(179, 0, 13)");

    // Nessuna frase prescrittiva nel testo visibile della scheda
    const bodyText = (await page.locator("body").innerText()).toLowerCase();
    for (const f of FRASI_VIETATE_NEL_TESTO) {
      expect(bodyText).not.toContain(f);
    }

    // Verifica formato italiano nello storico e riapertura da storico
    const metaStorico = await page.locator("#storico .meta").first().innerText();
    expect(metaStorico).toMatch(/\d{2}\/\d{2}\/\d{4}/);
    expect(metaStorico).not.toMatch(/\d{4}-\d{2}-\d{2}/);

    // Nuova ricerca che esclude Mario chiude la scheda
    await cerca(page, "zelda");
    await expect(page.locator("#chiudi-scheda")).toHaveCount(0);
    await page.locator("#lista button").first().click();
    await expect(page.locator("#risultato .intestazione h2")).toContainText("Zelda Solo Usato");

    // Riapre Mario dallo storico
    await page.locator("#storico ul button", { hasText: "Mario Kart" }).click();
    await expect(page.locator("#q")).toHaveValue(/Mario Kart/i);
    await expect(page.locator("#risultato .intestazione h2")).toContainText("Mario Kart 8 Deluxe");
    await expect(page.locator('#lista button[aria-current="true"]')).toHaveCount(1);

    // Azzera storico con conferma
    page.once("dialog", (d) => d.accept());
    await page.locator("#storico button.azzera").click();
    await expect(page.locator("#storico ul button")).toHaveCount(0);
    await expect(page.locator("#storico .vuoto")).toBeVisible();
  });

  test("chiudi scheda ripristina lista e riporta il fuoco su #q", async ({ page }) => {
    await apriApp(page, 390, 844);
    await cerca(page, "minecraft");
    await page.locator("#lista button").first().click();
    await page.locator("#chiudi-scheda").click();
    await expect(page.locator("#chiudi-scheda")).toHaveCount(0);
    await expect(page.locator('#lista button[aria-current="true"]')).toHaveCount(0);
    expect(await page.evaluate(() => document.activeElement?.id)).toBe("q");
  });
});

test.describe("Layout responsive, segni visivi e accessibilita'", () => {
  test("desktop a 2 colonne e mobile impilato senza overflow orizzontale", async ({ page }) => {
    await apriApp(page, 1200, 900);
    await cerca(page, "mario");
    await page.locator("#lista button").first().click();
    expect(
      await page.evaluate(() => getComputedStyle(document.getElementById("vista")!).display),
    ).toBe("grid");
    const geomDesktop = await page.evaluate(() => {
      const l = document.getElementById("lista")!.getBoundingClientRect();
      const d = document.getElementById("risultato")!.getBoundingClientRect();
      return { listaRight: l.right, dettLeft: d.left };
    });
    expect(geomDesktop.listaRight).toBeLessThanOrEqual(geomDesktop.dettLeft + 1);

    for (const [w, h] of [
      [320, 800],
      [390, 844],
    ] as const) {
      await apriApp(page, w, h);
      await cerca(page, "minecraft dungeons");
      const overflowLista = await page.evaluate(
        () =>
          document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1,
      );
      expect(overflowLista).toBe(true);
      await page.locator("#lista button").first().click();
      const overflowScheda = await page.evaluate(
        () =>
          document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1,
      );
      expect(overflowScheda).toBe(true);
    }
  });

  test("suffisso edizioni visibile, badge regione solo non-EUR e bersagli tattili >= 44px", async ({
    page,
  }) => {
    await apriApp(page, 1200, 900);
    await cerca(page, "minecraft dungeons");
    const suffisso = await page.locator("#lista .t-attr").first().evaluate((t) => {
      const p = t.closest(".riga-titolo")!.querySelector(".prefisso")!;
      const rt = t.getBoundingClientRect();
      const rp = p.getBoundingClientRect();
      const s = getComputedStyle(t);
      return {
        testo: t.textContent?.trim(),
        display: s.display,
        peso: parseInt(s.fontWeight, 10),
        larghezza: rt.width,
        rigaPropria: rt.top >= rp.bottom - 1,
      };
    });
    expect(["Hero Edition", "Ultimate Edition"]).toContain(suffisso.testo);
    expect(suffisso.display).toBe("block");
    expect(suffisso.larghezza).toBeGreaterThan(0);
    expect(suffisso.rigaPropria).toBe(true);
    expect(suffisso.peso).toBeGreaterThanOrEqual(600);

    await apriApp(page, 390, 844);
    await cerca(page, "adam wolfe");
    await expect(page.locator("#lista .plat-mini .regione")).toHaveText("USA");
    await cerca(page, "minecraft");
    await expect(page.locator("#lista .regione")).toHaveCount(0);

    await cerca(page, "mario");
    await page.locator("#lista button").first().click();
    for (const sel of [
      "#q",
      "#btn-scanner",
      "#btn-foto",
      "#lista button",
      "#chiudi-scheda",
      "#storico button.azzera",
      "#storico ul button",
    ]) {
      const box = await page.locator(sel).first().boundingBox();
      expect(box, `elemento mancante: ${sel}`).not.toBeNull();
      expect(box!.height).toBeGreaterThanOrEqual(44);
      expect(box!.width).toBeGreaterThanOrEqual(44);
    }
  });

  test("accessibilita', live region, navigazione tastiera e smoke test su dist/index.html reale (2914 edizioni)", async ({
    page,
  }) => {
    await apriApp(page, 390, 844);
    expect(await page.evaluate(() => document.documentElement.lang)).toBe("it");
    await expect(page).toHaveTitle(/Prezzi Switch/);
    await expect(page.locator("#q")).toHaveAttribute("role", "searchbox");
    for (const id of ["risultato", "conteggio", "lista", "storico"]) {
      await expect(page.locator(`#${id}`)).toHaveAttribute("aria-live", "polite");
    }
    await expect(page.locator("#conteggio")).toHaveAttribute("role", "status");

    await page.locator("#q").focus();
    await page.keyboard.press("Tab");
    expect(await page.evaluate(() => document.activeElement?.id)).toBe("btn-scanner");
    await page.keyboard.press("Tab");
    expect(await page.evaluate(() => document.activeElement?.id)).toBe("btn-foto");

    await cerca(page, "zelda");
    await page.locator("#lista button").first().press("Enter");
    await expect(page.locator("#chiudi-scheda")).toBeVisible();
    await page.locator("#chiudi-scheda").press("Enter");
    await expect(page.locator("#chiudi-scheda")).toHaveCount(0);
    expect(await page.evaluate(() => document.activeElement?.id)).toBe("q");

    // Smoke test su dist/index.html del repo reale: 2914 righe e ricerca interattiva funzionante
    const errori: string[] = [];
    page.on("pageerror", (e) => errori.push(e.message));
    await page.goto(urlDistRepoHtml);
    await expect(page.locator("h1")).toHaveText("Prezzi Switch");
    // @ts-expect-error variabile globale in app.js
    const numRighe = await page.evaluate(() => GIOCHI.length);
    expect(numRighe).toBe(2914);
    await cerca(page, "mario kart");
    expect(await page.locator("#lista button").count()).toBeGreaterThan(0);
    await page.locator("#lista button").first().click();
    await expect(page.locator("#risultato .scheda")).toBeVisible();
    expect(errori).toEqual([]);
  });
});

test.describe("PWA e offline opzionale su HTTP (GitHub Pages)", () => {
  test("registra il service worker su HTTP e continua a funzionare dopo reload offline", async ({
    page,
  }) => {
    const dirDist = path.join(RADICE_REPO, "dist");
    const MIME: Record<string, string> = {
      ".html": "text/html; charset=utf-8",
      ".js": "application/javascript; charset=utf-8",
      ".css": "text/css; charset=utf-8",
      ".wasm": "application/wasm",
      ".webmanifest": "application/manifest+json; charset=utf-8",
      ".png": "image/png",
    };

    const server = http.createServer((req, res) => {
      const reqPath = new URL(req.url ?? "/", "http://127.0.0.1").pathname;
      const rel = reqPath === "/" ? "index.html" : path.posix.normalize(reqPath).replace(/^\/+/, "");
      const filePath = path.resolve(dirDist, rel);
      if (!filePath.startsWith(dirDist) || !fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
        res.writeHead(404);
        res.end("Not Found");
        return;
      }
      const ext = path.extname(filePath);
      res.writeHead(200, {
        "Content-Type": MIME[ext] ?? "application/octet-stream",
        "Cache-Control": "no-store",
      });
      fs.createReadStream(filePath).pipe(res);
    });

    await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", () => resolve()));
    const address = server.address();
    const port = typeof address === "object" && address ? address.port : 0;
    const baseUrl = `http://127.0.0.1:${port}/`;

    const errori: string[] = [];
    page.on("pageerror", (e) => errori.push(e.message));

    try {
      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto(baseUrl, { waitUntil: "load" });
      await page.evaluate(() => navigator.serviceWorker.ready);
      await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller));

      await page.context().setOffline(true);
      await page.reload({ waitUntil: "load" });

      await expect(page.locator("h1")).toHaveText("Prezzi Switch");
      // @ts-expect-error variabile globale in app.js
      const numRighe = await page.evaluate(() => GIOCHI.length);
      expect(numRighe).toBe(2914);
      await cerca(page, "mario kart");
      expect(await page.locator("#lista button").count()).toBeGreaterThan(0);
      await page.locator("#lista button").first().click();
      await expect(page.locator("#risultato .scheda")).toBeVisible();
      expect(errori).toEqual([]);
    } finally {
      await page.context().setOffline(false).catch(() => {});
      await new Promise<void>((resolve) => server.close(() => resolve()));
    }
  });
});

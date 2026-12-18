import fs from "node:fs";
import path from "node:path";
import type { RigaBarcode } from "./fonti/barcode.js";
import type { RigaCambio } from "./fonti/cambi.js";
import type { RigaCex } from "./fonti/cex.js";
import type { RigaNintendoEu } from "./fonti/nintendo-eu.js";
import type { RigaNintendoUs } from "./fonti/nintendo-us.js";
import type { DatiFonte } from "./fonti/tipi.js";
import { oggiIso } from "./fonti/tipi.js";
import { leggiJson, scriviAtomico, scriviGiochiSharded, scriviJsonCanonico } from "./lib/io.js";
import {
  chiavePiattaforma,
  chiaveScrittura,
  chiaveTitoloBase,
  eCodiceInScatola,
  normalizzaTitolo,
  separaTitoloEdizione,
  slugDaTesto,
} from "./lib/normalizza.js";
import {
  type Edizione,
  type Gioco,
  GiocoSchema,
  type Piattaforma,
  type Prezzo,
  type Regione,
  type Riferimenti,
  RiferimentiSchema,
  type Uscita,
  type UsciteSenzaGiocoFile,
  UsciteSenzaGiocoFileSchema,
} from "./schema/index.js";

export interface InputRiconciliazione {
  cexIt: RigaCex[];
  cexUk: RigaCex[];
  rola: RigaBarcode[];
  opf: RigaBarcode[];
  nintendoEu: RigaNintendoEu[];
  nintendoUs: RigaNintendoUs[];
  cambi: RigaCambio[];
  riferimentiBase: Riferimenti;
  oggi?: string;
}

export interface CasoAmbiguo {
  fonte: string;
  titolo: string;
  piattaforma: string;
  chiave: string;
  candidati: number;
}

export interface StatisticheRiconciliazione {
  giochi: number;
  edizioni: number;
  uscite: number;
  prezzi: number;
  barcode: number;
  matchNintendoEu: number;
  semiNintendoEuFisici: number;
  matchNintendoUs: number;
  matchRola: number;
  semiRola: number;
  matchOpf: number;
  saltatiAmbigui: CasoAmbiguo[];
}

export interface RisultatoRiconciliazione {
  giochi: Gioco[];
  usciteSenzaGioco: UsciteSenzaGiocoFile;
  riferimenti: Riferimenti;
  statistiche: StatisticheRiconciliazione;
  rapportoMarkdown: string;
}

interface EdizioneConContesto {
  gioco: Gioco;
  edizione: Edizione;
  titoloNorm: string;
}

export function riferimentiPredefiniti(oggi = oggiIso()): Riferimenti {
  return {
    $schema: "../../schema/riferimenti.schema.json",
    soglie: {
      soglia_eur: 5.0,
      soglia_dispersione: 0.2,
      min_comparabili_usato: 3,
    },
    cambi: {
      GBP: {
        base: "EUR",
        tasso: 1.17,
        data_lettura: oggi,
        fonte: "frankfurter.dev (tassi di riferimento BCE)",
      },
      USD: {
        base: "EUR",
        tasso: 0.88,
        data_lettura: oggi,
        fonte: "frankfurter.dev (tassi di riferimento BCE)",
      },
    },
    fonti: {
      cex_it: {
        nome: "CeX Italia",
        tipo: "statistica",
        url: "https://it.webuy.com/",
        licenza: null,
      },
      cex_uk: {
        nome: "CeX Regno Unito",
        tipo: "statistica",
        url: "https://uk.webuy.com/",
        licenza: null,
      },
      nintendo_eu: {
        nome: "Nintendo Europa",
        tipo: "catalogo",
        url: "https://www.nintendo.com/",
        licenza: null,
      },
      nintendo_us: {
        nome: "Nintendo USA",
        tipo: "catalogo",
        url: "https://www.nintendo.com/us/",
        licenza: null,
      },
      rolagames: {
        nome: "Rola Games",
        tipo: "barcode",
        url: "https://www.rolagames.com/TitleListing.php",
        licenza: null,
      },
      openproductsfacts: {
        nome: "Open Products Facts",
        tipo: "barcode",
        url: "https://world.openproductsfacts.org/",
        licenza: "ODbL v1.0",
      },
      manuale: {
        nome: "Correzione manuale",
        tipo: "catalogo",
        url: null,
        licenza: "opera dell'autore",
      },
      manuale_prezzo: {
        nome: "Prezzo segnalato a mano",
        tipo: "listino",
        url: null,
        licenza: "opera dell'autore",
      },
    },
    categorie: [
      {
        nome: "Identità",
        chiavi: {
          editore: "Editore",
          codice_nintendo: "Codice Nintendo",
          cart_id: "Codice confezione",
          data_uscita: "Data di uscita",
          anno_uscita: "Anno di uscita",
        },
      },
      {
        nome: "Edizione",
        chiavi: {
          edizione_limitata: "Edizione limitata",
        },
      },
    ],
  };
}

function aggiungiPrezzoUnico(lista: Prezzo[], nuovo: Prezzo): void {
  const idx = lista.findIndex((p) => p.tipo === nuovo.tipo && p.fonte === nuovo.fonte);
  if (idx === -1) {
    lista.push(nuovo);
    return;
  }
  const esistente = lista[idx];
  if (!esistente) return;
  // Mantiene il valore piu' recente o, a parita' di data, il piu' basso per acquisto
  if (nuovo.data_lettura > esistente.data_lettura || nuovo.valore < esistente.valore) {
    lista[idx] = nuovo;
  }
}

function aggiungiBarcodeUnico(lista: string[], ean: string): void {
  if (ean && !lista.includes(ean)) {
    lista.push(ean);
  }
}

function garantisciIdEdizioneUnico(gioco: Gioco, baseId: string, titoloNorm: string): string {
  const usati = new Set(gioco.edizioni.map((e) => e.id));
  if (!usati.has(baseId)) return baseId;
  const suff = slugDaTesto(titoloNorm).slice(0, 24);
  const conSuff = suff && !baseId.endsWith(suff) ? `${baseId}-${suff}` : baseId;
  if (/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(conSuff) && !usati.has(conSuff)) {
    return conSuff;
  }
  let n = 2;
  while (usati.has(`${baseId}-${n}`)) n++;
  return `${baseId}-${n}`;
}

function prezziDaCex(r: RigaCex): Prezzo[] {
  const out: Prezzo[] = [];
  const mapping: Array<[number | null, Prezzo["tipo"]]> = [
    [r.prezzo_vendita, "usato_negozio"],
    [r.prezzo_contanti, "acquisto_contanti"],
    [r.prezzo_permuta, "permuta"],
  ];
  for (const [valore, tipo] of mapping) {
    if (valore !== null && valore > 0) {
      out.push({
        tipo,
        valore,
        valuta: r.valuta,
        fonte: r.fonte,
        data_lettura: r.data_lettura,
      });
    }
  }
  return out;
}

function costruisciIndici(voci: EdizioneConContesto[]) {
  const perTitolo = new Map<string, EdizioneConContesto[]>();
  const perPlat = new Map<string, EdizioneConContesto[]>();
  const perCompatto = new Map<string, EdizioneConContesto[]>();
  const perOrdinato = new Map<string, EdizioneConContesto[]>();
  const perBase = new Map<string, EdizioneConContesto[]>();

  const push = (mappa: Map<string, EdizioneConContesto[]>, k: string, v: EdizioneConContesto) => {
    if (!k) return;
    const arr = mappa.get(k);
    if (arr) arr.push(v);
    else mappa.set(k, [v]);
  };

  for (const voce of voci) {
    const p = voce.edizione.piattaforma;
    const tn = voce.titoloNorm;
    push(perTitolo, `${p}::${tn}`, voce);
    push(perTitolo, `*::${tn}`, voce);

    const kp = chiavePiattaforma(tn);
    push(perPlat, `${p}::${kp}`, voce);
    push(perPlat, `*::${kp}`, voce);

    const [comp, ord] = chiaveScrittura(tn);
    push(perCompatto, `${p}::${comp}`, voce);
    push(perCompatto, `*::${comp}`, voce);
    push(perOrdinato, `${p}::${ord}`, voce);
    push(perOrdinato, `*::${ord}`, voce);

    const kb = chiaveTitoloBase(tn);
    push(perBase, `${p}::${kb}`, voce);
    push(perBase, `*::${kb}`, voce);
  }

  return { perTitolo, perPlat, perCompatto, perOrdinato, perBase };
}

type EsitoRicerca =
  | { stato: "trovato"; voce: EdizioneConContesto; chiave: string }
  | { stato: "ambiguo"; chiave: string; candidati: number }
  | { stato: "nessuno" };

function trovaEdizioneUnica(
  indici: ReturnType<typeof costruisciIndici>,
  titoloNorm: string,
  piattaforma: Piattaforma | "da_risolvere",
): EsitoRicerca {
  if (!titoloNorm) return { stato: "nessuno" };
  const scope = piattaforma === "da_risolvere" ? "*" : piattaforma;
  const [comp, ord] = chiaveScrittura(titoloNorm);
  const passi: Array<[string, Map<string, EdizioneConContesto[]>, string]> = [
    ["titolo", indici.perTitolo, `${scope}::${titoloNorm}`],
    ["piattaforma", indici.perPlat, `${scope}::${chiavePiattaforma(titoloNorm)}`],
    ["scrittura_compatto", indici.perCompatto, `${scope}::${comp}`],
    ["scrittura_ordinato", indici.perOrdinato, `${scope}::${ord}`],
    ["titolo_base", indici.perBase, `${scope}::${chiaveTitoloBase(titoloNorm)}`],
  ];

  for (const [nomeChiave, mappa, k] of passi) {
    const candidati = mappa.get(k);
    if (!candidati || candidati.length === 0) continue;
    // Deduplica per riferimento Edizione
    const unici = [...new Map(candidati.map((c) => [`${c.gioco.id}::${c.edizione.id}`, c])).values()];
    if (unici.length === 1 && unici[0]) {
      return { stato: "trovato", voce: unici[0], chiave: nomeChiave };
    }
    if (unici.length > 1) {
      return { stato: "ambiguo", chiave: nomeChiave, candidati: unici.length };
    }
  }
  return { stato: "nessuno" };
}

/**
 * Riconcilia tutte le fonti grezze nella gerarchia canonica a 3 livelli:
 * `Gioco` -> `Edizione` -> `Uscita` (con prezzi e barcode a livello scatola).
 */
export function riconciliaFonti(inp: InputRiconciliazione): RisultatoRiconciliazione {
  const oggi = inp.oggi ?? oggiIso();
  const giochiPerId = new Map<string, Gioco>();
  const vociPerChiaveEd = new Map<string, EdizioneConContesto>();
  const saltatiAmbigui: CasoAmbiguo[] = [];

  const assicuraGiocoEdizione = (
    titoloGrezzo: string,
    piattaforma: Piattaforma,
    editore?: string,
    titoloNormEsplicito?: string,
  ): EdizioneConContesto => {
    const sep = separaTitoloEdizione(titoloGrezzo);
    const titoloNorm = titoloNormEsplicito || normalizzaTitolo(sep.titoloPulito) || normalizzaTitolo(titoloGrezzo);
    const chiaveEd = `${piattaforma}::${titoloNorm}`;
    const esistente = vociPerChiaveEd.get(chiaveEd);
    if (esistente) {
      if (editore && !esistente.gioco.editore) esistente.gioco.editore = editore;
      return esistente;
    }

    let gioco = giochiPerId.get(sep.slugBase);
    if (!gioco) {
      gioco = {
        $schema: "../../../../schema/gioco.schema.json",
        id: sep.slugBase,
        titolo: sep.titoloBase,
        titolo_norm: normalizzaTitolo(sep.titoloBase) || titoloNorm,
        titoli_alt: [],
        ...(editore ? { editore } : {}),
        edizioni: [],
      };
      giochiPerId.set(gioco.id, gioco);
    } else if (editore && !gioco.editore) {
      gioco.editore = editore;
    }

    const baseIdEdizione = `${piattaforma}-${sep.slugEdizione}`;
    const idEdizione = garantisciIdEdizioneUnico(gioco, baseIdEdizione, titoloNorm);
    const nuovaEd: Edizione = {
      id: idEdizione,
      piattaforma,
      ...(sep.edizione ? { titolo: sep.titoloPulito, edizione: sep.edizione } : {}),
      edizione_limitata: /\b(limited|collector'?s?)\b/i.test(sep.edizione ?? ""),
      tirature: [],
      prezzi: [],
      uscite: [],
    };
    gioco.edizioni.push(nuovaEd);
    const voce: EdizioneConContesto = { gioco, edizione: nuovaEd, titoloNorm };
    vociPerChiaveEd.set(chiaveEd, voce);
    return voce;
  };

  const aggiungiOAggiornaUscita = (
    ed: Edizione,
    nuova: Omit<Uscita, "barcode" | "prezzi"> & { barcode?: string[]; prezzi?: Prezzo[] },
  ): void => {
    let uscita = ed.uscite.find((u) => u.id === nuova.id);
    if (!uscita) {
      uscita = {
        id: nuova.id,
        regione: nuova.regione,
        ...(nuova.cart_id ? { cart_id: nuova.cart_id } : {}),
        ...(nuova.edizione ? { edizione: nuova.edizione } : {}),
        stato: nuova.stato,
        supporto: "cartuccia",
        ...(nuova.data_uscita ? { data_uscita: nuova.data_uscita } : {}),
        ...(nuova.editore ? { editore: nuova.editore } : {}),
        ...(nuova.numero_lp ? { numero_lp: nuova.numero_lp } : {}),
        barcode: [],
        prezzi: [],
        fonte: nuova.fonte,
        data_lettura: nuova.data_lettura,
      };
      ed.uscite.push(uscita);
    } else {
      if (nuova.data_uscita && !uscita.data_uscita) uscita.data_uscita = nuova.data_uscita;
      if (nuova.editore && !uscita.editore) uscita.editore = nuova.editore;
      if (nuova.cart_id && !uscita.cart_id) uscita.cart_id = nuova.cart_id;
    }
    for (const bc of nuova.barcode ?? []) {
      aggiungiBarcodeUnico(uscita.barcode, bc);
    }
    for (const p of nuova.prezzi ?? []) {
      aggiungiPrezzoUnico(uscita.prezzi, p);
    }
  };

  // 1. Seed da CeX IT (EUR) e CeX UK (GBP) — sempre versioni fisiche con EAN e prezzi
  for (const [uscitaId, righe] of [
    ["it-cex", inp.cexIt],
    ["uk-cex", inp.cexUk],
  ] as const) {
    for (const r of righe) {
      if (eCodiceInScatola(r.titolo)) continue;
      const voce = assicuraGiocoEdizione(r.titolo, r.piattaforma, undefined, r.titolo_norm);
      aggiungiOAggiornaUscita(voce.edizione, {
        id: uscitaId,
        regione: "EU",
        stato: "rilasciata",
        supporto: "cartuccia",
        barcode: [r.ean],
        prezzi: prezziDaCex(r),
        fonte: r.fonte,
        data_lettura: r.data_lettura,
      });
    }
  }

  // 2. Rola Games (US EAN-13): aggancio unico su edizioni note, o seed di nuove edizioni US
  let matchRola = 0;
  let semiRola = 0;
  const indiciPreRola = costruisciIndici([...vociPerChiaveEd.values()]);
  for (const r of inp.rola) {
    if (r.piattaforma !== "nsw1" && r.piattaforma !== "nsw2") continue;
    if (eCodiceInScatola(r.titolo)) continue;
    const esito = trovaEdizioneUnica(indiciPreRola, r.titolo_norm, r.piattaforma);
    let target: EdizioneConContesto;
    if (esito.stato === "trovato") {
      target = esito.voce;
      matchRola++;
    } else if (esito.stato === "ambiguo") {
      saltatiAmbigui.push({
        fonte: "rolagames",
        titolo: r.titolo,
        piattaforma: r.piattaforma,
        chiave: esito.chiave,
        candidati: esito.candidati,
      });
      continue;
    } else {
      target = assicuraGiocoEdizione(r.titolo, r.piattaforma, undefined, r.titolo_norm);
      semiRola++;
    }
    aggiungiOAggiornaUscita(target.edizione, {
      id: "us-rola",
      regione: "US",
      stato: "rilasciata",
      supporto: "cartuccia",
      barcode: [r.ean],
      prezzi: [],
      fonte: "rolagames",
      data_lettura: r.data_lettura,
    });
  }

  // 3. Nintendo EU (Solr): arricchimento su match unico + seed di titoli fisici ufficiali
  let matchNintendoEu = 0;
  let semiNintendoEuFisici = 0;
  const indiciPreEu = costruisciIndici([...vociPerChiaveEd.values()]);
  for (const r of inp.nintendoEu) {
    if (r.piattaforma !== "nsw1" && r.piattaforma !== "nsw2") continue;
    if (r.ciab || eCodiceInScatola(r.titolo)) continue;
    const esito = trovaEdizioneUnica(indiciPreEu, r.titolo_norm, r.piattaforma);
    let target: EdizioneConContesto;
    if (esito.stato === "trovato") {
      target = esito.voce;
      matchNintendoEu++;
    } else if (esito.stato === "ambiguo") {
      saltatiAmbigui.push({
        fonte: "nintendo_eu",
        titolo: r.titolo,
        piattaforma: r.piattaforma,
        chiave: esito.chiave,
        candidati: esito.candidati,
      });
      continue;
    } else if (r.physical_version_b) {
      target = assicuraGiocoEdizione(r.titolo, r.piattaforma, r.publisher, r.titolo_norm);
      semiNintendoEuFisici++;
    } else {
      continue;
    }

    const ed = target.edizione;
    if (r.publisher && !target.gioco.editore) target.gioco.editore = r.publisher;
    if (r.boxart && !ed.boxart) ed.boxart = r.boxart;
    if (r.url_nintendo && !ed.url_nintendo) ed.url_nintendo = r.url_nintendo;
    if (r.codice_nintendo && !ed.codice_nintendo) ed.codice_nintendo = r.codice_nintendo;
    // Preferisce il casing pulito di Nintendo EU sul titolo base se il gioco e' nato da CeX
    const sepEu = separaTitoloEdizione(r.titolo);
    if (!sepEu.edizione && target.gioco.titolo === target.gioco.titolo.toUpperCase()) {
      target.gioco.titolo = sepEu.titoloBase;
    }
    aggiungiOAggiornaUscita(ed, {
      id: "eu-nintendo",
      regione: "EU",
      stato: "rilasciata",
      supporto: "cartuccia",
      ...(r.data_uscita ? { data_uscita: r.data_uscita } : {}),
      ...(r.publisher ? { editore: r.publisher } : {}),
      barcode: [],
      prezzi: [],
      fonte: "nintendo_eu",
      data_lettura: r.data_lettura,
    });
  }

  // 4. Nintendo US (Algolia): solo arricchimento su match unico (no seed per evitare digital-only)
  let matchNintendoUs = 0;
  const indiciPreUs = costruisciIndici([...vociPerChiaveEd.values()]);
  for (const r of inp.nintendoUs) {
    if (r.ciab || eCodiceInScatola(r.titolo)) continue;
    const esito = trovaEdizioneUnica(indiciPreUs, r.titolo_norm, r.piattaforma);
    if (esito.stato === "ambiguo") {
      saltatiAmbigui.push({
        fonte: "nintendo_us",
        titolo: r.titolo,
        piattaforma: r.piattaforma,
        chiave: esito.chiave,
        candidati: esito.candidati,
      });
      continue;
    }
    if (esito.stato !== "trovato") continue;
    matchNintendoUs++;
    const { gioco, edizione: ed } = esito.voce;
    if (r.publisher && !gioco.editore) gioco.editore = r.publisher;
    if (r.boxart && !ed.boxart) ed.boxart = r.boxart;
    if (r.url_nintendo && !ed.url_nintendo) ed.url_nintendo = r.url_nintendo;
    aggiungiOAggiornaUscita(ed, {
      id: "us-nintendo",
      regione: "US",
      stato: "rilasciata",
      supporto: "cartuccia",
      ...(r.data_uscita ? { data_uscita: r.data_uscita } : {}),
      ...(r.publisher ? { editore: r.publisher } : {}),
      barcode: [],
      prezzi: [],
      fonte: "nintendo_us",
      data_lettura: r.data_lettura,
    });
  }

  // 5. Open Products Facts (ODbL): solo arricchimento barcode su match unico
  let matchOpf = 0;
  const indiciPreOpf = costruisciIndici([...vociPerChiaveEd.values()]);
  for (const r of inp.opf) {
    if (eCodiceInScatola(r.titolo)) continue;
    const esito = trovaEdizioneUnica(indiciPreOpf, r.titolo_norm, r.piattaforma);
    if (esito.stato === "ambiguo") {
      saltatiAmbigui.push({
        fonte: "openproductsfacts",
        titolo: r.titolo,
        piattaforma: r.piattaforma,
        chiave: esito.chiave,
        candidati: esito.candidati,
      });
      continue;
    }
    if (esito.stato !== "trovato") continue;
    matchOpf++;
    aggiungiOAggiornaUscita(esito.voce.edizione, {
      id: "eu-opf",
      regione: "EU",
      stato: "rilasciata",
      supporto: "cartuccia",
      barcode: [r.ean],
      prezzi: [],
      fonte: "openproductsfacts",
      data_lettura: r.data_lettura,
    });
  }

  // 6. Normalizzazione deterministica e validazione Zod di ogni gioco
  const giochi: Gioco[] = [];
  let totEdizioni = 0;
  let totUscite = 0;
  let totPrezzi = 0;
  let totBarcode = 0;

  for (const g of [...giochiPerId.values()].sort((a, b) => a.id.localeCompare(b.id))) {
    g.edizioni.sort(
      (a, b) => a.piattaforma.localeCompare(b.piattaforma) || a.id.localeCompare(b.id),
    );
    for (const ed of g.edizioni) {
      ed.uscite.sort((a, b) => a.regione.localeCompare(b.regione) || a.id.localeCompare(b.id));
      ed.prezzi.sort((a, b) => a.tipo.localeCompare(b.tipo) || a.fonte.localeCompare(b.fonte));
      for (const u of ed.uscite) {
        u.barcode.sort();
        u.prezzi.sort((a, b) => a.tipo.localeCompare(b.tipo) || a.fonte.localeCompare(b.fonte));
        totUscite++;
        totPrezzi += u.prezzi.length;
        totBarcode += u.barcode.length;
      }
      totEdizioni++;
      totPrezzi += ed.prezzi.length;
    }
    giochi.push(GiocoSchema.parse(g));
  }

  // Aggiorna i cambi in riferimenti.json mantenendo eventuali fallback precedenti
  const nuoviCambi = { ...inp.riferimentiBase.cambi };
  for (const c of inp.cambi) {
    nuoviCambi[c.valuta] = {
      base: c.base,
      tasso: c.tasso,
      data_lettura: c.data_lettura,
      fonte: c.fonte,
    };
  }
  const riferimenti = RiferimentiSchema.parse({
    ...inp.riferimentiBase,
    $schema: "../../schema/riferimenti.schema.json",
    cambi: nuoviCambi,
  });

  const usciteSenzaGioco: UsciteSenzaGiocoFile = UsciteSenzaGiocoFileSchema.parse({
    $schema: "../../../schema/uscite-senza-gioco.schema.json",
    uscite: [],
  });

  const statistiche: StatisticheRiconciliazione = {
    giochi: giochi.length,
    edizioni: totEdizioni,
    uscite: totUscite,
    prezzi: totPrezzi,
    barcode: totBarcode,
    matchNintendoEu,
    semiNintendoEuFisici,
    matchNintendoUs,
    matchRola,
    semiRola,
    matchOpf,
    saltatiAmbigui,
  };

  const righeReport = [
    `# Rapporto di riconciliazione (${oggi})`,
    "",
    "| Metrica | Valore |",
    "|---|---|",
    `| Giochi canonici | ${statistiche.giochi} |`,
    `| Edizioni fisiche (righe app) | ${statistiche.edizioni} |`,
    `| Uscite regionali | ${statistiche.uscite} |`,
    `| Rilevazioni di prezzo | ${statistiche.prezzi} |`,
    `| Barcode EAN-13 | ${statistiche.barcode} |`,
    `| Match Nintendo EU | ${statistiche.matchNintendoEu} (+${statistiche.semiNintendoEuFisici} nuovi fisici) |`,
    `| Match Nintendo US | ${statistiche.matchNintendoUs} |`,
    `| Match Rola Games | ${statistiche.matchRola} (+${statistiche.semiRola} nuovi) |`,
    `| Match Open Products Facts | ${statistiche.matchOpf} |`,
    `| Saltati per ambiguita' | ${statistiche.saltatiAmbigui.length} |`,
    "",
  ];

  if (saltatiAmbigui.length > 0) {
    righeReport.push("## Elementi saltati per match ambiguo (primi 50)");
    righeReport.push("");
    for (const a of saltatiAmbigui.slice(0, 50)) {
      righeReport.push(
        `- \`${a.fonte}\` (${a.piattaforma}): **${a.titolo}** — chiave \`${a.chiave}\` (${a.candidati} candidati)`,
      );
    }
    righeReport.push("");
  }

  return {
    giochi,
    usciteSenzaGioco,
    riferimenti,
    statistiche,
    rapportoMarkdown: righeReport.join("\n"),
  };
}

function caricaFonteOpzionale<T>(percorso: string): T[] {
  if (!fs.existsSync(percorso)) return [];
  const d = leggiJson<DatiFonte<T>>(percorso);
  return Array.isArray(d.righe) ? d.righe : [];
}

/** Esegue la riconciliazione leggendo `data/v2/fonti/` e scrivendo `data/v2/`. */
export function eseguiRiconciliazioneSuDisco(dirV2: string): RisultatoRiconciliazione {
  const dirFonti = path.join(dirV2, "fonti");
  const pathRif = path.join(dirV2, "riferimenti.json");
  const riferimentiBase = fs.existsSync(pathRif)
    ? RiferimentiSchema.parse(leggiJson(pathRif))
    : riferimentiPredefiniti();

  const risultato = riconciliaFonti({
    cexIt: caricaFonteOpzionale<RigaCex>(path.join(dirFonti, "cex_it.json")),
    cexUk: caricaFonteOpzionale<RigaCex>(path.join(dirFonti, "cex_uk.json")),
    rola: caricaFonteOpzionale<RigaBarcode>(path.join(dirFonti, "rolagames.json")),
    opf: caricaFonteOpzionale<RigaBarcode>(path.join(dirFonti, "openproductsfacts.json")),
    nintendoEu: caricaFonteOpzionale<RigaNintendoEu>(path.join(dirFonti, "nintendo_eu.json")),
    nintendoUs: caricaFonteOpzionale<RigaNintendoUs>(path.join(dirFonti, "nintendo_us.json")),
    cambi: caricaFonteOpzionale<RigaCambio>(path.join(dirFonti, "cambi.json")),
    riferimentiBase,
  });

  scriviGiochiSharded(path.join(dirV2, "giochi"), risultato.giochi, true);
  scriviJsonCanonico(
    path.join(dirV2, "uscite_senza_gioco", "uscite.json"),
    risultato.usciteSenzaGioco,
  );
  scriviJsonCanonico(pathRif, risultato.riferimenti);
  scriviAtomico(path.join(dirV2, "rapporto-riconciliazione.md"), risultato.rapportoMarkdown);

  console.log(
    `riconciliazione ok: ${risultato.statistiche.giochi} giochi, ${risultato.statistiche.edizioni} edizioni, ` +
      `${risultato.statistiche.prezzi} prezzi, ${risultato.statistiche.barcode} barcode, ` +
      `${risultato.statistiche.saltatiAmbigui.length} ambigui saltati`,
  );
  return risultato;
}

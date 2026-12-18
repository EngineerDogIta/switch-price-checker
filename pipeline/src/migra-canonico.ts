import fs from "node:fs";
import path from "node:path";
import { leggiJson, scriviGiochiSharded, scriviJsonCanonico } from "./lib/io.js";
import {
  codiceBaseCartId,
  normalizzaTitolo,
  normalizzaUrlHttp,
  separaTitoloEdizione,
  slugDaTesto,
} from "./lib/normalizza.js";
import {
  type CategoriaCaratteristiche,
  type Edizione,
  type Gioco,
  GiocoSchema,
  type Piattaforma,
  type Prezzo,
  type Regione,
  type Riferimenti,
  RiferimentiSchema,
  type Uscita,
  type UscitaSenzaGioco,
  type UsciteSenzaGiocoFile,
  UsciteSenzaGiocoFileSchema,
} from "./schema/index.js";

export interface GiocoCanonicoLegacy {
  uid: string;
  titolo: string;
  titolo_norm: string;
  titoli_alt?: string[] | null;
  piattaforma: string;
  supporto: string;
  editore?: string | null;
  data_uscita?: string | null;
  codice_nintendo?: string | null;
  cart_id?: string | null;
  numero_catalogo?: string | null;
  edizione?: string | null;
  edizione_limitata?: number | boolean | null;
  regione_edizione?: string | null;
  regione_cartuccia?: string | null;
  tirature?: Array<[string, number | null]> | null;
  boxart?: string | null;
  url_nintendo?: string | null;
  barcode?: string[] | null;
}

export interface ReleaseCanonicaLegacy {
  cart_id: string;
  regione: string;
  edizione?: string | null;
  numero_lp?: string | null;
  stato: string;
  supporto: string;
  data_uscita?: string | null;
  publisher?: string | null;
  chiave_naturale: string;
  fonte: string;
  data_lettura: string;
  uid?: string | null;
}

export interface PrezzoCorrenteLegacy {
  tipo: string;
  valore: number;
  valuta?: string | null;
  fonte: string;
  data_lettura: string;
  n?: number | null;
}

export interface RiferimentiLegacy {
  cambio: Record<
    string,
    {
      base: string;
      data_lettura: string;
      fonte: string;
      tasso: number;
    }
  >;
  costante: Record<string, string>;
  fonte: Record<
    string,
    {
      nome: string;
      tipo: string;
      url: string | null;
      licenza: string | null;
    }
  >;
}

export interface InputMigrazioneCanonico {
  giochi: GiocoCanonicoLegacy[];
  releases: ReleaseCanonicaLegacy[];
  prezziCorrente: Record<string, PrezzoCorrenteLegacy[]>;
  riferimenti: RiferimentiLegacy;
}

export interface StatisticheMigrazione {
  giochi: number;
  edizioni: number;
  uscite: number;
  usciteSenzaGioco: number;
  prezzi: number;
  barcode: number;
}

export interface RisultatoMigrazioneCanonico {
  giochi: Gioco[];
  usciteSenzaGioco: UsciteSenzaGiocoFile;
  riferimenti: Riferimenti;
  statistiche: StatisticheMigrazione;
}

export const CATEGORIE_PREDEFINITE: CategoriaCaratteristiche[] = [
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
];

function testoOpzionale(v: string | null | undefined): string | undefined {
  const pulito = typeof v === "string" ? v.trim() : "";
  return pulito || undefined;
}

function eTuttoMaiuscolo(testo: string): boolean {
  const lettere = testo.replace(/[^a-zA-ZÀ-ÿ]/g, "");
  return lettere.length > 0 && lettere === lettere.toUpperCase();
}

function suffissoRevisione(cartId: string | null | undefined): string {
  if (!cartId) return "";
  const ultimo = cartId.split("-").pop() ?? "";
  const m = /(\d+)$/.exec(ultimo);
  return m?.[1] ?? "";
}

function idUnico(base: string, usati: Set<string>, suffissoFallback?: string): string {
  const pulito = slugDaTesto(base) || "elemento";
  if (!usati.has(pulito)) {
    usati.add(pulito);
    return pulito;
  }
  if (suffissoFallback) {
    const sf = slugDaTesto(suffissoFallback);
    if (sf) {
      const candidato = `${pulito}-${sf}`;
      if (!usati.has(candidato)) {
        usati.add(candidato);
        return candidato;
      }
    }
  }
  let n = 2;
  while (usati.has(`${pulito}-${n}`)) n++;
  const finale = `${pulito}-${n}`;
  usati.add(finale);
  return finale;
}

function statoRelease(raw: string): "rilasciata" | "annunciata" {
  return raw === "annunciata" ? "annunciata" : "rilasciata";
}

function costruisciUscitaDaRelease(
  id: string,
  r: ReleaseCanonicaLegacy,
  barcode: string[] = [],
): Uscita {
  const edizione = testoOpzionale(r.edizione);
  const dataUscita = testoOpzionale(r.data_uscita);
  const editore = testoOpzionale(r.publisher);
  const numeroLp = testoOpzionale(r.numero_lp);
  return {
    id,
    regione: r.regione as Regione,
    cart_id: r.cart_id,
    ...(edizione ? { edizione } : {}),
    stato: statoRelease(r.stato),
    supporto: "cartuccia",
    ...(dataUscita ? { data_uscita: dataUscita } : {}),
    ...(editore ? { editore } : {}),
    ...(numeroLp ? { numero_lp: numeroLp } : {}),
    barcode: [...new Set(barcode)].sort(),
    prezzi: [],
    fonte: r.fonte,
    data_lettura: r.data_lettura,
  };
}

function costruisciRiferimenti(raw: RiferimentiLegacy): Riferimenti {
  const c = raw.costante;
  const sogliaEur = Number.parseFloat(c.soglia_eur ?? "5.0");
  const sogliaDisp = Number.parseFloat(c.soglia_dispersione ?? "0.2");
  const minComp = Number.parseInt(c.min_comparabili_usato ?? "3", 10);

  return RiferimentiSchema.parse({
    $schema: "../../schema/riferimenti.schema.json",
    soglie: {
      soglia_eur: Number.isFinite(sogliaEur) && sogliaEur > 0 ? sogliaEur : 5.0,
      soglia_dispersione: Number.isFinite(sogliaDisp) && sogliaDisp > 0 ? sogliaDisp : 0.2,
      min_comparabili_usato: Number.isInteger(minComp) && minComp >= 3 ? minComp : 3,
    },
    cambi: Object.fromEntries(
      Object.entries(raw.cambio)
        .sort(([a], [b]) => a.localeCompare(b))
        .map(([valuta, info]) => [
          valuta,
          {
            base: info.base as "EUR",
            tasso: info.tasso,
            data_lettura: info.data_lettura,
            fonte: info.fonte,
          },
        ]),
    ),
    fonti: Object.fromEntries(
      Object.entries(raw.fonte)
        .sort(([a], [b]) => a.localeCompare(b))
        .map(([chiave, meta]) => [
          chiave,
          {
            nome: meta.nome,
            tipo: meta.tipo,
            url: meta.url ?? null,
            licenza: meta.licenza ?? null,
          },
        ]),
    ),
    categorie: CATEGORIE_PREDEFINITE,
  });
}

/**
 * Converte deterministicamente i domini piatti storici (`data/canonico/`) nella gerarchia
 * a 3 livelli `Gioco -> Edizione -> Uscita` (`data/v2/`), senza alcuna chiamata di rete.
 */
export function migraDaCanonico(input: InputMigrazioneCanonico): RisultatoMigrazioneCanonico {
  const riferimenti = costruisciRiferimenti(input.riferimenti);

  // Data snapshot deterministica derivata dalle letture storiche (zero orologio di sistema)
  const dateLettura = [
    ...input.releases.map((r) => r.data_lettura),
    ...Object.values(input.riferimenti.cambio).map((c) => c.data_lettura),
  ]
    .filter((d) => /^\d{4}-\d{2}-\d{2}$/.test(d))
    .sort();
  const dataSnapshot = dateLettura[dateLettura.length - 1] ?? "2026-10-02";

  const giochiOrdinati = [...input.giochi].sort((a, b) => a.uid.localeCompare(b.uid));

  const releasesPerBase = new Map<string, ReleaseCanonicaLegacy[]>();
  for (const r of input.releases) {
    const base = codiceBaseCartId(r.cart_id);
    if (!base) continue;
    const lista = releasesPerBase.get(base);
    if (lista) lista.push(r);
    else releasesPerBase.set(base, [r]);
  }

  const giochiPerBase = new Map<string, GiocoCanonicoLegacy[]>();
  for (const g of giochiOrdinati) {
    const base = codiceBaseCartId(g.cart_id);
    if (!base) continue;
    const lista = giochiPerBase.get(base);
    if (lista) lista.push(g);
    else giochiPerBase.set(base, [g]);
  }

  interface GruppoGiocoTemp {
    gioco: Gioco;
    altSet: Set<string>;
    titoloOriginalePerEdizione: Map<Edizione, string>;
    idEdizioniUsati: Set<string>;
  }

  const gruppiPerId = new Map<string, GruppoGiocoTemp>();

  for (const g of giochiOrdinati) {
    const sep = separaTitoloEdizione(g.titolo);
    const giocoId = sep.slugBase;
    const editore = testoOpzionale(g.editore);

    let gruppo = gruppiPerId.get(giocoId);
    if (!gruppo) {
      gruppo = {
        gioco: {
          $schema: "../../../../schema/gioco.schema.json",
          id: giocoId,
          titolo: sep.titoloBase,
          titolo_norm: normalizzaTitolo(sep.titoloBase) || g.titolo_norm,
          titoli_alt: [],
          ...(editore ? { editore } : {}),
          edizioni: [],
        },
        altSet: new Set<string>(),
        titoloOriginalePerEdizione: new Map<Edizione, string>(),
        idEdizioniUsati: new Set<string>(),
      };
      gruppiPerId.set(giocoId, gruppo);
    } else {
      if (editore && !gruppo.gioco.editore) {
        gruppo.gioco.editore = editore;
      }
      // Preferisce una variante in casing misto se la prima edizione era tutta maiuscola
      if (eTuttoMaiuscolo(gruppo.gioco.titolo) && !eTuttoMaiuscolo(sep.titoloBase)) {
        gruppo.gioco.titolo = sep.titoloBase;
        gruppo.gioco.titolo_norm = normalizzaTitolo(sep.titoloBase) || gruppo.gioco.titolo_norm;
      }
    }

    for (const alt of g.titoli_alt ?? []) {
      const pulito = alt.trim();
      if (pulito && pulito !== g.titolo_norm && pulito !== gruppo.gioco.titolo_norm) {
        gruppo.altSet.add(pulito);
      }
    }

    const edRaw = testoOpzionale(g.edizione);
    const edBaseSlug =
      edRaw && sep.slugEdizione === "standard"
        ? slugDaTesto(edRaw).slice(0, 32) || "standard"
        : sep.slugEdizione;
    const idEdizione = idUnico(
      `${g.piattaforma}-${edBaseSlug}`,
      gruppo.idEdizioniUsati,
      testoOpzionale(g.codice_nintendo) ?? g.uid,
    );

    const prezziRaw = input.prezziCorrente[g.uid] ?? [];
    const prezzi: Prezzo[] = prezziRaw
      .map((p): Prezzo => ({
        tipo: p.tipo as Prezzo["tipo"],
        valore: p.valore,
        valuta: (p.valuta || "EUR") as Prezzo["valuta"],
        fonte: p.fonte,
        data_lettura: p.data_lettura,
        ...(typeof p.n === "number" && Number.isInteger(p.n) && p.n > 0 ? { n: p.n } : {}),
      }))
      .sort((a, b) => a.tipo.localeCompare(b.tipo) || a.fonte.localeCompare(b.fonte));

    const barcode = [...new Set((g.barcode ?? []).map((b) => b.trim()).filter(Boolean))].sort();
    const cartId = testoOpzionale(g.cart_id);
    let uscite: Uscita[] = [];

    if (cartId) {
      const base = codiceBaseCartId(cartId);
      const relBase = base ? (releasesPerBase.get(base) ?? []) : [];
      const giochiStessaBase = base ? (giochiPerBase.get(base) ?? [g]) : [g];
      const cartIdsDistinti = new Set(giochiStessaBase.map((x) => x.cart_id).filter(Boolean));

      let scelte: ReleaseCanonicaLegacy[];
      if (cartIdsDistinti.size > 1) {
        const mioSuffisso = suffissoRevisione(cartId);
        const suffissiEdizioni = new Set(
          giochiStessaBase.map((x) => suffissoRevisione(x.cart_id)),
        );
        const sonoPrimario = giochiStessaBase[0]?.uid === g.uid;
        scelte = relBase.filter((r) => {
          const sRel = suffissoRevisione(r.cart_id);
          if (sRel === mioSuffisso) return true;
          return sonoPrimario && !suffissiEdizioni.has(sRel);
        });
        if (scelte.length === 0) {
          scelte = relBase.filter((r) => r.cart_id === cartId);
        }
        if (scelte.length === 0) {
          scelte = relBase;
        }
      } else {
        scelte = relBase;
      }

      if (scelte.length > 0) {
        const ordinate = [...scelte].sort(
          (a, b) =>
            a.regione.localeCompare(b.regione) ||
            (a.data_uscita ?? "").localeCompare(b.data_uscita ?? "") ||
            a.cart_id.localeCompare(b.cart_id) ||
            a.chiave_naturale.localeCompare(b.chiave_naturale),
        );
        const idUsciteUsati = new Set<string>();
        uscite = ordinate.map((r) => {
          const edUsc = slugDaTesto(r.edizione || "standard").slice(0, 32) || "standard";
          const idUsc = idUnico(
            `${r.regione.toLowerCase()}-${edUsc}`,
            idUsciteUsati,
            r.cart_id.split("-").pop() ?? undefined,
          );
          return costruisciUscitaDaRelease(idUsc, r);
        });

        const targetBarcode =
          uscite.find((u) => u.cart_id === cartId && (u.regione === "EU" || u.regione === "IT")) ??
          uscite.find((u) => u.cart_id === cartId) ??
          uscite[0];
        if (targetBarcode) {
          targetBarcode.barcode = barcode;
        }
      } else {
        const dataUscita = testoOpzionale(g.data_uscita);
        uscite = [
          {
            id: "eu-catalogo",
            regione: "EU",
            cart_id: cartId,
            ...(edRaw ? { edizione: edRaw } : {}),
            stato: "rilasciata",
            supporto: "cartuccia",
            ...(dataUscita ? { data_uscita: dataUscita } : {}),
            ...(editore ? { editore } : {}),
            barcode,
            prezzi: [],
            fonte: "cataloghi",
            data_lettura: dataSnapshot,
          },
        ];
      }
    } else {
      const dataUscita = testoOpzionale(g.data_uscita);
      uscite = [
        {
          id: "eu-catalogo",
          regione: "EU",
          ...(edRaw ? { edizione: edRaw } : {}),
          stato: "rilasciata",
          supporto: "cartuccia",
          ...(dataUscita ? { data_uscita: dataUscita } : {}),
          ...(editore ? { editore } : {}),
          barcode,
          prezzi: [],
          fonte: "cataloghi",
          data_lettura: dataSnapshot,
        },
      ];
    }

    uscite.sort((a, b) => a.regione.localeCompare(b.regione) || a.id.localeCompare(b.id));

    const numeroCatalogo = testoOpzionale(g.numero_catalogo);
    const codiceNintendo = testoOpzionale(g.codice_nintendo);
    const boxart = normalizzaUrlHttp(g.boxart);
    const urlNintendo = normalizzaUrlHttp(g.url_nintendo);
    const tirature = (g.tirature ?? [])
      .map(([etichetta, quantita]): [string, number | null] => [
        etichetta.trim(),
        typeof quantita === "number" && Number.isInteger(quantita) && quantita > 0
          ? quantita
          : null,
      ])
      .filter(([etichetta]) => Boolean(etichetta));

    const edizione: Edizione = {
      id: idEdizione,
      piattaforma: g.piattaforma as Piattaforma,
      ...(edRaw ? { edizione: edRaw } : {}),
      edizione_limitata: Boolean(g.edizione_limitata),
      tirature,
      ...(numeroCatalogo ? { numero_catalogo: numeroCatalogo } : {}),
      ...(codiceNintendo ? { codice_nintendo: codiceNintendo } : {}),
      ...(boxart ? { boxart } : {}),
      ...(urlNintendo ? { url_nintendo: urlNintendo } : {}),
      prezzi,
      uscite,
    };

    gruppo.gioco.edizioni.push(edizione);
    gruppo.titoloOriginalePerEdizione.set(edizione, g.titolo.trim());
  }

  const giochi: Gioco[] = [];
  let totEdizioni = 0;
  let totUscite = 0;
  let totPrezzi = 0;
  let totBarcode = 0;

  for (const gruppo of [...gruppiPerId.values()].sort((a, b) =>
    a.gioco.id.localeCompare(b.gioco.id),
  )) {
    const g = gruppo.gioco;
    g.titoli_alt = [...gruppo.altSet].sort();
    g.edizioni.sort(
      (a, b) => a.piattaforma.localeCompare(b.piattaforma) || a.id.localeCompare(b.id),
    );
    for (const ed of g.edizioni) {
      const titoloOrig = gruppo.titoloOriginalePerEdizione.get(ed);
      if (titoloOrig && titoloOrig !== g.titolo) {
        ed.titolo = titoloOrig;
      } else {
        delete ed.titolo;
      }
      totEdizioni++;
      totPrezzi += ed.prezzi.length;
      for (const u of ed.uscite) {
        totUscite++;
        totPrezzi += u.prezzi.length;
        totBarcode += u.barcode.length;
      }
    }
    giochi.push(GiocoSchema.parse(g));
  }

  const usciteSenzaGiocoRaw = input.releases
    .filter((r) => {
      const base = codiceBaseCartId(r.cart_id);
      return !base || !giochiPerBase.has(base);
    })
    .sort(
      (a, b) =>
        a.cart_id.localeCompare(b.cart_id) ||
        a.regione.localeCompare(b.regione) ||
        (a.data_uscita ?? "").localeCompare(b.data_uscita ?? "") ||
        a.chiave_naturale.localeCompare(b.chiave_naturale),
    );

  const idSenzaGiocoUsati = new Set<string>();
  const usciteSenza: UscitaSenzaGioco[] = usciteSenzaGiocoRaw.map((r) => {
    const id = idUnico(`${r.regione.toLowerCase()}-${slugDaTesto(r.cart_id)}`, idSenzaGiocoUsati);
    return costruisciUscitaDaRelease(id, r);
  });

  const usciteSenzaGioco = UsciteSenzaGiocoFileSchema.parse({
    $schema: "../../../schema/uscite-senza-gioco.schema.json",
    uscite: usciteSenza,
  });

  return {
    giochi,
    usciteSenzaGioco,
    riferimenti,
    statistiche: {
      giochi: giochi.length,
      edizioni: totEdizioni,
      uscite: totUscite,
      usciteSenzaGioco: usciteSenzaGioco.uscite.length,
      prezzi: totPrezzi,
      barcode: totBarcode,
    },
  };
}

/** Legge `data/canonico/` e scrive i domini canonici `data/v2/` su disco in modo deterministico. */
export function eseguiMigrazioneSuDisco(
  dirCanonico: string,
  dirV2: string,
): RisultatoMigrazioneCanonico {
  for (const rel of [
    "giochi.json",
    "releases.json",
    "riferimenti.json",
    path.join("prezzi", "prezzi_corrente.json"),
  ]) {
    const p = path.join(dirCanonico, rel);
    if (!fs.existsSync(p)) {
      throw new Error(`File canonico storico mancante per migrazione: ${p}`);
    }
  }

  const giochi = leggiJson<GiocoCanonicoLegacy[]>(path.join(dirCanonico, "giochi.json"));
  const releases = leggiJson<ReleaseCanonicaLegacy[]>(path.join(dirCanonico, "releases.json"));
  const prezziCorrente = leggiJson<Record<string, PrezzoCorrenteLegacy[]>>(
    path.join(dirCanonico, "prezzi", "prezzi_corrente.json"),
  );
  const riferimenti = leggiJson<RiferimentiLegacy>(path.join(dirCanonico, "riferimenti.json"));

  const risultato = migraDaCanonico({
    giochi,
    releases,
    prezziCorrente,
    riferimenti,
  });

  scriviGiochiSharded(path.join(dirV2, "giochi"), risultato.giochi, true);
  scriviJsonCanonico(
    path.join(dirV2, "uscite_senza_gioco", "uscite.json"),
    risultato.usciteSenzaGioco,
  );
  scriviJsonCanonico(path.join(dirV2, "riferimenti.json"), risultato.riferimenti);

  console.log(
    `migrazione ok: ${risultato.statistiche.giochi} giochi · ` +
      `${risultato.statistiche.edizioni} edizioni · ` +
      `${risultato.statistiche.uscite} uscite · ` +
      `${risultato.statistiche.usciteSenzaGioco} uscite senza gioco · ` +
      `${risultato.statistiche.prezzi} prezzi · ` +
      `${risultato.statistiche.barcode} barcode`,
  );
  return risultato;
}

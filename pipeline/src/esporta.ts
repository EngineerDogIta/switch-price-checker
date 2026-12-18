import path from "node:path";
import { applicaCorrezioni } from "./correzioni.js";
import {
  leggiCorrezioniGrezze,
  leggiGiochiShardedGrezzi,
  leggiJson,
  scriviJsonCanonico,
} from "./lib/io.js";
import { normalizzaDataIso, normalizzaTitolo } from "./lib/normalizza.js";
import {
  type Edizione,
  type Gioco,
  GiocoSchema,
  type PayloadApp,
  PayloadAppSchema,
  type Prezzo,
  type RigaPayload,
  type Riferimenti,
  RiferimentiSchema,
  type VoceListinoPayload,
  type VoceStatisticaPayload,
} from "./schema/index.js";

/** Etichetta italiana di un'osservazione (unica implementazione v2). */
export function etichettaPrezzo(tipo: Prezzo["tipo"], n?: number): string {
  if (tipo === "listino_fisico") return "listino cartuccia";
  if (tipo === "listino_digitale") return "listino eShop (edizione digitale)";
  if (tipo === "minimo_negozio_oggi") {
    const k = n ?? 1;
    return `minimo in negozio oggi (${k} offert${k === 1 ? "a" : "e"})`;
  }
  if (tipo === "usato_negozio") return "Vendita usato";
  if (tipo === "acquisto_contanti") return "Acquisto contanti";
  if (tipo === "permuta") return "Permuta";
  if (tipo === "usato_mediano") {
    return `usato mediano su ${n ?? 0} annunci Vinted`;
  }
  return String(tipo).replace(/_/g, " ");
}

function dataIt(iso: string): string {
  const parti = iso.split("-");
  return parti.length === 3 ? `${parti[2]}/${parti[1]}/${parti[0]}` : iso;
}

/**
 * Aggrega i prezzi da `Edizione.prezzi` e da tutte le `Edizione.uscite[].prezzi`.
 * Regola valuta per tipo: se esiste almeno un prezzo in EUR per un `tipo`, scarta
 * le valute estere su quel `tipo` per evitare somme o confronti tra EUR e GBP.
 */
export function aggregaPrezziEdizione(ed: Edizione): Prezzo[] {
  const tutti: Prezzo[] = [...ed.prezzi, ...ed.uscite.flatMap((u) => u.prezzi)];
  const perTipo = new Map<Prezzo["tipo"], Prezzo[]>();
  for (const p of tutti) {
    const arr = perTipo.get(p.tipo);
    if (arr) arr.push(p);
    else perTipo.set(p.tipo, [p]);
  }

  const out: Prezzo[] = [];
  for (const [, voci] of perTipo) {
    const haEur = voci.some((v) => v.valuta === "EUR");
    const filtrate = haEur ? voci.filter((v) => v.valuta === "EUR") : voci;
    const perChiaveFonte = new Map<string, Prezzo>();
    for (const v of filtrate) {
      const esistente = perChiaveFonte.get(v.fonte);
      if (
        !esistente ||
        v.data_lettura > esistente.data_lettura ||
        (v.data_lettura === esistente.data_lettura && v.valore < esistente.valore)
      ) {
        perChiaveFonte.set(v.fonte, v);
      }
    }
    out.push(...perChiaveFonte.values());
  }

  return out.sort(
    (a, b) =>
      a.tipo.localeCompare(b.tipo) ||
      a.data_lettura.localeCompare(b.data_lettura) ||
      a.fonte.localeCompare(b.fonte),
  );
}

function calcolaListinoIncerto(
  listini: VoceListinoPayload[],
  sogliaDispersione: number,
): boolean {
  const fisici = listini.filter((l) => l.tipo === "listino_fisico");
  const valute = new Set(fisici.map((l) => l.valuta));
  if (valute.size !== 1 || fisici.length < 2) return false;
  const valori = [...new Set(fisici.map((l) => Math.round(l.valore * 100) / 100))].sort(
    (a, b) => a - b,
  );
  if (valori.length < 2) return false;
  const min = valori[0] ?? 0;
  const max = valori[valori.length - 1] ?? 0;
  const centro = (min + max) / 2;
  if (centro <= 0) return false;
  return (max - min) / centro > sogliaDispersione;
}

function caratteristicheEdizione(
  g: Gioco,
  ed: Edizione,
  publisher: string,
  dataUscitaGioco: string,
): Array<[string, string]> {
  const voci: Array<[string, string]> = [];
  if (publisher) voci.push(["editore", publisher]);
  if (ed.codice_nintendo) voci.push(["codice_nintendo", ed.codice_nintendo]);
  const usciteConData = ed.uscite.some((u) => Boolean(u.data_uscita));
  if (dataUscitaGioco && !usciteConData) {
    if (/^\d{4}$/.test(dataUscitaGioco)) {
      voci.push(["anno_uscita", dataUscitaGioco]);
    } else {
      voci.push(["data_uscita", dataIt(dataUscitaGioco)]);
    }
  }
  if (ed.edizione_limitata) {
    voci.push(["edizione_limitata", "sì"]);
  }
  if (g.titoli_alt.length > 0) {
    voci.push(["titoli_alternativi", g.titoli_alt.join(", ")]);
  }
  return voci;
}

/** Appiattisce la gerarchia a 3 livelli nel payload consumato da `app.js` (1 riga = 1 Edizione). */
export function costruisciPayload(
  giochiBase: Gioco[],
  riferimenti: Riferimenti,
  oraGenerazione = new Date(),
): PayloadApp {
  const righe: RigaPayload[] = [];
  const dataOggi = oraGenerazione.toISOString().slice(0, 10);

  for (const g of [...giochiBase].sort((a, b) => a.id.localeCompare(b.id))) {
    for (const ed of [...g.edizioni].sort(
      (a, b) => a.piattaforma.localeCompare(b.piattaforma) || a.id.localeCompare(b.id),
    )) {
      const titolo = ed.titolo ?? g.titolo;
      const titoloNorm = normalizzaTitolo(titolo) || g.titolo_norm;
      const publisher =
        ed.uscite.map((u) => u.editore).find(Boolean) ?? g.editore ?? "";
      const uscitaEu = ed.uscite.find((u) => u.regione === "EU" || u.regione === "IT");
      const primaUscitaConCartId =
        ed.uscite.find((u) => (u.regione === "EU" || u.regione === "IT") && u.cart_id) ??
        ed.uscite.find((u) => Boolean(u.cart_id));
      const cartId = primaUscitaConCartId?.cart_id ?? null;
      const regioneCartuccia = cartId ? (cartId.split("-").pop() ?? null) : null;
      const dataUscita =
        normalizzaDataIso(uscitaEu?.data_uscita ?? ed.uscite.find((u) => u.data_uscita)?.data_uscita) ??
        "";

      const barcode = [...new Set(ed.uscite.flatMap((u) => u.barcode))].sort();
      const prezziAggregati = aggregaPrezziEdizione(ed);

      const listini: VoceListinoPayload[] = prezziAggregati
        .filter(
          (p): p is Prezzo & { tipo: "listino_fisico" | "listino_digitale" } =>
            p.tipo === "listino_fisico" || p.tipo === "listino_digitale",
        )
        .map((p) => ({
          tipo: p.tipo,
          valore: p.valore,
          valuta: p.valuta,
          fonte: p.fonte,
          data_lettura: p.data_lettura,
          etichetta: etichettaPrezzo(p.tipo, p.n),
        }));

      const statistiche: VoceStatisticaPayload[] = prezziAggregati
        .filter((p) => p.tipo !== "listino_fisico" && p.tipo !== "listino_digitale")
        .map((p) => ({
          tipo: p.tipo,
          valore: p.valore,
          valuta: p.valuta,
          n: p.n ?? null,
          fonte: p.fonte,
          data_lettura: p.data_lettura,
          etichetta: etichettaPrezzo(p.tipo, p.n),
        }));

      const usciteRegionali = [...ed.uscite]
        .sort(
          (a, b) =>
            a.regione.localeCompare(b.regione) ||
            (a.data_uscita ?? "").localeCompare(b.data_uscita ?? "") ||
            a.id.localeCompare(b.id),
        )
        .map((u) => ({
          regione: u.regione,
          cart_id: u.cart_id ?? null,
          edizione: u.edizione ?? null,
          numero_lp: u.numero_lp ?? null,
          stato: u.stato,
          data_uscita: u.data_uscita ?? null,
          fonte: u.fonte,
          data_lettura: u.data_lettura,
        }));

      righe.push({
        id: `${g.id}__${ed.id}`,
        id_gioco: g.id,
        id_edizione: ed.id,
        titolo,
        titolo_norm: titoloNorm,
        piattaforma: ed.piattaforma,
        cartuccia: true,
        publisher,
        data_uscita: dataUscita,
        boxart: ed.boxart ?? null,
        barcode,
        listini,
        statistiche,
        listino_incerto: calcolaListinoIncerto(
          listini,
          riferimenti.soglie.soglia_dispersione,
        ),
        note: "",
        cart_id: cartId,
        codice_gioco: ed.codice_nintendo ?? null,
        numero_catalogo: ed.numero_catalogo ?? null,
        edizione: ed.edizione ?? null,
        edizione_limitata: ed.edizione_limitata,
        regione_edizione: regioneCartuccia,
        tirature: ed.tirature,
        regione_cartuccia: regioneCartuccia,
        uscite_regionali: usciteRegionali,
        caratteristiche: caratteristicheEdizione(g, ed, publisher, dataUscita),
      });
    }
  }

  righe.sort((a, b) => a.id.localeCompare(b.id));

  const cambi: PayloadApp["cambi"] = {};
  for (const [valuta, info] of Object.entries(riferimenti.cambi)) {
    cambi[valuta] = {
      tasso: info.tasso,
      data: info.data_lettura,
      fonte: info.fonte,
    };
  }

  return PayloadAppSchema.parse({
    generato: oraGenerazione.toISOString().slice(0, 19),
    data_lettura: dataOggi,
    soglie: riferimenti.soglie,
    cambi,
    categorie: riferimenti.categorie,
    righe,
  });
}

/** Legge `data/v2/` + `correzioni/`, fonde e scrive `data/v2/catalogo.json`. */
export function esportaCatalogoSuDisco(
  dirV2: string,
  percorsoOut = path.join(dirV2, "catalogo.json"),
): PayloadApp {
  const riferimenti = RiferimentiSchema.parse(
    leggiJson(path.join(dirV2, "riferimenti.json")),
  );
  const giochiGrezzi = leggiGiochiShardedGrezzi(path.join(dirV2, "giochi")).map((f) =>
    GiocoSchema.parse(f.dato),
  );
  const correzioni = leggiCorrezioniGrezze(path.join(dirV2, "correzioni")).map((c) => c.dato);
  const giochiFusi = applicaCorrezioni(giochiGrezzi, correzioni);
  const payload = costruisciPayload(giochiFusi, riferimenti);
  const testo = JSON.stringify(payload, null, 1) + "\n";
  if (testo.includes("</script>")) {
    throw new Error("payload contiene '</script>': romperebbe l'HTML incorporato");
  }
  scriviJsonCanonico(percorsoOut, payload, 1);
  console.log(
    `esporta ok: ${giochiFusi.length} giochi -> ${payload.righe.length} righe in ${percorsoOut}`,
  );
  return payload;
}

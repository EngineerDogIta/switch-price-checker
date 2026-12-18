import {
  type ChiavePrezzo,
  type CorrezioneEdizione,
  type CorrezioneGioco,
  CorrezioneGiocoSchema,
  type CorrezioneUscita,
  type Edizione,
  type Gioco,
  GiocoSchema,
  type Prezzo,
  type Uscita,
} from "./schema/index.js";

function applicaPrezzi(
  base: Prezzo[],
  aggiunte: Prezzo[] = [],
  rimozioni: ChiavePrezzo[] = [],
): Prezzo[] {
  const rimuoviSet = new Set(rimozioni.map((r) => `${r.tipo}::${r.fonte}`));
  const mappa = new Map<string, Prezzo>();
  for (const p of base) {
    const k = `${p.tipo}::${p.fonte}`;
    if (!rimuoviSet.has(k)) mappa.set(k, { ...p });
  }
  for (const p of aggiunte) {
    const k = `${p.tipo}::${p.fonte}`;
    mappa.set(k, { ...p });
  }
  return [...mappa.values()].sort(
    (a, b) => a.tipo.localeCompare(b.tipo) || a.fonte.localeCompare(b.fonte),
  );
}

function applicaUscita(base: Uscita | undefined, patch: CorrezioneUscita): Uscita {
  if (!base) {
    if (!patch.regione || !patch.fonte || !patch.data_lettura) {
      throw new Error(
        `Correzione uscita '${patch.id}' nuova richiede 'regione', 'fonte' e 'data_lettura'`,
      );
    }
    return {
      id: patch.id,
      regione: patch.regione,
      ...(patch.cart_id ? { cart_id: patch.cart_id } : {}),
      ...(patch.edizione ? { edizione: patch.edizione } : {}),
      stato: patch.stato ?? "rilasciata",
      supporto: patch.supporto ?? "cartuccia",
      ...(patch.data_uscita ? { data_uscita: patch.data_uscita } : {}),
      ...(patch.editore ? { editore: patch.editore } : {}),
      ...(patch.numero_lp ? { numero_lp: patch.numero_lp } : {}),
      barcode: [...new Set(patch.barcode ?? [])].sort(),
      prezzi: applicaPrezzi([], patch.prezzi, patch.rimuovi_prezzi),
      fonte: patch.fonte,
      data_lettura: patch.data_lettura,
    };
  }

  const rimuoviBc = new Set(patch.rimuovi_barcode ?? []);
  const bcSet = new Set(base.barcode.filter((b) => !rimuoviBc.has(b)));
  for (const b of patch.barcode ?? []) bcSet.add(b);

  return {
    ...base,
    ...(patch.regione ? { regione: patch.regione } : {}),
    ...(patch.cart_id ? { cart_id: patch.cart_id } : {}),
    ...(patch.edizione ? { edizione: patch.edizione } : {}),
    ...(patch.stato ? { stato: patch.stato } : {}),
    ...(patch.supporto ? { supporto: patch.supporto } : {}),
    ...(patch.data_uscita ? { data_uscita: patch.data_uscita } : {}),
    ...(patch.editore ? { editore: patch.editore } : {}),
    ...(patch.numero_lp ? { numero_lp: patch.numero_lp } : {}),
    ...(patch.fonte ? { fonte: patch.fonte } : {}),
    ...(patch.data_lettura ? { data_lettura: patch.data_lettura } : {}),
    barcode: [...bcSet].sort(),
    prezzi: applicaPrezzi(base.prezzi, patch.prezzi, patch.rimuovi_prezzi),
  };
}

function applicaEdizione(base: Edizione | undefined, patch: CorrezioneEdizione): Edizione {
  if (!base) {
    if (!patch.piattaforma || !patch.uscite || patch.uscite.length === 0) {
      throw new Error(
        `Correzione edizione '${patch.id}' nuova richiede 'piattaforma' e almeno una 'uscita'`,
      );
    }
    const uscite = patch.uscite.map((u) => applicaUscita(undefined, u));
    return {
      id: patch.id,
      piattaforma: patch.piattaforma,
      ...(patch.titolo ? { titolo: patch.titolo } : {}),
      ...(patch.edizione ? { edizione: patch.edizione } : {}),
      edizione_limitata: patch.edizione_limitata ?? false,
      tirature: patch.tirature ?? [],
      ...(patch.numero_catalogo ? { numero_catalogo: patch.numero_catalogo } : {}),
      ...(patch.codice_nintendo ? { codice_nintendo: patch.codice_nintendo } : {}),
      ...(patch.boxart ? { boxart: patch.boxart } : {}),
      ...(patch.url_nintendo ? { url_nintendo: patch.url_nintendo } : {}),
      prezzi: applicaPrezzi([], patch.prezzi, patch.rimuovi_prezzi),
      uscite,
    };
  }

  const rimuoviUsc = new Set(patch.rimuovi_uscite ?? []);
  const usciteMap = new Map<string, Uscita>();
  for (const u of base.uscite) {
    if (!rimuoviUsc.has(u.id)) usciteMap.set(u.id, { ...u });
  }
  for (const uPatch of patch.uscite ?? []) {
    usciteMap.set(uPatch.id, applicaUscita(usciteMap.get(uPatch.id), uPatch));
  }

  return {
    ...base,
    ...(patch.piattaforma ? { piattaforma: patch.piattaforma } : {}),
    ...(patch.titolo ? { titolo: patch.titolo } : {}),
    ...(patch.edizione ? { edizione: patch.edizione } : {}),
    ...(patch.edizione_limitata !== undefined
      ? { edizione_limitata: patch.edizione_limitata }
      : {}),
    ...(patch.tirature ? { tirature: patch.tirature } : {}),
    ...(patch.numero_catalogo ? { numero_catalogo: patch.numero_catalogo } : {}),
    ...(patch.codice_nintendo ? { codice_nintendo: patch.codice_nintendo } : {}),
    ...(patch.boxart ? { boxart: patch.boxart } : {}),
    ...(patch.url_nintendo ? { url_nintendo: patch.url_nintendo } : {}),
    prezzi: applicaPrezzi(base.prezzi, patch.prezzi, patch.rimuovi_prezzi),
    uscite: [...usciteMap.values()].sort(
      (a, b) => a.regione.localeCompare(b.regione) || a.id.localeCompare(b.id),
    ),
  };
}

/** Applica deterministicamente un elenco di correzioni manuali sopra al catalogo giochi base. */
export function applicaCorrezioni(
  giochiBase: Gioco[],
  correzioniRaw: CorrezioneGioco[],
): Gioco[] {
  const mappa = new Map<string, Gioco>();
  for (const g of giochiBase) {
    mappa.set(g.id, structuredClone(g));
  }

  const correzioni = correzioniRaw
    .map((c) => CorrezioneGiocoSchema.parse(c))
    .sort((a, b) => a.id.localeCompare(b.id));

  for (const corr of correzioni) {
    const base = mappa.get(corr.id);
    if (!base) {
      if (!corr.nuovo_gioco) {
        throw new Error(
          `Correzione '${corr.id}' fa riferimento a un gioco inesistente (imposta 'nuovo_gioco: true' per crearlo)`,
        );
      }
      if (!corr.titolo || !corr.titolo_norm || !corr.edizioni || corr.edizioni.length === 0) {
        throw new Error(
          `Correzione '${corr.id}' con 'nuovo_gioco: true' richiede 'titolo', 'titolo_norm' ed 'edizioni'`,
        );
      }
      const nuovo: Gioco = GiocoSchema.parse({
        id: corr.id,
        titolo: corr.titolo,
        titolo_norm: corr.titolo_norm,
        titoli_alt: [...new Set(corr.titoli_alt ?? [])],
        ...(corr.editore ? { editore: corr.editore } : {}),
        edizioni: corr.edizioni.map((e) => applicaEdizione(undefined, e)),
      });
      mappa.set(nuovo.id, nuovo);
      continue;
    }

    const rimuoviEd = new Set(corr.rimuovi_edizioni ?? []);
    const edMap = new Map<string, Edizione>();
    for (const e of base.edizioni) {
      if (!rimuoviEd.has(e.id)) edMap.set(e.id, e);
    }
    for (const edPatch of corr.edizioni ?? []) {
      edMap.set(edPatch.id, applicaEdizione(edMap.get(edPatch.id), edPatch));
    }

    const titoliAlt = [...new Set([...base.titoli_alt, ...(corr.titoli_alt ?? [])])];
    const fuso = GiocoSchema.parse({
      ...base,
      ...(corr.titolo ? { titolo: corr.titolo } : {}),
      ...(corr.titolo_norm ? { titolo_norm: corr.titolo_norm } : {}),
      ...(corr.editore ? { editore: corr.editore } : {}),
      titoli_alt: titoliAlt,
      edizioni: [...edMap.values()].sort(
        (a, b) => a.piattaforma.localeCompare(b.piattaforma) || a.id.localeCompare(b.id),
      ),
    });
    mappa.set(fuso.id, fuso);
  }

  return [...mappa.values()].sort((a, b) => a.id.localeCompare(b.id));
}

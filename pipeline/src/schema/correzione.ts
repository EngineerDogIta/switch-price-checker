import { z } from "zod";
import {
  CartIdSchema,
  DataCompletaIsoSchema,
  DataIsoSchema,
  Ean13Schema,
  PiattaformaSchema,
  RegioneSchema,
  SlugSchema,
  TipoPrezzoSchema,
} from "./comuni.js";
import { PrezzoSchema } from "./prezzo.js";

export const ChiavePrezzoSchema = z
  .object({
    tipo: TipoPrezzoSchema,
    fonte: z.string().min(1),
  })
  .strict();

/** Patch o inserimento mirato su una singola uscita regionale identificata da `id`. */
export const CorrezioneUscitaSchema = z
  .object({
    id: SlugSchema,
    regione: RegioneSchema.optional(),
    cart_id: CartIdSchema.optional(),
    edizione: z.string().min(1).optional(),
    stato: z.enum(["rilasciata", "annunciata"]).optional(),
    supporto: z.literal("cartuccia").optional(),
    data_uscita: DataIsoSchema.optional(),
    editore: z.string().min(1).optional(),
    numero_lp: z.string().min(1).optional(),
    barcode: z.array(Ean13Schema).optional(),
    prezzi: z.array(PrezzoSchema).optional(),
    fonte: z.string().min(1).optional(),
    data_lettura: DataCompletaIsoSchema.optional(),
    rimuovi_barcode: z.array(Ean13Schema).optional(),
    rimuovi_prezzi: z.array(ChiavePrezzoSchema).optional(),
  })
  .strict();

/** Patch o inserimento mirato su un'edizione fisica identificata da `id`. */
export const CorrezioneEdizioneSchema = z
  .object({
    id: SlugSchema,
    piattaforma: PiattaformaSchema.optional(),
    titolo: z.string().min(1).optional(),
    edizione: z.string().min(1).optional(),
    edizione_limitata: z.boolean().optional(),
    tirature: z
      .array(z.tuple([z.string().min(1), z.number().int().positive().nullable()]))
      .optional(),
    numero_catalogo: z.string().min(1).optional(),
    codice_nintendo: z.string().regex(/^[A-Z0-9]{4,6}$/).optional(),
    boxart: z.string().url().optional(),
    url_nintendo: z.string().url().optional(),
    prezzi: z.array(PrezzoSchema).optional(),
    uscite: z.array(CorrezioneUscitaSchema).optional(),
    rimuovi_prezzi: z.array(ChiavePrezzoSchema).optional(),
    rimuovi_uscite: z.array(SlugSchema).optional(),
  })
  .strict();

/**
 * File di correzione manuale (`data/v2/correzioni/<bucket>/<id>.json`).
 * Si fonde sopra al gioco automatico in fase di esportazione senza mai essere toccato dai refresh.
 */
export const CorrezioneGiocoSchema = z
  .object({
    $schema: z.string().optional(),
    id: SlugSchema,
    nuovo_gioco: z.boolean().optional(),
    titolo: z.string().min(1).optional(),
    titolo_norm: z.string().min(1).optional(),
    titoli_alt: z.array(z.string().min(1)).optional(),
    editore: z.string().min(1).optional(),
    edizioni: z.array(CorrezioneEdizioneSchema).optional(),
    rimuovi_edizioni: z.array(SlugSchema).optional(),
    nota: z.string().min(1).optional(),
  })
  .strict();

export type ChiavePrezzo = z.infer<typeof ChiavePrezzoSchema>;
export type CorrezioneUscita = z.infer<typeof CorrezioneUscitaSchema>;
export type CorrezioneEdizione = z.infer<typeof CorrezioneEdizioneSchema>;
export type CorrezioneGioco = z.infer<typeof CorrezioneGiocoSchema>;

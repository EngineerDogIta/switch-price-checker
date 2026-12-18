import { z } from "zod";
import {
  CartIdSchema,
  DataCompletaIsoSchema,
  DataIsoSchema,
  Ean13Schema,
  PiattaformaSchema,
  RegioneSchema,
  TipoPrezzoSchema,
  ValutaSchema,
} from "./comuni.js";
import { CategoriaCaratteristicheSchema, SoglieSchema } from "./riferimenti.js";

export const VoceListinoPayloadSchema = z
  .object({
    tipo: z.enum(["listino_fisico", "listino_digitale"]),
    valore: z.number().positive(),
    valuta: ValutaSchema,
    fonte: z.string().min(1),
    data_lettura: DataCompletaIsoSchema,
    etichetta: z.string().min(1),
  })
  .strict();

export const VoceStatisticaPayloadSchema = z
  .object({
    tipo: TipoPrezzoSchema,
    valore: z.number().positive(),
    valuta: ValutaSchema,
    n: z.number().int().nonnegative().nullable(),
    fonte: z.string().min(1),
    data_lettura: DataCompletaIsoSchema,
    etichetta: z.string().min(1),
  })
  .strict();

export const UscitaPayloadSchema = z
  .object({
    regione: RegioneSchema,
    cart_id: CartIdSchema.nullable(),
    edizione: z.string().nullable(),
    numero_lp: z.string().nullable(),
    stato: z.enum(["rilasciata", "annunciata"]),
    data_uscita: DataIsoSchema.nullable(),
    fonte: z.string().min(1),
    data_lettura: DataCompletaIsoSchema,
  })
  .strict();

export const RigaPayloadSchema = z
  .object({
    id: z.string().min(1),
    id_gioco: z.string().min(1),
    id_edizione: z.string().min(1),
    titolo: z.string().min(1),
    titolo_norm: z.string().min(1),
    piattaforma: PiattaformaSchema,
    cartuccia: z.literal(true),
    publisher: z.string(),
    data_uscita: z.string(),
    boxart: z.string().nullable(),
    barcode: z.array(Ean13Schema),
    listini: z.array(VoceListinoPayloadSchema),
    statistiche: z.array(VoceStatisticaPayloadSchema),
    listino_incerto: z.boolean(),
    note: z.string(),
    cart_id: CartIdSchema.nullable(),
    codice_gioco: z.string().nullable(),
    numero_catalogo: z.string().nullable(),
    edizione: z.string().nullable(),
    edizione_limitata: z.boolean(),
    regione_edizione: z.string().nullable(),
    tirature: z.array(z.tuple([z.string(), z.number().int().positive().nullable()])),
    regione_cartuccia: z.string().nullable(),
    uscite_regionali: z.array(UscitaPayloadSchema),
    caratteristiche: z.array(z.tuple([z.string().min(1), z.string().min(1)])),
  })
  .strict();

export const CambioPayloadSchema = z
  .object({
    tasso: z.number().positive(),
    data: DataCompletaIsoSchema,
    fonte: z.string().min(1),
  })
  .strict();

export const PayloadAppSchema = z
  .object({
    generato: z.string().min(1),
    data_lettura: DataCompletaIsoSchema,
    soglie: SoglieSchema,
    cambi: z.record(z.string().min(1), CambioPayloadSchema),
    categorie: z.array(CategoriaCaratteristicheSchema),
    righe: z.array(RigaPayloadSchema),
  })
  .strict();

export type VoceListinoPayload = z.infer<typeof VoceListinoPayloadSchema>;
export type VoceStatisticaPayload = z.infer<typeof VoceStatisticaPayloadSchema>;
export type UscitaPayload = z.infer<typeof UscitaPayloadSchema>;
export type RigaPayload = z.infer<typeof RigaPayloadSchema>;
export type PayloadApp = z.infer<typeof PayloadAppSchema>;

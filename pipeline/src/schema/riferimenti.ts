import { z } from "zod";
import { DataCompletaIsoSchema } from "./comuni.js";

export const SoglieSchema = z
  .object({
    soglia_eur: z.number().positive(),
    soglia_dispersione: z.number().positive(),
    min_comparabili_usato: z.number().int().min(3),
  })
  .strict();

export const CambioSchema = z
  .object({
    base: z.literal("EUR"),
    tasso: z.number().positive(),
    data_lettura: DataCompletaIsoSchema,
    fonte: z.string().min(1),
  })
  .strict();

export const FonteMetaSchema = z
  .object({
    nome: z.string().min(1),
    tipo: z.enum(["prezzi", "catalogo", "statistica", "listino", "censimento", "barcode"]),
    url: z.string().url().nullable(),
    licenza: z.string().min(1).nullable(),
  })
  .strict();

export const CategoriaCaratteristicheSchema = z
  .object({
    nome: z.string().min(1),
    chiavi: z.record(z.string().min(1), z.string().min(1)),
  })
  .strict();

export const RiferimentiSchema = z
  .object({
    $schema: z.string().optional(),
    soglie: SoglieSchema,
    cambi: z.record(z.string().min(1), CambioSchema),
    fonti: z.record(z.string().min(1), FonteMetaSchema),
    categorie: z.array(CategoriaCaratteristicheSchema).min(1),
  })
  .strict();

export type Soglie = z.infer<typeof SoglieSchema>;
export type Cambio = z.infer<typeof CambioSchema>;
export type FonteMeta = z.infer<typeof FonteMetaSchema>;
export type CategoriaCaratteristiche = z.infer<typeof CategoriaCaratteristicheSchema>;
export type Riferimenti = z.infer<typeof RiferimentiSchema>;

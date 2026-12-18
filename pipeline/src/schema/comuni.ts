import { z } from "zod";
import { cartIdValido, ean13Valido } from "../lib/normalizza.js";

/** Piattaforma fisica ammessa dal catalogo. */
export const PiattaformaSchema = z.enum(["nsw1", "nsw2"]);
export type Piattaforma = z.infer<typeof PiattaformaSchema>;

/** Valuta delle osservazioni di prezzo. */
export const ValutaSchema = z.enum(["EUR", "GBP", "USD"]);
export type Valuta = z.infer<typeof ValutaSchema>;

/** Data di uscita regionale o di gioco: `YYYY`, `YYYY-MM` oppure `YYYY-MM-DD`. */
export const DataIsoSchema = z
  .string()
  .regex(/^\d{4}(-\d{2}(-\d{2})?)?$/, "data non in formato ISO (atteso YYYY, YYYY-MM o YYYY-MM-DD)");

/** Data di lettura completa `YYYY-MM-DD`. */
export const DataCompletaIsoSchema = z
  .string()
  .regex(/^\d{4}-\d{2}-\d{2}$/, "data_lettura non in formato YYYY-MM-DD");

/** Codice a barre EAN-13 con cifra di controllo valida. */
export const Ean13Schema = z
  .string()
  .regex(/^\d{13}$/, "EAN-13 deve contenere esattamente 13 cifre")
  .refine(ean13Valido, "cifra di controllo EAN-13 non valida");

/** Identificatore fisico stampato sulla cartuccia/confezione (es. LA-H-AEUCA-EUR). */
export const CartIdSchema = z
  .string()
  .min(5)
  .refine(cartIdValido, "formato cart_id non valido");

/** Tipi di prezzo supportati dalla pipeline e dall'interfaccia. */
export const TipoPrezzoSchema = z.enum([
  "listino_fisico",
  "listino_digitale",
  "minimo_negozio_oggi",
  "usato_negozio",
  "acquisto_contanti",
  "permuta",
  "usato_mediano",
]);
export type TipoPrezzo = z.infer<typeof TipoPrezzoSchema>;

/** Regioni di stampa / mercato delle uscite fisiche. */
export const RegioneSchema = z.enum([
  "EU",
  "IT",
  "UK",
  "US",
  "JP",
  "AUS",
  "KOR",
  "CHT",
  "ASI",
  "CHN",
]);
export type Regione = z.infer<typeof RegioneSchema>;

/** Slug deterministico minuscolo separato da trattini. */
export const SlugSchema = z
  .string()
  .regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/, "slug non valido (solo [a-z0-9-])");

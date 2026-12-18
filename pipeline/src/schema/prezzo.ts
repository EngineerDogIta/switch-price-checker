import { z } from "zod";
import { DataCompletaIsoSchema, TipoPrezzoSchema, ValutaSchema } from "./comuni.js";

/** Singola rilevazione di prezzo corrente, sempre accompagnata da fonte, data e valuta. */
export const PrezzoSchema = z
  .object({
    tipo: TipoPrezzoSchema,
    valore: z.number().positive("il valore del prezzo deve essere positivo"),
    valuta: ValutaSchema,
    fonte: z.string().min(1),
    data_lettura: DataCompletaIsoSchema,
    n: z.number().int().positive().optional(),
  })
  .strict()
  .superRefine((p, ctx) => {
    if (p.tipo === "usato_mediano" && (p.n ?? 0) < 3) {
      ctx.addIssue({
        code: "custom",
        path: ["n"],
        message: "usato_mediano richiede almeno 3 annunci comparabili",
      });
    }
  });

export type Prezzo = z.infer<typeof PrezzoSchema>;

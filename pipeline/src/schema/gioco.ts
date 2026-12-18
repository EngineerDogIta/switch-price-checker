import { z } from "zod";
import {
  CartIdSchema,
  DataCompletaIsoSchema,
  DataIsoSchema,
  Ean13Schema,
  PiattaformaSchema,
  RegioneSchema,
  SlugSchema,
} from "./comuni.js";
import { PrezzoSchema } from "./prezzo.js";

function verificaPrezziUnici(
  prezzi: Array<{ tipo: string; fonte: string }>,
  ctx: z.RefinementCtx,
  percorsoBase: (string | number)[],
): void {
  const visti = new Set<string>();
  prezzi.forEach((p, idx) => {
    const k = `${p.tipo}::${p.fonte}`;
    if (visti.has(k)) {
      ctx.addIssue({
        code: "custom",
        path: [...percorsoBase, idx],
        message: `prezzo duplicato per (tipo=${p.tipo}, fonte=${p.fonte})`,
      });
    }
    visti.add(k);
  });
}

/** Livello 3: singola confezione/uscita regionale (possiede barcode e prezzi di scatola). */
export const UscitaSchema = z
  .object({
    id: SlugSchema,
    regione: RegioneSchema,
    cart_id: CartIdSchema.optional(),
    edizione: z.string().min(1).optional(),
    stato: z.enum(["rilasciata", "annunciata"]).default("rilasciata"),
    supporto: z.literal("cartuccia"),
    data_uscita: DataIsoSchema.optional(),
    editore: z.string().min(1).optional(),
    numero_lp: z.string().min(1).optional(),
    barcode: z.array(Ean13Schema).default([]),
    prezzi: z.array(PrezzoSchema).default([]),
    fonte: z.string().min(1),
    data_lettura: DataCompletaIsoSchema,
  })
  .strict()
  .superRefine((u, ctx) => {
    verificaPrezziUnici(u.prezzi, ctx, ["prezzi"]);
    if (new Set(u.barcode).size !== u.barcode.length) {
      ctx.addIssue({
        code: "custom",
        path: ["barcode"],
        message: `barcode duplicati nell'uscita '${u.id}'`,
      });
    }
  });

export type Uscita = z.infer<typeof UscitaSchema>;

/** Livello 2: edizione fisica / SKU su una piattaforma (esportata come 1 riga nella UI). */
export const EdizioneSchema = z
  .object({
    id: SlugSchema,
    piattaforma: PiattaformaSchema,
    titolo: z.string().min(1).optional(),
    edizione: z.string().min(1).optional(),
    edizione_limitata: z.boolean().default(false),
    tirature: z
      .array(z.tuple([z.string().min(1), z.number().int().positive().nullable()]))
      .default([]),
    numero_catalogo: z.string().min(1).optional(),
    codice_nintendo: z.string().regex(/^[A-Z0-9]{4,6}$/).optional(),
    boxart: z.string().url().optional(),
    url_nintendo: z.string().url().optional(),
    prezzi: z.array(PrezzoSchema).default([]),
    uscite: z.array(UscitaSchema).min(1),
  })
  .strict()
  .superRefine((e, ctx) => {
    verificaPrezziUnici(e.prezzi, ctx, ["prezzi"]);
    const visti = new Set<string>();
    e.uscite.forEach((u, idx) => {
      if (visti.has(u.id)) {
        ctx.addIssue({
          code: "custom",
          path: ["uscite", idx, "id"],
          message: `id uscita duplicato '${u.id}' nell'edizione '${e.id}'`,
        });
      }
      visti.add(u.id);
    });
  });

export type Edizione = z.infer<typeof EdizioneSchema>;

/** Livello 1: opera/gioco (`data/v2/giochi/<bucket>/<id>.json`). */
export const GiocoSchema = z
  .object({
    $schema: z.string().optional(),
    id: SlugSchema,
    titolo: z.string().min(1),
    titolo_norm: z.string().min(1),
    titoli_alt: z.array(z.string().min(1)).default([]),
    editore: z.string().min(1).optional(),
    edizioni: z.array(EdizioneSchema).min(1),
  })
  .strict()
  .superRefine((g, ctx) => {
    const visti = new Set<string>();
    g.edizioni.forEach((e, idx) => {
      if (visti.has(e.id)) {
        ctx.addIssue({
          code: "custom",
          path: ["edizioni", idx, "id"],
          message: `id edizione duplicato '${e.id}' nel gioco '${g.id}'`,
        });
      }
      visti.add(e.id);
    });
  });

export type Gioco = z.infer<typeof GiocoSchema>;

/** Uscita regionale non ancora agganciata a nessun gioco (`data/v2/uscite_senza_gioco/`). */
export const UscitaSenzaGiocoSchema = UscitaSchema.extend({
  titolo_origine: z.string().min(1).optional(),
  piattaforma_origine: PiattaformaSchema.optional(),
}).strict();

export const UsciteSenzaGiocoFileSchema = z
  .object({
    $schema: z.string().optional(),
    uscite: z.array(UscitaSenzaGiocoSchema),
  })
  .strict();

export type UscitaSenzaGioco = z.infer<typeof UscitaSenzaGiocoSchema>;
export type UsciteSenzaGiocoFile = z.infer<typeof UsciteSenzaGiocoFileSchema>;

import * as z from 'zod';

const CODE_LENGTH = 6;

/** Spaces, dashes and small letters are fine: the backend ignores them too. */
export const joinSchema = z.object({
  code: z
    .string()
    .transform((value) => value.replace(/[\s-]/g, '').toUpperCase())
    .refine((value) => value.length === CODE_LENGTH, `Enter the ${CODE_LENGTH} letters and digits of your code.`),
});

export type JoinInput = z.input<typeof joinSchema>;
export type JoinValues = z.output<typeof joinSchema>;
export const joinFields = ['code'] as const;

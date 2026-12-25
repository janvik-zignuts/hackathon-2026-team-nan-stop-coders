import * as z from 'zod';

import { DECISIONS } from './types';

export const decisionSchema = z.object({
  decision: z.enum(DECISIONS, 'Choose a decision.'),
  note: z.string().trim().max(2000, 'Use 2,000 characters or fewer.'),
});

export type DecisionInput = z.infer<typeof decisionSchema>;
export const decisionFields = decisionSchema.keyof().options;

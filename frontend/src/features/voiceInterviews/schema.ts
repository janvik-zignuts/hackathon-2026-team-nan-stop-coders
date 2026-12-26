import * as z from 'zod';

// Mirrors InvitationCreate and EventReview in backend/src/voice_interviews/schemas.py.
export const inviteSchema = z.object({ isProctored: z.boolean() });
export type InviteFormInput = z.infer<typeof inviteSchema>;

// Mirrors IntegrityReview in backend/src/proctoring/schemas.py.
export const integrityReviewSchema = z.object({
  // Empty until someone chooses.
  status: z.enum(['', 'confirmed', 'dismissed']).refine((value): boolean => value !== '', 'Choose one.'),
  note: z.string().trim().max(2000, 'Use at most 2,000 characters.'),
});
export type IntegrityReviewFormInput = z.infer<typeof integrityReviewSchema>;

/** What the camera checks tell about one moment. A field that is missing or has another shape is left out. */
export const integrityDetailsSchema = z.object({
  devices: z.array(z.object({ label: z.string(), score: z.number() })).catch([]),
  people: z.number().catch(0),
  faces: z.number().catch(0),
  direction: z.string().nullable().catch(null),
  confidence: z.number().nullable().catch(null),
});

export const eventReviewSchema = z.object({
  // Empty until someone chooses.
  review: z.enum(['', 'no_problem', 'not_sure', 'concern']).refine((value): boolean => value !== '', 'Choose one.'),
  note: z.string().trim().max(2000, 'Use at most 2,000 characters.'),
});
export type EventReviewFormInput = z.infer<typeof eventReviewSchema>;

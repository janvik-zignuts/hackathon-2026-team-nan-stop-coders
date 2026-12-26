import * as z from 'zod';

// Mirrors InvitationCreate and EventReview in backend/src/voice_interviews/schemas.py.
export const inviteSchema = z.object({ isProctored: z.boolean() });
export type InviteFormInput = z.infer<typeof inviteSchema>;

export const eventReviewSchema = z.object({
  // Empty until someone chooses.
  review: z.enum(['', 'no_problem', 'not_sure', 'concern']).refine((value): boolean => value !== '', 'Choose one.'),
  note: z.string().trim().max(2000, 'Use at most 2,000 characters.'),
});
export type EventReviewFormInput = z.infer<typeof eventReviewSchema>;

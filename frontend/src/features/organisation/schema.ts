import * as z from 'zod';

export const organisationProfileSchema = z.object({
  name: z.string().trim().min(1, 'Enter the organisation name.').max(200, 'Use 200 characters or fewer.'),
  contactEmail: z.email('Enter a valid email.').max(200, 'Use 200 characters or fewer.'),
});

export type OrganisationProfileInput = z.infer<typeof organisationProfileSchema>;
export const organisationProfileFields = organisationProfileSchema.keyof().options;

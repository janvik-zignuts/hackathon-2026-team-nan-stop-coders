import * as z from 'zod';

import { emailField } from '@/lib/forms/emailField';

export const organisationProfileSchema = z.object({
  name: z.string().trim().min(1, 'Enter the organisation name.').max(200, 'Use 200 characters or fewer.'),
  email: emailField('Enter the contact email.'),
});

export type OrganisationProfileInput = z.infer<typeof organisationProfileSchema>;
export const organisationProfileFields = organisationProfileSchema.keyof().options;

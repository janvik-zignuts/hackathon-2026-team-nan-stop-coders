import * as z from 'zod';

import { optionalEmailField } from '@/lib/forms/emailField';
import { industry, organisationAndAdminShape, organisationName, optionalPhone, website } from '@/lib/forms/organisationFields';

export const inviteOrganisationSchema = z.object({ ...organisationAndAdminShape, modules: z.array(z.string()) });

export type InviteOrganisationInput = z.infer<typeof inviteOrganisationSchema>;

// The platform admin's edit form. Every field is optional on the API; this form always sends all of them.
export const editOrganisationSchema = z.object({
  name: organisationName,
  industry,
  website,
  phone: optionalPhone,
  email: optionalEmailField(),
});

export type EditOrganisationInput = z.infer<typeof editOrganisationSchema>;
export const editOrganisationFields = editOrganisationSchema.keyof().options;

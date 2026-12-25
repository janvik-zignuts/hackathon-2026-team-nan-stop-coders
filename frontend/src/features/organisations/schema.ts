import * as z from 'zod';

import { emailField } from '@/lib/forms/emailField';
import { industry, organisationName, phone, website } from '@/lib/forms/organisationFields';

const modules = z.array(z.string());

export const inviteOrganisationSchema = z.object({
  organisation_name: organisationName,
  owner_email: emailField("Enter the owner's email."),
  industry,
  website,
  phone,
  modules,
});

export type InviteOrganisationInput = z.infer<typeof inviteOrganisationSchema>;
export const inviteOrganisationFields = inviteOrganisationSchema.keyof().options;

export const approveOrganisationSchema = z.object({ modules });

export type ApproveOrganisationInput = z.infer<typeof approveOrganisationSchema>;
export const approveOrganisationFields = approveOrganisationSchema.keyof().options;

export const rejectOrganisationSchema = z.object({
  reason: z.string().trim().min(1, 'Give a reason.').max(1000, 'Use 1000 characters or fewer.'),
});

export type RejectOrganisationInput = z.infer<typeof rejectOrganisationSchema>;
export const rejectOrganisationFields = rejectOrganisationSchema.keyof().options;

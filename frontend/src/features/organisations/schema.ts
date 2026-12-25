import * as z from 'zod';

import { optionalEmailField } from '@/lib/forms/emailField';
import {
  industry,
  organisationAndAdminShape,
  organisationName,
  optionalPhone,
  website,
} from '@/lib/forms/organisationFields';

import { planGrantSchema } from './planGrant';

export const inviteOrganisationSchema = z.object({
  ...organisationAndAdminShape,
  modules: z.array(z.string()),
  plan: planGrantSchema,
});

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

export const deactivateSchema = z.object({ reason: z.string().trim().max(1000, 'Use 1000 characters or fewer.') });
export type DeactivateInput = z.infer<typeof deactivateSchema>;

/** Deleting asks for the name, so that the wrong organisation is not deleted by habit. */
export const deleteOrganisationSchema = (name: string) =>
  z.object({
    confirmation: z
      .string()
      .trim()
      .refine((value) => value === name.trim(), 'Type the name exactly as shown.'),
  });
export type DeleteOrganisationInput = z.infer<ReturnType<typeof deleteOrganisationSchema>>;

export const transferOwnershipSchema = z.object({ member_id: z.string().min(1, 'Choose the new owner.') });
export type TransferOwnershipInput = z.infer<typeof transferOwnershipSchema>;

const MAX_CREDITS = 100_000;

export const creditAdjustmentSchema = z.object({
  amount: z
    .string()
    .trim()
    .regex(/^[+-]?\d+$/, 'Enter a whole number, such as 5 or -5.')
    .refine((value) => Number(value) !== 0, 'Enter a number other than 0.')
    .refine((value) => Math.abs(Number(value)) <= MAX_CREDITS, 'Use 100000 credits or fewer.'),
  reason: z.string().trim().min(3, 'Enter at least 3 characters.').max(1000, 'Use 1000 characters or fewer.'),
});
export type CreditAdjustmentInput = z.infer<typeof creditAdjustmentSchema>;

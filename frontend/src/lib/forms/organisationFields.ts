import * as z from 'zod';

import { emailField } from './emailField';

// The backend's rules for a company and its admin, shared by registration and the super admin's invite.
// The API adds https:// to a website without it, and reads an empty optional value as "not given".
export const requiredText = (message: string) =>
  z.string().trim().min(1, message).max(200, 'Use 200 characters or fewer.');

export const organisationName = requiredText('Enter the organisation name.');

const industry = z.string().trim().max(200, 'Use 200 characters or fewer.');

const website = z
  .string()
  .trim()
  .regex(/^$|^(?:https?:\/\/)?[^\s/:]+\.[^\s/:]+(?:[/:?#]\S*)?$/, 'Enter a web address, such as example.com.')
  // The API counts its 200 characters after adding the scheme.
  .refine((value) => (value.includes('://') ? value : `https://${value}`).length <= 200, 'Use a shorter web address.');

const phone = z
  .string()
  .trim()
  .min(1, 'Enter a phone number.')
  .max(40, 'Use 40 characters or fewer.')
  .regex(/^\+?[0-9 ().-]{5,}$/, 'Enter a phone number, such as +91 98765 43210.');

const companySchema = z.object({
  name: organisationName,
  email: emailField("Enter the company's email."),
  phone,
  industry,
  website,
});

const adminSchema = z.object({
  name: requiredText('Enter the full name.'),
  email: emailField('Enter the login email.'),
  phone,
});

export const organisationAndAdminShape = { organisation: companySchema, admin: adminSchema };

export type OrganisationAndAdminInput = z.infer<z.ZodObject<typeof organisationAndAdminShape>>;

/** Every input's name, in screen order, which is how the API names them in a validation error. */
export const organisationAndAdminFields = [
  ...companySchema.keyof().options.map((key) => `organisation.${key}` as const),
  ...adminSchema.keyof().options.map((key) => `admin.${key}` as const),
];

export const EMPTY_ORGANISATION_AND_ADMIN: OrganisationAndAdminInput = {
  organisation: { name: '', email: '', phone: '', industry: '', website: '' },
  admin: { name: '', email: '', phone: '' },
};

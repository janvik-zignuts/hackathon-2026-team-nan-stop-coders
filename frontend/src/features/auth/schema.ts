import * as z from 'zod';

import type { InvitePreview } from './types';

// The API's limits for a new password (`PASSWORD_MIN_LENGTH` and `PASSWORD_MAX_LENGTH` in the backend).
export const NEW_PASSWORD_MIN_LENGTH = 8;
const NEW_PASSWORD_MAX_LENGTH = 128;

const requiredText = (message: string) => z.string().trim().min(1, message).max(200, 'Use 200 characters or fewer.');

const organisationName = requiredText('Enter the organisation name.');
const personName = requiredText('Enter your full name.');
const email = z.email('Enter a valid email, such as name@company.com.');
const existingPassword = z.string().min(1, 'Enter your password.');
const newPassword = z
  .string()
  .min(NEW_PASSWORD_MIN_LENGTH, `Use at least ${NEW_PASSWORD_MIN_LENGTH} characters.`)
  .max(NEW_PASSWORD_MAX_LENGTH, `Use ${NEW_PASSWORD_MAX_LENGTH} characters or fewer.`);

export const loginSchema = z.object({ email, password: existingPassword });

export type LoginInput = z.infer<typeof loginSchema>;
export const loginFields = loginSchema.keyof().options;

// The API adds https:// to a website without it, and reads an empty optional value as "not given".
export const registerSchema = z.object({
  organisation_name: organisationName,
  name: personName,
  email,
  password: newPassword,
  industry: z.string().trim().max(200, 'Use 200 characters or fewer.'),
  website: z
    .string()
    .trim()
    .max(192, 'Use a shorter web address.')
    .regex(/^$|^(?:https?:\/\/)?[^\s/:]+\.[^\s/:]+(?:[/:?#]\S*)?$/, 'Enter a web address, such as example.com.'),
  phone: z
    .string()
    .trim()
    .max(40, 'Use 40 characters or fewer.')
    .regex(/^$|^\+?[0-9 ().-]{5,}$/, 'Enter a phone number, such as +91 98765 43210.'),
});

export type RegisterInput = z.infer<typeof registerSchema>;
export const registerFields = registerSchema.keyof().options;

export type JoinInput = { organisation_name: string; name: string; password: string };
export const joinFields = ['organisation_name', 'name', 'password'] as const satisfies readonly (keyof JoinInput)[];

/** The invite decides which fields the form shows. The others are not checked. */
export const createJoinSchema = ({ is_owner, has_account }: Pick<InvitePreview, 'is_owner' | 'has_account'>) =>
  z.object({
    organisation_name: is_owner ? organisationName : z.string(),
    name: has_account ? z.string() : personName,
    password: has_account ? existingPassword : newPassword,
  });

import * as z from 'zod';

import { emailField } from '@/lib/forms/emailField';
import { industry, organisationName, phone, requiredText, website } from '@/lib/forms/organisationFields';

import type { InvitePreview } from './types';

// The API's limits for a new password (`PASSWORD_MIN_LENGTH` and `PASSWORD_MAX_LENGTH` in the backend).
export const NEW_PASSWORD_MIN_LENGTH = 8;
const NEW_PASSWORD_MAX_LENGTH = 128;

const personName = requiredText('Enter your full name.');
const email = emailField('Enter your email.');
const existingPassword = z
  .string()
  .min(1, 'Enter your password.')
  .max(NEW_PASSWORD_MAX_LENGTH, `Use ${NEW_PASSWORD_MAX_LENGTH} characters or fewer.`);
const newPassword = z
  .string()
  .min(NEW_PASSWORD_MIN_LENGTH, `Use at least ${NEW_PASSWORD_MIN_LENGTH} characters.`)
  .max(NEW_PASSWORD_MAX_LENGTH, `Use ${NEW_PASSWORD_MAX_LENGTH} characters or fewer.`);

export const loginSchema = z.object({ email, password: existingPassword });

export type LoginInput = z.infer<typeof loginSchema>;
export const loginFields = loginSchema.keyof().options;

export const registerSchema = z.object({
  organisation_name: organisationName,
  name: personName,
  email,
  password: newPassword,
  industry,
  website,
  phone,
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
    // Accepting an invite checks the length of an existing password too, unlike logging in.
    password: has_account ? existingPassword.pipe(newPassword) : newPassword,
  });

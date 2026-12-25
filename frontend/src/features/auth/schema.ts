import * as z from 'zod';

import { emailField } from '@/lib/forms/emailField';
import { organisationAndAdminShape, organisationName, requiredText } from '@/lib/forms/organisationFields';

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

export const registerSchema = z.object(organisationAndAdminShape);

export type RegisterInput = z.infer<typeof registerSchema>;

export const forgotPasswordSchema = z.object({ email });

export type ForgotPasswordInput = z.infer<typeof forgotPasswordSchema>;
export const forgotPasswordFields = forgotPasswordSchema.keyof().options;

// The repeat is only checked here: the API takes a new password once.
const newPasswordPair = {
  new_password: newPassword,
  confirm_password: z.string().min(1, 'Type the new password again.'),
};
const isRepeated = ({ new_password, confirm_password }: { new_password: string; confirm_password: string }) =>
  !confirm_password || new_password === confirm_password;
const mismatch = { path: ['confirm_password'], message: 'The passwords do not match.' };

export const resetPasswordSchema = z.object(newPasswordPair).refine(isRepeated, mismatch);

export type ResetPasswordInput = z.infer<typeof resetPasswordSchema>;
export const resetPasswordFields = ['new_password'] as const satisfies readonly (keyof ResetPasswordInput)[];

export const changePasswordSchema = z
  .object({
    current_password: z
      .string()
      .min(1, 'Enter your current password.')
      .max(NEW_PASSWORD_MAX_LENGTH, `Use ${NEW_PASSWORD_MAX_LENGTH} characters or fewer.`),
    ...newPasswordPair,
  })
  .refine(isRepeated, mismatch);

export type ChangePasswordInput = z.infer<typeof changePasswordSchema>;
export const changePasswordFields = [
  'current_password',
  'new_password',
] as const satisfies readonly (keyof ChangePasswordInput)[];

export const profileSchema = z.object({ name: personName });

export type ProfileInput = z.infer<typeof profileSchema>;
export const profileFields = profileSchema.keyof().options;

export type JoinInput = { organisation_name: string; name: string; password: string };
export const joinFields = ['organisation_name', 'name', 'password'] as const satisfies readonly (keyof JoinInput)[];

/** The invite decides which fields the form shows. The others are not checked. */
export const createJoinSchema = ({
  is_owner,
  has_account,
  name,
}: Pick<InvitePreview, 'is_owner' | 'has_account' | 'name'>) =>
  z.object({
    organisation_name: is_owner ? organisationName : z.string(),
    name: has_account || name ? z.string() : personName,
    // Accepting an invite checks the length of an existing password too, unlike logging in.
    password: has_account ? existingPassword.pipe(newPassword) : newPassword,
  });

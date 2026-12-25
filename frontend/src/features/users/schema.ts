import * as z from 'zod';

import { emailField } from '@/lib/forms/emailField';

export const inviteMemberSchema = z.object({
  email: emailField('Enter their work email.'),
  role_id: z.string().min(1, 'Choose a role.'),
});

export type InviteMemberInput = z.infer<typeof inviteMemberSchema>;
export const inviteMemberFields = inviteMemberSchema.keyof().options;

// `RoleCreate` in the backend.
export const roleSchema = z.object({
  name: z.string().trim().min(1, 'Enter a role name.').max(120, 'Use 120 characters or fewer.'),
  description: z.string().trim().max(1000, 'Use 1,000 characters or fewer.'),
  permissions: z.array(z.string()).min(1, 'Choose at least one permission.'),
});

export type RoleInput = z.infer<typeof roleSchema>;
export const roleFields = roleSchema.keyof().options;

export const memberRolesSchema = z.object({
  role_ids: z.array(z.string()).min(1, 'Choose at least one role.').max(20, 'Choose 20 roles or fewer.'),
});

export type MemberRolesInput = z.infer<typeof memberRolesSchema>;
export const memberRolesFields = memberRolesSchema.keyof().options;

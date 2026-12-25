import * as z from 'zod';

import { emailField } from '@/lib/forms/emailField';

export const inviteMemberSchema = z.object({
  email: emailField('Enter their work email.'),
  role_id: z.string().min(1, 'Choose a role.'),
});

export type InviteMemberInput = z.infer<typeof inviteMemberSchema>;
export const inviteMemberFields = inviteMemberSchema.keyof().options;

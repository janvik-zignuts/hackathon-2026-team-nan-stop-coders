import * as z from 'zod';

export const inviteMemberSchema = z.object({
  email: z.email('Enter a valid email.').max(200, 'Use 200 characters or fewer.'),
  role_id: z.string().min(1, 'Choose a role.'),
});

export type InviteMemberInput = z.infer<typeof inviteMemberSchema>;
export const inviteMemberFields = inviteMemberSchema.keyof().options;

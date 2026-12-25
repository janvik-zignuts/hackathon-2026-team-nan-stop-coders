import * as z from 'zod';

export const userSchema = z.object({
  name: z.string().min(1, 'Enter a name.'),
  email: z.email('Enter a valid email.'),
});

export type UserInput = z.infer<typeof userSchema>;
export const userFields = userSchema.keyof().options;

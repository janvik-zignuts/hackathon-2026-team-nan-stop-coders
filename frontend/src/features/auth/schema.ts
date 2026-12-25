import * as z from 'zod';

export const loginSchema = z.object({
  email: z.email('Enter a valid email.'),
  password: z.string().min(1, 'Enter your password.'),
});

export type LoginInput = z.infer<typeof loginSchema>;
export const loginFields = loginSchema.keyof().options;

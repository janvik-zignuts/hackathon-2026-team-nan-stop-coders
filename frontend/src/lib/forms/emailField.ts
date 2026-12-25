import * as z from 'zod';

// The API's own rule (`EmailAddress` in the backend), not `z.email()`, which refuses addresses it accepts.
export const emailField = (requiredMessage: string) =>
  z
    .string()
    .trim()
    .min(1, requiredMessage)
    .max(200, 'Use 200 characters or fewer.')
    .regex(/^[^@\s]+@[^@\s]+\.[^@\s]+$/, 'Enter a valid email, such as name@company.com.');

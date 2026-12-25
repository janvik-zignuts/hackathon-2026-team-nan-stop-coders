import * as z from 'zod';

// The backend's rules for a company's details, shared by registration and the super admin's invite.
// The API adds https:// to a website without it, and reads an empty optional value as "not given".
export const requiredText = (message: string) =>
  z.string().trim().min(1, message).max(200, 'Use 200 characters or fewer.');

export const organisationName = requiredText('Enter the organisation name.');

export const industry = z.string().trim().max(200, 'Use 200 characters or fewer.');

export const website = z
  .string()
  .trim()
  .regex(/^$|^(?:https?:\/\/)?[^\s/:]+\.[^\s/:]+(?:[/:?#]\S*)?$/, 'Enter a web address, such as example.com.')
  // The API counts its 200 characters after adding the scheme.
  .refine((value) => (value.includes('://') ? value : `https://${value}`).length <= 200, 'Use a shorter web address.');

export const phone = z
  .string()
  .trim()
  .max(40, 'Use 40 characters or fewer.')
  .regex(/^$|^\+?[0-9 ().-]{5,}$/, 'Enter a phone number, such as +91 98765 43210.');

'use client';

import type { ComponentProps } from 'react';
import { useFormState } from 'react-hook-form';

import { Button } from '@/components/ui/button';

/** Disabled while the form is submitting. */
export function SubmitButton(props: Omit<ComponentProps<typeof Button>, 'type' | 'disabled'>) {
  const { isSubmitting } = useFormState();
  return <Button {...props} type="submit" disabled={isSubmitting} aria-busy={isSubmitting} />;
}

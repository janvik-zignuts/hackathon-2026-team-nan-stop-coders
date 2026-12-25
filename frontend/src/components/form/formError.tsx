'use client';

import { useFormState } from 'react-hook-form';

import { FieldError } from '@/components/ui/field';

/** Shows an API error that belongs to no single field. */
export function FormError() {
  const { errors } = useFormState();
  return <FieldError>{errors.root?.server?.message}</FieldError>;
}

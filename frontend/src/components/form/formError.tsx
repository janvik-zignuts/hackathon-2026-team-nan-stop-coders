'use client';

import { CircleAlertIcon } from 'lucide-react';
import { useFormState } from 'react-hook-form';

import { Alert, AlertDescription } from '@/components/ui/alert';

/** Shows an API error that belongs to no single field. */
export function FormError() {
  const { errors } = useFormState();
  const message = errors.root?.server?.message;
  if (!message) return null;
  return (
    <Alert variant="destructive">
      <CircleAlertIcon aria-hidden />
      <AlertDescription>{message}</AlertDescription>
    </Alert>
  );
}

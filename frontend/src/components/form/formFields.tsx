'use client';

import { useEffect, useRef, type ReactNode } from 'react';
import { useFormState } from 'react-hook-form';

/** Locks every field and button inside while the form is submitting. Use inside FormProvider. */
export function FormFields({ children }: { children: ReactNode }) {
  const { isSubmitting, submitCount } = useFormState();
  const ref = useRef<HTMLFieldSetElement>(null);

  // A disabled field cannot take focus, so an error found during the submit is focused after it.
  useEffect(() => {
    if (isSubmitting || submitCount === 0) return;
    ref.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
  }, [isSubmitting, submitCount]);

  return (
    <fieldset ref={ref} disabled={isSubmitting} className="min-w-0">
      {children}
    </fieldset>
  );
}

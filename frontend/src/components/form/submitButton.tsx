'use client';

import { LoaderCircleIcon } from 'lucide-react';
import type { ComponentProps } from 'react';
import { useFormState } from 'react-hook-form';

import { Button } from '@/components/ui/button';

type SubmitButtonProps = Omit<ComponentProps<typeof Button>, 'type'> & {
  /** Shown while the form is submitting, such as "Logging in…". */
  pendingLabel?: string;
};

/** Disabled while the form is submitting. */
export function SubmitButton({ pendingLabel, disabled, children, ...props }: SubmitButtonProps) {
  const { isSubmitting } = useFormState();
  return (
    <Button {...props} type="submit" disabled={isSubmitting || disabled} aria-busy={isSubmitting}>
      {isSubmitting && pendingLabel ? (
        <>
          <LoaderCircleIcon aria-hidden className="animate-spin motion-reduce:animate-none" />
          {pendingLabel}
        </>
      ) : (
        children
      )}
    </Button>
  );
}

'use client';

import { useEffect, useState } from 'react';
import { useForm, useFormState, type DefaultValues, type FieldValues, type Resolver } from 'react-hook-form';

import { useSetupNavigation } from './setupContext';

/**
 * The form of one part of the setup. While nothing was typed, it follows the saved values. After typing it keeps
 * what was typed, and `isOutdated` says that someone else changed the saved values in the meantime.
 */
export function useSectionForm<I extends FieldValues, O extends FieldValues>(
  resolver: Resolver<I, unknown, O>,
  saved: I,
) {
  const { setHasUnsavedChanges } = useSetupNavigation();
  const form = useForm<I, unknown, O>({ resolver, defaultValues: saved as DefaultValues<I>, mode: 'all' });
  const { isDirty, isSubmitting } = useFormState({ control: form.control });

  // Compared as text, because every answer of the API is a new object.
  const latest = JSON.stringify(saved);
  const [loaded, setLoaded] = useState(latest);
  if (latest !== loaded && !isDirty) setLoaded(latest);

  useEffect(() => form.reset(JSON.parse(loaded) as I), [form, loaded]);

  useEffect(() => {
    setHasUnsavedChanges(isDirty);
    if (!isDirty) return;
    const askBeforeLeaving = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener('beforeunload', askBeforeLeaving);
    return () => {
      window.removeEventListener('beforeunload', askBeforeLeaving);
      setHasUnsavedChanges(false);
    };
  }, [isDirty, setHasUnsavedChanges]);

  return {
    form,
    isDirty,
    isSubmitting,
    isOutdated: latest !== loaded && isDirty && !isSubmitting,
    /** Drops what was typed. */
    loadLatest: () => {
      form.reset(saved);
      setLoaded(latest);
    },
  };
}

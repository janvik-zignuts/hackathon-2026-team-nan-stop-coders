'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useEffect, useEffectEvent, useRef, useState } from 'react';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { candidateInputFields, resumeDraftSchema, type CandidateInput } from '../schema';
import type { NeededSkill } from '../types';
import { CandidateDetailFields, ProfileLinkFields } from './candidateDetailFields';
import { getInProgressId, InProgressLink } from './inProgressLink';

/** The position and the consent are outside this form, so their errors show above the button. */
const draftFields = candidateInputFields.filter((name) => !['job_id', 'consent', 'resume'].includes(name));

type ResumeDraftFormProps = {
  defaultValues: CandidateInput;
  neededSkills: readonly NeededSkill[];
  isLocked: boolean;
  /** What to do for all resumes before one can be saved, such as choosing the position. */
  blockedReason: string;
  /** Keeps what is typed while another resume is open. */
  onChange: (values: CandidateInput) => void;
  onSave: (values: CandidateInput) => Promise<unknown>;
};

/** The details of one of several resumes. Give it the resume's ID as `key`. */
export function ResumeDraftForm({
  defaultValues,
  neededSkills,
  isLocked,
  blockedReason,
  onChange,
  onSave,
}: ResumeDraftFormProps) {
  const form = useForm<CandidateInput>({ resolver: zodResolver(resumeDraftSchema), defaultValues, mode: 'all' });
  const [inProgressId, setInProgressId] = useState('');

  const lastValues = useRef(JSON.stringify(defaultValues));
  const keep = useEffectEvent((values: CandidateInput) => {
    // The form also reports focus and errors. Only a real change counts.
    const text = JSON.stringify(values);
    if (text === lastValues.current) return;
    lastValues.current = text;
    onChange({ ...values });
  });
  const { subscribe } = form;
  useEffect(() => subscribe({ formState: { values: true }, callback: ({ values }) => keep(values) }), [subscribe]);

  const save = async (values: CandidateInput) => {
    setInProgressId('');
    if (blockedReason) {
      form.setError('root.server', { type: 'server', message: blockedReason });
      return;
    }
    try {
      await onSave(values);
    } catch (error) {
      setInProgressId(getInProgressId(error));
      applyServerErrors(error, draftFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(save)}>
        <FormFields>
          <div className="flex min-w-0 flex-col gap-8">
            <CandidateDetailFields neededSkills={neededSkills} />
            <ProfileLinkFields />
            <FormError />
            {inProgressId && <InProgressLink applicationId={inProgressId} />}
            <SubmitButton variant="outline" pendingLabel="Saving…" disabled={isLocked} className="self-start">
              Save this candidate
            </SubmitButton>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}

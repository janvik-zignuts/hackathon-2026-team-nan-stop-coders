'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import Link from 'next/link';
import { useId, useState } from 'react';
import { FormProvider, useForm, useFormContext, useFormState, useWatch, type FieldErrors } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { Panel } from '@/components/panel';
import { SplitLayout } from '@/components/splitLayout';
import { Steps } from '@/components/steps';
import { Button } from '@/components/ui/button';
import { FieldError } from '@/components/ui/field';
import { ApiError } from '@/lib/api/errors';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';

import { useJobSkills } from '../api/hooks/useJobSkills';
import {
  candidateInputFields,
  editCandidateSchema,
  hasResumeOrLink,
  newCandidateSchema,
  type CandidateInput,
} from '../schema';
import type { JobOption, Reading, ReadResumeInput } from '../types';
import { CandidateDetailFields } from './candidateDetailFields';
import { getInProgressId, InProgressLink } from './inProgressLink';
import { MatchPreview } from './matchPreview';
import { ResumeFields } from './resumeFields';

const STEPS = ['Upload the resume', 'Review the details', 'Save'];

type CandidateFormProps = {
  defaultValues: CandidateInput;
  jobs: JobOption[];
  canChangeJob?: boolean;
  /** Gets the values the form started with too, to find out what changed. */
  onSubmit: (values: CandidateInput, initialValues: CandidateInput) => Promise<unknown>;
  cancelHref: string;
} & (
  | {
      /** A new candidate also gets the steps, the resume upload and the consent. */
      isNew: true;
      isReading: boolean;
      onReadResume: (input: ReadResumeInput) => Promise<Reading>;
    }
  | { isNew: false; isReading?: undefined; onReadResume?: undefined }
);

export function CandidateForm({
  defaultValues,
  jobs,
  canChangeJob = true,
  isReading = false,
  onReadResume,
  onSubmit,
  isNew,
  cancelHref,
}: CandidateFormProps) {
  // The candidate may be loaded again while the form is open. The form keeps what it started with.
  const [initialValues] = useState(defaultValues);
  const form = useForm<CandidateInput>({
    resolver: zodResolver(isNew ? newCandidateSchema : editCandidateSchema(initialValues)),
    defaultValues: initialValues,
    mode: 'all',
  });
  const jobId = useWatch({ control: form.control, name: 'job_id' });
  const jobSkills = useJobSkills(jobId);
  const neededSkills = jobSkills.data?.skills ?? [];

  const [inProgressId, setInProgressId] = useState('');

  const save = async (values: CandidateInput) => {
    setInProgressId('');
    try {
      await onSubmit(values, initialValues);
    } catch (error) {
      // The position closed while the form was open, so another one has to be chosen.
      if (error instanceof ApiError && error.fieldErrors.job_id) form.setValue('job_id', '');
      setInProgressId(getInProgressId(error));
      applyServerErrors(error, candidateInputFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(save, warnMissingResume)}>
        <FormFields>
          <div className="flex flex-col gap-6 panel:gap-8">
            {isNew && <FormSteps isReading={isReading} />}
            <SplitLayout>
              <div className="flex min-w-0 flex-col gap-8">
                <ResumeFields
                  jobs={jobs}
                  canChangeJob={canChangeJob}
                  isReading={isReading}
                  onReadResume={onReadResume}
                />
                {/* Locked while the AI reads, so that its answer does not change a field someone is typing in. */}
                <fieldset disabled={isReading} aria-busy={isReading} className="flex min-w-0 flex-col gap-8">
                  <CandidateDetailFields neededSkills={neededSkills} />
                </fieldset>
              </div>

              <aside className="flex min-w-0 flex-col gap-4">
                <MatchPreview neededSkills={neededSkills} hasError={jobSkills.isError} />
                <Panel aria-label="Save">
                  {isNew ? (
                    <ConsentField />
                  ) : (
                    <>
                      <h2>Save your changes</h2>
                      <p>Finished interviews and their scores stay the same.</p>
                    </>
                  )}
                  <SubmitButton pendingLabel="Saving…" disabled={isReading} className="w-full">
                    {isNew ? 'Save candidate' : 'Save changes'}
                  </SubmitButton>
                  <Button variant="outline" className="w-full" nativeButton={false} render={<Link href={cancelHref} />}>
                    Cancel
                  </Button>
                  <FormError />
                  {inProgressId && <InProgressLink applicationId={inProgressId} />}
                  <ErrorCount />
                  <p className="text-sm text-muted-foreground">
                    {isNew
                      ? 'Saving is free. 1 credit is used only when the interview starts.'
                      : 'Your team sees the new details as soon as you save.'}
                  </p>
                </Panel>
              </aside>
            </SplitLayout>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}

/** The upload box has no error of its own. Its text already asks for a resume or a link. */
function warnMissingResume(errors: FieldErrors<CandidateInput>) {
  if (errors.resume) notify.warning('Upload the resume or add a profile link before you save.');
}

function FormSteps({ isReading }: { isReading: boolean }) {
  const [resume, linkedin_url, portfolio_url] = useWatch<CandidateInput, ['resume', 'linkedin_url', 'portfolio_url']>({
    name: ['resume', 'linkedin_url', 'portfolio_url'],
  });
  return (
    <Steps steps={STEPS} current={!isReading && hasResumeOrLink({ resume, linkedin_url, portfolio_url }) ? 1 : 0} />
  );
}

function ConsentField() {
  const id = useId();
  const { register } = useFormContext<CandidateInput>();
  const { errors } = useFormState<CandidateInput>({ name: 'consent' });
  return (
    <div className="flex flex-col gap-1.5">
      <label className="flex items-start gap-3 font-bold">
        <input
          type="checkbox"
          className="size-6 shrink-0 accent-primary"
          aria-invalid={!!errors.consent}
          aria-describedby={errors.consent && id}
          {...register('consent')}
        />
        The candidate agreed to share these details with us
      </label>
      <FieldError id={id} errors={[errors.consent]} />
    </div>
  );
}

function ErrorCount() {
  const { errors } = useFormState<CandidateInput>();
  // Every counted error shows next to its field. A missing resume shows as a notification instead.
  const count = candidateInputFields.filter((name) => name !== 'resume' && errors[name]).length;
  if (!count) return null;
  return (
    <p role="alert" className="text-destructive">
      {count === 1 ? '1 thing needs' : `${count} things need`} your attention before saving.
    </p>
  );
}

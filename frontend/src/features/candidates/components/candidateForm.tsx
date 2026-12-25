'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import Link from 'next/link';
import { useId, type ReactNode } from 'react';
import { FormProvider, useForm, useFormContext, useFormState, useWatch } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { Panel } from '@/components/panel';
import { toOptions } from '@/components/selectBox';
import { SplitLayout } from '@/components/splitLayout';
import { Steps } from '@/components/steps';
import { Button } from '@/components/ui/button';
import { FieldError } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import {
  candidateInputFields,
  candidateSchema,
  EXPERIENCE_LEVELS,
  hasResumeOrLink,
  NOTICE_PERIODS,
  SOURCES,
  type CandidateInput,
} from '../schema';
import type { OpenJob, ResumeResult } from '../types';
import { FromResumeBadge } from './fromResumeBadge';
import { MatchPreview } from './matchPreview';
import { ResumeFields } from './resumeFields';
import { SkillsField } from './skillsField';

const STEPS = ['Upload the resume', 'Review the details', 'Save'];
const pairClass = 'grid grid-cols-[repeat(auto-fit,minmax(min(15rem,100%),1fr))] gap-4';

type CandidateFormProps = {
  defaultValues: CandidateInput;
  jobs: OpenJob[];
  isReading: boolean;
  onReadResume: (file: File) => Promise<ResumeResult>;
  onSubmit: (values: CandidateInput) => Promise<unknown>;
  /** A new candidate also gets the steps and the consent. */
  isNew: boolean;
  cancelHref: string;
};

export function CandidateForm({
  defaultValues,
  jobs,
  isReading,
  onReadResume,
  onSubmit,
  isNew,
  cancelHref,
}: CandidateFormProps) {
  const form = useForm<CandidateInput>({ resolver: zodResolver(candidateSchema), defaultValues });

  const save = async (values: CandidateInput) => {
    try {
      await onSubmit(values);
    } catch (error) {
      applyServerErrors(error, candidateInputFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(save)}>
        <FormFields>
          <div className="flex flex-col gap-6 panel:gap-8">
            {isNew && <FormSteps isReading={isReading} />}
            <SplitLayout>
              <div className="flex min-w-0 flex-col gap-8">
                <ResumeFields
                  jobTitles={jobs.map(({ title }) => title)}
                  isReading={isReading}
                  onReadResume={onReadResume}
                />
                <FormSection title="Contact details">
                  <TextField<CandidateInput>
                    name="name"
                    label="Full name"
                    autoComplete="off"
                    required
                    labelAction={<FromResumeBadge name="name" />}
                  />
                  <div className={pairClass}>
                    <TextField<CandidateInput>
                      name="email"
                      type="email"
                      label="Email"
                      autoComplete="off"
                      placeholder="name@example.com"
                      required
                      labelAction={<FromResumeBadge name="email" />}
                    />
                    <TextField<CandidateInput>
                      name="phone"
                      type="tel"
                      label="Phone"
                      isOptional
                      autoComplete="off"
                      placeholder="+91"
                      labelAction={<FromResumeBadge name="phone" />}
                    />
                  </div>
                  <TextField<CandidateInput>
                    name="city"
                    label="City"
                    isOptional
                    autoComplete="off"
                    labelAction={<FromResumeBadge name="city" />}
                  />
                </FormSection>
                <SkillsField jobs={jobs} />
                <FormSection title="Work details">
                  <div className={pairClass}>
                    <SelectField<CandidateInput>
                      name="experience"
                      label="Experience"
                      options={toOptions(EXPERIENCE_LEVELS)}
                      labelAction={<FromResumeBadge name="experience" />}
                    />
                    <SelectField<CandidateInput>
                      name="notice"
                      label="Can start in"
                      isOptional
                      options={toOptions(NOTICE_PERIODS)}
                    />
                  </div>
                  <div className={pairClass}>
                    <TextField<CandidateInput>
                      name="role"
                      label="Current role"
                      isOptional
                      autoComplete="off"
                      labelAction={<FromResumeBadge name="role" />}
                    />
                    <TextField<CandidateInput>
                      name="company"
                      label="Current company"
                      isOptional
                      autoComplete="off"
                      labelAction={<FromResumeBadge name="company" />}
                    />
                  </div>
                  <SelectField<CandidateInput>
                    name="source"
                    label="How they found you"
                    isOptional
                    options={toOptions(SOURCES)}
                  />
                  <TextAreaField<CandidateInput>
                    name="note"
                    label="Note for your team"
                    isOptional
                    rows={3}
                    description="The candidate and the AI interviewers do not see this."
                  />
                </FormSection>
              </div>

              <aside className="flex min-w-0 flex-col gap-4">
                <MatchPreview jobs={jobs} />
                <Panel aria-label="Save">
                  {isNew ? (
                    <ConsentField />
                  ) : (
                    <>
                      <h2>Save your changes</h2>
                      <p>Finished interviews and their scores stay the same.</p>
                    </>
                  )}
                  <SubmitButton pendingLabel="Saving…" className="w-full">
                    {isNew ? 'Save candidate' : 'Save changes'}
                  </SubmitButton>
                  <Button variant="outline" className="w-full" nativeButton={false} render={<Link href={cancelHref} />}>
                    Cancel
                  </Button>
                  <FormError />
                  <ErrorCount />
                  <p className="text-sm text-muted-foreground">
                    {isNew
                      ? 'Saving is free. 1 credit is used only when the interview starts.'
                      : 'If you change the email, send the invite again from the profile.'}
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

function FormSection({ title, children }: { title: string; children: ReactNode }) {
  const id = useId();
  return (
    <section aria-labelledby={id} className="flex flex-col gap-4">
      <h2 id={id}>{title}</h2>
      {children}
    </section>
  );
}

function FormSteps({ isReading }: { isReading: boolean }) {
  const [resumeFile, linkedin, site] = useWatch<CandidateInput, ['resumeFile', 'linkedin', 'site']>({
    name: ['resumeFile', 'linkedin', 'site'],
  });
  return <Steps steps={STEPS} current={!isReading && hasResumeOrLink({ resumeFile, linkedin, site }) ? 1 : 0} />;
}

function ConsentField() {
  const id = useId();
  const { register } = useFormContext<CandidateInput>();
  const { errors } = useFormState<CandidateInput>({ name: 'hasAgreed' });
  return (
    <div className="flex flex-col gap-1.5">
      <label className="flex items-start gap-3 font-bold">
        <input
          type="checkbox"
          className="size-6 shrink-0 accent-primary"
          aria-invalid={!!errors.hasAgreed}
          aria-describedby={errors.hasAgreed && id}
          {...register('hasAgreed')}
        />
        The candidate agreed to share these details with us
      </label>
      <FieldError id={id} errors={[errors.hasAgreed]} />
    </div>
  );
}

function ErrorCount() {
  const { errors } = useFormState<CandidateInput>();
  const [resumeFile, linkedin, site] = useWatch<CandidateInput, ['resumeFile', 'linkedin', 'site']>({
    name: ['resumeFile', 'linkedin', 'site'],
  });
  const count = candidateInputFields.filter(
    (name) => errors[name] && !(name === 'resumeFile' && hasResumeOrLink({ resumeFile, linkedin, site })),
  ).length;
  if (!count) return null;
  return (
    <p role="alert" className="text-destructive">
      {count === 1 ? '1 thing needs' : `${count} things need`} your attention before saving.
    </p>
  );
}

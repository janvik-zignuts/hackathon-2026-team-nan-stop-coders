'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { Controller, FormProvider, useForm, useWatch, type Path } from 'react-hook-form';

import { FileDrop } from '@/components/fileDrop';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { OptionCard } from '@/components/optionCard';
import { Button } from '@/components/ui/button';
import { FieldError } from '@/components/ui/field';
import { ApiError } from '@/lib/api/errors';
import { plural } from '@/lib/plural';

import { applySchema, MAX_RESUME_BYTES, RESUME_NAME, type ApplyInput } from '../schema';
import type { PublicCampaign } from '../types';
import { NoticeText } from './noticeText';

const PAIR = 'grid grid-cols-[repeat(auto-fit,minmax(min(15rem,100%),1fr))] items-start gap-4';

/** The API's name of each field, and the form's. */
const FIELD_NAMES: Record<string, Path<ApplyInput>> = {
  job_id: 'jobId',
  name: 'name',
  email: 'email',
  phone: 'phone',
  degree: 'degree',
  graduation_year: 'graduationYear',
  marks_percent: 'marks',
  experience_years: 'experience',
  location: 'location',
  accept_notice: 'agreed',
  resume: 'resume',
};

function toFormData({ jobId, resume, agreed, graduationYear, marks, experience, ...values }: ApplyInput): FormData {
  const form = new FormData();
  const fields = {
    ...values,
    job_id: jobId,
    accept_notice: String(agreed),
    graduation_year: graduationYear,
    marks_percent: marks,
    experience_years: experience,
  };
  for (const [key, value] of Object.entries(fields)) {
    if (value) form.append(key, value);
  }
  if (resume) form.append('resume', resume);
  return form;
}

type ApplyFormProps = {
  details: NonNullable<PublicCampaign['details']>;
  onSubmit: (form: FormData, email: string) => Promise<unknown>;
};

export function ApplyForm({ details, onSubmit }: ApplyFormProps) {
  const { jobs, fields } = details;
  const form = useForm<ApplyInput>({
    resolver: zodResolver(applySchema(fields)),
    mode: 'all',
    defaultValues: {
      jobId: jobs.length === 1 ? jobs[0].job_id : '',
      name: '',
      email: '',
      phone: '',
      degree: '',
      graduationYear: '',
      marks: '',
      experience: '',
      location: '',
      resume: null,
      agreed: false,
    },
  });
  const { errors } = form.formState;
  const jobId = useWatch({ control: form.control, name: 'jobId' });
  const job = jobs.find((item) => item.job_id === jobId);

  const submit = async (values: ApplyInput) => {
    try {
      await onSubmit(toFormData(values), values.email);
    } catch (error) {
      const fieldErrors = error instanceof ApiError ? Object.entries(error.fieldErrors) : [];
      const known = fieldErrors.filter(([name]) => FIELD_NAMES[name]);
      known.forEach(([name, message], index) =>
        form.setError(FIELD_NAMES[name], { type: 'server', message }, { shouldFocus: index === 0 }),
      );
      // A refused file has no field of its own in the answer.
      if (error instanceof ApiError && (error.status === 413 || error.status === 415)) {
        form.setError('resume', { type: 'server', message: error.message });
      } else if (!known.length) {
        const message = error instanceof ApiError ? error.message : 'Something went wrong. Please try again.';
        form.setError('root.server', { type: 'server', message });
      }
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate className="min-w-0" onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-4">
            <fieldset className="flex min-w-0 flex-col gap-3">
              <legend className="mb-3">
                <h2>Choose a job</h2>
              </legend>
              {jobs.map((item) => (
                <OptionCard
                  key={item.job_id}
                  type="radio"
                  value={item.job_id}
                  aria-invalid={!!errors.jobId}
                  className="items-start py-3"
                  description={[
                    plural(item.openings, 'opening'),
                    item.department,
                    ...item.steps.map(
                      (step) => `${step.kind === 'test' ? 'Test' : 'AI interview'}, ${step.minutes} min`,
                    ),
                  ]
                    .filter(Boolean)
                    .join('. ')}
                  {...form.register('jobId')}
                >
                  {item.title}
                </OptionCard>
              ))}
            </fieldset>
            <FieldError errors={[errors.jobId]} />
            {job && <p className="wrap-break-word whitespace-pre-line">{job.description}</p>}

            <h2 className="mt-4">Your details</h2>
            <TextField<ApplyInput> name="name" label="Full name" autoComplete="name" required />
            <div className={PAIR}>
              <TextField<ApplyInput>
                name="email"
                type="email"
                label="Email"
                autoComplete="email"
                description="We send your personal link here."
                required
              />
              <TextField<ApplyInput> name="phone" type="tel" label="Phone" autoComplete="tel" required />
            </div>
            <div className={PAIR}>
              {fields.includes('degree') && <TextField<ApplyInput> name="degree" label="Degree" required />}
              {fields.includes('graduation_year') && (
                <TextField<ApplyInput> name="graduationYear" inputMode="numeric" label="Graduation year" required />
              )}
              {fields.includes('marks_percent') && (
                <TextField<ApplyInput> name="marks" inputMode="decimal" label="Marks, in percent" required />
              )}
              {fields.includes('experience_years') && (
                <TextField<ApplyInput> name="experience" inputMode="decimal" label="Experience, in years" required />
              )}
              {fields.includes('location') && (
                <TextField<ApplyInput> name="location" label="City" autoComplete="address-level2" required />
              )}
            </div>

            <Controller
              control={form.control}
              name="resume"
              render={({ field, fieldState }) => (
                <div className="flex flex-col gap-2">
                  <FileDrop
                    title={field.value?.name ?? 'Your resume (optional)'}
                    description="PDF or DOCX, up to 5 MB."
                    accept=".pdf,.docx"
                    buttonLabel={field.value ? 'Replace file' : 'Choose file'}
                    onFile={(file) => {
                      if (!RESUME_NAME.test(file.name) || file.size > MAX_RESUME_BYTES) {
                        form.setError('resume', { message: 'Choose a PDF or DOCX file of up to 5 MB.' });
                        return;
                      }
                      form.setValue('resume', file, { shouldDirty: true, shouldValidate: true });
                    }}
                    actions={
                      field.value && (
                        <Button
                          type="button"
                          variant="ghost"
                          onClick={() => form.setValue('resume', null, { shouldValidate: true })}
                        >
                          Remove file
                        </Button>
                      )
                    }
                  />
                  <FieldError errors={[fieldState.error]} />
                </div>
              )}
            />
            {job ? <NoticeText notice={job.data_notice} /> : <p>Choose a job to read how your data is used.</p>}
            <OptionCard aria-invalid={!!errors.agreed} {...form.register('agreed')}>
              I have read how my data is used and agree.
            </OptionCard>
            <FieldError errors={[errors.agreed]} />
            <FormError />
            <SubmitButton pendingLabel="Sending…" className="self-start max-sm:w-full">
              Send application
            </SubmitButton>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}

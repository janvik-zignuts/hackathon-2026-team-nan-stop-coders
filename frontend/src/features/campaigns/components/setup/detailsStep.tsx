'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { PlusIcon, Trash2Icon } from 'lucide-react';
import { FormProvider, useFieldArray, useForm, useFormContext, useWatch, type Path } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { FormProblems } from '@/components/form/formProblems';
import { JobDescriptionField } from '@/components/form/jobDescriptionField';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { OptionCard } from '@/components/optionCard';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { EMPLOYMENT_TYPES, employmentLabels } from '@/lib/employmentType';
import { notify } from '@/lib/notify';

import { useUpdateCampaign } from '../../api/hooks/useUpdateCampaign';
import { applyApiErrors } from '../../formErrors';
import { detailsSchema, type DetailsInput } from '../../schema';
import { type Campaign, type CampaignUpdate, type JobInput, type Setup } from '../../types';
import { changedKeys, useNeverSaved, useUnsavedChanges } from './unsavedChanges';

const PAIR = 'grid grid-cols-[repeat(auto-fit,minmax(min(15rem,100%),1fr))] items-start gap-4';
// The select reads an empty value as "nothing chosen", so "not set" is a choice of its own.
const EMPLOYMENT_OPTIONS = [
  { value: 'none', label: 'Not set' },
  ...EMPLOYMENT_TYPES.map((value) => ({ value, label: employmentLabels[value] })),
];

const numberText = (value: number | null) => (value === null ? '' : String(value));
const numberValue = (value: string) => (value.trim() ? Number(value) : null);

function toValues(campaign: Campaign, setup: Setup): DetailsInput {
  return {
    name: campaign.name,
    description: campaign.description,
    opensOn: campaign.opens_on ?? '',
    closesOn: campaign.closes_on ?? '',
    registrationEnabled: campaign.registration_enabled,
    needsApproval: setup.first_step_access === 'approval',
    jobs: campaign.jobs.map((job) => ({
      jobId: job.job_id,
      canEdit: job.can_edit,
      title: job.title,
      description: job.description,
      department: job.department,
      employmentType: job.employment_type ?? 'none',
      experienceMin: numberText(job.experience_min),
      experienceMax: numberText(job.experience_max),
      openings: String(job.openings),
      isActive: job.status === 'active',
    })),
  };
}

function toJob(job: DetailsInput['jobs'][number]): JobInput {
  const counts = { openings: Number(job.openings), status: job.isActive ? 'active' : 'inactive' } as const;
  if (!job.canEdit) return { job_id: job.jobId, ...counts };
  return {
    ...(job.jobId && { job_id: job.jobId }),
    ...counts,
    title: job.title,
    description: job.description,
    department: job.department,
    employment_type: job.employmentType === 'none' ? null : job.employmentType,
    experience_min: numberValue(job.experienceMin),
    experience_max: numberValue(job.experienceMax),
  };
}

/** Only what changed is sent, so two people editing different things do not undo each other. */
function toUpdate(values: DetailsInput, before: DetailsInput, updatedAt: string): CampaignUpdate {
  const changed = (key: keyof DetailsInput) => JSON.stringify(values[key]) !== JSON.stringify(before[key]);
  return {
    updated_at: updatedAt,
    ...(changed('name') && { name: values.name }),
    ...(changed('description') && { description: values.description }),
    ...(changed('opensOn') && { opens_on: values.opensOn || null }),
    ...(changed('closesOn') && { closes_on: values.closesOn || null }),
    ...(changed('registrationEnabled') && { registration_enabled: values.registrationEnabled }),
    ...(changed('needsApproval') && { first_step_access: values.needsApproval ? 'approval' : 'open' }),
    ...(changed('jobs') && { jobs: values.jobs.map(toJob) }),
  };
}

const FIELD_NAMES: Record<Exclude<keyof DetailsInput, 'jobs'>, string> = {
  name: 'the campaign name',
  description: 'the text about the campaign',
  opensOn: 'the opening date',
  closesOn: 'the closing date',
  registrationEnabled: 'the public link choice',
  needsApproval: 'the choice to let each person in',
};
const JOB_FIELD_NAMES: Record<Exclude<keyof DetailsInput['jobs'][number], 'jobId' | 'canEdit'>, string> = {
  title: 'job title',
  description: 'job description',
  department: 'department',
  employmentType: 'employment type',
  experienceMin: 'experience from',
  experienceMax: 'experience up to',
  openings: 'openings',
  isActive: 'takes new people',
};

/** The fields that differ from what is saved, for the warning. */
function unsavedNames(values: DetailsInput, saved: DetailsInput): string[] {
  const names = changedKeys(values, saved).flatMap((key) => (key === 'jobs' ? [] : FIELD_NAMES[key]));
  values.jobs.forEach((job, index) => {
    const before = saved.jobs.find((item) => item.jobId === job.jobId);
    if (!before) return names.push(`job ${index + 1}`);
    const fields = changedKeys(job, before).flatMap((key) =>
      key === 'jobId' || key === 'canEdit' ? [] : JOB_FIELD_NAMES[key],
    );
    if (fields.length) names.push(`job ${index + 1} (${fields.join(', ')})`);
  });
  if (saved.jobs.some((job) => !values.jobs.some((item) => item.jobId === job.jobId))) names.push('the removed job');
  return names.length ? names : ['your changes'];
}

/** The name of a field from its path, such as "Job 1, job description". */
function fieldLabel(path: string): string {
  const [key, index, field] = path.split('.');
  if (key !== 'jobs') return FIELD_NAMES[key as keyof typeof FIELD_NAMES] ?? path;
  if (index === undefined) return 'jobs';
  return `job ${Number(index) + 1}, ${JOB_FIELD_NAMES[field as keyof typeof JOB_FIELD_NAMES] ?? 'details'}`;
}
const toHeading = (label: string) => label.charAt(0).toUpperCase() + label.slice(1);

/** What the saved campaign still lacks, such as an untouched new draft. */
const missingNames = (saved: DetailsInput) => [
  ...new Set(detailsSchema.safeParse(saved).error?.issues.map((issue) => fieldLabel(issue.path.join('.')))),
];

/** The API's name of each field, and the form's. */
const errorNames = (jobCount: number): Record<string, Path<DetailsInput>> => {
  const names: Record<string, Path<DetailsInput>> = {
    name: 'name',
    description: 'description',
    opens_on: 'opensOn',
    closes_on: 'closesOn',
  };
  for (let index = 0; index < jobCount; index += 1) {
    const fields = {
      title: 'title',
      description: 'description',
      department: 'department',
      employment_type: 'employmentType',
      experience_min: 'experienceMin',
      experience_max: 'experienceMax',
      openings: 'openings',
    } as const;
    for (const [apiName, field] of Object.entries(fields)) {
      names[`jobs.${index}.${apiName}`] = `jobs.${index}.${field}`;
    }
  }
  return names;
};

export function DetailsStep({ campaign, setup, onNext }: { campaign: Campaign; setup: Setup; onNext: () => void }) {
  const form = useForm<DetailsInput>({
    resolver: zodResolver(detailsSchema),
    mode: 'all',
    defaultValues: toValues(campaign, setup),
  });
  const jobs = useFieldArray({ control: form.control, name: 'jobs' });
  const { isDirty } = form.formState;
  const update = useUpdateCampaign(campaign.id);
  useUnsavedChanges(isDirty, () => unsavedNames(form.getValues(), toValues(campaign, setup)));
  const missing = missingNames(toValues(campaign, setup));
  useNeverSaved(!isDirty && missing.length > 0, ...missing);
  const isDraft = campaign.status === 'draft';

  const save = async (values: DetailsInput) => {
    try {
      const saved = await update.mutateAsync(toUpdate(values, toValues(campaign, setup), setup.updated_at));
      // The server cleans up text and gives new jobs their IDs.
      form.reset(toValues(saved, saved.setup ?? setup));
      notify.success('Saved.');
    } catch (error) {
      applyApiErrors(error, errorNames(values.jobs.length), form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form
        method="post"
        noValidate
        onSubmit={form.handleSubmit(save, () =>
          notify.warning('Not saved. Fix the marked fields first.', 'details-problems'),
        )}
      >
        <FormFields>
          <div className="flex flex-col gap-8">
            <section aria-labelledby="about-title" className="flex flex-col gap-4">
              <h2 id="about-title">About the campaign</h2>
              <p className="text-muted-foreground">Fill in every field with * to save and continue.</p>
              <TextField<DetailsInput>
                name="name"
                label="Campaign name"
                required
                autoComplete="off"
                readOnly={!isDraft && setup.has_applications}
                description={!isDraft && setup.has_applications ? 'People applied, so the name stays.' : undefined}
              />
              <TextAreaField<DetailsInput> name="description" label="About the campaign" isOptional rows={4} />
              <div className={PAIR}>
                <TextField<DetailsInput> name="opensOn" type="date" label="Opens on" required />
                <TextField<DetailsInput> name="closesOn" type="date" label="Closes on" required />
              </div>
            </section>

            <section aria-labelledby="jobs-title" className="flex flex-col gap-4">
              <h2 id="jobs-title">Jobs</h2>
              {!isDraft && (
                <p>A new job starts as not taking people. Set up its skills and questions, then turn it on.</p>
              )}
              {jobs.fields.map((field, index) => (
                <JobFields
                  key={field.id}
                  index={index}
                  title={`Job ${index + 1}`}
                  onRemove={() => jobs.remove(index)}
                />
              ))}
              {jobs.fields.length === 0 && <p className="text-muted-foreground">Add at least one job to save.</p>}
              <Button
                type="button"
                variant="outline"
                className="self-start max-sm:w-full"
                disabled={jobs.fields.length >= 20}
                onClick={() =>
                  jobs.append({
                    jobId: '',
                    canEdit: true,
                    title: '',
                    description: '',
                    department: '',
                    employmentType: 'none',
                    experienceMin: '',
                    experienceMax: '',
                    openings: '1',
                    isActive: isDraft,
                  })
                }
              >
                <PlusIcon aria-hidden />
                Add a job
              </Button>
            </section>

            <section aria-labelledby="joining-title" className="flex flex-col gap-3">
              <h2 id="joining-title">How people join</h2>
              <OptionCard {...form.register('registrationEnabled')}>The public link takes new people</OptionCard>
              <OptionCard {...form.register('needsApproval')}>
                Someone on your team lets each person in before the first step
              </OptionCard>
            </section>

            <FormProblems getLabel={(path) => toHeading(fieldLabel(path))} />
            <FormError />
            <div className="flex flex-wrap items-center gap-3">
              <SubmitButton pendingLabel="Saving…" className="max-sm:w-full" variant={isDirty ? 'default' : 'outline'}>
                Save
              </SubmitButton>
              <Button
                type="button"
                variant="outline"
                className="max-sm:w-full"
                // Checks the fields first, so what is missing is marked instead of only refused.
                onClick={form.handleSubmit(onNext, () =>
                  notify.warning('Fix the marked fields before moving on.', 'details-problems'),
                )}
              >
                Next: skills and steps
              </Button>
              <p role="status" className="text-muted-foreground">
                {isDirty ? 'You have changes that are not saved.' : ''}
              </p>
            </div>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}

function JobFields({ index, title, onRemove }: { index: number; title: string; onRemove: () => void }) {
  const { control, register } = useFormContext<DetailsInput>();
  const canEdit = useWatch({ control, name: `jobs.${index}.canEdit` });

  return (
    <Panel as="div">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3>{title}</h3>
        <Button type="button" variant="ghost" onClick={onRemove}>
          <Trash2Icon aria-hidden />
          Remove<span className="sr-only"> {title}</span>
        </Button>
      </div>
      {!canEdit && (
        <p className="text-muted-foreground">
          People applied for this job, or another campaign uses it. Only openings and status can change.
        </p>
      )}
      <div className={PAIR}>
        <TextField<DetailsInput>
          name={`jobs.${index}.title`}
          label="Job title"
          required
          autoComplete="off"
          readOnly={!canEdit}
        />
        <TextField<DetailsInput> name={`jobs.${index}.openings`} inputMode="numeric" label="Openings" required />
      </div>
      <JobDescriptionField<DetailsInput>
        name={`jobs.${index}.description`}
        label="Job description"
        rows={5}
        className="field-sizing-fixed resize-none"
        readOnly={!canEdit}
      />
      <div className={PAIR}>
        <TextField<DetailsInput>
          name={`jobs.${index}.department`}
          label="Department (optional)"
          autoComplete="off"
          readOnly={!canEdit}
        />
        <SelectField<DetailsInput>
          name={`jobs.${index}.employmentType`}
          label="Employment type"
          options={EMPLOYMENT_OPTIONS}
          disabled={!canEdit}
        />
      </div>
      <div className={PAIR}>
        <TextField<DetailsInput>
          name={`jobs.${index}.experienceMin`}
          inputMode="decimal"
          label="Experience from, in years (optional)"
          readOnly={!canEdit}
        />
        <TextField<DetailsInput>
          name={`jobs.${index}.experienceMax`}
          inputMode="decimal"
          label="Experience up to, in years (optional)"
          readOnly={!canEdit}
        />
      </div>
      <OptionCard {...register(`jobs.${index}.isActive`)}>This job takes new people</OptionCard>
    </Panel>
  );
}

'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { PlusIcon, Trash2Icon } from 'lucide-react';
import { useEffect, type RefObject } from 'react';
import { FormProvider, useFieldArray, useForm, useFormContext, useWatch, type Path } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { FormProblems } from '@/components/form/formProblems';
import { JobDescriptionField } from '@/components/form/jobDescriptionField';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { Note } from '@/components/note';
import { OptionCard } from '@/components/optionCard';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { EMPLOYMENT_TYPES, employmentLabels } from '@/lib/employmentType';
import { notify } from '@/lib/notify';
import { Can } from '@/lib/rbac/can';

import { usePrepareJobs } from '../../api/hooks/usePrepareJobs';
import { useSaveRules } from '../../api/hooks/useSaveRules';
import { useUpdateCampaign } from '../../api/hooks/useUpdateCampaign';
import { errorText } from '../../display';
import { applyApiErrors } from '../../formErrors';
import { detailsSchema, splitList, type DetailsInput, type RulesFormInput } from '../../schema';
import type { Campaign, CampaignUpdate, JobInput, Opening, Rules, Setup } from '../../types';
import { OpeningPicker } from './openingPicker';

const PAIR = 'grid grid-cols-[repeat(auto-fit,minmax(min(15rem,100%),1fr))] items-start gap-4';
// The select reads an empty value as "nothing chosen", so "not set" is a choice of its own.
const EMPLOYMENT_OPTIONS = [
  { value: 'none', label: 'Not set' },
  ...EMPLOYMENT_TYPES.map((value) => ({ value, label: employmentLabels[value] })),
];

const numberText = (value: number | null) => (value === null ? '' : String(value));
const numberValue = (value: string) => (value.trim() ? Number(value) : null);

const toRuleValues = (rules: Rules): RulesFormInput => ({
  degrees: rules.degrees.join(', '),
  locations: rules.locations.join(', '),
  yearFrom: numberText(rules.year_from),
  yearTo: numberText(rules.year_to),
  minMarks: numberText(rules.min_marks),
  minExperience: numberText(rules.min_experience),
});

const toRules = (values: RulesFormInput): Rules => ({
  degrees: splitList(values.degrees),
  locations: splitList(values.locations),
  year_from: numberValue(values.yearFrom),
  year_to: numberValue(values.yearTo),
  min_marks: numberValue(values.minMarks),
  min_experience: numberValue(values.minExperience),
});

function toValues(campaign: Campaign, setup: Setup): DetailsInput {
  return {
    name: campaign.name,
    description: campaign.description,
    opensOn: campaign.opens_on ?? '',
    closesOn: campaign.closes_on ?? '',
    registrationEnabled: campaign.registration_enabled,
    rules: toRuleValues(setup.rules),
    jobs: campaign.jobs.map((job) => ({
      jobId: job.job_id,
      isOpening: false,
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
  if (job.isOpening || !job.canEdit) return { job_id: job.jobId, ...counts };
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
    ...(changed('jobs') && { jobs: values.jobs.map(toJob) }),
  };
}

const RULE_NAMES: Record<keyof RulesFormInput, string> = {
  yearFrom: 'graduation year, from',
  yearTo: 'graduation year, up to',
  minMarks: 'lowest marks',
  minExperience: 'lowest experience',
  degrees: 'degrees',
  locations: 'cities',
};
const JOB_FIELD_NAMES: Record<string, string> = {
  title: 'job title',
  description: 'job description',
  department: 'department',
  employmentType: 'employment type',
  experienceMin: 'experience from',
  experienceMax: 'experience up to',
  openings: 'openings',
};
const FIELD_NAMES: Record<string, string> = {
  name: 'campaign name',
  description: 'about the campaign',
  opensOn: 'opening date',
  closesOn: 'closing date',
  jobs: 'jobs',
};

/** The name of a field from its path, such as "Job 1, job description". */
function fieldLabel(path: string): string {
  const [key, index, field] = path.split('.');
  let label = FIELD_NAMES[key] ?? path;
  if (key === 'rules') label = RULE_NAMES[index as keyof RulesFormInput] ?? 'who can apply';
  else if (index !== undefined) label = `job ${Number(index) + 1}, ${JOB_FIELD_NAMES[field] ?? 'details'}`;
  return label.charAt(0).toUpperCase() + label.slice(1);
}

const RULE_ERROR_NAMES: Record<string, Path<DetailsInput>> = {
  degrees: 'rules.degrees',
  locations: 'rules.locations',
  year_from: 'rules.yearFrom',
  year_to: 'rules.yearTo',
  min_marks: 'rules.minMarks',
  min_experience: 'rules.minExperience',
};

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

type DetailsStepProps = {
  campaign: Campaign;
  setup: Setup;
  /** The step pills send this form too. */
  formRef: RefObject<HTMLFormElement | null>;
  onNext: () => void;
};

export function DetailsStep({ campaign, setup, formRef, onNext }: DetailsStepProps) {
  const form = useForm<DetailsInput>({
    resolver: zodResolver(detailsSchema),
    mode: 'all',
    defaultValues: toValues(campaign, setup),
  });
  const jobs = useFieldArray({ control: form.control, name: 'jobs' });
  const { isDirty } = form.formState;
  const update = useUpdateCampaign(campaign.id);
  const saveRules = useSaveRules(campaign.id, false);
  const prepare = usePrepareJobs(campaign.id);
  const isDraft = campaign.status === 'draft';
  const pausedIds = campaign.jobs.filter((job) => job.status === 'inactive').map((job) => job.job_id);

  useEffect(() => {
    if (!isDirty) return;
    // Closing or reloading the tab asks first.
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [isDirty]);

  /** "Next" saves what changed, starts AI on the jobs that need it, and moves on. */
  const next = async (values: DetailsInput) => {
    // The step pills can send the form a second time, which would add a new job twice.
    if (saveRules.isPending || update.isPending || prepare.isPending) return;
    const before = toValues(campaign, setup);
    let saved: Campaign | undefined;
    try {
      // First, because saving the details can build this form again. Rules that AI suggested count once they are saved.
      if (
        JSON.stringify(values.rules) !== JSON.stringify(before.rules) ||
        (!setup.rules_approval && campaign.rules_in_words.length > 0)
      ) {
        saved = await saveRules.mutateAsync({ ...toRules(values.rules), updated_at: setup.updated_at });
      }
    } catch (error) {
      return applyApiErrors(error, RULE_ERROR_NAMES, form.setError);
    }
    try {
      const changes = toUpdate(values, before, setup.updated_at);
      if (Object.keys(changes).length > 1) saved = await update.mutateAsync(changes);
    } catch (error) {
      return applyApiErrors(error, errorNames(values.jobs.length), form.setError);
    }
    const jobIds = findJobsToPrepare(saved ?? campaign);
    // The next screen shows the state of each job and lets the person try again.
    if (jobIds.length) await prepare.mutateAsync(jobIds).catch((error: unknown) => notify.danger(errorText(error)));
    onNext();
  };

  const addJob = (job: Partial<DetailsInput['jobs'][number]>) =>
    jobs.append({
      jobId: '',
      isOpening: false,
      canEdit: true,
      title: '',
      description: '',
      department: '',
      employmentType: 'none',
      experienceMin: '',
      experienceMax: '',
      openings: '1',
      isActive: isDraft,
      ...job,
    });
  const addOpening = ({ id, title, openings }: Opening) =>
    addJob({ jobId: id, isOpening: true, title, openings: String(openings) });

  return (
    <FormProvider {...form}>
      <form
        ref={formRef}
        method="post"
        noValidate
        onSubmit={form.handleSubmit(next, () =>
          notify.warning('Fix the marked fields before moving on.', 'details-problems'),
        )}
      >
        <FormFields>
          <div className="flex flex-col gap-8">
            <section aria-labelledby="about-title" className="flex flex-col gap-4">
              <h2 id="about-title">About the campaign</h2>
              <p className="text-muted-foreground">Fill in every field with *. Next saves everything.</p>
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
                <p>A new job starts as not taking people. AI prepares it after you press Next. Then turn it on here.</p>
              )}
              {jobs.fields.map((field, index) => (
                <JobFields
                  key={field.id}
                  index={index}
                  title={`Job ${index + 1}`}
                  showsActive={!isDraft || pausedIds.includes(field.jobId)}
                  onRemove={() => jobs.remove(index)}
                />
              ))}
              {jobs.fields.length === 0 && <p className="text-muted-foreground">Add at least one job.</p>}
              <Can permissions={['campaigns.read']}>
                <OpeningPicker
                  usedIds={jobs.fields.map((field) => field.jobId)}
                  isDisabled={jobs.fields.length >= 20}
                  onPick={addOpening}
                />
              </Can>
              <Button
                type="button"
                variant="outline"
                className="self-start max-sm:w-full"
                disabled={jobs.fields.length >= 20}
                onClick={() => addJob({})}
              >
                <PlusIcon aria-hidden />
                Add a new job
              </Button>
            </section>

            <section aria-labelledby="joining-title" className="flex flex-col gap-4">
              <h2 id="joining-title">Who can apply (optional)</h2>
              <p className="text-muted-foreground">
                The same for every job. Leave a field empty when it does not matter.
              </p>
              <RuleFields />
              <Note>People outside these rules can still apply. No one is rejected automatically.</Note>
              <OptionCard {...form.register('registrationEnabled')}>The public link takes new people</OptionCard>
            </section>

            <FormProblems getLabel={fieldLabel} />
            <FormError />
            <SubmitButton pendingLabel="Saving…" className="self-start max-sm:w-full">
              Next: publish
            </SubmitButton>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}

/** Jobs whose test and interview AI still has to write. A job that takes people already has them. */
function findJobsToPrepare({ status, jobs, setup }: Campaign): string[] {
  const wanted = status === 'draft' ? 'active' : 'inactive';
  const states = new Map(setup?.jobs.map((job) => [job.job_id, job.preparation]));
  return jobs
    .filter((job) => job.status === wanted && ['none', 'failed'].includes(states.get(job.job_id) ?? 'ready'))
    .map((job) => job.job_id);
}

function RuleFields() {
  return (
    <>
      <div className={PAIR}>
        <TextField<DetailsInput>
          name="rules.degrees"
          label="Degrees"
          placeholder="e.g. B.Tech, BCA, MCA"
          description="Put commas between them."
        />
        <TextField<DetailsInput>
          name="rules.locations"
          label="Cities"
          placeholder="e.g. Ahmedabad, Surat"
          description="Put commas between them."
        />
      </div>
      <div className={PAIR}>
        <TextField<DetailsInput>
          name="rules.yearFrom"
          inputMode="numeric"
          label="Graduation year, from"
          placeholder="e.g. 2024"
        />
        <TextField<DetailsInput>
          name="rules.yearTo"
          inputMode="numeric"
          label="Graduation year, up to"
          placeholder="e.g. 2026"
        />
      </div>
      <div className={PAIR}>
        <TextField<DetailsInput>
          name="rules.minMarks"
          inputMode="decimal"
          label="Lowest marks, in percent"
          placeholder="e.g. 60"
        />
        <TextField<DetailsInput>
          name="rules.minExperience"
          inputMode="decimal"
          label="Lowest experience, in years"
          placeholder="e.g. 1"
        />
      </div>
    </>
  );
}

type JobFieldsProps = { index: number; title: string; showsActive: boolean; onRemove: () => void };

function JobFields({ index, title, showsActive, onRemove }: JobFieldsProps) {
  const { control, register } = useFormContext<DetailsInput>();
  const isOpening = useWatch({ control, name: `jobs.${index}.isOpening` });
  const canEdit = useWatch({ control, name: `jobs.${index}.canEdit` }) && !isOpening;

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
          {isOpening
            ? 'Its description and other details come from Openings.'
            : 'People applied for this job, or another campaign uses it. Only the number of openings can change here.'}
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
      {!isOpening && (
        <>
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
        </>
      )}
      {showsActive && <OptionCard {...register(`jobs.${index}.isActive`)}>This job takes new people</OptionCard>}
    </Panel>
  );
}

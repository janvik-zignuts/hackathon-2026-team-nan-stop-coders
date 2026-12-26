'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useEffect } from 'react';
import { FormProvider, useForm, useFormState } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { FormProblems } from '@/components/form/formProblems';
import { JobDescriptionField } from '@/components/form/jobDescriptionField';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TagsField } from '@/components/form/tagsField';
import { TextField } from '@/components/form/textField';
import { Panel } from '@/components/panel';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';

import { EMPLOYMENT_TYPE_OPTIONS, JOB_STATUS_LABELS } from '../display';
import { editableJobSchema, jobInputFields, jobSchema, type JobInput, type JobOutput } from '../schema';
import { DomainField } from './domainField';

const CREATE_STATUS_OPTIONS = [
  { value: 'draft', label: JOB_STATUS_LABELS.draft },
  { value: 'active', label: JOB_STATUS_LABELS.active },
];
const EDIT_STATUS_OPTIONS = [...CREATE_STATUS_OPTIONS, { value: 'closed', label: JOB_STATUS_LABELS.closed }];

const FIELD_LABELS: Record<keyof JobInput, string> = {
  title: 'Opening title',
  description: 'Job description',
  industry: 'Domain',
  requirements: 'Must have',
  department: 'Department',
  employment_type: 'Employment type',
  experience_min: 'Minimum experience',
  experience_max: 'Maximum experience',
  openings: 'Openings',
  status: 'Status',
};
/** From a path such as `requirements.0`. */
const fieldLabel = (path: string) => FIELD_LABELS[path.split('.')[0] as keyof JobInput] ?? path;

type JobFormProps = {
  defaultValues: JobInput;
  /** False disables everything but the title, the status and the number of openings. */
  canEditDetails: boolean;
  /** True offers "Closed" as a status and changes the submit label. */
  isEditing: boolean;
  onSubmit: (values: JobOutput, isDirty: boolean) => Promise<unknown>;
  /** Must be stable. */
  onDirtyChange: (isDirty: boolean) => void;
};

export function JobForm({ defaultValues, canEditDetails, isEditing, onSubmit, onDirtyChange }: JobFormProps) {
  const form = useForm<JobInput, unknown, JobOutput>({
    resolver: zodResolver(canEditDetails ? editableJobSchema : jobSchema),
    defaultValues,
    mode: 'all',
  });

  const { isDirty } = useFormState({ control: form.control });

  useEffect(() => {
    onDirtyChange(isDirty);
    if (!isDirty) return;
    const askBeforeLeaving = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener('beforeunload', askBeforeLeaving);
    return () => {
      window.removeEventListener('beforeunload', askBeforeLeaving);
      onDirtyChange(false);
    };
  }, [isDirty, onDirtyChange]);

  const save = async (values: JobOutput) => {
    try {
      await onSubmit(values, isDirty);
    } catch (error) {
      applyServerErrors(error, jobInputFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form
        method="post"
        noValidate
        onSubmit={form.handleSubmit(save, () =>
          notify.warning('Not saved. Fix the marked fields first.', 'opening-problems'),
        )}
      >
        <FormFields>
          <div className="flex flex-col gap-4">
            {!canEditDetails && (
              <Panel tone="sun" role="status">
                <p>
                  Someone has already applied or was invited. Only the title, the status and the number of openings can
                  still change.
                </p>
              </Panel>
            )}
            <DomainField disabled={!canEditDetails} />
            <div className="grid items-start gap-4 sm:grid-cols-[minmax(0,1fr)_9rem]">
              <TextField<JobInput>
                name="title"
                label="Opening title"
                placeholder="Backend developer"
                autoComplete="off"
                required
              />
              <TextField<JobInput> name="openings" label="Openings" type="number" min={1} max={100_000} required />
            </div>
            <JobDescriptionField<JobInput>
              name="description"
              label="Job description"
              rows={6}
              disabled={!canEditDetails}
            />
            <TagsField<JobInput>
              name="requirements"
              label="Must have (optional)"
              placeholder="Two years with Python"
              description="What a person must have. AI makes these must-have skills. Press Enter after each one."
              disabled={!canEditDetails}
            />
            <div className="grid items-start gap-4 sm:grid-cols-2">
              <TextField<JobInput>
                name="department"
                label="Department (optional)"
                autoComplete="off"
                disabled={!canEditDetails}
              />
              <SelectField<JobInput>
                name="employment_type"
                label="Employment type"
                options={EMPLOYMENT_TYPE_OPTIONS}
                disabled={!canEditDetails}
              />
              <TextField<JobInput>
                name="experience_min"
                label="Minimum experience, years (optional)"
                type="number"
                min={0}
                max={60}
                disabled={!canEditDetails}
              />
              <TextField<JobInput>
                name="experience_max"
                label="Maximum experience, years (optional)"
                type="number"
                min={0}
                max={60}
                disabled={!canEditDetails}
              />
            </div>
            <SelectField<JobInput>
              name="status"
              label="Status"
              options={isEditing ? EDIT_STATUS_OPTIONS : CREATE_STATUS_OPTIONS}
            />
            <FormProblems getLabel={fieldLabel} />
            <FormError />
            <SubmitButton pendingLabel="Saving…">
              {isEditing ? (isDirty ? 'Save and continue' : 'Continue') : 'Create and continue'}
            </SubmitButton>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}

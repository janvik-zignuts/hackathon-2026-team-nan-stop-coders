'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useState, type FormEvent } from 'react';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { FormProblems } from '@/components/form/formProblems';
import { JobDescriptionField } from '@/components/form/jobDescriptionField';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { Panel } from '@/components/panel';
import { SplitLayout } from '@/components/splitLayout';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';

import { EMPLOYMENT_TYPE_OPTIONS, JOB_STATUS_LABELS } from '../display';
import { editableJobSchema, jobInputFields, jobSchema, type JobInput, type JobOutput } from '../schema';
import { addSkill, JobSkillsField } from './jobSkillsField';

const CREATE_STATUS_OPTIONS = [
  { value: 'draft', label: JOB_STATUS_LABELS.draft },
  { value: 'active', label: JOB_STATUS_LABELS.active },
];
const EDIT_STATUS_OPTIONS = [...CREATE_STATUS_OPTIONS, { value: 'closed', label: JOB_STATUS_LABELS.closed }];

const FIELD_LABELS: Record<keyof JobInput, string> = {
  title: 'Opening title',
  description: 'Description',
  department: 'Department',
  employment_type: 'Employment type',
  experience_min: 'Minimum experience',
  experience_max: 'Maximum experience',
  openings: 'Openings',
  status: 'Status',
  skills: 'Skills',
};
/** From a path such as `skills.0.name`. */
const fieldLabel = (path: string) => FIELD_LABELS[path.split('.')[0] as keyof JobInput] ?? path;

type JobFormProps = {
  defaultValues: JobInput;
  /** False disables title, description, department, employment type and experience. */
  canEditDetails: boolean;
  /** True offers "Closed" as a status and changes the submit label. */
  isEditing: boolean;
  onSubmit: (values: JobOutput) => Promise<unknown>;
};

export function JobForm({ defaultValues, canEditDetails, isEditing, onSubmit }: JobFormProps) {
  const form = useForm<JobInput, unknown, JobOutput>({
    resolver: zodResolver(canEditDetails ? editableJobSchema : jobSchema),
    defaultValues,
    mode: 'all',
  });

  const [typedSkill, setTypedSkill] = useState('');

  const save = async (values: JobOutput) => {
    try {
      await onSubmit(values);
    } catch (error) {
      applyServerErrors(error, jobInputFields, form.setError);
    }
  };

  const submit = (event: FormEvent<HTMLFormElement>, onInvalid?: () => void) => {
    // Someone can write a skill and save without pressing Add. It must not get lost.
    const skills = form.getValues('skills');
    const next = addSkill(skills, typedSkill);
    if (next !== skills) form.setValue('skills', next, { shouldDirty: true });
    setTypedSkill('');
    return form.handleSubmit(save, onInvalid)(event);
  };

  return (
    <FormProvider {...form}>
      <form
        method="post"
        noValidate
        onSubmit={(event) => void submit(event, () =>
          notify.warning('Not saved. Fix the marked fields first.', 'opening-problems'),
        )}
      >
        <FormFields>
          <SplitLayout>
            <div className="flex flex-col gap-4">
              {!canEditDetails && (
                <Panel tone="sun" role="status">
                  <p>
                    A campaign uses this opening, or someone has already applied. Title, description, department,
                    employment type and experience can no longer change here. Status, openings and skills still can.
                  </p>
                </Panel>
              )}
              <TextField<JobInput>
                name="title"
                label="Opening title"
                autoComplete="off"
                required
                disabled={!canEditDetails}
              />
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
              <div className="flex flex-wrap gap-4">
                <TextField<JobInput>
                  name="experience_min"
                  label="Minimum experience, years (optional)"
                  type="number"
                  min={0}
                  max={60}
                  disabled={!canEditDetails}
                  containerClassName="min-w-48 flex-1"
                />
                <TextField<JobInput>
                  name="experience_max"
                  label="Maximum experience, years (optional)"
                  type="number"
                  min={0}
                  max={60}
                  disabled={!canEditDetails}
                  containerClassName="min-w-48 flex-1"
                />
              </div>
              <JobDescriptionField<JobInput>
                name="description"
                label="Description"
                rows={6}
                disabled={!canEditDetails}
              />
            </div>

            <aside aria-label="Status, openings and skills" className="flex min-w-0 flex-col gap-4">
              <SelectField<JobInput>
                name="status"
                label="Status"
                options={isEditing ? EDIT_STATUS_OPTIONS : CREATE_STATUS_OPTIONS}
              />
              <TextField<JobInput> name="openings" label="Openings" type="number" min={1} max={100_000} required />
              <JobSkillsField typed={typedSkill} onTyped={setTypedSkill} />
              <FormProblems getLabel={fieldLabel} />
              <FormError />
              <SubmitButton pendingLabel="Saving…">{isEditing ? 'Save changes' : 'Create opening'}</SubmitButton>
            </aside>
          </SplitLayout>
        </FormFields>
      </form>
    </FormProvider>
  );
}

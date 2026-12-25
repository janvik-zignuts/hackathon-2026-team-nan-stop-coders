'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm, type Path } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { CANDIDATE_SOURCES, sourceLabels } from '@/lib/candidateStage';
import { notify } from '@/lib/notify';

import { useAddPerson } from '../api/hooks/useAddPerson';
import { applyApiErrors } from '../formErrors';
import { personSchema, type PersonInput } from '../schema';
import { type Campaign } from '../types';

const PAIR = 'grid grid-cols-[repeat(auto-fit,minmax(min(14rem,100%),1fr))] items-start gap-4';
// The other sources are set by the server, by how a person came in.
const SOURCES = CANDIDATE_SOURCES.filter((source) => !['PUBLIC_LINK', 'CSV_IMPORT', 'ATS_IMPORT'].includes(source)).map(
  (value) => ({ value, label: sourceLabels[value] }),
);
const FIELDS = ['name', 'email', 'phone', 'degree', 'year', 'marks', 'experience', 'location', 'source'] as const;

export function AddCandidateForm({ campaign, onDone }: { campaign: Campaign; onDone: () => void }) {
  const jobs = campaign.jobs.filter((job) => job.status === 'active');
  const form = useForm<PersonInput>({
    resolver: zodResolver(personSchema),
    mode: 'all',
    defaultValues: {
      jobId: jobs.length === 1 ? jobs[0].job_id : '',
      name: '',
      email: '',
      phone: '',
      degree: '',
      year: '',
      marks: '',
      experience: '',
      location: '',
      source: 'HR_MANUAL',
    },
  });
  const add = useAddPerson(campaign.id);

  const submit = async (values: PersonInput) => {
    try {
      const result = await add.mutateAsync(values);
      if (result.added) {
        notify.success(`${values.name} was added. Their personal link is sent by email.`);
        onDone();
        return;
      }
      // Nothing was saved: say why, such as a person who already applied.
      const problems = result.skipped_rows.flatMap((row) => row.problems).join(' ');
      form.setError('root.server', { message: problems || 'This person was not added.' });
    } catch (error) {
      const names: Record<string, Path<PersonInput>> = { job_id: 'jobId' };
      for (const field of FIELDS) names[`rows.0.${field}`] = field;
      applyApiErrors(error, names, form.setError);
    }
  };

  return (
    <Panel tone="muted">
      <h3>Add one person</h3>
      <FormProvider {...form}>
        <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
          <FormFields>
            <div className="flex flex-col gap-4">
              <div className={PAIR}>
                <SelectField<PersonInput>
                  name="jobId"
                  label="Job"
                  required
                  options={jobs.map((job) => ({ value: job.job_id, label: job.title }))}
                />
                <SelectField<PersonInput> name="source" label="Source" options={SOURCES} required />
              </div>
              <div className={PAIR}>
                <TextField<PersonInput> name="name" label="Full name" autoComplete="off" required />
                <TextField<PersonInput> name="email" type="email" label="Email" autoComplete="off" required />
              </div>
              <div className={PAIR}>
                <TextField<PersonInput> name="phone" type="tel" label="Phone (optional)" autoComplete="off" />
                <TextField<PersonInput> name="location" label="City (optional)" autoComplete="off" />
              </div>
              <div className={PAIR}>
                <TextField<PersonInput> name="degree" label="Degree (optional)" autoComplete="off" />
                <TextField<PersonInput> name="year" inputMode="numeric" label="Graduation year (optional)" />
              </div>
              <div className={PAIR}>
                <TextField<PersonInput> name="marks" inputMode="decimal" label="Marks in percent (optional)" />
                <TextField<PersonInput> name="experience" inputMode="decimal" label="Experience in years (optional)" />
              </div>
              <FormError />
              <div className="flex flex-wrap gap-3">
                <SubmitButton pendingLabel="Adding…" className="max-sm:w-full">
                  Add person
                </SubmitButton>
                <Button type="button" variant="outline" className="max-sm:w-full" onClick={onDone}>
                  Cancel
                </Button>
              </div>
            </div>
          </FormFields>
        </form>
      </FormProvider>
    </Panel>
  );
}

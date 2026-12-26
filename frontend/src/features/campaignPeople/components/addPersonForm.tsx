'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { FieldGroup } from '@/components/ui/field';
import { sourceLabels } from '@/lib/candidateStage';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useAddPeople } from '../api/hooks/useAddPeople';
import { addPersonFields, addPersonSchema, HAND_SOURCES, type AddPersonInput } from '../schema';
import type { CampaignJobOption } from '../types';
import { getOpenJobs, NoOpenPosition } from './noOpenPosition';

const SOURCE_OPTIONS = HAND_SOURCES.map((value) => ({ value, label: sourceLabels[value] }));

type AddPersonFormProps = {
  campaignId: string;
  jobs: readonly CampaignJobOption[];
  onAdded: (name: string) => void;
};

export function AddPersonForm({ campaignId, jobs, onAdded }: AddPersonFormProps) {
  const addPeople = useAddPeople(campaignId);
  const openJobs = getOpenJobs(jobs);
  const form = useForm<AddPersonInput>({
    resolver: zodResolver(addPersonSchema),
    mode: 'all',
    defaultValues: {
      name: '',
      email: '',
      job_id: openJobs.length === 1 ? openJobs[0].id : '',
      source: 'HR_MANUAL',
      phone: '',
      degree: '',
      year: '',
      marks: '',
      experience: '',
      location: '',
    },
  });

  if (!openJobs.length) return <NoOpenPosition />;

  const onSubmit = async ({ job_id, ...row }: AddPersonInput) => {
    try {
      const { added, skipped_rows } = await addPeople.mutateAsync({ job_id, rows: [row] });
      if (added) {
        onAdded(row.name);
        return;
      }
      // The form checks everything else first, so what is left is about the email: this person is already in progress.
      const message = skipped_rows.flatMap(({ problems }) => problems).join('. ');
      form.setError(
        'email',
        { type: 'server', message: message || 'This person could not be added.' },
        { shouldFocus: true },
      );
    } catch (error) {
      applyServerErrors(error, addPersonFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <TextField<AddPersonInput> name="name" label="Full name" autoComplete="off" maxLength={200} required />
              <TextField<AddPersonInput>
                name="email"
                label="Email"
                type="email"
                autoComplete="off"
                maxLength={200}
                required
              />
              <SelectField<AddPersonInput>
                name="job_id"
                label="Position"
                options={openJobs.map(({ id, title }) => ({ value: id, label: title }))}
              />
              <SelectField<AddPersonInput> name="source" label="Source" options={SOURCE_OPTIONS} />
            </div>
            <fieldset className="min-w-0">
              <legend className="font-bold">More details</legend>
              <p className="mb-4 text-muted-foreground">
                All optional. They are compared with who can apply. Anything empty shows as “Details missing”.
              </p>
              <div className="grid gap-4 sm:grid-cols-2">
                <TextField<AddPersonInput> name="degree" label="Degree" placeholder="B.Tech" maxLength={200} />
                <TextField<AddPersonInput>
                  name="year"
                  label="Graduation year"
                  placeholder="2026"
                  inputMode="numeric"
                  maxLength={4}
                />
                <TextField<AddPersonInput>
                  name="marks"
                  label="Marks in percent"
                  placeholder="78.5"
                  inputMode="decimal"
                />
                <TextField<AddPersonInput>
                  name="experience"
                  label="Years of experience"
                  placeholder="2.5"
                  inputMode="decimal"
                />
                <TextField<AddPersonInput> name="location" label="Location" placeholder="Ahmedabad" maxLength={200} />
                <TextField<AddPersonInput> name="phone" label="Phone" type="tel" autoComplete="off" maxLength={40} />
              </div>
            </fieldset>
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton pendingLabel="Adding…">Add and send the email</SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}

'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm, type Path } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { Note } from '@/components/note';
import { Panel } from '@/components/panel';
import { notify } from '@/lib/notify';

import { useSaveRules } from '../../api/hooks/useSaveRules';
import { applyApiErrors } from '../../formErrors';
import { rulesSchema, splitList, type RulesFormInput } from '../../schema';
import { isSuggested } from '../../suggested';
import type { Campaign, Rules, RulesInput, Setup } from '../../types';
import { ApprovalBar } from './approvalBar';
import { changedKeys, useUnsavedChanges } from './unsavedChanges';

const PAIR = 'grid grid-cols-[repeat(auto-fit,minmax(min(15rem,100%),1fr))] items-start gap-4';
const ERROR_NAMES: Record<string, Path<RulesFormInput>> = {
  degrees: 'degrees',
  locations: 'locations',
  year_from: 'yearFrom',
  year_to: 'yearTo',
  min_marks: 'minMarks',
  min_experience: 'minExperience',
};

const FIELD_NAMES: Record<keyof RulesFormInput, string> = {
  yearFrom: 'graduation year from',
  yearTo: 'graduation year up to',
  minMarks: 'lowest marks',
  minExperience: 'lowest experience',
  degrees: 'degrees',
  locations: 'cities',
};

const numberText = (value: number | null) => (value === null ? '' : String(value));
const numberValue = (value: string) => (value.trim() ? Number(value) : null);

const toValues = (rules: Rules): RulesFormInput => ({
  degrees: rules.degrees.join(', '),
  locations: rules.locations.join(', '),
  yearFrom: numberText(rules.year_from),
  yearTo: numberText(rules.year_to),
  minMarks: numberText(rules.min_marks),
  minExperience: numberText(rules.min_experience),
});

const toRules = (values: RulesFormInput, updatedAt: string): RulesInput => ({
  updated_at: updatedAt,
  degrees: splitList(values.degrees),
  locations: splitList(values.locations),
  year_from: numberValue(values.yearFrom),
  year_to: numberValue(values.yearTo),
  min_marks: numberValue(values.minMarks),
  min_experience: numberValue(values.minExperience),
});

export function RulesForm({ campaign, setup }: { campaign: Campaign; setup: Setup }) {
  const form = useForm<RulesFormInput>({
    resolver: zodResolver(rulesSchema),
    mode: 'all',
    defaultValues: toValues(setup.rules),
  });
  const { isDirty } = form.formState;
  const needsReview = setup.jobs.some(isSuggested);
  const save = useSaveRules(campaign.id, !needsReview);
  useUnsavedChanges(isDirty, () => {
    const changed = changedKeys(form.getValues(), toValues(setup.rules)).map((key) => FIELD_NAMES[key]);
    return [`who can apply${changed.length ? ` (${changed.join(', ')})` : ''}`];
  });

  const submit = async (values: RulesFormInput) => {
    try {
      await save.mutateAsync(toRules(values, setup.updated_at));
      form.reset(values);
      notify.success(needsReview ? 'Saved. Approve it when it is right.' : 'Saved.');
    } catch (error) {
      applyApiErrors(error, ERROR_NAMES, form.setError);
    }
  };

  return (
    <Panel aria-labelledby="rules-title">
      <h2 id="rules-title">Who can apply</h2>
      <p>
        Say who you are looking for. These rules are the same for every job. Every field is optional: leave it empty
        when it does not matter.
      </p>
      <FormProvider {...form}>
        <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
          <FormFields>
            <div className="flex flex-col gap-4">
              <div className={PAIR}>
                <TextField<RulesFormInput>
                  name="yearFrom"
                  inputMode="numeric"
                  label="Graduation year, from"
                  placeholder="e.g. 2024"
                  description="The earliest year a person may have finished their degree."
                />
                <TextField<RulesFormInput>
                  name="yearTo"
                  inputMode="numeric"
                  label="Graduation year, up to"
                  placeholder="e.g. 2026"
                  description="The latest year. Use a coming year to include final-year students."
                />
              </div>
              <div className={PAIR}>
                <TextField<RulesFormInput>
                  name="minMarks"
                  inputMode="decimal"
                  label="Lowest marks, in percent"
                  placeholder="e.g. 60"
                  description="The lowest final score of their degree."
                />
                <TextField<RulesFormInput>
                  name="minExperience"
                  inputMode="decimal"
                  label="Lowest experience, in years"
                  placeholder="e.g. 1"
                  description="Years of work so far. Use 0 or leave empty for freshers."
                />
              </div>
              <div className={PAIR}>
                <TextField<RulesFormInput>
                  name="degrees"
                  label="Degrees"
                  placeholder="e.g. B.Tech, BCA, MCA"
                  description="Degrees you accept. Put commas between them."
                />
                <TextField<RulesFormInput>
                  name="locations"
                  label="Cities"
                  placeholder="e.g. Ahmedabad, Surat"
                  description="Cities people may live in. Put commas between them."
                />
              </div>
              <Note>People outside these rules can still apply. No one is rejected automatically.</Note>
              <FormError />
              <SubmitButton pendingLabel="Saving…" variant="outline" className="self-start max-sm:w-full">
                Save rules
              </SubmitButton>
            </div>
          </FormFields>
        </form>
      </FormProvider>
      <ApprovalBar
        campaignId={campaign.id}
        part="rules"
        approval={setup.rules_approval}
        updatedAt={setup.updated_at}
        isDirty={isDirty}
        needsReview={needsReview}
        saveLabel="Save rules"
      />
    </Panel>
  );
}

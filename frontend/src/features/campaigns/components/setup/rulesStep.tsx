'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { TextField } from '@/components/form/textField';
import { TagsField } from '@/components/form/tagsField';
import { Note } from '@/components/note';

import { useApprovePart } from '../../api/hooks/useApprovePart';
import { useSaveRules } from '../../api/hooks/useSaveRules';
import { rulesFields, rulesSchema, toRulesInput, type RulesInput } from '../../schema';
import type { EditableCampaign } from '../../types';
import { showSaveProblem } from './saveProblem';
import { useSetupNavigation } from './setupContext';
import { OutdatedNotice, ReadyBadge, StepFooter, StepIntro } from './setupParts';
import { useSectionForm } from './useSectionForm';

const resolver = zodResolver(rulesSchema);

export function RulesStep({ campaign }: { campaign: EditableCampaign }) {
  const { goNext } = useSetupNavigation();
  const saveRules = useSaveRules(campaign.id);
  const approve = useApprovePart(campaign.id);
  const { rules, rules_approval: approval } = campaign.setup;
  const { form, isDirty, isSubmitting, isOutdated, loadLatest } = useSectionForm(resolver, toRulesInput(rules));

  const save = (isReady: boolean) =>
    form.handleSubmit(async (values) => {
      try {
        if (isDirty) {
          const saved = await saveRules.mutateAsync(values);
          if (saved.setup) form.reset(toRulesInput(saved.setup.rules));
        }
        if (!isReady) return;
        await approve.mutateAsync({ part: 'rules', jobId: null });
        goNext();
      } catch (error) {
        showSaveProblem(error, rulesFields, form.setError, campaign.jobs);
      }
    })();

  const isReady = !!approval && !isDirty;

  return (
    <>
      <StepIntro title="Who can apply" badge={<ReadyBadge approval={isDirty ? null : approval} />}>
        These rules are the same for every position. Leave empty what does not matter.
      </StepIntro>
      {isOutdated && <OutdatedNotice onLoadLatest={loadLatest} />}
      <FormProvider {...form}>
        <form
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            void save(false);
          }}
        >
          <FormFields>
            <div className="flex flex-col gap-6">
              <TagsField<RulesInput>
                name="degrees"
                label="Courses or degrees"
                placeholder="B.Tech, BCA"
                description="Press Enter after each one. Any one of them is enough."
              />
              <div className="grid items-start gap-4 sm:grid-cols-2">
                <TextField<RulesInput>
                  name="year_from"
                  label="Graduates from (year)"
                  inputMode="numeric"
                  autoComplete="off"
                />
                <TextField<RulesInput>
                  name="year_to"
                  label="Graduates up to (year)"
                  inputMode="numeric"
                  autoComplete="off"
                />
                <TextField<RulesInput>
                  name="min_marks"
                  label="Lowest marks, in percent"
                  inputMode="decimal"
                  autoComplete="off"
                />
                <TextField<RulesInput>
                  name="min_experience"
                  label="Lowest experience, in years"
                  inputMode="decimal"
                  autoComplete="off"
                />
              </div>
              <TagsField<RulesInput>
                name="locations"
                label="Locations"
                placeholder="Pune, Mumbai"
                description="Press Enter after each one. Any one of them is enough."
              />
              <Note>
                People outside these rules can still apply. We only mark them for your team to check. Nobody is rejected
                automatically.
              </Note>
              <FormError />
            </div>
          </FormFields>
        </form>
      </FormProvider>
      <StepFooter
        label={isReady ? 'Continue' : 'Mark as ready and continue'}
        onContinue={() => (isReady ? goNext() : void save(true))}
        onSave={() => void save(false)}
        isBusy={isSubmitting}
        isDirty={isDirty}
      />
    </>
  );
}

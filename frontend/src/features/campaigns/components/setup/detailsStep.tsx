'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useId } from 'react';
import { Controller, FormProvider } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { OptionCard } from '@/components/optionCard';
import { FieldLegend, FieldSet } from '@/components/ui/field';
import { Switch } from '@/components/ui/switch';

import { useUpdateCampaign } from '../../api/hooks/useUpdateCampaign';
import { detailsFields, detailsSchema, getDetailChanges, toDetailsInput, type DetailsInput } from '../../schema';
import type { EditableCampaign, FirstStepAccess } from '../../types';
import { PositionsPanel } from './positionsPanel';
import { showSaveProblem } from './saveProblem';
import { useSetupNavigation } from './setupContext';
import { OutdatedNotice, StepFooter, StepIntro } from './setupParts';
import { useSectionForm } from './useSectionForm';

const resolver = zodResolver(detailsSchema);

const ACCESS_OPTIONS: { value: FirstStepAccess; label: string; description: string }[] = [
  { value: 'open', label: 'Start at once', description: 'People begin the first round right after they apply.' },
  {
    value: 'approval',
    label: 'Wait for your team',
    description: 'Someone on your team looks at each person first and lets them start.',
  },
];

export function DetailsStep({ campaign }: { campaign: EditableCampaign }) {
  const { goNext } = useSetupNavigation();
  const update = useUpdateCampaign(campaign.id);
  const { form, isDirty, isSubmitting, isOutdated, loadLatest } = useSectionForm(resolver, toDetailsInput(campaign));
  const switchId = useId();
  const isNameFixed = campaign.status !== 'draft' && campaign.setup.has_applications;

  const save = (isLeaving: boolean) =>
    form.handleSubmit(async (values) => {
      try {
        const changes = getDetailChanges(campaign, values);
        if (Object.keys(changes).length) {
          const { setup, ...saved } = await update.mutateAsync(changes);
          if (setup) form.reset(toDetailsInput({ ...saved, setup }));
        } else {
          form.reset(toDetailsInput(campaign)); // only spaces were typed
        }
        if (isLeaving) goNext();
      } catch (error) {
        showSaveProblem(error, detailsFields, form.setError, campaign.jobs);
      }
    })();

  return (
    <>
      <StepIntro title="Details and positions">
        Name the campaign, choose the dates and the openings you hire for.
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
              <TextField<DetailsInput>
                name="name"
                label="Campaign name"
                placeholder="Campus drive 2027"
                autoComplete="off"
                maxLength={120}
                required
                disabled={isNameFixed}
                description={isNameFixed ? 'The name cannot change after the first person applied.' : undefined}
              />
              <TextAreaField<DetailsInput>
                name="description"
                label="About the campaign"
                isOptional
                rows={3}
                description="People read this on the page where they apply."
              />
              <div className="grid items-start gap-4 sm:grid-cols-2">
                <TextField<DetailsInput> name="opens_on" label="First day to apply" type="date" required />
                <TextField<DetailsInput> name="closes_on" label="Last day to apply" type="date" required />
              </div>
              <FieldSet>
                <FieldLegend>After someone applies</FieldLegend>
                <div className="grid gap-3 sm:grid-cols-2">
                  {ACCESS_OPTIONS.map(({ value, label, description }) => (
                    <OptionCard
                      key={value}
                      type="radio"
                      value={value}
                      description={description}
                      {...form.register('first_step_access')}
                    >
                      {label}
                    </OptionCard>
                  ))}
                </div>
              </FieldSet>
              <Controller
                control={form.control}
                name="registration_enabled"
                render={({ field }) => (
                  <div className="flex items-start justify-between gap-4 rounded-lg border px-4 py-3">
                    <div className="min-w-0">
                      <label htmlFor={switchId} className="cursor-pointer font-bold">
                        People can apply with the public link
                      </label>
                      <p id={`${switchId}-help`} className="text-muted-foreground">
                        When off, only your team can add people.
                      </p>
                    </div>
                    <Switch
                      id={switchId}
                      className="mt-1.5"
                      aria-describedby={`${switchId}-help`}
                      ref={field.ref}
                      checked={field.value}
                      onCheckedChange={(checked) => field.onChange(checked)}
                      onBlur={field.onBlur}
                    />
                  </div>
                )}
              />
              <FormError />
            </div>
          </FormFields>
        </form>
      </FormProvider>
      {/* Not inside the form: positions save on their own, in a pop-up with a form of its own. */}
      <PositionsPanel campaign={campaign} />
      <StepFooter
        label={isDirty ? 'Save and continue' : 'Continue'}
        onContinue={() => (isDirty ? void save(true) : goNext())}
        onSave={() => void save(false)}
        isBusy={isSubmitting}
        isDirty={isDirty}
      />
    </>
  );
}

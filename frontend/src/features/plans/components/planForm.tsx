'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { Note } from '@/components/note';
import { FieldGroup } from '@/components/ui/field';
import { ApiError } from '@/lib/api/errors';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import type { AdminPlan } from '@/lib/platform/plans';

import { useCreatePlan } from '../api/hooks/useCreatePlan';
import { useUpdatePlan } from '../api/hooks/useUpdatePlan';
import { planFields, planSchema, toPlanCreate, toPlanInput, toPlanUpdate, type PlanInput } from '../schema';
import { FREE_PLAN_CODE } from '../types';
import { PlanPricePreview } from './planPricePreview';
import { PublicPlanCheckbox } from './publicPlanCheckbox';

/** Creates a plan, or edits `plan` when one is given. */
export function PlanForm({ plan, onSaved }: { plan?: AdminPlan; onSaved: (message: string) => void }) {
  const createPlan = useCreatePlan();
  const updatePlan = useUpdatePlan();
  const form = useForm<PlanInput>({
    resolver: zodResolver(planSchema),
    mode: 'all',
    defaultValues: toPlanInput(plan),
  });
  const isFree = plan?.code === FREE_PLAN_CODE;

  const onSubmit = async (values: PlanInput) => {
    try {
      if (plan) {
        const changes = toPlanUpdate(values, plan);
        if (Object.keys(changes).length > 0) await updatePlan.mutateAsync([plan.id, changes]);
        onSaved('Plan saved.');
      } else {
        await createPlan.mutateAsync(toPlanCreate(values));
        onSaved('Plan created.');
      }
    } catch (error) {
      // The API names the price in paise; the form holds it in rupees.
      const priceError = error instanceof ApiError ? error.fieldErrors.price_minor : undefined;
      if (priceError) {
        form.setError('price', { type: 'server', message: priceError }, { shouldFocus: true });
      } else if (!plan && error instanceof ApiError && error.status === 409) {
        form.setError('code', { type: 'server', message: error.message }, { shouldFocus: true });
      } else {
        applyServerErrors(error, planFields, form.setError);
      }
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            {isFree && <Note>The Free plan always stays free, offered to everyone and active.</Note>}
            <TextField<PlanInput> name="name" label="Plan name" autoComplete="off" required />
            {!plan && (
              <TextField<PlanInput>
                name="code"
                label="Code"
                autoComplete="off"
                autoCapitalize="none"
                description="Small letters, digits and hyphens. It cannot be changed later."
                required
              />
            )}
            <TextAreaField<PlanInput> name="description" label="Description" isOptional />
            <div className="grid gap-4 sm:grid-cols-3">
              <TextField<PlanInput>
                name="price"
                label="Price (₹)"
                inputMode="decimal"
                autoComplete="off"
                description="Before GST."
                readOnly={isFree}
                required
              />
              <TextField<PlanInput>
                name="included_credits"
                label="Credits"
                inputMode="numeric"
                autoComplete="off"
                description="1 credit is 1 interview."
                required
              />
              <TextField<PlanInput>
                name="valid_days"
                label="Valid for (days)"
                inputMode="numeric"
                autoComplete="off"
                description="Empty: no end date."
              />
            </div>
            <PlanPricePreview currency={plan?.currency ?? 'INR'} />
            <TextField<PlanInput>
              name="position"
              label="Order on screen"
              inputMode="numeric"
              autoComplete="off"
              description="Lower numbers show first."
              required
            />
            <PublicPlanCheckbox disabled={isFree} />
            {plan && <Note>Changes apply to new purchases only. Orders and credits that exist stay the same.</Note>}
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton pendingLabel="Saving…">{plan ? 'Save plan' : 'Create plan'}</SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}

'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';
import * as z from 'zod';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { FieldGroup } from '@/components/ui/field';
import { ApiError } from '@/lib/api/errors';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useGivePlan } from '../api/hooks/useGivePlan';
import { toPlanFieldErrors } from '../planFieldErrors';
import { EMPTY_PLAN_GRANT, planGrantFields, planGrantSchema, toPlanGrant, type PlanGrantValues } from '../planGrant';
import type { PlanGiven } from '../types';
import { PlanGrantFields } from './planGrantFields';

const schema = z.object({ plan: planGrantSchema });

export function GivePlanForm({
  organisationId,
  onGiven,
}: {
  organisationId: string;
  onGiven: (given: PlanGiven) => void;
}) {
  const givePlan = useGivePlan();
  const form = useForm<{ plan: PlanGrantValues }>({
    resolver: zodResolver(schema),
    mode: 'all',
    defaultValues: { plan: EMPTY_PLAN_GRANT },
  });

  const onSubmit = async ({ plan }: { plan: PlanGrantValues }) => {
    try {
      onGiven(await givePlan.mutateAsync({ id: organisationId, grant: toPlanGrant(plan) }));
    } catch (error) {
      if (error instanceof ApiError && error.status === 409 && /reference/i.test(error.message)) {
        form.setError('plan.payment.reference', { type: 'server', message: error.message }, { shouldFocus: true });
      } else {
        applyServerErrors(toPlanFieldErrors(error, 'plan.'), planGrantFields, form.setError);
      }
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            <PlanGrantFields />
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton pendingLabel="Giving plan…">Give plan</SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}

'use client';

import { useFormContext, useWatch } from 'react-hook-form';

import { PaymentFields } from '@/components/form/paymentFields';
import { SelectField } from '@/components/form/selectField';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { Button } from '@/components/ui/button';
import { FieldGroup, FieldLegend, FieldSet } from '@/components/ui/field';
import { Skeleton } from '@/components/ui/skeleton';
import { formatMoney } from '@/lib/platform/money';
import { FREE_PLAN_CODE } from '@/lib/platform/publicPlans';

import { usePlanOptions } from '../api/hooks/usePlanOptions';
import { TERMS, type PlanGrantValues } from '../planGrant';

type Values = { plan: PlanGrantValues };

const TERMS_OPTIONS = Object.entries(TERMS).map(([value, { label }]) => ({ value, label }));

/** The `plan` field: which plan, and how it is paid. Use inside FormProvider. */
export function PlanGrantFields() {
  const { control } = useFormContext<Values>();
  const [planCode, terms] = useWatch({ control, name: ['plan.plan_code', 'plan.terms'] });
  const plans = usePlanOptions();

  const options = (plans.data?.items ?? [])
    .filter((plan) => plan.is_active && plan.code !== FREE_PLAN_CODE)
    .sort((a, b) => a.position - b.position)
    .map((plan) => ({
      value: plan.code,
      label: `${plan.name}, ${plan.included_credits} credits, ${formatMoney(plan.price_minor, plan.currency)}${
        plan.is_public ? '' : ' (private)'
      }`,
    }));

  return (
    <FieldSet className="gap-3">
      <FieldLegend variant="label">Plan</FieldLegend>
      <FieldGroup className="gap-4">
        {plans.isPending ? (
          <div role="status" className="flex flex-col gap-2">
            <span className="sr-only">Loading plans…</span>
            <Skeleton className="h-5 w-28" />
            <Skeleton className="h-12 rounded-xl" />
          </div>
        ) : (
          <SelectField<Values>
            name="plan.plan_code"
            label="Plan to give"
            options={[{ value: FREE_PLAN_CODE, label: 'Free' }, ...options]}
          />
        )}
        {!plans.data && plans.error && (
          <div role="alert" className="flex flex-wrap items-center gap-3">
            <p className="text-destructive">{plans.error.message}</p>
            <Button type="button" variant="outline" size="sm" onClick={() => void plans.refetch()}>
              Load plans again
            </Button>
          </div>
        )}
        {planCode !== FREE_PLAN_CODE && (
          <>
            <SelectField<Values>
              name="plan.terms"
              label="How it is paid"
              options={TERMS_OPTIONS}
              description={TERMS[terms].hint}
            />
            {terms === 'pay_later' && (
              <TextField<Values>
                name="plan.due_on"
                type="date"
                label="Payment due on"
                min={new Date().toLocaleDateString('en-CA')}
                required
              />
            )}
            {terms === 'complimentary' && <TextAreaField<Values> name="plan.reason" label="Reason" maxLength={1000} />}
            {terms === 'already_paid' && <PaymentFields prefix="plan.payment." />}
          </>
        )}
      </FieldGroup>
    </FieldSet>
  );
}

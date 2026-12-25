'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { CopyIcon } from 'lucide-react';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { Note } from '@/components/note';
import { Button } from '@/components/ui/button';
import { FieldGroup } from '@/components/ui/field';
import { copyText } from '@/lib/copyText';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { formatMoney } from '@/lib/platform/money';

import { useReportPayment } from '../../api/hooks/useReportPayment';
import { reportPaymentSchema, type ReportPaymentInput } from '../../schema';
import type { Order, PaymentAccount } from '../../types';

/** `copy` is what lands on the clipboard. Without it there is no button. */
type TransferLine = { label: string; value: string; copy?: string };

function getLines(order: Order, payTo: PaymentAccount | null): TransferLine[] {
  const same = (label: string, value: string) => ({ label, value, copy: value });
  return [
    {
      label: 'Amount',
      value: formatMoney(order.total_minor, order.currency),
      // A bank app takes the number only.
      copy: String(order.total_minor / 100),
    },
    same('Transfer note', order.reference),
    ...(payTo
      ? [
          { label: 'Account name', value: payTo.account_name },
          same('Account number', payTo.account_number),
          same('IFSC', payTo.ifsc),
          same('UPI ID', payTo.upi_id),
        ]
      : []),
  ].filter(({ value }) => value !== '');
}

function ReportForm({ order }: { order: Order }) {
  const reportPayment = useReportPayment();
  const form = useForm<ReportPaymentInput>({
    resolver: zodResolver(reportPaymentSchema),
    mode: 'all',
    defaultValues: { reference: '' },
  });

  // The page shows "We are checking your payment" by itself, once the order is read again.
  const onSubmit = async (values: ReportPaymentInput) => {
    try {
      await reportPayment.mutateAsync([order.id, values]);
    } catch (error) {
      applyServerErrors(error, ['reference'], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            <TextField<ReportPaymentInput>
              name="reference"
              label="Transfer number"
              description="The UTR or UPI reference in your bank or UPI app."
              autoComplete="off"
              required
            />
            <FormError />
            <SubmitButton pendingLabel="Sending…" className="w-full">
              I have paid
            </SubmitButton>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}

/** Paying by hand: where to send the money, then telling Verviq that it was sent. */
export function TransferPayment({ order, payTo }: { order: Order; payTo: PaymentAccount | null }) {
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-3">
        <h3>1. Send the money</h3>
        {!payTo && <Note>We will email you the account to send the money to.</Note>}
        <dl>
          {getLines(order, payTo).map(({ label, value, copy }) => (
            <div key={label} className="grid min-h-11 items-center gap-x-4 sm:grid-cols-[9rem_minmax(0,1fr)]">
              <dt className="text-muted-foreground">{label}</dt>
              <dd className="flex min-h-11 items-center justify-between gap-3">
                <span className="min-w-0 font-bold wrap-anywhere tabular-nums">{value}</span>
                {copy && (
                  <Button type="button" variant="ghost" onClick={() => void copyText(copy, label)}>
                    <CopyIcon aria-hidden />
                    Copy<span className="sr-only"> {label}</span>
                  </Button>
                )}
              </dd>
            </div>
          ))}
        </dl>
      </div>
      <div className="flex flex-col gap-3">
        <h3>2. Tell us that you paid</h3>
        <ReportForm order={order} />
      </div>
    </div>
  );
}

'use client';

import { PAYMENT_METHODS, paymentSchema } from '@/lib/forms/paymentFields';

import { SelectField } from './selectField';
import { TextAreaField } from './textAreaField';
import { TextField } from './textField';

const METHOD_OPTIONS = paymentSchema.shape.method.options.map((value) => ({ value, label: PAYMENT_METHODS[value] }));

/**
 * The fields of a recorded payment, for `paymentSchema`. Use inside FormProvider.
 * `prefix` is the object they sit in, such as "payment.".
 */
export function PaymentFields({ prefix = '' }: { prefix?: string }) {
  return (
    <>
      <SelectField name={`${prefix}method`} label="Paid by" options={METHOD_OPTIONS} />
      <TextField name={`${prefix}reference`} label="Reference number" required maxLength={100} />
      <TextField
        name={`${prefix}paid_on`}
        label="Paid on"
        type="date"
        required
        max={new Date().toLocaleDateString('en-CA')}
      />
      <TextField
        name={`${prefix}amount`}
        label="Amount received (₹)"
        inputMode="decimal"
        description="Leave empty if it matches the order total."
      />
      <TextAreaField name={`${prefix}note`} label="Note" isOptional description="Needed if the amount differs." />
    </>
  );
}

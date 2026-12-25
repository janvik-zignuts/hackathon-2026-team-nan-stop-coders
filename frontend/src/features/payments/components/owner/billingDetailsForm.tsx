'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { Button } from '@/components/ui/button';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useSaveBillingDetails } from '../../api/hooks/useSaveBillingDetails';
import { billingDetailsSchema, type BillingDetailsInput } from '../../schema';
import type { BillingDetails, StateOption } from '../../types';

type BillingDetailsFormProps = {
  details: BillingDetails | null;
  states: StateOption[];
  onSaved: () => void;
  onCancel: () => void;
};

export function BillingDetailsForm({ details, states, onSaved, onCancel }: BillingDetailsFormProps) {
  const saveDetails = useSaveBillingDetails();
  const form = useForm<BillingDetailsInput>({
    resolver: zodResolver(billingDetailsSchema),
    mode: 'all',
    defaultValues: {
      name: details?.name ?? '',
      address: details?.address ?? '',
      state_code: details?.state_code ?? '',
      gst_number: details?.gst_number ?? '',
    },
  });

  const onSubmit = async (values: BillingDetailsInput) => {
    try {
      await saveDetails.mutateAsync({ ...values, gst_number: values.gst_number || null });
      onSaved();
    } catch (error) {
      applyServerErrors(error, ['name', 'address', 'state_code', 'gst_number'], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            <TextField<BillingDetailsInput> name="name" label="Legal name" autoComplete="organization" required />
            <TextAreaField<BillingDetailsInput>
              name="address"
              label="Address"
              rows={2}
              autoComplete="street-address"
              required
            />
            <SelectField<BillingDetailsInput>
              name="state_code"
              label="State"
              placeholder="Choose a state"
              options={states.map(({ code, name }) => ({ value: code, label: `${code}, ${name}` }))}
              deps={['gst_number']}
              required
            />
            <TextField<BillingDetailsInput>
              name="gst_number"
              label="GST number (optional)"
              description="Only if you are registered for GST."
              autoComplete="off"
            />
            <FormError />
            <div className="flex flex-wrap gap-3">
              <SubmitButton pendingLabel="Saving…">Save details</SubmitButton>
              <Button type="button" variant="ghost" onClick={onCancel}>
                Cancel
              </Button>
            </div>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}

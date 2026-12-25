'use client';

import type { ComponentProps, ReactNode } from 'react';
import { FormProvider, type FieldValues, type UseFormReturn } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { FieldGroup } from '@/components/ui/field';

type DialogFormProps<T extends FieldValues> = {
  form: UseFormReturn<T>;
  onSubmit: (values: T) => Promise<void>;
  submitLabel: string;
  pendingLabel: string;
  submitVariant?: ComponentProps<typeof SubmitButton>['variant'];
  children: ReactNode;
};

/** The form of every `Modal` on the report: fields, the server's error, then Cancel and the action. */
export function DialogForm<T extends FieldValues>({
  form,
  onSubmit,
  submitLabel,
  pendingLabel,
  submitVariant,
  children,
}: DialogFormProps<T>) {
  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            {children}
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton variant={submitVariant} pendingLabel={pendingLabel}>
                {submitLabel}
              </SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}

'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useApproveOrganisation } from '../api/hooks/useApproveOrganisation';
import { ALL_MODULE_CODES } from '../modules';
import { approveOrganisationFields, approveOrganisationSchema, type ApproveOrganisationInput } from '../schema';
import { ModuleCheckboxes } from './moduleCheckboxes';

export function ApproveOrganisationForm({ id, onApproved }: { id: string; onApproved: () => void }) {
  const approveOrganisation = useApproveOrganisation();
  const form = useForm<ApproveOrganisationInput>({
    resolver: zodResolver(approveOrganisationSchema),
    mode: 'all',
    defaultValues: { modules: ALL_MODULE_CODES },
  });

  const onSubmit = async (values: ApproveOrganisationInput) => {
    try {
      await approveOrganisation.mutateAsync({ id, ...values });
      onApproved();
    } catch (error) {
      applyServerErrors(error, approveOrganisationFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup>
            <ModuleCheckboxes />
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton pendingLabel="Approving…">Approve organisation</SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}

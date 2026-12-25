'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { SelectField } from '@/components/form/selectField';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useTransferOwnership } from '../api/hooks/useTransferOwnership';
import { transferOwnershipSchema, type TransferOwnershipInput } from '../schema';
import type { OrganisationMember } from '../types';

export function TransferOwnershipForm({
  organisationId,
  members,
  onDone,
}: {
  organisationId: string;
  /** Only the people who can become the owner. */
  members: readonly OrganisationMember[];
  onDone: () => void;
}) {
  const transfer = useTransferOwnership();
  const form = useForm<TransferOwnershipInput>({
    resolver: zodResolver(transferOwnershipSchema),
    mode: 'all',
    defaultValues: { member_id: '' },
  });

  const onSubmit = async (values: TransferOwnershipInput) => {
    try {
      await transfer.mutateAsync({ id: organisationId, memberId: values.member_id });
      onDone();
    } catch (error) {
      applyServerErrors(error, ['member_id'], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            <SelectField<TransferOwnershipInput>
              name="member_id"
              label="New owner"
              placeholder="Choose a member"
              options={members.map(({ id, name, email }) => ({ value: id, label: `${name} (${email})` }))}
            />
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton pendingLabel="Transferring…">Transfer ownership</SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}

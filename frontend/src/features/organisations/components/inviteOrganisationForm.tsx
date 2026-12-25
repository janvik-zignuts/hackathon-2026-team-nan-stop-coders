'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { OrganisationAndAdminFields } from '@/components/form/organisationAndAdminFields';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { FieldGroup, FieldSeparator } from '@/components/ui/field';
import { ApiError } from '@/lib/api/errors';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { EMPTY_ORGANISATION_AND_ADMIN, organisationAndAdminFields } from '@/lib/forms/organisationFields';

import { useInviteOrganisation } from '../api/hooks/useInviteOrganisation';
import { ALL_MODULE_CODES } from '../modules';
import { toPlanFieldErrors } from '../planFieldErrors';
import { EMPTY_PLAN_GRANT, FREE_PLAN_CODE, planGrantFields, toPlanGrant } from '../planGrant';
import { inviteOrganisationSchema, type InviteOrganisationInput } from '../schema';
import type { OrganisationInvite } from '../types';
import { PlanGrantFields } from './planGrantFields';

export function InviteOrganisationForm({
  onInvited,
}: {
  onInvited: (invite: OrganisationInvite, email: string) => void;
}) {
  const inviteOrganisation = useInviteOrganisation();
  const form = useForm<InviteOrganisationInput>({
    resolver: zodResolver(inviteOrganisationSchema),
    mode: 'all',
    defaultValues: { ...EMPTY_ORGANISATION_AND_ADMIN, modules: ALL_MODULE_CODES, plan: EMPTY_PLAN_GRANT },
  });

  const onSubmit = async ({ plan, ...values }: InviteOrganisationInput) => {
    try {
      // Left out, the API gives the Free plan.
      const grant = plan.plan_code === FREE_PLAN_CODE ? undefined : toPlanGrant(plan);
      onInvited(await inviteOrganisation.mutateAsync({ ...values, plan: grant }), values.admin.email);
    } catch (error) {
      // The API answers 409 without a field: for a taken email, or a payment reference recorded before.
      if (error instanceof ApiError && error.status === 409) {
        const field = /reference/i.test(error.message) ? 'plan.payment.reference' : 'admin.email';
        form.setError(field, { type: 'server', message: error.message }, { shouldFocus: true });
      } else {
        applyServerErrors(toPlanFieldErrors(error), [...organisationAndAdminFields, ...planGrantFields], form.setError);
      }
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup>
            <OrganisationAndAdminFields />
            <FieldSeparator />
            <PlanGrantFields />
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton pendingLabel="Sending invite…">Send invite</SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}

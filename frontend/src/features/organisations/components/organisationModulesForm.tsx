'use client';

import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { FieldGroup } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useSetOrganisationModules } from '../api/hooks/useSetOrganisationModules';
import type { OrganisationModule } from '../types';
import { ModuleCheckboxes } from './moduleCheckboxes';

type Values = { modules: string[] };

export function OrganisationModulesForm({
  organisationId,
  modules,
  onDone,
}: {
  organisationId: string;
  modules: readonly OrganisationModule[];
  onDone: () => void;
}) {
  const setModules = useSetOrganisationModules();
  // Checkboxes cannot hold a wrong value, so there is no schema. Core modules are always on and are left out.
  const form = useForm<Values>({
    mode: 'all',
    defaultValues: {
      modules: modules.filter((module) => module.is_enabled && !module.is_core).map((module) => module.code),
    },
  });

  const onSubmit = async (values: Values) => {
    try {
      await setModules.mutateAsync({ id: organisationId, modules: values.modules });
      onDone();
    } catch (error) {
      applyServerErrors(error, [], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            <ModuleCheckboxes modules={modules} />
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton pendingLabel="Saving…">Save modules</SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}

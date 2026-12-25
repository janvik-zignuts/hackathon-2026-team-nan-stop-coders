'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useRouter } from 'next/navigation';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';

import { useCreateCampaign } from '../api/hooks/useCreateCampaign';
import { newCampaignSchema, type NewCampaignInput } from '../schema';
import { getSetupPath } from '../searchParams';

export function NewCampaignSection() {
  const router = useRouter();
  const create = useCreateCampaign();
  const form = useForm<NewCampaignInput>({
    resolver: zodResolver(newCampaignSchema),
    defaultValues: { name: '' },
    mode: 'all',
  });

  const submit = async ({ name }: NewCampaignInput) => {
    try {
      const { campaign, isComplete } = await create.mutateAsync({ name });
      if (isComplete) notify.success('Draft created. Now set it up.');
      else notify.warning('The draft was created, but its name was not saved. Add it in the setup.');
      // Replaced, so that Back does not lead to this form and to a second draft.
      router.replace(getSetupPath(campaign.id, 'details'));
    } catch (error) {
      applyServerErrors(error, ['name'], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)} className="max-w-xl">
        <FormFields>
          <div className="flex flex-col gap-6">
            <TextField<NewCampaignInput>
              name="name"
              label="Campaign name"
              placeholder="Campus drive 2027"
              description="Candidates see this name."
              autoComplete="off"
              maxLength={120}
              required
            />
            <FormError />
            <SubmitButton pendingLabel="Creating…" className="self-start">
              Create and set up
            </SubmitButton>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}

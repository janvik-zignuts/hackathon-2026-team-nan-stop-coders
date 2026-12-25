'use client';

import type { ReactNode } from 'react';
import { toast } from 'sonner';

import { AsyncContent } from '@/components/asyncContent';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { SplitLayout } from '@/components/splitLayout';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useOrganisationOverview } from '../api/hooks/useOrganisationOverview';
import { useUpdateOrganisationProfile } from '../api/hooks/useUpdateOrganisationProfile';
import { CreditsPanel } from './creditsPanel';
import { OrganisationProfileForm } from './organisationProfileForm';

/** `team` sits beside the profile. The page passes it in, because it belongs to another feature. */
export function OrganisationSection({ team }: { team?: ReactNode }) {
  const { data, error, refetch } = useOrganisationOverview();
  const updateProfile = useUpdateOrganisationProfile();
  const { can } = usePermissions();

  return (
    <>
      <PageHeader title="Organisation" description={data && `${data.name}, on the ${data.plan} plan.`} />
      <AsyncContent data={data} error={error} onRetry={() => void refetch()} loadingLabel="Loading your organisation…">
        {({ name, contactEmail, credits }) => (
          <>
            <CreditsPanel credits={credits} />
            <SplitLayout>
              <div className="flex min-w-0 flex-col gap-4">{team}</div>
              <Panel aria-labelledby="profile-title">
                <h2 id="profile-title">Profile</h2>
                <OrganisationProfileForm
                  defaultValues={{ name, contactEmail }}
                  canEdit={can('settings.update')}
                  onSubmit={async (values) => {
                    await updateProfile.mutateAsync(values);
                    toast.success('Changes saved.');
                  }}
                />
              </Panel>
            </SplitLayout>
          </>
        )}
      </AsyncContent>
    </>
  );
}

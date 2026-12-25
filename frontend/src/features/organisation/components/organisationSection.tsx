'use client';

import type { ReactNode } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { SplitLayout } from '@/components/splitLayout';
import { notify } from '@/lib/notify';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useOrganisationOverview } from '../api/hooks/useOrganisationOverview';
import { useUpdateOrganisationProfile } from '../api/hooks/useUpdateOrganisationProfile';
import { OrganisationProfileForm } from './organisationProfileForm';

/** `team` sits beside the profile. The page passes it in, because it belongs to another feature. */
export function OrganisationSection({ team }: { team?: ReactNode }) {
  const { data, error, refetch } = useOrganisationOverview();
  const updateProfile = useUpdateOrganisationProfile();
  const { can } = usePermissions();

  return (
    <>
      <PageHeader
        title="Organisation"
        description={data && (data.plan ? `${data.name}, on the ${data.plan.name} plan.` : data.name)}
      />
      <AsyncContent data={data} error={error} onRetry={() => void refetch()} loadingLabel="Loading your organisation…">
        {({ name, email }) => (
          <>
            <SplitLayout>
              <div className="flex min-w-0 flex-col gap-4">{team}</div>
              <Panel aria-labelledby="profile-title">
                <h2 id="profile-title">Profile</h2>
                <OrganisationProfileForm
                  defaultValues={{ name, email: email ?? '' }}
                  canEdit={can('settings.update')}
                  onSubmit={async (values) => {
                    await updateProfile.mutateAsync(values);
                    notify.success('Changes saved.');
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

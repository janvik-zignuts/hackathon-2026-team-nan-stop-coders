'use client';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';

import { useCampaign } from '../../api/hooks/useCampaign';
import type { Campaign } from '../../types';
import { PeopleUpload } from './peopleUpload';
import { ResumesUpload } from './resumesUpload';

/** Many people from one list, and then their resumes. */
export function UploadSection({ campaignId }: { campaignId: string }) {
  const campaign = useCampaign(campaignId);
  return (
    <AsyncContent
      data={campaign.data}
      error={campaign.error}
      onRetry={() => void campaign.refetch()}
      loadingLabel="Loading the campaign…"
    >
      {(data) => <Uploads campaign={data} />}
    </AsyncContent>
  );
}

function Uploads({ campaign }: { campaign: Campaign }) {
  return (
    <>
      <PageHeader
        title="Add many people"
        description={campaign.name}
        backLink={{ href: `/campaigns/${campaign.id}`, label: 'Back to the campaign' }}
      />
      {campaign.status === 'published' ? (
        <PeopleUpload campaign={campaign} />
      ) : (
        <EmptyState
          title="This campaign takes nobody new"
          description="You can add people while the campaign is open."
        />
      )}
      {campaign.status !== 'draft' && <ResumesUpload campaignId={campaign.id} />}
    </>
  );
}

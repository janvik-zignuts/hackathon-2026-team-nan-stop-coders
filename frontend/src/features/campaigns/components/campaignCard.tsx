import Link from 'next/link';

import { Illustration } from '@/components/illustration';
import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { plural } from '@/lib/plural';
import { Can } from '@/lib/rbac/can';

import { campaignStatusDisplay, datesText } from '../display';
import type { CampaignListItem } from '../types';

export function CampaignCard({ campaign }: { campaign: CampaignListItem }) {
  const { label, tone, illustration } = campaignStatusDisplay[campaign.status];
  const isDraft = campaign.status === 'draft';
  const name = campaign.name || 'Untitled campaign';
  const jobs = campaign.jobs
    .map((job) => job.title)
    .filter(Boolean)
    .join(', ');
  const view = (href: string, text: string) => (
    <Button variant="outline" className="max-sm:w-full" nativeButton={false} render={<Link href={href} />}>
      {text}
      <span className="sr-only">: {name}</span>
    </Button>
  );

  return (
    <Panel as="article" tone={tone} className="h-full">
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-2">
          <p className="flex flex-wrap items-center gap-2">
            {plural(campaign.jobs.length, 'job')}
            <Badge variant="plain">{label}</Badge>
          </p>
          <h2 className="wrap-break-word">{name}</h2>
          <p className="wrap-break-word">{[jobs, datesText(campaign)].filter(Boolean).join('. ')}</p>
        </div>
        <Illustration name={illustration} className="max-sm:w-20" />
      </div>
      <div className="mt-auto flex flex-wrap items-center justify-between gap-3">
        <strong className="tabular-nums">
          {isDraft ? 'Finish the setup to publish' : plural(campaign.candidate_count, 'candidate')}
        </strong>
        {isDraft ? (
          <Can permissions={['campaigns.update']} fallback={view(`/campaigns/${campaign.id}`, 'View campaign')}>
            {view(`/campaigns/${campaign.id}/setup`, 'Finish setup')}
          </Can>
        ) : (
          view(`/campaigns/${campaign.id}`, 'View campaign')
        )}
      </div>
    </Panel>
  );
}

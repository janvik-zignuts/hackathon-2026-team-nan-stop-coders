import { CopyPlusIcon } from 'lucide-react';
import Link from 'next/link';

import { Panel } from '@/components/panel';
import { RowMenu, RowMenuItem, RowMenuSkeleton } from '@/components/rowActions';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';

import { count, describeDates, describePositions, getName, STATUS_DISPLAY } from '../display';
import { getSetupPath } from '../searchParams';
import type { CampaignListItem } from '../types';

type CampaignCardProps = {
  campaign: CampaignListItem;
  canUpdate: boolean;
  /** Without it, this person cannot copy. */
  onCopy?: () => void;
};

export function CampaignCard({ campaign, canUpdate, onCopy }: CampaignCardProps) {
  const { id, status, jobs, openings, candidate_count: people } = campaign;
  const { label, badge, tone } = STATUS_DISPLAY[status];
  const isUnfinished = status === 'draft' && canUpdate;
  const name = getName(campaign);

  return (
    <Panel as="article" tone={tone} className="h-full">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 space-y-2">
          <p className="flex flex-wrap items-center gap-2">
            {count(jobs.length, 'position')}
            <Badge variant={badge}>{label}</Badge>
          </p>
          <h2 className="wrap-anywhere">{name}</h2>
        </div>
        {onCopy && (
          <RowMenu label={`More actions for ${name}`}>
            <RowMenuItem icon={<CopyPlusIcon />} onClick={onCopy}>
              Make a copy
            </RowMenuItem>
          </RowMenu>
        )}
      </div>
      <div className="wrap-anywhere">
        <p>{describePositions(campaign)}</p>
        <p>{describeDates(campaign)}</p>
      </div>
      <div className="mt-auto flex flex-wrap items-center justify-between gap-3">
        <strong className="tabular-nums">
          {status === 'draft' ? count(openings, 'opening') : `${count(people, 'person', 'people')} applied`}
        </strong>
        <Button
          variant={isUnfinished ? 'default' : 'outline'}
          nativeButton={false}
          render={<Link href={isUnfinished ? getSetupPath(id) : `/campaigns/${encodeURIComponent(id)}`} />}
        >
          {isUnfinished ? 'Finish setup' : 'View campaign'}
          <span className="sr-only">: {name}</span>
        </Button>
      </div>
    </Panel>
  );
}

/** Shaped like a real card, so nothing moves when the data arrives. */
export function CampaignCardSkeleton() {
  return (
    <Panel as="div" className="h-full">
      <div className="flex items-start justify-between gap-3">
        <div className="flex flex-1 flex-col gap-2">
          <Skeleton className="h-6 w-36 rounded-full" />
          <Skeleton className="h-7 w-3/4" />
        </div>
        <RowMenuSkeleton />
      </div>
      <Skeleton className="h-4 w-4/5" />
      <Skeleton className="h-4 w-40" />
      <div className="mt-auto flex flex-wrap items-center justify-between gap-3">
        <Skeleton className="h-4 w-28" />
        <Skeleton className="h-11 w-36 rounded-full" />
      </div>
    </Panel>
  );
}

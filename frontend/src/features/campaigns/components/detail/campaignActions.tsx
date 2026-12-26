'use client';

import { CircleStopIcon, CopyPlusIcon, PauseIcon, PencilIcon, PlayIcon } from 'lucide-react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useState } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { RowMenu, RowMenuItem } from '@/components/rowActions';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { CREATE_RULE } from '../../access';
import { useChangeCampaignStatus } from '../../api/hooks/useChangeCampaignStatus';
import { useCopyCampaign } from '../../api/hooks/useCopyCampaign';
import { getErrorText, getName } from '../../display';
import { getSetupPath } from '../../searchParams';
import type { Campaign } from '../../types';

type NextStatus = 'published' | 'paused' | 'closed';

const CHANGES: Record<
  NextStatus,
  { title: string; description: string; confirmLabel: string; variant: 'default' | 'destructive'; done: string }
> = {
  paused: {
    title: 'Pause this campaign?',
    description: 'Nobody can apply or start a step until you resume it. Everything stays saved.',
    confirmLabel: 'Pause campaign',
    variant: 'default',
    done: 'Campaign paused.',
  },
  published: {
    title: 'Resume this campaign?',
    description: 'People can apply again. We also email everyone who has a step to do.',
    confirmLabel: 'Resume campaign',
    variant: 'default',
    done: 'Campaign resumed.',
  },
  closed: {
    title: 'Close this campaign for good?',
    description:
      'Nobody can apply or start a step any more, and it cannot be opened again. You can still read everything, or make a copy to hire again.',
    confirmLabel: 'Close campaign',
    variant: 'destructive',
    done: 'Campaign closed.',
  },
};

/** What a person may do with a campaign after it was published. */
export function CampaignActions({ campaign }: { campaign: Campaign }) {
  const router = useRouter();
  const { can, canAccess } = usePermissions();
  const changeStatus = useChangeCampaignStatus(campaign.id);
  const copy = useCopyCampaign();
  const [asked, setAsked] = useState<NextStatus | null>(null);

  const { status } = campaign;
  const canUpdate = can('campaigns.update');
  const canCopy = canAccess(CREATE_RULE);
  if (!canUpdate && !canCopy) return null;

  const fail = (error: Error) => notify.danger(getErrorText(error));
  const confirm = () => {
    if (!asked) return;
    changeStatus.mutate(asked, {
      onSuccess: () => notify.success(CHANGES[asked].done),
      onError: fail,
      onSettled: () => setAsked(null),
    });
  };
  const makeCopy = () => {
    if (copy.isPending) return;
    notify.info('Making a copy…');
    copy.mutate(campaign.id, {
      onSuccess: ({ id }) => {
        notify.success('Copied as a new draft. Check the name and dates.');
        router.push(getSetupPath(id, 'details'));
      },
      onError: fail,
    });
  };
  const text = asked && CHANGES[asked];

  return (
    <>
      {canUpdate && (
        <Button
          variant={status === 'paused' ? 'outline' : 'default'}
          nativeButton={false}
          render={<Link href={getSetupPath(campaign.id, status === 'closed' ? 'reviewers' : 'details')} />}
        >
          <PencilIcon aria-hidden />
          {status === 'closed' ? 'Change reviewers' : 'Edit campaign'}
        </Button>
      )}
      {canUpdate && status === 'paused' && (
        <Button type="button" onClick={() => setAsked('published')}>
          <PlayIcon aria-hidden />
          Resume
        </Button>
      )}
      <RowMenu label={`More actions for ${getName(campaign)}`}>
        {canUpdate && status === 'published' && (
          <RowMenuItem icon={<PauseIcon />} onClick={() => setAsked('paused')}>
            Pause
          </RowMenuItem>
        )}
        {canCopy && (
          <RowMenuItem icon={<CopyPlusIcon />} onClick={makeCopy}>
            Make a copy
          </RowMenuItem>
        )}
        {canUpdate && (status === 'published' || status === 'paused') && (
          <RowMenuItem icon={<CircleStopIcon />} isDanger onClick={() => setAsked('closed')}>
            Close for good
          </RowMenuItem>
        )}
      </RowMenu>
      <ConfirmDialog
        open={asked !== null}
        onOpenChange={(open) => !open && setAsked(null)}
        title={text?.title ?? ''}
        description={text?.description}
        confirmLabel={text?.confirmLabel}
        confirmVariant={text?.variant}
        isConfirming={changeStatus.isPending}
        onConfirm={confirm}
      />
    </>
  );
}

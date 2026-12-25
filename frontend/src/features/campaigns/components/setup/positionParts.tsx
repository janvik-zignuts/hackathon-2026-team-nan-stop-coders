'use client';

import type { ReactNode } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { PanelSkeleton } from '@/components/skeletons';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useDuplicatePosition } from '../../api/hooks/useAddPosition';
import { useReopenPosition } from '../../api/hooks/useChangeRounds';
import { useRounds } from '../../api/hooks/useRounds';
import { getErrorText } from '../../display';
import type { EditableCampaign, Position, PositionRounds, PositionSetup } from '../../types';
import { useSetupNavigation } from './setupContext';

export type PositionStepParts = {
  campaign: EditableCampaign;
  position: Position;
  setup: PositionSetup;
  isReadOnly: boolean;
};

/** Loads the rounds of the position, for the steps that need more than the campaign says. */
export function WithRounds({
  campaign,
  position,
  children,
}: Pick<PositionStepParts, 'campaign' | 'position'> & { children: (rounds: PositionRounds) => ReactNode }) {
  const rounds = useRounds(campaign.id, position.job_id);
  return (
    <AsyncContent
      data={rounds.data}
      error={rounds.error}
      onRetry={() => void rounds.refetch()}
      loadingLabel="Loading the rounds…"
      skeleton={<PanelSkeleton rows={5} />}
    >
      {children}
    </AsyncContent>
  );
}

export function useCopyPosition(campaignId: string) {
  const { goTo } = useSetupNavigation();
  const duplicate = useDuplicatePosition(campaignId);
  return {
    isCopying: duplicate.isPending,
    copy: (jobId: string) =>
      duplicate.mutate(jobId, {
        onSuccess: ({ job_id }) => {
          notify.success('Position copied. Check each part once.');
          goTo('skills', job_id);
        },
        onError: (error) => notify.danger(getErrorText(error)),
      }),
  };
}

/** Why nothing can change, and what to do about it. */
export function ReadOnlyNotice({ campaign, position, setup }: Omit<PositionStepParts, 'isReadOnly'>) {
  const { copy, isCopying } = useCopyPosition(campaign.id);
  const reopen = useReopenPosition(campaign.id);
  return (
    <div role="status" className="flex flex-col items-start gap-3 rounded-lg bg-muted p-4">
      {setup.is_locked ? (
        <>
          <p>
            <strong>This position can no longer change.</strong> Someone applied or was invited, so it stays the same
            and fair for everyone. Copy it to make a new version.
          </p>
          <Button type="button" variant="outline" disabled={isCopying} onClick={() => copy(position.job_id)}>
            {isCopying ? 'Copying…' : 'Duplicate position'}
          </Button>
        </>
      ) : (
        <>
          <p>
            <strong>This position is finalised.</strong> Open it again to make changes.
          </p>
          <Button
            type="button"
            variant="outline"
            disabled={reopen.isPending}
            onClick={() =>
              reopen.mutate(position.job_id, {
                onSuccess: () => notify.success('You can change the position again.'),
                onError: (error) => notify.danger(getErrorText(error)),
              })
            }
          >
            {reopen.isPending ? 'Opening…' : 'Open it again'}
          </Button>
        </>
      )}
    </div>
  );
}

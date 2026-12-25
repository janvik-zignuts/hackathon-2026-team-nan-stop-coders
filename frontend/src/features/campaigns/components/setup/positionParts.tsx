'use client';

import type { ReactNode } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { PanelSkeleton } from '@/components/skeletons';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useReopenPosition } from '../../api/hooks/useChangeRounds';
import { useRounds } from '../../api/hooks/useRounds';
import { getErrorText } from '../../display';
import type { EditableCampaign, Position, PositionRounds, PositionSetup } from '../../types';

export type PositionStepParts = {
  campaign: EditableCampaign;
  position: Position;
  setup: PositionSetup;
  isReadOnly: boolean;
};

/** Loads the rounds of the opening, for the steps that need more than the campaign says. */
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

/** Why nothing can change, and what to do about it. */
export function ReadOnlyNotice({ campaign, position, setup }: Omit<PositionStepParts, 'isReadOnly'>) {
  const reopen = useReopenPosition(campaign.id);
  return (
    <div role="status" className="flex flex-col items-start gap-3 rounded-lg bg-muted p-4">
      {setup.is_locked ? (
        <p>
          <strong>The skills, rounds and questions can no longer change.</strong> Someone has joined, so they stay the
          same and fair for everyone. Create a new opening to hire in another way.
        </p>
      ) : (
        <>
          <p>
            <strong>This opening is finalised.</strong> Open it again to make changes. Campaigns that use it keep their
            own copy.
          </p>
          <Button
            type="button"
            variant="outline"
            disabled={reopen.isPending}
            onClick={() =>
              reopen.mutate(position.job_id, {
                onSuccess: () => notify.success('You can change the opening again. Finalise it when you are done.'),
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

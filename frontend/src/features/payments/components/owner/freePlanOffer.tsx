'use client';

import { useState } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useSwitchToFree } from '../../api/hooks/useSwitchToFree';

/** For an organisation that never used the Free plan. Starting it cancels an order that was not paid yet. */
export function FreePlanOffer({ hasOpenOrder }: { hasOpenOrder: boolean }) {
  const switchToFree = useSwitchToFree();
  const [isAsking, setIsAsking] = useState(false);

  return (
    <Panel tone="muted" aria-labelledby="free-plan-title" className="flex-row flex-wrap items-center justify-between">
      <div className="min-w-0 flex-1 basis-80 space-y-1">
        <h2 id="free-plan-title" className="text-xl">
          Try the Free plan
        </h2>
        <p>Your organisation has not used it yet. You can start it once, without paying.</p>
      </div>
      <Button type="button" variant="outline" onClick={() => setIsAsking(true)}>
        Start the Free plan
      </Button>
      <ConfirmDialog
        open={isAsking}
        onOpenChange={setIsAsking}
        title="Start the Free plan?"
        description={
          hasOpenOrder
            ? 'The free credits are added now, and your unpaid order is cancelled.'
            : 'The free credits are added now. You can do this only once.'
        }
        confirmLabel="Start the Free plan"
        confirmVariant="default"
        isConfirming={switchToFree.isPending}
        onConfirm={() =>
          switchToFree.mutate(undefined, {
            onSuccess: () => notify.success('You are now on the Free plan.'),
            onError: (error) => notify.danger(error.message),
            onSettled: () => setIsAsking(false),
          })
        }
      />
    </Panel>
  );
}

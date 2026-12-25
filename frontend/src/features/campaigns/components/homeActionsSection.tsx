'use client';

import { AsyncContent } from '@/components/asyncContent';
import { WaitingList } from '@/components/waitingList';

import { useHomeActions } from '../api/hooks/useHomeActions';

/** Everyone who waits for the signed-in person, up to the API's 50. The dashboard itself has only the first 5. */
export function HomeActionsSection() {
  const actions = useHomeActions();
  return (
    <AsyncContent
      data={actions.data}
      error={actions.error}
      onRetry={() => void actions.refetch()}
      loadingLabel="Loading everyone who waits for you…"
    >
      {({ items, total }) => (
        <>
          <WaitingList items={items} />
          {total > items.length && (
            <p className="text-muted-foreground">
              The first {items.length} of {total}. Open a campaign to see the others.
            </p>
          )}
        </>
      )}
    </AsyncContent>
  );
}

'use client';

import { useRef, useState, type ReactNode } from 'react';

import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { WaitingList } from '@/components/waitingList';

import type { DashboardSummary } from '../types';

type WaitingPanelProps = { actions: DashboardSummary['actions']; allWaiting: ReactNode };

/** What the signed-in person has to do: the most urgent first, and everyone after "Show all". */
export function WaitingPanel({ actions: { items, total }, allWaiting }: WaitingPanelProps) {
  const [showsAll, setShowsAll] = useState(false);
  const titleRef = useRef<HTMLHeadingElement>(null);

  return (
    <Panel aria-labelledby="actions-title">
      <h2 ref={titleRef} id="actions-title" tabIndex={-1} className="outline-none">
        Waiting for you
      </h2>
      {total === 0 ? (
        <p className="text-muted-foreground">Nothing in your campaigns waits for you.</p>
      ) : showsAll ? (
        allWaiting
      ) : (
        <>
          <WaitingList items={items} />
          {total > items.length && (
            <Button
              type="button"
              variant="outline"
              className="self-start"
              onClick={() => {
                setShowsAll(true);
                // The button goes away, so the focus needs a place to stay.
                titleRef.current?.focus();
              }}
            >
              Show all {total}
            </Button>
          )}
        </>
      )}
    </Panel>
  );
}

import { ColumnsIcon } from 'lucide-react';
import Link from 'next/link';

import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';

import { countPeople } from '../display';
import type { BulkAction } from '../types';

/** The API decides about no more people in one request. */
const MAX_PEOPLE = 200;

type PeopleSelectionBarProps = {
  count: number;
  /** Nobody can move in a closed campaign. */
  canMove: boolean;
  /** Omit for people who may not decide. */
  onDecide?: (action: BulkAction) => void;
  /** Set when the chosen people can be compared. */
  compareHref?: string;
  onClear: () => void;
};

/** What to do with the chosen people. Stays in reach at the bottom of the screen. */
export function PeopleSelectionBar({ count, canMove, onDecide, compareHref, onClear }: PeopleSelectionBarProps) {
  const isTooMany = count > MAX_PEOPLE;
  return (
    <Panel
      tone="mint"
      aria-label="What to do with the chosen people"
      className="sticky bottom-3 z-10 animate-in gap-3 border-primary p-4 duration-200 fade-in slide-in-from-bottom-2 motion-reduce:animate-none panel:p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p role="status">
          <strong>{countPeople(count)} chosen</strong>
          {!onDecide && !compareHref && ' Choose 2 to 4 people of one position to compare them.'}
          {onDecide && isTooMany && ` You can decide about ${MAX_PEOPLE} at a time.`}
        </p>
        <div className="flex flex-wrap gap-2">
          <Button type="button" variant="ghost" onClick={onClear}>
            Choose nobody
          </Button>
          {compareHref && (
            <Button variant="outline" nativeButton={false} render={<Link href={compareHref} />}>
              <ColumnsIcon aria-hidden />
              Compare
            </Button>
          )}
          {onDecide && (
            <>
              <Button
                type="button"
                variant="outline-destructive"
                disabled={isTooMany}
                onClick={() => onDecide('reject')}
              >
                Reject
              </Button>
              <Button type="button" variant="outline" disabled={isTooMany} onClick={() => onDecide('hold')}>
                Put on hold
              </Button>
            </>
          )}
          {onDecide && canMove && (
            <Button type="button" disabled={isTooMany} onClick={() => onDecide('move_forward')}>
              Move to the next step
            </Button>
          )}
        </div>
      </div>
    </Panel>
  );
}

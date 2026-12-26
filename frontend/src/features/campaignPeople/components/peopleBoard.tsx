import Link from 'next/link';
import type { ReactNode } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { LinearProgress } from '@/components/linearProgress';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import { getStageDisplay } from '@/lib/candidateStage';
import { cn } from '@/lib/utils';

import { isFinal, matchText, RULE_DISPLAY, scoreText } from '../display';
import type { BoardColumn, CampaignPerson } from '../types';
import { NoMatches } from './peopleTable';

const columnsClass = 'grid auto-cols-[minmax(16rem,1fr)] grid-flow-col gap-4';

type PeopleBoardProps = {
  columns: BoardColumn[] | undefined;
  isRefreshing: boolean;
  error: { message: string } | null;
  onRetry: () => void;
  isFiltered: boolean;
  /** Shown when nobody is in the campaign. */
  emptyState: ReactNode;
  onClear: () => void;
};

/** One column for each stage. It only shows people: a stage changes with a decision. */
export function PeopleBoard({
  columns,
  isRefreshing,
  error,
  onRetry,
  isFiltered,
  emptyState,
  onClear,
}: PeopleBoardProps) {
  return (
    <AsyncContent
      data={columns}
      error={error}
      onRetry={onRetry}
      loadingLabel="Loading the board…"
      skeleton={
        <div className={cn(columnsClass, 'overflow-hidden')}>
          {Array.from({ length: 4 }, (_, index) => (
            <div key={index} className="flex flex-col gap-3 rounded-xl bg-muted p-4">
              <Skeleton className="h-6 w-28" />
              <Skeleton className="h-32 rounded-lg" />
              <Skeleton className="h-32 rounded-lg" />
            </div>
          ))}
        </div>
      }
    >
      {(shown) => {
        if (shown.every(({ total }) => total === 0)) return isFiltered ? <NoMatches onClear={onClear} /> : emptyState;
        return (
          <div className="relative overflow-hidden rounded-xl">
            {isRefreshing && <LinearProgress label="Updating the board…" />}
            <div
              role="region"
              aria-label="People by stage"
              tabIndex={0}
              className={cn('overflow-x-auto pb-2 transition-opacity', isRefreshing && 'opacity-60')}
            >
              <div className={columnsClass}>
                {shown.map((column) => (
                  <StageColumn key={column.stage} column={column} />
                ))}
              </div>
            </div>
          </div>
        );
      }}
    </AsyncContent>
  );
}

function StageColumn({ column: { stage, total, items } }: { column: BoardColumn }) {
  const { label } = getStageDisplay(stage);
  return (
    <section aria-label={label} className="flex min-w-0 flex-col gap-3 rounded-xl bg-muted p-4">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-lg md:text-lg">{label}</h2>
        <Badge variant="plain" className="tabular-nums">
          {total}
        </Badge>
      </div>
      {items.length ? (
        <ul className="flex max-h-[36rem] flex-col gap-3 overflow-y-auto overscroll-y-contain">
          {items.map((person) => (
            <PersonCard key={person.id} person={person} />
          ))}
        </ul>
      ) : (
        <p className="text-muted-foreground">Nobody is here now.</p>
      )}
      {total > items.length && (
        <p className="text-sm">
          The newest {items.length} of {total}. Use the list to see everyone.
        </p>
      )}
    </section>
  );
}

function PersonCard({ person }: { person: CampaignPerson }) {
  const { id, name, job, on_hold, rule_result, next_action } = person;
  const rule = RULE_DISPLAY[rule_result];
  return (
    <li className="relative flex shrink-0 flex-col gap-1.5 rounded-lg border bg-card p-4 transition-colors focus-within:border-primary hover:border-primary">
      {/* The link covers the whole card. */}
      <Link
        href={`/reports/${id}`}
        className="font-bold wrap-break-word after:absolute after:inset-0 after:rounded-lg focus-visible:outline-none focus-visible:after:outline-2 focus-visible:after:-outline-offset-2 focus-visible:after:outline-ring"
      >
        {name}
      </Link>
      <span className="text-muted-foreground">{job.title}</span>
      <span className="text-sm tabular-nums">Score: {scoreText(person)}</span>
      <span className="text-sm tabular-nums">Resume match: {matchText(person)}</span>
      {!isFinal(person) && (
        <span className={cn('text-sm', next_action.who === 'team' ? 'font-bold' : 'text-muted-foreground')}>
          {next_action.text}
        </span>
      )}
      {(on_hold || rule_result !== 'met') && (
        <span className="flex flex-wrap gap-2 pt-1">
          {on_hold && <Badge variant="warning">On hold</Badge>}
          {rule_result !== 'met' && <Badge variant={rule.variant}>Who can apply: {rule.label.toLowerCase()}</Badge>}
        </span>
      )}
    </li>
  );
}

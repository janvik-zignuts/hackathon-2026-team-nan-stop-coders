import { SearchXIcon } from 'lucide-react';
import Link from 'next/link';
import type { ReactNode } from 'react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { RowActions } from '@/components/rowActions';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { sourceLabels } from '@/lib/candidateStage';
import { labelOf } from '@/lib/labelOf';
import { stepWords } from '@/lib/roundKind';

import { isFinal, matchText, RULE_DISPLAY, scoreText, statusDisplay } from '../display';
import type { CampaignPerson } from '../types';

const checkboxClass = 'size-6 shrink-0 accent-primary';

type PeopleTableProps = {
  people: CampaignPerson[] | undefined;
  isPending: boolean;
  isRefreshing: boolean;
  error: { message: string } | null;
  onRetry: () => void;
  /** Interviewers never get the match. */
  showsMatch: boolean;
  /** The chosen people by ID. Leave it out for someone who may not decide. */
  selected?: ReadonlyMap<string, CampaignPerson>;
  onChoose: (people: readonly CampaignPerson[], isChosen: boolean) => void;
  isFiltered: boolean;
  /** Shown when nobody is in the campaign. */
  emptyState: ReactNode;
  onClear: () => void;
};

export function PeopleTable({
  people,
  showsMatch,
  selected,
  onChoose,
  isFiltered,
  emptyState,
  onClear,
  ...tableProps
}: PeopleTableProps) {
  const open = people?.filter((person) => !isFinal(person)) ?? [];
  const isReady = !tableProps.isPending && !tableProps.isRefreshing;

  const columns: DataTableColumn<CampaignPerson>[] = [
    {
      id: 'person',
      header: 'Person',
      isRowHeader: true,
      cell: (person) => (
        <div className="flex items-start gap-3">
          {selected && (
            <input
              type="checkbox"
              className={checkboxClass}
              aria-label={`Choose ${person.name}`}
              checked={selected.has(person.id)}
              // Nothing can be decided about them any more.
              disabled={isFinal(person)}
              onChange={(event) => onChoose([person], event.target.checked)}
            />
          )}
          <div className="min-w-0">
            {person.name}
            <span className="block font-normal text-muted-foreground">{person.job.title}</span>
            <span className="block text-sm font-normal wrap-anywhere text-muted-foreground">{person.email}</span>
          </div>
        </div>
      ),
      skeleton: (
        <>
          <Skeleton className="h-4 w-36" />
          <Skeleton className="h-3 w-28" />
        </>
      ),
    },
    {
      id: 'source',
      header: 'Source',
      cell: ({ source }) => labelOf(sourceLabels, source),
    },
    ...(showsMatch
      ? [
          {
            id: 'match',
            header: 'Resume match',
            cell: (person: CampaignPerson) => <span className="tabular-nums">{matchText(person)}</span>,
            skeleton: <Skeleton className="h-4 w-12" />,
          },
        ]
      : []),
    {
      id: 'rule',
      header: 'Who can apply',
      cell: ({ rule_result }) => {
        const { label, variant } = RULE_DISPLAY[rule_result];
        return <Badge variant={variant}>{label}</Badge>;
      },
      skeleton: <Skeleton className="h-6 w-20 rounded-full" />,
    },
    {
      id: 'score',
      header: 'Score',
      cell: (person) => <ScoreCell person={person} />,
    },
    {
      id: 'status',
      header: 'Status and what is next',
      cell: (person) => {
        const { label, variant } = statusDisplay(person);
        const { text, who } = person.next_action;
        return (
          <div className="flex flex-col items-start gap-1 whitespace-normal">
            <Badge variant={variant}>{label}</Badge>
            {!isFinal(person) && <span className={who === 'team' ? 'font-bold' : 'text-muted-foreground'}>{text}</span>}
          </div>
        );
      },
      skeleton: (
        <>
          <Skeleton className="h-6 w-20 rounded-full" />
          <Skeleton className="h-3 w-32" />
        </>
      ),
    },
    {
      id: 'actions',
      header: 'Actions',
      align: 'end',
      isActions: true,
      cell: ({ id, name }) => (
        <RowActions>
          <Button variant="outline" size="sm" nativeButton={false} render={<Link href={`/reports/${id}`} />}>
            Open
            <span className="sr-only"> the report of {name}</span>
          </Button>
        </RowActions>
      ),
      skeleton: <Skeleton className="h-9 w-18 rounded-full" />,
    },
  ];

  return (
    <div className="flex min-w-0 flex-col gap-3">
      {selected && isReady && open.length > 0 && (
        <label className="flex min-h-11 items-center gap-3 self-start font-bold">
          <input
            type="checkbox"
            className={checkboxClass}
            checked={open.every(({ id }) => selected.has(id))}
            onChange={(event) => onChoose(open, event.target.checked)}
          />
          Choose everyone on this page
        </label>
      )}
      <DataTable
        {...tableProps}
        caption="People in this campaign"
        columns={columns}
        data={people}
        getRowId={({ id }) => id}
        stackWhenNarrow
        emptyState={isFiltered ? <NoMatches onClear={onClear} /> : emptyState}
      />
    </div>
  );
}

export function NoMatches({ onClear }: { onClear: () => void }) {
  return (
    <EmptyState
      icon={<SearchXIcon />}
      title="Nobody matches"
      description="Try another word, or show everyone again."
      actions={
        <Button type="button" variant="outline" onClick={onClear}>
          Clear filters
        </Button>
      }
    />
  );
}

function ScoreCell({ person }: { person: CampaignPerson }) {
  const low = person.score?.steps.filter(({ below_pass_mark }) => below_pass_mark) ?? [];
  return (
    <div className="max-w-44 whitespace-normal">
      <span className="tabular-nums">{scoreText(person)}</span>
      {low.length > 0 && (
        <span className="block text-sm text-muted-foreground">
          Below the pass mark: {low.map(({ kind }) => labelOf(stepWords, kind).toLowerCase()).join(' and ')}
        </span>
      )}
    </div>
  );
}

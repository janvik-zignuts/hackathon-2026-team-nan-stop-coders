import Link from 'next/link';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { StageBadges } from '@/components/stageBadges';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { sourceLabels } from '@/lib/candidateStage';
import { formatDay } from '@/lib/formatDate';

import { scoreText } from '../display';
import type { ApplicationItem } from '../types';

const COLUMNS: Omit<DataTableColumn<ApplicationItem>, 'isRowHeader'>[] = [
  { id: 'source', header: 'Source', cell: ({ source }) => sourceLabels[source] },
  { id: 'applied', header: 'Applied', cell: ({ applied_at }) => formatDay(applied_at) },
  {
    id: 'rules',
    header: 'Who can apply',
    cell: ({ rule_result }) => (
      <Badge variant={rule_result === 'met' ? 'success' : 'warning'}>{rule_result === 'met' ? 'Fits' : 'Check'}</Badge>
    ),
  },
  {
    id: 'score',
    header: 'Score',
    align: 'end',
    cell: ({ score, marks_hidden }) => scoreText(score?.total, marks_hidden),
  },
  { id: 'next', header: 'Next', cell: ({ next_action }) => next_action.text },
];

type ApplicationListProps = {
  campaignId: string;
  items: readonly ApplicationItem[];
  /** Shows a checkbox for each person. */
  selection?: {
    has: (id: string) => boolean;
    onToggle: (item: ApplicationItem) => void;
    canChoose: (item: ApplicationItem) => boolean;
  };
};

/** A table where there is room for one, and a card for each person where there is not. */
export function ApplicationList({ campaignId, items, selection }: ApplicationListProps) {
  const box = (item: ApplicationItem) =>
    selection && (
      <input
        type="checkbox"
        aria-label={`Choose ${item.name}`}
        className="size-6 shrink-0 accent-primary"
        disabled={!selection.canChoose(item)}
        checked={selection.has(item.id)}
        onChange={() => selection.onToggle(item)}
      />
    );
  const open = ({ id, name }: ApplicationItem, className?: string) => (
    <Button
      variant="outline"
      className={className}
      nativeButton={false}
      render={<Link href={`/campaigns/${campaignId}/candidates/${id}`} />}
    >
      Open profile
      <span className="sr-only"> of {name}</span>
    </Button>
  );
  const tableColumns: DataTableColumn<ApplicationItem>[] = [
    ...(selection ? [{ id: 'choose', header: 'Choose', cell: box }] : []),
    {
      id: 'candidate',
      header: 'Candidate',
      isRowHeader: true,
      cell: ({ name, job }) => (
        <>
          {name}
          <span className="block font-normal text-muted-foreground">{job.title}</span>
        </>
      ),
    },
    ...COLUMNS,
    { id: 'stage', header: 'Stage', cell: ({ stage, on_hold }) => <StageBadges stage={stage} onHold={on_hold} /> },
    { id: 'actions', header: 'Actions', align: 'end', cell: (item) => open(item) },
  ];

  return (
    <div className="@container">
      <div className="hidden overflow-x-auto @4xl:block">
        <DataTable
          caption="Candidates"
          columns={tableColumns}
          data={items}
          getRowId={(item) => item.id}
          emptyState={null}
        />
      </div>
      <ul aria-label="Candidates" className="grid gap-3 @xl:grid-cols-2 @4xl:hidden">
        {items.map((item) => (
          <li key={item.id} className="flex min-w-0 flex-col gap-3 rounded-xl border bg-card p-4">
            <div className="flex flex-wrap items-start justify-between gap-2">
              {box(item)}
              <div className="min-w-0 flex-1">
                <strong className="wrap-break-word">{item.name}</strong>
                <p className="text-muted-foreground">{item.job.title}</p>
              </div>
              <StageBadges stage={item.stage} onHold={item.on_hold} />
            </div>
            <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-2 text-sm">
              {COLUMNS.map(({ id, header, cell }) => (
                <div key={id} className="contents">
                  <dt className="text-muted-foreground">{header}</dt>
                  <dd className="text-right">{cell(item)}</dd>
                </div>
              ))}
            </dl>
            {open(item, 'mt-auto w-full')}
          </li>
        ))}
      </ul>
    </div>
  );
}

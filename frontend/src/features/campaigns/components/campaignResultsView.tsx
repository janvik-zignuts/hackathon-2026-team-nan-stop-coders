import { CircleCheckBigIcon, StarIcon } from 'lucide-react';

import { BarList } from '@/components/barList';
import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { Note } from '@/components/note';
import { Panel } from '@/components/panel';
import { StatPanel } from '@/components/statPanel';
import { plural } from '@/lib/plural';

import { roundLabels, scoreText } from '../display';
import type { CampaignResults, RoundResult } from '../types';

const FUNNEL = [
  { key: 'applied', label: 'Applied' },
  { key: 'invited', label: 'Invited' },
  { key: 'started', label: 'Started' },
  { key: 'completed', label: 'Completed' },
  { key: 'selected', label: 'Selected' },
] as const satisfies readonly { key: keyof CampaignResults['funnel']; label: string }[];

const ROUND_COLUMNS: DataTableColumn<RoundResult>[] = [
  { id: 'round', header: 'Round', isRowHeader: true, cell: ({ kind }) => roundLabels[kind] },
  { id: 'started', header: 'Started', align: 'end', cell: ({ started }) => started },
  { id: 'finished', header: 'Finished', align: 'end', cell: ({ finished }) => finished },
];

const MARK_COLUMNS: DataTableColumn<RoundResult>[] = [
  { id: 'average', header: 'Average score', align: 'end', cell: ({ average_score }) => scoreText(average_score) },
  { id: 'below', header: 'Below pass mark', align: 'end', cell: ({ below_pass_mark }) => below_pass_mark ?? 0 },
];

type CampaignResultsViewProps = { results: CampaignResults; isFiltered: boolean };

export function CampaignResultsView({ results, isFiltered }: CampaignResultsViewProps) {
  if (!results.has_candidates) {
    return (
      <p className="text-muted-foreground">
        {isFiltered
          ? 'No candidates match. Try another job or other days.'
          : 'Results show up here when people have applied.'}
      </p>
    );
  }

  const {
    funnel,
    completion_rate: completionRate,
    average_score: averageScore,
    scored,
    marks_hidden: areMarksHidden,
    score_ranges: scoreRanges,
    steps,
    truncated,
  } = results;
  const mostInRange = Math.max(1, ...scoreRanges.map(({ candidates }) => candidates));

  return (
    <>
      {truncated && <Note>Only the newest 5,000 candidates are counted here.</Note>}

      <div className="@container">
        <div className="grid gap-4 @4xl:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
          <Panel aria-labelledby="funnel-title">
            <h3 id="funnel-title">From applied to selected</h3>
            <BarList
              className="grow justify-between"
              items={FUNNEL.map(({ key, label }) => ({
                key,
                label,
                percent: (funnel[key] / Math.max(1, funnel.applied)) * 100,
                value: funnel[key],
                barLabel: `${label}: ${funnel[key]} of ${plural(funnel.applied, 'candidate')}`,
              }))}
            />
          </Panel>
          <div className="grid gap-4 @md:grid-cols-[repeat(auto-fit,minmax(12rem,1fr))]">
            <StatPanel
              tone="coral"
              icon={<CircleCheckBigIcon />}
              title="Completion rate"
              value={completionRate === null ? 'None yet' : `${completionRate}%`}
              description={
                completionRate === null
                  ? 'No one has reached a round yet.'
                  : `${funnel.completed} of ${plural(funnel.invited, 'invited candidate')} finished every round.`
              }
            />
            {!areMarksHidden && (
              <StatPanel
                tone="sun"
                icon={<StarIcon />}
                title="Average score"
                value={averageScore ?? 'None yet'}
                unit={averageScore === null ? undefined : 'of 100'}
                description={
                  scored
                    ? `Across ${plural(scored, 'candidate')} with a complete score.`
                    : 'No one has a complete score yet.'
                }
              />
            )}
          </div>
        </div>
      </div>

      {areMarksHidden && <Note>Average scores are hidden, because they could show you one person’s marks.</Note>}

      {steps.length > 0 && (
        <DataTable
          caption="Results of each round"
          columns={areMarksHidden ? ROUND_COLUMNS : [...ROUND_COLUMNS, ...MARK_COLUMNS]}
          data={steps}
          getRowId={({ kind }) => kind}
          emptyState={<EmptyState title="No rounds yet" />}
          stackWhenNarrow
        />
      )}

      {!!scored && (
        <Panel aria-labelledby="ranges-title">
          <h3 id="ranges-title">Candidates by score</h3>
          <BarList
            items={scoreRanges.map(({ lowest, highest, candidates }) => {
              const label = `${lowest} to ${highest}`;
              return {
                key: label,
                label,
                percent: (candidates / mostInRange) * 100,
                value: candidates,
                barLabel: `Score ${label}: ${plural(candidates, 'candidate')}`,
              };
            })}
          />
        </Panel>
      )}
    </>
  );
}

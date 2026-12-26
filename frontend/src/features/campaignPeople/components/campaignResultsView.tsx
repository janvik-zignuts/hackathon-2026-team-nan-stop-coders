import { CircleCheckBigIcon, GaugeIcon, UserCheckIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { BarList } from '@/components/barList';
import { KeyValueList } from '@/components/keyValueList';
import { Note } from '@/components/note';
import { Panel } from '@/components/panel';
import { ProgressBar } from '@/components/progressBar';
import { StatPanel } from '@/components/statPanel';
import { STAGES, stageDisplay } from '@/lib/candidateStage';
import { labelOf } from '@/lib/labelOf';
import { REVEAL_GROUP } from '@/lib/motion/useRevealOnScroll';
import { stepLabels } from '@/lib/roundKind';

import { countPeople } from '../display';
import type { CampaignResults } from '../types';

const FUNNEL = [
  { key: 'applied', label: 'Applied' },
  { key: 'invited', label: 'Invited' },
  { key: 'started', label: 'Started' },
  { key: 'completed', label: 'Finished' },
  { key: 'selected', label: 'Selected' },
] as const;

type Count = { key: string; label: string; count: number };

/** Bars compared with `full`, or with the longest one. */
const toBars = (counts: readonly Count[], full = Math.max(...counts.map(({ count }) => count))) =>
  counts.map(({ key, label, count }) => ({
    key,
    label,
    percent: full ? (count / full) * 100 : 0,
    value: count.toLocaleString('en-IN'),
    barLabel: `${label}: ${countPeople(count)}`,
  }));

export function CampaignResultsView({ results }: { results: CampaignResults }) {
  const { funnel, stages, steps, completion_rate, average_score, scored, score_ranges, marks_hidden, truncated } =
    results;

  return (
    <div className="flex flex-col gap-4">
      {truncated && <Note>These results cover only the newest 5,000 people.</Note>}
      {marks_hidden && <Note>Scores are only for the hiring team.</Note>}

      <div {...REVEAL_GROUP} className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <StatPanel
          tone="mint"
          icon={<CircleCheckBigIcon />}
          title="Finished every step"
          value={completion_rate === null ? '—' : `${completion_rate}%`}
          description={
            completion_rate === null
              ? 'Nobody is invited to a step yet.'
              : `${funnel.completed} of ${funnel.invited} invited people.`
          }
        >
          {completion_rate !== null && (
            <ProgressBar value={completion_rate} label={`${completion_rate}% finished every step`} />
          )}
        </StatPanel>
        {!marks_hidden && (
          <StatPanel
            tone="sun"
            icon={<GaugeIcon />}
            title="Average score"
            value={average_score ?? '—'}
            unit={average_score === null ? undefined : 'of 100'}
            description={scored ? `From ${countPeople(scored)} with a complete score.` : 'No complete scores yet.'}
          />
        )}
        <StatPanel
          icon={<UserCheckIcon />}
          title="Selected"
          value={funnel.selected}
          description={`Out of ${countPeople(funnel.applied)} who applied.`}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Chart title="How far people came" description="Each bar is compared with everyone who applied.">
          <BarList
            items={toBars(
              FUNNEL.map(({ key, label }) => ({ key, label, count: funnel[key] })),
              funnel.applied,
            )}
          />
        </Chart>
        <Chart title="Where people are now" description="Everyone is in one of these.">
          <BarList
            items={toBars(
              STAGES.map((stage) => ({ key: stage, label: stageDisplay[stage].label, count: stages[stage] ?? 0 })),
            )}
          />
        </Chart>
        {steps.map(({ kind, started, finished, average_score: average, below_pass_mark }) => (
          <Chart key={kind} title={labelOf(stepLabels, kind)}>
            <KeyValueList
              items={[
                { label: 'Started', value: countPeople(started) },
                { label: 'Finished', value: countPeople(finished) },
                ...(marks_hidden
                  ? []
                  : [
                      { label: 'Average score', value: average === null ? 'No scores yet' : `${average} of 100` },
                      { label: 'Below the pass mark', value: countPeople(below_pass_mark ?? 0) },
                    ]),
              ]}
            />
          </Chart>
        ))}
        {!marks_hidden && (
          <Chart title="Scores" description="How many people have a total score in each range, out of 100.">
            {scored ? (
              <BarList
                items={toBars(
                  score_ranges.map(({ lowest, highest, candidates }) => ({
                    key: String(lowest),
                    label: `${lowest} to ${highest}`,
                    count: candidates,
                  })),
                )}
              />
            ) : (
              <p>No complete scores yet. They show up when people finish every step and all answers are marked.</p>
            )}
          </Chart>
        )}
      </div>
    </div>
  );
}

function Chart({ title, description, children }: { title: string; description?: string; children: ReactNode }) {
  return (
    <Panel aria-label={title}>
      <div className="space-y-1">
        <h2>{title}</h2>
        {description && <p className="text-muted-foreground">{description}</p>}
      </div>
      {children}
    </Panel>
  );
}

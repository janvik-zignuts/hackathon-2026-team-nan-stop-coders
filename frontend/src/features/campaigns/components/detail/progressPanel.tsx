'use client';

import { AsyncContent } from '@/components/asyncContent';
import { BarList } from '@/components/barList';
import { Panel } from '@/components/panel';
import { DetailsSkeleton } from '@/components/skeletons';

import { useCampaignProgress } from '../../api/hooks/useCampaignProgress';
import { count, joinWords, SOURCE_LABELS } from '../../display';
import { CANDIDATE_SOURCES, type CampaignProgress } from '../../types';

const STAGES: { key: keyof CampaignProgress['stages']; label: string }[] = [
  { key: 'applied', label: 'Applied' },
  { key: 'test', label: 'Online test' },
  { key: 'interview', label: 'AI interview' },
  { key: 'selected', label: 'Selected' },
  { key: 'rejected', label: 'Rejected' },
];

/** Where people are now. Everyone is in exactly one stage. */
export function ProgressPanel({ campaignId }: { campaignId: string }) {
  const progress = useCampaignProgress(campaignId);
  return (
    <Panel aria-labelledby="campaign-progress">
      <h2 id="campaign-progress">Where people are now</h2>
      <AsyncContent
        data={progress.data}
        error={progress.error}
        onRetry={() => void progress.refetch()}
        loadingLabel="Loading the numbers…"
        skeleton={<DetailsSkeleton rows={5} />}
      >
        {(data) => <Progress progress={data} />}
      </AsyncContent>
    </Panel>
  );
}

function Progress({ progress }: { progress: CampaignProgress }) {
  const { applied, tested, interviewed, on_hold, stages, sources } = progress;
  if (!applied) return <p>Nobody has applied yet. Share the link, or add people yourself.</p>;

  // A step that no position has shows only when someone is in it anyway.
  const shown = STAGES.filter(
    ({ key }) =>
      (key !== 'test' || tested !== null || stages.test > 0) &&
      (key !== 'interview' || interviewed !== null || stages.interview > 0),
  );
  const finished = [
    tested !== null && `${count(tested, 'person', 'people')} finished the online test`,
    interviewed !== null && `${count(interviewed, 'person', 'people')} finished the AI interview`,
    on_hold > 0 && `${count(on_hold, 'person is', 'people are')} on hold`,
  ].filter((text) => text !== false);
  const origins = CANDIDATE_SOURCES.filter((source) => sources[source] > 0).map(
    (source) => `${SOURCE_LABELS[source]} (${sources[source]})`,
  );

  return (
    <>
      <p>
        <strong className="tabular-nums">{count(applied, 'person', 'people')}</strong> applied so far.
      </p>
      <BarList
        items={shown.map(({ key, label }) => ({
          key,
          label,
          percent: Math.round((stages[key] / applied) * 100),
          value: stages[key],
          barLabel: `${label}: ${stages[key]} of ${applied}`,
        }))}
      />
      <div className="text-muted-foreground">
        {finished.length > 0 && <p>{joinWords(finished)}.</p>}
        {origins.length > 0 && <p>They came from: {joinWords(origins)}.</p>}
      </div>
    </>
  );
}

'use client';

import { AsyncContent } from '@/components/asyncContent';
import { BarList } from '@/components/barList';
import { Panel } from '@/components/panel';
import { DetailsSkeleton } from '@/components/skeletons';
import { CANDIDATE_SOURCES, sourceLabels, type Stage, stageDisplay, STAGES } from '@/lib/candidateStage';

import { useCampaignProgress } from '../../api/hooks/useCampaignProgress';
import { count, joinWords } from '../../display';
import type { CampaignProgress } from '../../types';

/** Not every position has these. */
const ROUND_STAGES: readonly Stage[] = ['test', 'interview', 'work_task', 'group_discussion'];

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

  // A round that no position has shows only when someone is in it anyway. The API says it for the first two.
  const hasRound: Partial<Record<Stage, boolean>> = { test: tested !== null, interview: interviewed !== null };
  const shown = STAGES.map((key) => ({ key, label: stageDisplay[key].label, people: stages[key] ?? 0 })).filter(
    ({ key, people }) => people > 0 || !ROUND_STAGES.includes(key) || hasRound[key],
  );
  const finished = [
    tested !== null && `${count(tested, 'person', 'people')} finished the online test`,
    interviewed !== null && `${count(interviewed, 'person', 'people')} finished the AI interview`,
    on_hold > 0 && `${count(on_hold, 'person is', 'people are')} on hold`,
  ].filter((text) => text !== false);
  const origins = CANDIDATE_SOURCES.filter((source) => sources[source] > 0).map(
    (source) => `${sourceLabels[source]} (${sources[source]})`,
  );

  return (
    <>
      <p>
        <strong className="tabular-nums">{count(applied, 'person', 'people')}</strong> applied so far.
      </p>
      <BarList
        items={shown.map(({ key, label, people }) => ({
          key,
          label,
          percent: Math.round((people / applied) * 100),
          value: people,
          barLabel: `${label}: ${people} of ${applied}`,
        }))}
      />
      <div className="text-muted-foreground">
        {finished.length > 0 && <p>{joinWords(finished)}.</p>}
        {origins.length > 0 && <p>They came from: {joinWords(origins)}.</p>}
      </div>
    </>
  );
}

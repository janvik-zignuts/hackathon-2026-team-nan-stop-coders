'use client';

import { useQueryStates } from 'nuqs';
import { useEffect, useId, useRef } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { FilterPills } from '@/components/filterPills';
import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { formatDateTime } from '@/lib/formatDate';

import { useDiscussionScore } from '../api/hooks/useDiscussionScore';
import { useVoiceInterviews } from '../api/hooks/useVoiceInterviews';
import { END_REASONS, INTERVIEW_BADGES, isEnded } from '../display';
import { interviewResultsSearchParams, type RESULT_VIEWS } from '../searchParams';
import type { VoiceInterview } from '../types';
import { CameraChecksView } from './cameraChecksView';
import { EvaluationView } from './evaluationView';
import { EventsView } from './eventsView';
import { RecordingList } from './recordingList';
import { TranscriptView } from './transcriptView';

const VIEWS = [
  { value: 'assessment', label: 'Assessment' },
  { value: 'transcript', label: 'What was said' },
  { value: 'events', label: 'Notes about the call' },
  { value: 'camera', label: 'Camera checks' },
] as const satisfies { value: (typeof RESULT_VIEWS)[number]; label: string }[];
/** A group discussion has a score instead of an assessment of answers. */
const DISCUSSION_VIEWS = VIEWS.map((view) => (view.value === 'assessment' ? { ...view, label: 'Score' } : view));

/** Everything about the interviews of one person. Shows nothing before the first one. */
export function InterviewResults({ applicationId }: { applicationId: string }) {
  const id = useId();
  const interviews = useVoiceInterviews(applicationId);
  if (interviews.data?.length === 0 || (interviews.isPending && !interviews.error)) return null;
  return (
    <Panel aria-labelledby={id}>
      <h2 id={id}>Interview results</h2>
      <AsyncContent data={interviews.data} error={interviews.error} onRetry={() => void interviews.refetch()}>
        {(items) => <Tries applicationId={applicationId} interviews={items} />}
      </AsyncContent>
    </Panel>
  );
}

const byStart = (a: VoiceInterview, b: VoiceInterview) => (a.started_at ?? '9').localeCompare(b.started_at ?? '9');

function Tries({ applicationId, interviews }: { applicationId: string; interviews: VoiceInterview[] }) {
  const tries = [...interviews].sort(byStart);
  const [{ interview: chosenId, results: view }, setParams] = useQueryStates(interviewResultsSearchParams);
  const current = tries.find(({ id }) => id === chosenId) ?? tries[tries.length - 1];
  const badge = INTERVIEW_BADGES[current.status];
  // Only a call without an assessment can be a discussion. Null for any other call.
  const discussion = useDiscussionScore(current.id, isEnded(current) && current.evaluation_status === 'none');

  // Someone who comes from the report wants to see this part, which is far down on the page.
  const top = useRef<HTMLDivElement>(null);
  const isLinked = useRef(chosenId !== null);
  useEffect(() => {
    if (isLinked.current) top.current?.scrollIntoView();
  }, []);

  return (
    <div ref={top} className="flex min-w-0 scroll-mt-24 flex-col gap-4">
      {tries.length > 1 && (
        <FilterPills
          label="Try"
          options={tries.map(({ id }, index) => ({ value: id, label: `Try ${index + 1}` }))}
          value={current.id}
          onValueChange={(interview) => void setParams({ interview })}
        />
      )}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <Badge variant={badge.variant}>{badge.label}</Badge>
        <p>
          {[
            current.started_at ? formatDateTime(current.started_at) : 'Not started yet',
            current.end_reason && END_REASONS[current.end_reason]?.replace(/\.$/, ''),
          ]
            .filter(Boolean)
            .join('. ')}
          .
        </p>
      </div>
      <RecordingList applicationId={applicationId} />
      {isEnded(current) ? (
        <>
          <FilterPills
            label="Show"
            options={discussion.data ? DISCUSSION_VIEWS : VIEWS}
            value={view}
            onValueChange={(results) => void setParams({ results })}
          />
          {/* Each try starts fresh. Only the chosen view loads, because reading a transcript is recorded. */}
          <div key={current.id} className="flex min-w-0 flex-col gap-4">
            {view === 'assessment' && <EvaluationView interviewId={current.id} />}
            {view === 'transcript' && <TranscriptView interviewId={current.id} />}
            {view === 'events' && <EventsView interviewId={current.id} />}
            {view === 'camera' && <CameraChecksView applicationId={applicationId} interviewId={current.id} />}
          </div>
        </>
      ) : (
        <p role="status">The results show here when the interview has ended.</p>
      )}
    </div>
  );
}

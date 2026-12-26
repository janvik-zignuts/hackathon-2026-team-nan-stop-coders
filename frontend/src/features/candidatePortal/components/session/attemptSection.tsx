'use client';

import { AsyncContent } from '@/components/asyncContent';
import { PublicPage } from '@/components/publicPage';

import { useAttempt } from '../../api/hooks/useAttempt';
import { useCandidatePage } from '../../api/hooks/useCandidatePage';
import type { Attempt } from '../../types';
import { FinishedStep } from './finishedStep';
import { InterviewRoom } from './interviewRoom';
import { SessionMessage, sessionProblem } from './sessionAccess';
import { TestRoom } from './testRoom';
import { WorkTaskRoom } from './workTaskRoom';

/** The round decides the screen, and the code editor needs the room. */
const needsWidth = ({ state, kind, questions }: Attempt) =>
  state === 'open' && (kind === 'work_task' || questions.some(({ type }) => type === 'code'));

/** One started step of any kind while it runs, and what comes after it. */
export function AttemptSection({ attemptId }: { attemptId: string }) {
  const page = useCandidatePage();
  const attempt = useAttempt(attemptId);
  const company = page.data?.organisation_name;

  return (
    <PublicPage
      context={[page.data?.job_name, company].filter(Boolean).join(', ')}
      width={attempt.data && needsWidth(attempt.data) ? 'wide' : 'default'}
    >
      {(!attempt.data && sessionProblem(attempt.error)) || (
        <AsyncContent
          data={attempt.data}
          error={attempt.error}
          onRetry={() => void attempt.refetch()}
          loadingLabel="Loading your step…"
        >
          {(data) => <Room attempt={data} receivedAt={attempt.dataUpdatedAt} company={company ?? 'The company'} />}
        </AsyncContent>
      )}
    </PublicPage>
  );
}

function Room({ attempt, receivedAt, company }: { attempt: Attempt; receivedAt: number; company: string }) {
  if (attempt.state === 'submitted') return <FinishedStep attempt={attempt} company={company} />;
  if (attempt.state === 'needs_team') {
    return (
      <SessionMessage title="Your interview was stopped">
        <p>
          The connection was lost for more than 10 minutes. Your answers so far are saved. {company} decides what
          happens next and contacts you by email.
        </p>
      </SessionMessage>
    );
  }
  switch (attempt.kind) {
    case 'test':
      return <TestRoom attempt={attempt} receivedAt={receivedAt} />;
    case 'work_task':
      return <WorkTaskRoom attempt={attempt} receivedAt={receivedAt} />;
    case 'interview':
      return <InterviewRoom attempt={attempt} />;
    default:
      return (
        <SessionMessage title="This round is not open here yet">
          <p>{company} contacts you by email about this round.</p>
        </SessionMessage>
      );
  }
}

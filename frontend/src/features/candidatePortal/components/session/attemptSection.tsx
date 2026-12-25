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

/** One started step: the test or interview while it runs, and what comes after it. */
export function AttemptSection({ attemptId }: { attemptId: string }) {
  const page = useCandidatePage();
  const attempt = useAttempt(attemptId);
  const company = page.data?.organisation_name;

  return (
    <PublicPage context={[page.data?.job_name, company].filter(Boolean).join(', ')}>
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
  return attempt.kind === 'test' ? (
    <TestRoom attempt={attempt} receivedAt={receivedAt} />
  ) : (
    <InterviewRoom attempt={attempt} />
  );
}

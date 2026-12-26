'use client';

import { AsyncContent } from '@/components/asyncContent';
import { LineList } from '@/components/lineList';
import { LinearProgress } from '@/components/linearProgress';
import { Note } from '@/components/note';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatDateTime } from '@/lib/formatDate';
import { notify } from '@/lib/notify';
import { plural } from '@/lib/plural';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useEvaluateAgain } from '../api/hooks/useEvaluateAgain';
import { useEvaluation } from '../api/hooks/useEvaluation';
import { LEVELS } from '../display';
import type { Evaluation } from '../types';
import { DiscussionScoreView } from './discussionScoreView';

/** What the AI read in the answers. It never decides: a person does. */
export function EvaluationView({ interviewId }: { interviewId: string }) {
  const evaluation = useEvaluation(interviewId);
  return (
    <AsyncContent
      data={evaluation.data}
      error={evaluation.error}
      onRetry={() => void evaluation.refetch()}
      loadingLabel="Loading the assessment…"
    >
      {({ status, evaluation: result, marks_hidden }) => {
        if (status === 'processing') {
          return (
            <div className="flex flex-col gap-3">
              <p role="status">AI is reading the answers. This page shows the result by itself.</p>
              {/* The words above already say that something is happening. */}
              <div aria-hidden className="relative h-1 overflow-hidden rounded-full">
                <LinearProgress label="AI is reading the answers" />
              </div>
            </div>
          );
        }
        if (marks_hidden) {
          return (
            <Note>
              Rate this person first, then you see the assessment. This way it does not change what you think.
            </Note>
          );
        }
        if (result) return <EvaluationDetails evaluation={result} />;
        const noAssessment = (
          <div className="flex flex-col items-start gap-3">
            <p>
              {status === 'failed'
                ? 'The assessment did not work. The answers are safe.'
                : 'There is no assessment. An interview that broke off is not assessed by itself.'}
            </p>
            <AssessButton interviewId={interviewId} label={status === 'failed' ? 'Try again' : 'Assess the answers'} />
          </div>
        );
        return status === 'none' ? (
          <DiscussionScoreView interviewId={interviewId}>{noAssessment}</DiscussionScoreView>
        ) : (
          noAssessment
        );
      }}
    </AsyncContent>
  );
}

function AssessButton({ interviewId, label }: { interviewId: string; label: string }) {
  const assess = useEvaluateAgain(interviewId);
  const { can } = usePermissions();
  if (!can('candidates.update')) return null;
  return (
    <Button
      type="button"
      disabled={assess.isPending}
      aria-busy={assess.isPending}
      onClick={() => assess.mutate(undefined, { onError: ({ message }) => notify.danger(message) })}
    >
      {label}
    </Button>
  );
}

function EvaluationDetails({ evaluation }: { evaluation: Evaluation }) {
  const { summary, skills, limitations, hints_used, unanswered, updated_at } = evaluation;
  return (
    <>
      <p className="wrap-anywhere whitespace-pre-line">{summary}</p>
      {skills.length > 0 && (
        <section className="flex flex-col gap-3">
          <h3>Skills</h3>
          <LineList>
            {skills.map(({ skill, level, evidence, reason }) => (
              <li key={skill} className="flex flex-col gap-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <strong className="wrap-anywhere">{skill}</strong>
                  <Badge variant={LEVELS[level].variant}>{LEVELS[level].label}</Badge>
                </div>
                {reason && <p className="wrap-anywhere">{reason}</p>}
                {evidence && <Quote>{evidence}</Quote>}
              </li>
            ))}
          </LineList>
        </section>
      )}
      {limitations.length > 0 && (
        <section className="flex flex-col gap-2">
          <h3>Keep in mind</h3>
          <ul className="list-disc space-y-1 pl-5">
            {limitations.map((text) => (
              <li key={text} className="wrap-anywhere">
                {text}
              </li>
            ))}
          </ul>
        </section>
      )}
      <p className="text-sm text-muted-foreground">
        {plural(hints_used, 'hint')} used. {plural(unanswered, 'question')} without an answer. Written by AI on{' '}
        {formatDateTime(updated_at)}. A person makes the decision.
      </p>
    </>
  );
}

/** The exact words of the candidate. */
export function Quote({ children }: { children: string }) {
  return (
    <blockquote className="border-l-4 border-secondary pl-3 wrap-anywhere text-muted-foreground">
      “{children}”
    </blockquote>
  );
}

'use client';

import { MessagesSquareIcon, PencilIcon, PlusIcon, SparklesIcon, Trash2Icon } from 'lucide-react';
import { useState } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { EmptyState } from '@/components/emptyState';
import { Modal } from '@/components/modal';
import { Note } from '@/components/note';
import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';
import { notify } from '@/lib/notify';

import { useRemoveInterviewQuestion } from '../api/hooks/useRemoveInterviewQuestion';
import { countOf, DIFFICULTY_LABELS, ROLE_LABELS } from '../labels';
import { MAX_QUESTIONS } from '../limits';
import { INTERVIEWER_ROLES, type InterviewQuestion, type JobSkill, type QuestionRound } from '../types';
import { InterviewQuestionForm } from './interviewQuestionForm';
import { Disclosure, PointList } from './questionDetails';
import { ReplaceQuestionDialog } from './replaceQuestionDialog';
import { QuestionBody } from './testQuestionCard';

type InterviewQuestionsPanelProps = {
  campaignId: string;
  questions: readonly InterviewQuestion[];
  skills: readonly JobSkill[];
  isPrepared: boolean;
  /** The interview they belong to. Undefined for questions whose round was removed. */
  round: QuestionRound | undefined;
  title: string;
  /** Questions of the position in all its interviews together, which is what the limit counts. */
  total: number;
  canChange: boolean;
  /** AI can replace a question until the position is live. */
  canAskAi: boolean;
};

export function InterviewQuestionsPanel({
  campaignId,
  questions,
  skills,
  isPrepared,
  round,
  title,
  total,
  canChange,
  canAskAi,
}: InterviewQuestionsPanelProps) {
  const remove = useRemoveInterviewQuestion(campaignId);
  /** `'new'` while a question is being written. */
  const [editing, setEditing] = useState<InterviewQuestion | 'new' | null>(null);
  const [replacing, setReplacing] = useState<InterviewQuestion | null>(null);
  const [removing, setRemoving] = useState<InterviewQuestion | null>(null);

  const skillNames = new Map(skills.map(({ id, name }) => [id, name]));
  const groups = INTERVIEWER_ROLES.map((role) => ({
    role,
    items: questions.filter((question) => question.asked_by === role),
  })).filter(({ items }) => items.length > 0);
  const headingId = `interview-questions-${round?.id ?? 'none'}`;
  const isFull = total >= MAX_QUESTIONS;

  const addButton = canChange && round && skills.length > 0 && (
    <Button type="button" variant="secondary" disabled={isFull} onClick={() => setEditing('new')}>
      <PlusIcon aria-hidden />
      Write a question
    </Button>
  );

  return (
    <Panel aria-labelledby={headingId}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0 space-y-1">
          <h2 id={headingId}>{title}</h2>
          <p className="text-muted-foreground">
            {countOf(questions.length, 'question')}.
            {round && ` The interview takes up to ${countOf(round.minutes, 'minute')}.`}
          </p>
        </div>
        {questions.length > 0 && addButton}
      </div>

      {!round && <Note>The interview of these questions was removed, so they are not asked.</Note>}
      {canChange && round && questions.length > 0 && (
        <Note>
          {round.approved_at
            ? 'You approved this round. If you change its questions, it may need your approval again.'
            : 'Read these before you approve this round. Approving the round approves them.'}
        </Note>
      )}
      {canChange && isFull && (
        <Note>A position can have up to {MAX_QUESTIONS} interview questions. Remove one before you add another.</Note>
      )}

      {groups.map(({ role, items }) => (
        <section key={role} aria-labelledby={`${headingId}-${role}`} className="flex flex-col gap-3">
          <h3 id={`${headingId}-${role}`}>{ROLE_LABELS[role]}</h3>
          <ul className="flex flex-col gap-3">
            {items.map((question) => (
              <li key={question.id}>
                <article className="flex flex-col gap-2 rounded-lg border bg-card p-4 sm:p-5">
                  {question.source === 'ai' && (
                    <Badge variant="sun">
                      <SparklesIcon aria-hidden />
                      {isPrepared ? 'Prepared example' : 'Written by AI'}
                    </Badge>
                  )}
                  <QuestionBody>{question.body}</QuestionBody>
                  <p className="text-muted-foreground">
                    {skillNames.get(question.skill_id) ?? 'Skill removed'} · {DIFFICULTY_LABELS[question.difficulty]}
                    {question.answer_seconds !== null && ` · ${question.answer_seconds} seconds to answer`}
                  </p>
                  <p className="wrap-anywhere whitespace-pre-wrap">
                    <strong>Follow-up:</strong> {question.follow_up}
                  </p>
                  {question.expected_points.length > 0 && (
                    <Disclosure label="Show what a good answer covers">
                      <PointList points={question.expected_points} />
                    </Disclosure>
                  )}
                  {canChange && (
                    <div className="flex flex-wrap justify-end gap-2">
                      <Button type="button" variant="outline" onClick={() => setEditing(question)}>
                        <PencilIcon aria-hidden />
                        Edit<span className="sr-only">: {question.body}</span>
                      </Button>
                      {canAskAi && round && (
                        <Button type="button" variant="outline" onClick={() => setReplacing(question)}>
                          <SparklesIcon aria-hidden />
                          Another question from AI<span className="sr-only">, instead of: {question.body}</span>
                        </Button>
                      )}
                      <Button type="button" variant="outline-destructive" onClick={() => setRemoving(question)}>
                        <Trash2Icon aria-hidden />
                        Remove<span className="sr-only">: {question.body}</span>
                      </Button>
                    </div>
                  )}
                </article>
              </li>
            ))}
          </ul>
        </section>
      ))}

      {!questions.length && (
        <EmptyState
          icon={<MessagesSquareIcon />}
          title="No interview questions yet"
          description={
            !canChange
              ? 'Nobody has added any for this position.'
              : skills.length
                ? 'Write the first one.'
                : 'Choose the skills of this position first. Every question checks one of them.'
          }
          actions={addButton}
        />
      )}

      <Modal
        open={!!editing}
        onOpenChange={(open) => !open && setEditing(null)}
        title={editing === 'new' ? 'Write an interview question' : 'Edit the question'}
        size="lg"
      >
        {editing && (
          <InterviewQuestionForm
            campaignId={campaignId}
            stepId={round?.id}
            question={editing === 'new' ? null : editing}
            skills={skills}
            onSaved={() => {
              notify.success(editing === 'new' ? 'Question added.' : 'Question saved.');
              setEditing(null);
            }}
          />
        )}
      </Modal>

      <ReplaceQuestionDialog
        campaignId={campaignId}
        stepId={round?.id}
        question={replacing}
        onClose={() => setReplacing(null)}
      />

      <ConfirmDialog
        open={!!removing}
        onOpenChange={(open) => !open && setRemoving(null)}
        title="Remove this question?"
        description="It is no longer asked in the interview. You cannot undo this."
        confirmLabel="Remove"
        cancelLabel="Keep it"
        isConfirming={remove.isPending}
        onConfirm={() =>
          removing &&
          remove.mutate(removing.id, {
            onSuccess: () => {
              notify.success('Question removed.');
              setRemoving(null);
            },
            onError: (error) => {
              notify.danger(error.message);
              // It changed elsewhere, so asking again cannot work.
              if (error instanceof ApiError && (error.status === 404 || error.status === 409)) setRemoving(null);
            },
          })
        }
      />
    </Panel>
  );
}

'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { FormProvider, useForm } from 'react-hook-form';

import { AsyncContent } from '@/components/asyncContent';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatDateTime } from '@/lib/formatDate';
import { interviewerRoleLabels } from '@/lib/interviewerRole';
import { labelOf } from '@/lib/labelOf';
import { notify } from '@/lib/notify';
import { stepLabels } from '@/lib/roundKind';

import { useAnswers } from '../../api/hooks/useAnswers';
import { useChangeMark } from '../../api/hooks/useChangeMark';
import { questionTypeLabels } from '../../display';
import { applyApiErrors } from '../../formErrors';
import { markSchema, type MarkInput } from '../../schema';
import type { ApplicationAnswers, ApplicationDetail, InterviewTurn, Mark, TestAnswer } from '../../types';

const MARKED_BY = { key: 'the right answer', tests: 'the tests', ai: 'AI', person: 'a person' };

/** Closed at first: opening the answers is written in the application's history. */
export function AnswersPanel({ application }: { application: ApplicationDetail }) {
  const [isOpen, setIsOpen] = useState(false);
  if (!application.attempts.length) return null;
  return (
    <Panel aria-labelledby="answers-title">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="answers-title">Answers</h2>
        <Button type="button" variant="outline" aria-expanded={isOpen} onClick={() => setIsOpen(!isOpen)}>
          {isOpen ? 'Hide answers' : 'Show answers'}
        </Button>
      </div>
      {isOpen ? (
        <Answers applicationId={application.id} canChangeMarks={application.allowed.can_change_marks} />
      ) : (
        <p className="text-muted-foreground">The history shows who opened the answers.</p>
      )}
    </Panel>
  );
}

type AnswersProps = { applicationId: string; canChangeMarks: boolean };

function Answers({ applicationId, canChangeMarks }: AnswersProps) {
  const answers = useAnswers(applicationId);
  return (
    <AsyncContent
      data={answers.data}
      error={answers.error}
      onRetry={() => void answers.refetch()}
      loadingLabel="Loading the answers…"
    >
      {(data) => (
        <>
          {data.marks_hidden && <p>Rate this person first. Then you see the AI scores.</p>}
          {data.attempts.map((entry) => (
            <Attempt
              key={entry.attempt.id}
              entry={entry}
              applicationId={applicationId}
              canChangeMarks={canChangeMarks}
            />
          ))}
        </>
      )}
    </AsyncContent>
  );
}

function Attempt({ entry, ...rest }: AnswersProps & { entry: ApplicationAnswers['attempts'][number] }) {
  const { attempt, test_answers: testAnswers, turns } = entry;
  return (
    <section className="flex flex-col gap-3">
      <h3>
        {labelOf(stepLabels, attempt.step_kind)}, try {attempt.number}
        <span className="block text-sm font-normal text-muted-foreground">
          {formatDateTime(attempt.started_at)}
          {!attempt.submitted_at && ', not finished'}
          {attempt.submitted_at && !attempt.counted && ', not used for the score'}
        </span>
      </h3>
      <ol className="flex flex-col gap-3">
        {testAnswers.map((item, index) => (
          <li key={item.question_id} className="flex min-w-0 flex-col gap-2 rounded-lg border p-4">
            <div className="flex flex-wrap items-center gap-2">
              <strong>Question {index + 1}</strong>
              <Badge variant="secondary">{questionTypeLabels[item.type]}</Badge>
            </div>
            <p className="wrap-break-word whitespace-pre-wrap">{item.body}</p>
            <GivenAnswer item={item} />
            <ExpectedPoints points={item.expected_points} />
            <MarkView mark={item.mark} {...rest} />
          </li>
        ))}
        {turns.map((turn) => (
          <Turn key={turn.id} turn={turn} {...rest} />
        ))}
      </ol>
      {!testAnswers.length && !turns.length && <p className="text-muted-foreground">No answers yet.</p>}
    </section>
  );
}

function GivenAnswer({ item }: { item: TestAnswer }) {
  const { answer } = item;
  if (item.type === 'choice') {
    return (
      <ul className="flex flex-col gap-1">
        {item.options.map((option, index) => {
          const notes = [
            answer?.option === index && 'their answer',
            item.correct_option === index && 'right answer',
          ].filter(Boolean);
          return (
            <li key={option} className="wrap-break-word">
              {option}
              {notes.length > 0 && <strong> ({notes.join(', ')})</strong>}
            </li>
          );
        })}
        {typeof answer?.option !== 'number' && <li className="text-muted-foreground">No answer</li>}
      </ul>
    );
  }
  if (item.type === 'code') {
    return answer?.code ? (
      <pre
        // Long lines scroll, so the keyboard has to reach it.
        tabIndex={0}
        aria-label={`Code in ${answer.language}`}
        className="max-h-96 overflow-auto rounded-lg bg-muted p-3 font-mono text-sm"
      >
        {answer.code}
      </pre>
    ) : (
      <NoAnswer />
    );
  }
  return answer?.text ? <Words text={answer.text} /> : <NoAnswer />;
}

const NoAnswer = () => <p className="text-muted-foreground">No answer</p>;
const Words = ({ text }: { text: string }) => (
  <blockquote className="border-l-4 border-primary pl-3 wrap-break-word whitespace-pre-wrap">{text}</blockquote>
);

function ExpectedPoints({ points }: { points: string[] }) {
  if (!points.length) return null;
  return (
    <div className="text-sm text-muted-foreground">
      A good answer has:
      <ul className="list-disc pl-5">
        {points.map((point) => (
          <li key={point} className="wrap-break-word">
            {point}
          </li>
        ))}
      </ul>
    </div>
  );
}

function Turn({ turn, ...rest }: AnswersProps & { turn: InterviewTurn }) {
  const isFollowUp = turn.kind === 'follow_up';
  return (
    <li className="flex min-w-0 flex-col gap-2 rounded-lg border p-4">
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant="secondary">{labelOf(interviewerRoleLabels, turn.asked_by)}</Badge>
        {isFollowUp && <Badge variant="secondary">Follow-up</Badge>}
        {turn.kind === 'own_answer' && <Badge variant="secondary">About their test answer</Badge>}
      </div>
      <p className="wrap-break-word whitespace-pre-wrap">{turn.body}</p>
      {turn.answer ? (
        <Words text={turn.answer} />
      ) : (
        <p className="text-muted-foreground">{turn.answered_at ? 'Skipped' : 'No answer'}</p>
      )}
      <ExpectedPoints points={turn.expected_points} />
      {isFollowUp ? (
        <p className="text-sm text-muted-foreground">Marked together with the question before it.</p>
      ) : (
        <MarkView mark={turn.mark} {...rest} />
      )}
    </li>
  );
}

function MarkView({ mark, applicationId, canChangeMarks }: AnswersProps & { mark: Mark | null }) {
  const [isEditing, setIsEditing] = useState(false);
  if (!mark) return null;
  return (
    <div className="flex flex-col gap-2 rounded-lg bg-muted p-3">
      <p>
        <strong>{mark.score === null ? 'Needs a mark by a person' : `${mark.score} of 100`}</strong>
        {mark.score !== null && (
          <span>
            , by {mark.changed_by ?? MARKED_BY[mark.marked_by]}
            {mark.is_ai_suggestion && ' (AI suggestion)'}
          </span>
        )}
      </p>
      {mark.reason && <p className="wrap-break-word">{mark.reason}</p>}
      {mark.quote && <q className="wrap-break-word text-muted-foreground">{mark.quote}</q>}
      {mark.first_score !== null && mark.changed_at && (
        <p className="text-sm text-muted-foreground">
          Before: {mark.first_score} of 100
          {mark.first_marked_by && `, by ${MARKED_BY[mark.first_marked_by]}`}. Changed {formatDateTime(mark.changed_at)}
          .
        </p>
      )}
      {canChangeMarks &&
        (isEditing ? (
          <MarkForm applicationId={applicationId} mark={mark} onDone={() => setIsEditing(false)} />
        ) : (
          <Button type="button" variant="outline" size="sm" className="self-start" onClick={() => setIsEditing(true)}>
            {mark.score === null ? 'Give a mark' : 'Change the mark'}
          </Button>
        ))}
    </div>
  );
}

function MarkForm({ applicationId, mark, onDone }: { applicationId: string; mark: Mark; onDone: () => void }) {
  const changeMark = useChangeMark(applicationId);
  const form = useForm<MarkInput>({
    resolver: zodResolver(markSchema),
    mode: 'all',
    defaultValues: { score: mark.score === null ? '' : String(mark.score), reason: '' },
  });

  const submit = async ({ score, reason }: MarkInput) => {
    try {
      await changeMark.mutateAsync({ id: mark.id, score: Number(score), reason });
      notify.success('Mark saved.');
      onDone();
    } catch (error) {
      applyApiErrors(error, { score: 'score', reason: 'reason' }, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-3">
            <TextField<MarkInput>
              name="score"
              inputMode="numeric"
              label="Mark, 0 to 100"
              containerClassName="max-w-40"
              required
            />
            <TextAreaField<MarkInput> name="reason" label="Reason" rows={2} required />
            <FormError />
            <div className="flex flex-wrap gap-3">
              <SubmitButton pendingLabel="Saving…">Save mark</SubmitButton>
              <Button type="button" variant="outline" onClick={onDone}>
                Cancel
              </Button>
            </div>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}

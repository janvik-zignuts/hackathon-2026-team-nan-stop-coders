'use client';

import { BookmarkIcon } from 'lucide-react';
import { useEffect, useEffectEvent, useRef, useState } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { LeaveNotice } from '@/components/leaveNotice';
import { OptionCard } from '@/components/optionCard';
import { Panel } from '@/components/panel';
import { ScreenCover } from '@/components/screenCover';
import { SplitLayout } from '@/components/splitLayout';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { useLeaveLimit } from '@/lib/hooks/useLeaveLimit';
import { useScreenLock } from '@/lib/hooks/useScreenLock';
import { notify } from '@/lib/notify';
import { plural } from '@/lib/plural';
import { cn } from '@/lib/utils';

import { useAnswerQueue } from '../../api/hooks/useAnswerQueue';
import { useReloadAttempt } from '../../api/hooks/useReloadAttempt';
import { useSendWarnings } from '../../api/hooks/useSendWarnings';
import { useSubmitAttempt } from '../../api/hooks/useSubmitAttempt';
import { errorText } from '../../display';
import type { AnswerValue, Attempt, TestQuestion } from '../../types';
import { useCameraChecks } from '../../useCameraChecks';
import { useScreenChecks } from '../../useScreenChecks';
import { clockOffset, clockText, useSecondsLeft } from '../../useServerClock';
import { ChecksPanel } from './checksPanel';
import { CodeAnswer } from './codeAnswer';

const MAX_TEXT = 10_000;
const LOW_TIME_SECONDS = 5 * 60;

const SAVE_TEXT = {
  saved: 'All answers are saved',
  saving: 'Saving…',
  failed: 'Not saved yet. We keep trying, so stay on this page.',
};

function isAnswered(value: AnswerValue | undefined): boolean {
  if (!value) return false;
  if ('option' in value) return value.option !== null;
  return !!('text' in value ? value.text : value.code).trim();
}

export function TestRoom({ attempt, receivedAt }: { attempt: Attempt; receivedAt: number }) {
  const { questions } = attempt;
  const [answers, setAnswers] = useState<Record<string, AnswerValue | undefined>>(() =>
    Object.fromEntries(attempt.answers.map((answer) => [answer.question_id, answer.value])),
  );
  const [index, setIndex] = useState(0);
  const [marked, setMarked] = useState<ReadonlySet<string>>(new Set());
  const [isFinishing, setIsFinishing] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);

  const { queue, saveState } = useAnswerQueue(attempt.id);
  const warnings = useSendWarnings(attempt.id);
  const reload = useReloadAttempt(attempt.id);
  const submit = useSubmitAttempt(attempt.id, async () => {
    await queue.flush();
    await warnings.flush();
  });

  const reading = { serverNow: attempt.server_now, deadlineAt: attempt.deadline_at, receivedAt };
  const seconds = useSecondsLeft(reading);
  const isTimeUp = seconds === 0;
  const checks = {
    place: `Question ${index + 1}`,
    offsetMs: clockOffset(reading),
    onWarning: warnings.add.bind(warnings),
  };
  const { latest, finishAbsence } = useScreenChecks(checks);
  const camera = useCameraChecks({ ...checks, isEnabled: attempt.monitoring === 'screen_camera' });

  // Not at the end: then there is nothing left to hide, and the person has to see what happens.
  const isRunning = !!questions.length && !isTimeUp && !submit.isPending;
  const lock = useScreenLock({ isOn: isRunning, isAsking: camera.state === 'starting' });

  const handIn = () => submit.mutate(undefined, { onError: () => void reload() });
  const {
    count: leaves,
    isOverLimit,
    warning,
  } = useLeaveLimit({
    id: attempt.id,
    isOn: isRunning,
    isAsking: camera.state === 'starting',
    onLimit: () => {
      finishAbsence();
      handIn();
    },
  });

  const hasWarning = warning.isOpen && isRunning;

  // The server closes the test by itself. This saves the last words and shows the next screen.
  const endByTime = useEffectEvent(handIn);
  useEffect(() => {
    if (isTimeUp) endByTime();
  }, [isTimeUp]);

  const question = questions[index];
  const missing = questions.filter(({ id }) => !isAnswered(answers[id])).length;

  const change = (value: AnswerValue, isTyping: boolean) => {
    setAnswers((current) => ({ ...current, [question.id]: value }));
    queue.put(question.id, value, isTyping);
  };
  const open = (next: number) => {
    setIndex(next);
    heading.current?.focus();
  };
  const toggleMark = () =>
    setMarked((current) => {
      const next = new Set(current);
      if (!next.delete(question.id)) next.add(question.id);
      return next;
    });
  const finish = () =>
    submit.mutate(undefined, {
      onError: (error) => {
        notify.danger(errorText(error));
        // The test may have ended on the server in the meantime.
        void reload();
      },
      onSettled: () => setIsFinishing(false),
    });

  if (!question) {
    return (
      <Panel tone="muted">
        <h1>This test has no questions</h1>
        <p>Please tell the company. You can finish the test here.</p>
        <Button type="button" className="self-start" disabled={submit.isPending} onClick={finish}>
          Finish the test
        </Button>
      </Panel>
    );
  }

  const isMarked = marked.has(question.id);

  return (
    <ScreenCover
      reason={lock}
      kind="test"
      warning={{ ...warning, isOpen: hasWarning }}
      handIn={isOverLimit ? { isFailed: submit.isError, onRetry: handIn } : null}
    >
      <div className="sticky top-0 z-10 -mx-4 flex flex-wrap items-center justify-between gap-3 border-b bg-background px-4 py-3">
        <p role="status" className={cn(saveState === 'failed' && 'font-bold text-destructive')}>
          {SAVE_TEXT[saveState]}
        </p>
        <p className="text-lg">
          <strong className={cn('tabular-nums', seconds <= LOW_TIME_SECONDS && 'text-destructive')} role="timer">
            {clockText(seconds)}
          </strong>{' '}
          left
        </p>
        <LeaveNotice count={leaves} kind="test" />
      </div>
      {/* Read aloud once, not every second. */}
      <p className="sr-only" aria-live="assertive">
        {seconds <= LOW_TIME_SECONDS && !isTimeUp && 'Less than 5 minutes left.'}
      </p>

      {isTimeUp && (
        <Panel tone="sun" role="status">
          <p>The time is over. {submit.isPending ? 'We are submitting your answers.' : 'Your saved answers count.'}</p>
          {!submit.isPending && (
            <Button type="button" variant="outline" className="self-start" onClick={() => void reload()}>
              See what is next
            </Button>
          )}
        </Panel>
      )}

      <SplitLayout>
        <Panel>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h1 ref={heading} tabIndex={-1} className="text-2xl outline-none">
              Question {index + 1} of {questions.length}
            </h1>
            <Badge variant="secondary">{plural(question.marks, 'mark')}</Badge>
          </div>
          <p className="text-lg wrap-break-word whitespace-pre-wrap">{question.body}</p>
          <fieldset disabled={isTimeUp || submit.isPending} className="min-w-0">
            <legend className="sr-only">Your answer</legend>
            <AnswerField
              key={question.id}
              attemptId={attempt.id}
              question={question}
              value={answers[question.id]}
              onChange={change}
            />
          </fieldset>
          <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4">
            <Button type="button" variant="outline" disabled={index === 0} onClick={() => open(index - 1)}>
              Back
            </Button>
            <Button type="button" variant="ghost" aria-pressed={isMarked} onClick={toggleMark}>
              <BookmarkIcon aria-hidden className={cn(isMarked && 'fill-current')} />
              {isMarked ? 'Marked to check later' : 'Mark to check later'}
            </Button>
            {index < questions.length - 1 ? (
              <Button type="button" onClick={() => open(index + 1)}>
                Next
              </Button>
            ) : (
              <Button type="button" onClick={() => setIsFinishing(true)}>
                Finish the test
              </Button>
            )}
          </div>
        </Panel>

        <aside aria-label="All questions" className="flex min-w-0 flex-col gap-4">
          <Panel>
            <h2>All questions</h2>
            <ol className="flex flex-wrap gap-2">
              {questions.map(({ id }, position) => {
                const done = isAnswered(answers[id]);
                return (
                  <li key={id}>
                    <Button
                      type="button"
                      size="icon"
                      variant={position === index ? 'default' : done ? 'secondary' : 'outline'}
                      aria-current={position === index ? 'step' : undefined}
                      className={cn(marked.has(id) && 'ring-2 ring-sun')}
                      onClick={() => open(position)}
                    >
                      <span className="sr-only">Question </span>
                      {position + 1}
                      <span className="sr-only">
                        {done ? ', answered' : ', not answered'}
                        {marked.has(id) && ', marked to check later'}
                      </span>
                    </Button>
                  </li>
                );
              })}
            </ol>
            <p className="text-muted-foreground">
              {missing ? `${plural(missing, 'question')} without an answer.` : 'Every question has an answer.'}
            </p>
            <p>If the time ends, we submit what you have written.</p>
            <Button type="button" variant="outline" onClick={() => setIsFinishing(true)}>
              Finish the test
            </Button>
          </Panel>
          <ChecksPanel latest={latest} camera={camera.state} videoRef={camera.videoRef} />
        </aside>
      </SplitLayout>

      <ConfirmDialog
        open={isFinishing && !lock && !hasWarning && !isOverLimit}
        onOpenChange={setIsFinishing}
        title="Finish the test?"
        description={
          missing
            ? `${plural(missing, 'question')} without an answer. You cannot come back after this.`
            : 'You cannot change your answers after this.'
        }
        confirmLabel="Finish the test"
        cancelLabel="Keep going"
        confirmVariant="default"
        isConfirming={submit.isPending}
        onConfirm={finish}
      />
    </ScreenCover>
  );
}

type AnswerFieldProps = {
  attemptId: string;
  question: TestQuestion;
  value: AnswerValue | undefined;
  onChange: (value: AnswerValue, isTyping: boolean) => void;
};

function AnswerField({ attemptId, question, value, onChange }: AnswerFieldProps) {
  if (question.type === 'choice') {
    const chosen = value && 'option' in value ? value.option : null;
    return (
      <div className="flex flex-col gap-3">
        {question.options.map((option, position) => (
          <OptionCard
            key={option}
            type="radio"
            name={question.id}
            checked={chosen === position}
            onChange={() => onChange({ option: position }, false)}
          >
            <span className="wrap-break-word">{option}</span>
          </OptionCard>
        ))}
        {chosen !== null && (
          <Button
            type="button"
            variant="ghost"
            className="self-start"
            onClick={() => onChange({ option: null }, false)}
          >
            Clear my answer
          </Button>
        )}
      </div>
    );
  }
  if (question.type === 'code') {
    return (
      <CodeAnswer
        attemptId={attemptId}
        question={question}
        value={value && 'code' in value ? value : undefined}
        onChange={onChange}
      />
    );
  }
  const text = value && 'text' in value ? value.text : '';
  const id = `answer-${question.id}`;
  return (
    <div className="flex flex-col gap-2">
      <Label htmlFor={id}>Your answer</Label>
      <Textarea
        id={id}
        rows={10}
        maxLength={MAX_TEXT}
        aria-describedby={`${id}-length`}
        value={text}
        onChange={(event) => onChange({ text: event.target.value }, true)}
      />
      <p id={`${id}-length`} className="text-sm text-muted-foreground tabular-nums">
        {text.length.toLocaleString('en')} of {MAX_TEXT.toLocaleString('en')} characters
      </p>
    </div>
  );
}

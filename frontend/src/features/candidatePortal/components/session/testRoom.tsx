'use client';

import { BookmarkIcon } from 'lucide-react';
import { useRef, useState } from 'react';
import { flushSync } from 'react-dom';

import { ConfirmDialog } from '@/components/confirmDialog';
import { OptionCard } from '@/components/optionCard';
import { Panel } from '@/components/panel';
import { ScreenCover } from '@/components/screenCover';
import { SplitLayout } from '@/components/splitLayout';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { plural } from '@/lib/plural';
import { cn } from '@/lib/utils';

import { useAnswerQueue } from '../../api/hooks/useAnswerQueue';
import { MAX_ANSWER_TEXT } from '../../schema';
import type { AnswerValue, Attempt, TestQuestion } from '../../types';
import { useTimedStep } from '../../useTimedStep';
import { ChecksPanel } from './checksPanel';
import { CodeWorkspace } from './codeWorkspace';
import { QuestionSteps } from './questionSteps';
import { StepBar, TimeUp } from './stepBar';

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
  const step = useTimedStep({
    attempt,
    receivedAt,
    place: `Question ${index + 1}`,
    isReady: questions.length > 0,
    save: () => queue.flush(),
  });

  const question = questions[index];
  const missing = questions.filter(({ id }) => !isAnswered(answers[id])).length;

  const change = (value: AnswerValue, isTyping: boolean) => {
    setAnswers((current) => ({ ...current, [question.id]: value }));
    queue.put(question.id, value, isTyping);
  };
  const open = (next: number) => {
    // At once, because another question can have another heading, and that one takes the focus.
    flushSync(() => setIndex(next));
    heading.current?.focus();
  };
  const toggleMark = () =>
    setMarked((current) => {
      const next = new Set(current);
      if (!next.delete(question.id)) next.add(question.id);
      return next;
    });

  if (!question) {
    return (
      <Panel tone="muted">
        <h1>This test has no questions</h1>
        <p>Please tell the company. You can finish the test here.</p>
        <Button type="button" className="self-start" disabled={step.isSubmitting} onClick={() => step.finish()}>
          Finish the test
        </Button>
      </Panel>
    );
  }

  const isCode = question.type === 'code';
  const isMarked = marked.has(question.id);
  const title = `Question ${index + 1} of ${questions.length}`;
  const answer = answers[question.id];

  const actions = (
    <>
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
    </>
  );

  return (
    <ScreenCover kind="test" {...step.cover}>
      <StepBar
        kind="test"
        seconds={step.seconds}
        saveState={saveState}
        savedText="All answers are saved"
        leaves={step.leaves}
      />
      {step.isTimeUp && <TimeUp isSubmitting={step.isSubmitting} onNext={() => void step.reload()} />}

      {isCode && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <QuestionSteps
            steps={questions.map(({ id }) => ({ id, isAnswered: isAnswered(answers[id]), isMarked: marked.has(id) }))}
            current={index}
            onOpen={open}
          />
          <Button type="button" variant="outline" onClick={() => setIsFinishing(true)}>
            Finish the test
          </Button>
        </div>
      )}

      {/* One layout for every type of question, so that the camera picture stays on when the question changes. */}
      <SplitLayout className={isCode ? 'lg:grid-cols-[minmax(0,1fr)]' : 'mx-auto w-full max-w-250'}>
        {isCode ? (
          <CodeWorkspace
            key={question.id}
            question={question}
            title={title}
            headingRef={heading}
            value={answer && 'code' in answer ? answer : undefined}
            isLocked={step.isLocked}
            onChange={change}
            actions={actions}
          />
        ) : (
          <Panel>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h1 ref={heading} tabIndex={-1} className="text-2xl outline-none">
                {title}
              </h1>
              <Badge variant="secondary">{plural(question.marks, 'mark')}</Badge>
            </div>
            <p className="text-lg wrap-break-word whitespace-pre-wrap">{question.body}</p>
            <fieldset disabled={step.isLocked} className="min-w-0">
              <legend className="sr-only">Your answer</legend>
              <AnswerField key={question.id} question={question} value={answer} onChange={change} />
            </fieldset>
            <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4">{actions}</div>
          </Panel>
        )}

        <aside aria-label={isCode ? 'Checks' : 'All questions'} className="flex min-w-0 flex-col gap-4">
          {!isCode && (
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
          )}
          <ChecksPanel latest={step.latest} camera={step.camera.state} videoRef={step.camera.videoRef} />
        </aside>
      </SplitLayout>

      <ConfirmDialog
        open={isFinishing && !step.isCovered}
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
        isConfirming={step.isSubmitting}
        onConfirm={() => step.finish(() => setIsFinishing(false))}
      />
    </ScreenCover>
  );
}

type AnswerFieldProps = {
  question: TestQuestion;
  value: AnswerValue | undefined;
  onChange: (value: AnswerValue, isTyping: boolean) => void;
};

function AnswerField({ question, value, onChange }: AnswerFieldProps) {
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
  const text = value && 'text' in value ? value.text : '';
  const id = `answer-${question.id}`;
  return (
    <div className="flex flex-col gap-2">
      <Label htmlFor={id}>Your answer</Label>
      <Textarea
        id={id}
        rows={10}
        maxLength={MAX_ANSWER_TEXT}
        aria-describedby={`${id}-length`}
        value={text}
        onChange={(event) => onChange({ text: event.target.value }, true)}
      />
      <p id={`${id}-length`} className="text-sm text-muted-foreground tabular-nums">
        {text.length.toLocaleString('en')} of {MAX_ANSWER_TEXT.toLocaleString('en')} characters
      </p>
    </div>
  );
}

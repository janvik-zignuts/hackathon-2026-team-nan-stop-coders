import { CheckIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import { ASKED_BY, MARKED_BY } from '../labels';
import type { InterviewTurn, Mark, TestAnswer } from '../types';

/** Brings a linked answer into view, also for keyboard and screen reader users. */
const goTo = (node: HTMLLIElement | null) => {
  node?.focus({ preventScroll: true });
  node?.scrollIntoView({ block: 'center' });
};

type CardProps = {
  number: number;
  /** undefined while marks are hidden. */
  skill: string | undefined;
  /** Someone followed a link to this answer. */
  isTarget: boolean;
  /** Omit when the user may not change marks. */
  onChangeMark?: (mark: Mark) => void;
};

export function TestAnswerCard({ answer, ...props }: CardProps & { answer: TestAnswer }) {
  return (
    <AnswerCard {...props} question={answer.body} expectedPoints={answer.expected_points} mark={answer.mark}>
      <TestAnswerBody answer={answer} />
    </AnswerCard>
  );
}

type InterviewTurnCardProps = CardProps & { turn: InterviewTurn; followUps: InterviewTurn[] };

export function InterviewTurnCard({ turn, followUps, ...props }: InterviewTurnCardProps) {
  return (
    <AnswerCard
      {...props}
      note={`Asked by the AI ${ASKED_BY[turn.asked_by]}${turn.kind === 'own_answer' ? ', about an answer in the test' : ''}. ${turn.source_text}`}
      question={turn.body}
      expectedPoints={turn.expected_points}
      mark={turn.mark}
    >
      <GivenText>{turn.answer}</GivenText>
      {followUps.map(({ id, body, answer }) => (
        <div key={id} className="flex flex-col gap-2 border-l-4 border-secondary pl-4">
          <p className="font-bold wrap-anywhere">
            <span className="font-normal text-muted-foreground">Follow-up: </span>
            {body}
          </p>
          <GivenText>{answer}</GivenText>
        </div>
      ))}
    </AnswerCard>
  );
}

type AnswerCardProps = CardProps & {
  note?: string;
  question: string;
  expectedPoints: string[];
  mark: Mark | null;
  children: ReactNode;
};

function AnswerCard({
  number,
  skill,
  isTarget,
  note,
  question,
  expectedPoints,
  mark,
  onChangeMark,
  children,
}: AnswerCardProps) {
  const details = [skill && `Skill: ${skill}`, note].filter(Boolean).join('. ');
  return (
    <li ref={isTarget ? goTo : undefined} tabIndex={isTarget ? -1 : undefined}>
      <Panel as="article" aria-label={`Question ${number}`} className={cn(isTarget && 'border-primary')}>
        <div className="flex flex-col gap-1">
          {details && <p className="text-muted-foreground">{details}</p>}
          <h3 className="wrap-anywhere whitespace-pre-line">
            {number}. {question}
          </h3>
        </div>
        {children}
        {expectedPoints.length > 0 && (
          <details>
            <summary className="cursor-pointer py-2 font-bold text-primary">What a good answer has</summary>
            <ul className="list-disc space-y-1 pl-6">
              {expectedPoints.map((point) => (
                <li key={point} className="wrap-anywhere">
                  {point}
                </li>
              ))}
            </ul>
          </details>
        )}
        {mark && <MarkSummary mark={mark} number={number} onChangeMark={onChangeMark} />}
      </Panel>
    </li>
  );
}

function GivenText({ children }: { children: string | undefined }) {
  if (!children?.trim()) return <p className="text-muted-foreground">No answer.</p>;
  return <p className="wrap-anywhere whitespace-pre-line">{children}</p>;
}

function TestAnswerBody({ answer: { type, options, correct_option, answer } }: { answer: TestAnswer }) {
  if (type === 'choice') {
    return (
      <>
        <ul className="flex flex-col gap-2">
          {options.map((option, index) => {
            const isChosen = answer?.option === index;
            const isCorrect = correct_option === index;
            return (
              <li
                key={index}
                className={cn(
                  'flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border px-4 py-2.5',
                  isChosen && 'border-primary bg-secondary',
                )}
              >
                <span className="min-w-0 flex-1 wrap-anywhere">{option}</span>
                {isChosen && <Badge variant="plain">Their answer</Badge>}
                {isCorrect && (
                  <Badge variant="success">
                    <CheckIcon aria-hidden />
                    Correct
                  </Badge>
                )}
              </li>
            );
          })}
        </ul>
        {answer?.option === undefined && <p className="text-muted-foreground">No answer.</p>}
      </>
    );
  }
  if (type === 'code' && answer?.code) {
    return (
      <pre
        tabIndex={0}
        aria-label={`Code${answer.language ? ` in ${answer.language}` : ''}`}
        className="max-h-96 overflow-auto rounded-lg bg-muted p-4 text-sm"
      >
        <code>{answer.code}</code>
      </pre>
    );
  }
  return <GivenText>{answer?.text}</GivenText>;
}

type MarkSummaryProps = { mark: Mark; number: number; onChangeMark?: (mark: Mark) => void };

function MarkSummary({ mark, number, onChangeMark }: MarkSummaryProps) {
  const { score, marked_by, is_ai_suggestion, reason, quote, first_score, changed_by } = mark;
  const { covered_points, missed_points } = mark;
  return (
    <div className="flex flex-col gap-2 border-t pt-4">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <p className="font-bold tabular-nums">{score === null ? 'No mark yet' : `${score} of 100`}</p>
        {score === null ? (
          <Badge variant="warning">A person must mark this</Badge>
        ) : (
          <Badge variant={is_ai_suggestion ? 'sun' : 'secondary'}>
            {changed_by ? `Marked by ${changed_by}` : MARKED_BY[marked_by]}
          </Badge>
        )}
        {onChangeMark && (
          <Button type="button" variant="outline" size="sm" className="ml-auto" onClick={() => onChangeMark(mark)}>
            {score === null ? 'Add a mark' : 'Change the mark'}
            <span className="sr-only"> of question {number}</span>
          </Button>
        )}
      </div>
      {reason && <p className="wrap-anywhere">{reason}</p>}
      {quote && <blockquote className="wrap-anywhere">“{quote}”</blockquote>}
      {!!covered_points?.length && <p className="wrap-anywhere">Covered: {covered_points.join('; ')}</p>}
      {!!missed_points?.length && <p className="wrap-anywhere">Missing: {missed_points.join('; ')}</p>}
      {changed_by && first_score !== null && (
        <p className="text-muted-foreground">It was {first_score} before the change.</p>
      )}
    </div>
  );
}

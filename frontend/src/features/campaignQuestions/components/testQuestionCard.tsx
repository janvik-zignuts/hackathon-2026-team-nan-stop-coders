import {
  ArrowDownIcon,
  ArrowUpIcon,
  BookmarkIcon,
  CheckIcon,
  PencilIcon,
  SparklesIcon,
  Trash2Icon,
} from 'lucide-react';
import type { ReactNode } from 'react';

import { Panel } from '@/components/panel';
import { RowMenu, RowMenuItem } from '@/components/rowActions';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';

import { countOf, TYPE_DISPLAY } from '../labels';
import type { QuestionContent, TestQuestion } from '../types';
import { Disclosure, hasDetails, QuestionDetails } from './questionDetails';

/** The kind, skill and marks of a question in one line. */
export function QuestionFacts({ question, skill }: { question: QuestionContent; skill: string }) {
  return (
    <p className="text-muted-foreground">
      {TYPE_DISPLAY[question.type].label} · {skill} · {countOf(question.marks, 'mark')}
    </p>
  );
}

export function QuestionBody({ children }: { children: ReactNode }) {
  return <p className="font-bold wrap-anywhere whitespace-pre-wrap">{children}</p>;
}

type DraftCardProps = {
  question: TestQuestion;
  skill: string;
  /** The suggestions are prepared examples and not written by AI. */
  isPrepared: boolean;
  canChange: boolean;
  isApproving: boolean;
  onApprove: () => void;
  onEdit: () => void;
  /** Gets another question from AI. Undefined when that is not possible. */
  onReplace: (() => void) | undefined;
  onDiscard: () => void;
};

/** A suggestion that waits for a person. Everything is open, because it has to be read before it is approved. */
export function DraftCard({
  question,
  skill,
  isPrepared,
  canChange,
  isApproving,
  onApprove,
  onEdit,
  onReplace,
  onDiscard,
}: DraftCardProps) {
  return (
    <Panel as="article" tone="sun">
      <div className="flex flex-col gap-2">
        <Badge variant="plain">
          <SparklesIcon aria-hidden />
          {question.source === 'ai' ? (isPrepared ? 'Draft, prepared example' : 'Draft, written by AI') : 'Draft'}
        </Badge>
        <QuestionBody>{question.body}</QuestionBody>
        <p>
          {TYPE_DISPLAY[question.type].label} · {skill} · {countOf(question.marks, 'mark')}
        </p>
      </div>
      <QuestionDetails question={question} />
      {canChange && (
        <div className="flex flex-wrap gap-2">
          <Button type="button" disabled={isApproving} aria-busy={isApproving} onClick={onApprove}>
            <CheckIcon aria-hidden />
            {isApproving ? 'Approving…' : 'Approve'}
          </Button>
          <Button type="button" variant="outline" disabled={isApproving} onClick={onEdit}>
            <PencilIcon aria-hidden />
            Edit
          </Button>
          {onReplace && (
            <Button type="button" variant="outline" disabled={isApproving} onClick={onReplace}>
              <SparklesIcon aria-hidden />
              Another question from AI
            </Button>
          )}
          <Button type="button" variant="outline-destructive" disabled={isApproving} onClick={onDiscard}>
            <Trash2Icon aria-hidden />
            Discard
          </Button>
        </div>
      )}
    </Panel>
  );
}

type MoveButtonProps = { direction: 'up' | 'down'; place: number; disabled: boolean; onClick: () => void };

function MoveButton({ direction, place, disabled, onClick }: MoveButtonProps) {
  const label = `Move ${direction}`;
  return (
    <Tooltip>
      <TooltipTrigger
        render={
          <Button
            type="button"
            variant="outline"
            size="icon"
            data-move={direction}
            aria-label={`${label}, question ${place}`}
            disabled={disabled}
            onClick={onClick}
          />
        }
      >
        {direction === 'up' ? <ArrowUpIcon aria-hidden /> : <ArrowDownIcon aria-hidden />}
      </TooltipTrigger>
      <TooltipContent>{label}</TooltipContent>
    </Tooltip>
  );
}

type ReadyCardProps = {
  question: TestQuestion;
  skill: string;
  /** Its number in the test, from 1. */
  place: number;
  total: number;
  canChange: boolean;
  onMove: (direction: 'up' | 'down') => void;
  onEdit: () => void;
  /** Gets another question from AI. Undefined when that is not possible. */
  onReplace: (() => void) | undefined;
  onSave: () => void;
  onRemove: () => void;
};

/** A question that candidates get. Keeping a copy works in a locked setup too. */
export function ReadyCard({
  question,
  skill,
  place,
  total,
  canChange,
  onMove,
  onEdit,
  onReplace,
  onSave,
  onRemove,
}: ReadyCardProps) {
  return (
    <article className="flex flex-col gap-2 rounded-lg border bg-card p-4 sm:p-5">
      <div className="flex items-start gap-3">
        <span className="font-bold text-muted-foreground tabular-nums">
          <span className="sr-only">Question </span>
          {place}.
        </span>
        <div className="min-w-0 flex-1 space-y-1">
          <QuestionBody>{question.body}</QuestionBody>
          <QuestionFacts question={question} skill={skill} />
        </div>
      </div>
      {hasDetails(question) && (
        <Disclosure label="Show the answer">
          <QuestionDetails question={question} />
        </Disclosure>
      )}
      <div className="flex flex-wrap justify-end gap-2">
        {canChange && total > 1 && (
          <>
            <MoveButton direction="up" place={place} disabled={place === 1} onClick={() => onMove('up')} />
            <MoveButton direction="down" place={place} disabled={place === total} onClick={() => onMove('down')} />
          </>
        )}
        {canChange ? (
          <>
            <Button type="button" variant="outline" onClick={onEdit}>
              <PencilIcon aria-hidden />
              Edit<span className="sr-only"> question {place}</span>
            </Button>
            <RowMenu label={`More for question ${place}`}>
              <RowMenuItem icon={<BookmarkIcon />} onClick={onSave}>
                Save for other campaigns
              </RowMenuItem>
              {onReplace && (
                <RowMenuItem icon={<SparklesIcon />} onClick={onReplace}>
                  Another question from AI
                </RowMenuItem>
              )}
              <RowMenuItem icon={<Trash2Icon />} isDanger onClick={onRemove}>
                Remove
              </RowMenuItem>
            </RowMenu>
          </>
        ) : (
          <Button type="button" variant="outline" onClick={onSave}>
            <BookmarkIcon aria-hidden />
            Save for other campaigns<span className="sr-only">, question {place}</span>
          </Button>
        )}
      </div>
    </article>
  );
}

import { CheckIcon } from 'lucide-react';

import { cn } from '@/lib/utils';

export type QuestionStep = { id: string; isAnswered: boolean; isMarked: boolean };

/** With more questions than this, only the numbers fit in one row. */
const MAX_WITH_WORDS = 4;

type QuestionStepsProps = { steps: readonly QuestionStep[]; current: number; onOpen: (index: number) => void };

/** All questions in one row above the code workspace. */
export function QuestionSteps({ steps, current, onOpen }: QuestionStepsProps) {
  const hasWords = steps.length <= MAX_WITH_WORDS;

  return (
    <ol aria-label="Questions in this test" className="flex flex-wrap gap-2">
      {steps.map(({ id, isAnswered, isMarked }, index) => {
        const isCurrent = index === current;
        return (
          <li key={id}>
            <button
              type="button"
              aria-current={isCurrent ? 'step' : undefined}
              onClick={() => onOpen(index)}
              className={cn(
                'flex min-h-13 items-center gap-3 rounded-full p-2 text-left font-bold transition-colors',
                isCurrent ? 'bg-sun-soft text-sun-foreground' : 'bg-muted hover:bg-secondary',
                hasWords && 'panel:pr-5',
                isMarked && 'ring-2 ring-sun',
              )}
            >
              <span
                className={cn(
                  'grid size-9 shrink-0 place-items-center rounded-full bg-background tabular-nums',
                  isAnswered && 'bg-primary text-primary-foreground',
                  isCurrent && 'bg-sun text-sun-foreground',
                )}
              >
                {isAnswered && !isCurrent ? <CheckIcon aria-hidden className="size-5" /> : index + 1}
              </span>
              <span className={hasWords ? 'max-panel:sr-only' : 'sr-only'}>
                Question {index + 1}{' '}
                <span className="font-normal">
                  {isCurrent ? 'Now' : isAnswered ? 'Answered' : 'Not answered'}
                  {isMarked && ', marked to check later'}
                </span>
              </span>
            </button>
          </li>
        );
      })}
    </ol>
  );
}

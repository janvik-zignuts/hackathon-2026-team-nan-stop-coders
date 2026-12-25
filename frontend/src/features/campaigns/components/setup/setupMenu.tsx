'use client';

import { CheckIcon } from 'lucide-react';

import { ProgressBar } from '@/components/progressBar';
import { SelectField } from '@/components/selectField';
import { cn } from '@/lib/utils';

import type { SetupStep } from '../../searchParams';

type SetupMenuProps<S extends SetupStep> = {
  steps: readonly S[];
  labels: Record<S, string>;
  current: S;
  /** The parts that publishing needs. The others are optional or have a default. */
  done: Partial<Record<S, boolean>>;
  /** Only the first step can be opened: the others need what it saves. */
  isStarting?: boolean;
  onSelect: (step: S) => void;
};

/** All steps with their state: a list beside the step, or a dropdown where there is less room. */
export function SetupMenu<S extends SetupStep>({
  steps,
  labels,
  current,
  done,
  isStarting = false,
  onSelect,
}: SetupMenuProps<S>) {
  const needed = Object.values(done);
  const finished = needed.filter(Boolean).length;
  const position = steps.indexOf(current) + 1;

  return (
    <nav aria-label="Setup steps" className="flex flex-col gap-4 @4xl/setup:sticky @4xl/setup:top-6">
      <div className="flex flex-col gap-2">
        <p className="font-bold">
          {finished === needed.length ? 'All needed parts are ready' : `${finished} of ${needed.length} parts ready`}
        </p>
        <ProgressBar value={(finished / needed.length) * 100} label="Setup finished" />
      </div>

      <SelectField<S>
        label={`Step ${position} of ${steps.length}`}
        containerClassName="@4xl/setup:hidden"
        options={steps.map((step, index) => ({
          value: step,
          label: `${index + 1}. ${labels[step]}${done[step] ? ' (ready)' : ''}`,
        }))}
        value={current}
        disabled={isStarting}
        onValueChange={(step) => step && step !== current && onSelect(step)}
      />

      <ol className="hidden flex-col gap-1 @4xl/setup:flex">
        {steps.map((step, index) => {
          const isCurrent = step === current;
          return (
            <li key={step}>
              <button
                type="button"
                aria-current={isCurrent ? 'step' : undefined}
                disabled={isStarting && !isCurrent}
                onClick={() => !isCurrent && onSelect(step)}
                className={cn(
                  'flex min-h-12 w-full cursor-pointer items-center gap-3 rounded-full py-1.5 pr-4 pl-1.5 text-left leading-tight font-bold transition-colors disabled:cursor-not-allowed disabled:text-muted-foreground motion-reduce:transition-none',
                  isCurrent ? 'bg-sun-soft text-sun-foreground' : 'enabled:hover:bg-muted',
                )}
              >
                <span
                  className={cn(
                    'grid size-9 shrink-0 place-items-center rounded-full bg-muted tabular-nums transition-colors',
                    isCurrent && 'bg-sun',
                    done[step] && 'bg-primary text-primary-foreground',
                  )}
                >
                  {done[step] ? <CheckIcon role="img" aria-label="Ready:" className="size-5" /> : index + 1}
                </span>
                {labels[step]}
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

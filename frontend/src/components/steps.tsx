import { CheckIcon } from 'lucide-react';

import { cn } from '@/lib/utils';

type StepsProps = { steps: readonly string[]; /** Index of the current step. */ current: number; className?: string };

export function Steps({ steps, current, className }: StepsProps) {
  return (
    <ol
      aria-label="Steps"
      className={cn('grid grid-cols-[repeat(auto-fit,minmax(min(12.5rem,100%),1fr))] gap-3', className)}
    >
      {steps.map((step, index) => {
        const isDone = index < current;
        const isCurrent = index === current;
        return (
          <li
            key={step}
            aria-current={isCurrent ? 'step' : undefined}
            className={cn(
              'flex items-center gap-3 rounded-full py-2 pr-5 pl-2 font-bold',
              isCurrent ? 'bg-sun-soft text-sun-foreground' : 'bg-muted',
            )}
          >
            <span
              className={cn(
                'grid size-9 shrink-0 place-items-center rounded-full bg-background tabular-nums',
                isCurrent && 'bg-sun',
                isDone && 'bg-primary text-primary-foreground',
              )}
            >
              {isDone ? <CheckIcon role="img" aria-label="Done" className="size-5" /> : index + 1}
            </span>
            {step}
          </li>
        );
      })}
    </ol>
  );
}

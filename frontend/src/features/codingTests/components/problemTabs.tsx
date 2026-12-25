import { cn } from '@/lib/utils';

import type { SolvedProblem } from '../types';

type ProblemTabsProps = { problems: SolvedProblem[]; currentId: string; onOpen: (id: string) => void };

export function ProblemTabs({ problems, currentId, onOpen }: ProblemTabsProps) {
  return (
    <div
      role="group"
      aria-label="Choose a problem"
      className="grid grid-cols-[repeat(auto-fit,minmax(min(13.75rem,100%),1fr))] gap-3"
    >
      {problems.map(({ id, name, passedCount, checkCount }) => {
        const isCurrent = id === currentId;
        return (
          <button
            key={id}
            type="button"
            aria-pressed={isCurrent}
            onClick={() => onOpen(id)}
            className={cn(
              'flex min-w-0 flex-col items-start gap-1 rounded-xl border px-5 py-4.5 text-left transition-colors',
              isCurrent ? 'border-primary bg-primary text-primary-foreground' : 'bg-background hover:bg-muted',
            )}
          >
            <strong className="max-w-full break-words">{name}</strong>
            <span className="tabular-nums">
              {passedCount} of {checkCount} checks
            </span>
          </button>
        );
      })}
    </div>
  );
}

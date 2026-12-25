import { PlusIcon } from 'lucide-react';
import Link from 'next/link';

import { Initials } from '@/components/initials';
import { LineList } from '@/components/lineList';
import { Button } from '@/components/ui/button';

import type { ProblemSummary } from '../types';
import { ProblemLevelLabel } from './problemLevelLabel';

type TestProblemListProps = { problems: ProblemSummary[]; onChange: (ids: string[]) => void };

export function TestProblemList({ problems, onChange }: TestProblemListProps) {
  const ids = problems.map(({ id }) => id);
  const moveUp = (index: number) =>
    onChange([...ids.slice(0, index - 1), ids[index], ids[index - 1], ...ids.slice(index + 1)]);

  return (
    <section aria-labelledby="problems-title" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="problems-title">Problems, in order</h2>
        <Button variant="outline" nativeButton={false} render={<Link href="/templates/coding" />}>
          <PlusIcon aria-hidden />
          Add a problem
        </Button>
      </div>
      <LineList as="ol">
        {problems.map(({ id, name, level, minutes, checkCount }, index) => (
          <li key={id} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
            <div className="flex min-w-0 flex-[1_1_15rem] items-center gap-3">
              <Initials>{index + 1}</Initials>
              <div className="min-w-0">
                <h3 className="break-words">{name}</h3>
                <p className="flex flex-wrap items-center gap-x-3.5 text-muted-foreground tabular-nums">
                  <ProblemLevelLabel level={level} />
                  About {minutes} min, {checkCount} checks
                </p>
              </div>
            </div>
            <div className="flex flex-wrap gap-1">
              <Button
                type="button"
                variant="ghost"
                className="px-3"
                disabled={index === 0}
                onClick={() => moveUp(index)}
              >
                Move up<span className="sr-only"> {name}</span>
              </Button>
              <Button
                type="button"
                variant="ghost-destructive"
                className="px-3"
                disabled={problems.length === 1}
                onClick={() => onChange(ids.filter((item) => item !== id))}
              >
                Remove<span className="sr-only"> {name}</span>
              </Button>
            </div>
          </li>
        ))}
      </LineList>
    </section>
  );
}

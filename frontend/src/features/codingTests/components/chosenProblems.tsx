import { XIcon } from 'lucide-react';
import Link from 'next/link';

import { KeyValueList } from '@/components/keyValueList';
import { LineList } from '@/components/lineList';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';

import { levelDisplay } from '../problemLevels';
import type { ProblemSummary } from '../types';

type ChosenProblemsProps = { problems: ProblemSummary[]; onRemove: (id: string) => void };

export function ChosenProblems({ problems, onRemove }: ChosenProblemsProps) {
  return (
    <Panel tone="mint" aria-label="Your test">
      <h2>Your test</h2>
      {problems.length ? (
        <LineList as="ol">
          {problems.map(({ id, name, level, minutes, checkCount }) => (
            <li key={id} className="flex items-center justify-between gap-2">
              <div className="min-w-0">
                <strong className="break-words">{name}</strong>
                <p className="text-sm tabular-nums">
                  {levelDisplay[level].label}, {minutes} min, {checkCount} checks
                </p>
              </div>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label={`Remove ${name}`}
                onClick={() => onRemove(id)}
              >
                <XIcon aria-hidden />
              </Button>
            </li>
          ))}
        </LineList>
      ) : (
        <p>Nothing picked yet. Two or three problems suit a 45 minute test.</p>
      )}
      <div role="status">
        <KeyValueList
          items={[
            { label: 'Problems', value: problems.length },
            { label: 'Expected time', value: `${problems.reduce((sum, { minutes }) => sum + minutes, 0)} min` },
            { label: 'Checks', value: problems.reduce((sum, { checkCount }) => sum + checkCount, 0) },
          ]}
        />
      </div>
      {problems.length > 0 && (
        <Button className="w-full" nativeButton={false} render={<Link href="/templates/coding/test" />}>
          Set up the test
        </Button>
      )}
    </Panel>
  );
}

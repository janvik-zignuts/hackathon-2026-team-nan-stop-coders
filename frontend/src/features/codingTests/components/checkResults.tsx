'use client';

import { CheckIcon } from 'lucide-react';
import { useState } from 'react';

import { FilterPills } from '@/components/filterPills';
import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';

import type { SolvedProblem } from '../types';

type CheckResultsProps = {
  problem: Pick<SolvedProblem, 'checkCount' | 'passedCount' | 'failedChecks' | 'inputName'>;
  firstName: string;
};

export function CheckResults({ problem, firstName }: CheckResultsProps) {
  const { checkCount, passedCount, failedChecks, inputName } = problem;
  const [openNumber, setOpenNumber] = useState(String(failedChecks.at(0)?.checkNumber ?? ''));
  const open = failedChecks.find(({ checkNumber }) => String(checkNumber) === openNumber);

  return (
    <section aria-labelledby="results-title" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <h2 id="results-title">Checks</h2>
        <Badge variant={failedChecks.length ? 'warning' : 'success'}>
          {passedCount} of {checkCount} passed
        </Badge>
      </div>
      {open ? (
        <>
          <p className="text-muted-foreground">These did not pass. Choose one to see what happened.</p>
          <FilterPills
            label="Checks that did not pass"
            value={openNumber}
            onValueChange={setOpenNumber}
            options={failedChecks.map(({ checkNumber }) => ({
              value: String(checkNumber),
              label: `Check ${checkNumber}`,
            }))}
          />
          <div role="status">
            <dl className="grid gap-3 panel:grid-cols-[1.6fr_1fr_1fr]">
              <ResultValue label={inputName} value={open.input} />
              <ResultValue
                label={`${firstName}’s answer`}
                value={open.answer}
                className="bg-danger text-danger-foreground"
              />
              <ResultValue label="Expected" value={open.expected} />
            </dl>
          </div>
        </>
      ) : (
        <p className="flex items-start gap-3">
          <CheckIcon aria-hidden className="size-6 shrink-0 text-primary" />
          Every check passed, hidden ones too.
        </p>
      )}
    </section>
  );
}

function ResultValue({ label, value, className }: { label: string; value: string; className?: string }) {
  return (
    <div className={cn('min-w-0 rounded-lg bg-muted px-4 py-3', className)}>
      <dt className="text-sm font-bold">{label}</dt>
      <dd>
        <code className="font-mono text-[0.9375rem] break-words">{value}</code>
      </dd>
    </div>
  );
}

'use client';

import { CheckIcon, PlayIcon, XIcon } from 'lucide-react';
import { useId, useState, type ReactNode } from 'react';

import { PillButton } from '@/components/pillButton';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { cn } from '@/lib/utils';

import { errorText, runStatusLabels } from '../../display';
import { MAX_OWN_INPUT } from '../../schema';
import type { CodeTask, RunResult } from '../../types';
import type { CodeRuns } from '../../useCodeRuns';

type CodeTestsProps = {
  samples: CodeTask['sample_tests'];
  runs: CodeRuns;
  isLocked: boolean;
  onRunExamples: () => void;
  className?: string;
};

const OWN = 'own';

/** The examples of a work task with code, and a try with the candidate's own input. */
export function CodeTests({ samples, runs, isLocked, onRunExamples, className }: CodeTestsProps) {
  const id = useId();
  // Without examples there is only the own input.
  const [selected, setSelected] = useState<number | typeof OWN>(samples.length ? 0 : OWN);
  const { examples, own, waitsFor } = runs;
  const [ownInput, setOwnInput] = useState(own.input ?? '');
  const isOwn = selected === OWN;
  const shown = isOwn ? own : examples;
  const sample = isOwn ? undefined : samples[selected];
  const result = isOwn ? (own.input === ownInput ? own.data?.results[0] : undefined) : examples.data?.results[selected];
  const passed = examples.data?.results.filter((item) => item.passed).length ?? 0;
  const isAllPassed = examples.data?.status === 'done' && passed === samples.length;

  const summary = examples.isPending
    ? 'Running…'
    : !examples.data
      ? 'Not run yet'
      : examples.data.results.length
        ? `${passed} of ${samples.length} passed`
        : 'Did not run';

  return (
    <section aria-labelledby={`${id}-title`} className={cn('flex min-w-0 flex-col gap-4', className)}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <h2 id={`${id}-title`}>Tests</h2>
          {samples.length > 0 && (
            <Badge
              role="status"
              variant={!examples.data || examples.isPending ? 'secondary' : isAllPassed ? 'success' : 'warning'}
            >
              {summary}
            </Badge>
          )}
        </div>
        {samples.length > 0 && (
          <Button type="button" variant="outline" disabled={isLocked || !runs.canRun} onClick={onRunExamples}>
            <PlayIcon aria-hidden />
            {examples.isPending ? 'Running…' : 'Run tests'}
          </Button>
        )}
      </div>

      {waitsFor !== null && (
        <p role="status" className="text-muted-foreground">
          Problem {waitsFor} is still running. You can run this one after it.
        </p>
      )}

      <div role="group" aria-label="Choose a test" className="flex flex-wrap gap-2">
        {samples.map((_, index) => {
          const outcome = examples.data?.results[index];
          return (
            <PillButton key={index} pressed={selected === index} onClick={() => setSelected(index)}>
              {outcome && (outcome.passed ? <CheckIcon aria-hidden /> : <XIcon aria-hidden />)}
              Test {index + 1}
              {outcome && <span className="sr-only">{outcome.passed ? ', passed' : ', failed'}</span>}
            </PillButton>
          );
        })}
        <PillButton pressed={isOwn} onClick={() => setSelected(OWN)}>
          Own input
        </PillButton>
      </div>

      {isOwn && (
        <div className="flex flex-col gap-2">
          <Label htmlFor={`${id}-input`}>Your own input</Label>
          <Textarea
            id={`${id}-input`}
            rows={3}
            maxLength={MAX_OWN_INPUT}
            spellCheck={false}
            autoCapitalize="none"
            autoCorrect="off"
            disabled={isLocked}
            aria-describedby={`${id}-help`}
            className="font-mono text-[0.9375rem]"
            value={ownInput}
            onChange={(event) => setOwnInput(event.target.value)}
          />
          <p id={`${id}-help`} className="text-muted-foreground">
            Only to try your code. It does not count for your result.
          </p>
          <Button
            type="button"
            variant="outline"
            className="self-start"
            disabled={isLocked || !runs.canRun}
            onClick={() => runs.runOwn(ownInput)}
          >
            <PlayIcon aria-hidden />
            {own.isPending ? 'Running…' : 'Run with my input'}
          </Button>
        </div>
      )}

      {shown.error && (
        <p role="alert" className="rounded-lg bg-danger p-4 text-danger-foreground">
          {errorText(shown.error)}
        </p>
      )}
      {shown.data && <p role="status">{shown.data.message}</p>}
      {shown.data?.compile_error && <ErrorText label="Error" text={shown.data.compile_error} />}

      {(sample || result) && (
        <dl className="grid gap-3 panel:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)_minmax(0,1fr)]">
          {sample && <Box label="Input">{sample.input || '(empty)'}</Box>}
          <Box label="Your output" result={result}>
            {result ? result.output || '(nothing was printed)' : 'Run the tests to see'}
          </Box>
          {sample && <Box label="Expected">{sample.output || '(empty)'}</Box>}
        </dl>
      )}
      {result?.error && <ErrorText label="Error" text={result.error} />}
    </section>
  );
}

type BoxProps = { label: string; result?: RunResult['results'][number]; children: ReactNode };

function Box({ label, result, children }: BoxProps) {
  // The candidate's own input has no right answer, so it is never wrong either.
  const isBad = result && !result.passed && result.status !== 'finished';
  return (
    <div
      className={cn(
        'min-w-0 rounded-lg bg-muted px-4 py-3',
        result?.passed && 'bg-success text-success-foreground',
        isBad && 'bg-danger text-danger-foreground',
      )}
    >
      <dt className={cn('text-sm font-bold', !result?.passed && !isBad && 'text-muted-foreground')}>
        {label}
        {result && `: ${runStatusLabels[result.status]}`}
      </dt>
      <dd className="max-h-60 overflow-y-auto font-mono text-[0.9375rem] wrap-break-word whitespace-pre-wrap">
        {children}
      </dd>
    </div>
  );
}

function ErrorText({ label, text }: { label: string; text: string }) {
  return (
    <div className="min-w-0 rounded-lg bg-danger px-4 py-3 text-danger-foreground">
      <strong className="text-sm">{label}</strong>
      <pre className="max-h-60 overflow-auto font-mono text-[0.9375rem] wrap-break-word whitespace-pre-wrap">
        {text}
      </pre>
    </div>
  );
}

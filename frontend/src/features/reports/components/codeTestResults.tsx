import { Badge } from '@/components/ui/badge';

import { testStatusLabels } from '../display';
import type { ProblemResult } from '../types';

/** The hidden tests of one coding problem, which ran once after submitting. */
export function CodeTestResults({ result, hasCode }: { result: ProblemResult; hasCode: boolean }) {
  const { passed, total, compile_error, note, tests } = result;
  // Without hidden tests there is nothing to count.
  if (!total) return null;
  // The server counts a problem without code as 0. Code without any result was not tested, which is not a zero.
  const isTested = tests.length > 0 || !!compile_error || !hasCode;

  return (
    <div className="flex min-w-0 flex-col items-start gap-3">
      {isTested ? (
        <Badge variant={passed === total ? 'success' : 'warning'} className="tabular-nums">
          {passed} of {total} hidden tests passed
        </Badge>
      ) : (
        <p className="text-muted-foreground">There are no results of the hidden tests.</p>
      )}
      {compile_error && <Output label="The code could not be compiled" text={compile_error} />}
      {note && <p className="wrap-break-word">{note}</p>}
      {tests.length > 0 && (
        <details className="w-full min-w-0 rounded-lg border px-4 py-2">
          <summary className="flex min-h-11 cursor-pointer items-center font-bold">See each test</summary>
          <ol className="divide-y">
            {tests.map(({ number, status, input, expected, output, error }) => (
              <li key={number} className="flex min-w-0 flex-col gap-3 py-4">
                <div className="flex flex-wrap items-center gap-2">
                  <strong>Test {number}</strong>
                  <Badge variant={status === 'passed' ? 'success' : 'warning'}>{testStatusLabels[status]}</Badge>
                </div>
                <div className="grid gap-3 sm:grid-cols-3">
                  <Output label="Input" text={input} />
                  <Output label="Expected" text={expected} />
                  <Output label="Output" text={output} />
                </div>
                {error && <Output label="Error" text={error} />}
              </li>
            ))}
          </ol>
        </details>
      )}
    </div>
  );
}

function Output({ label, text }: { label: string; text: string }) {
  return (
    <div className="w-full min-w-0">
      <p className="text-sm font-bold text-muted-foreground">{label}</p>
      {/* Long lines scroll, so the keyboard has to reach it. */}
      <pre tabIndex={0} aria-label={label} className="max-h-60 overflow-auto rounded-lg bg-muted p-3 font-mono text-sm">
        {text || '(empty)'}
      </pre>
    </div>
  );
}

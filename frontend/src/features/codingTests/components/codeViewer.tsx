import type { ReactNode } from 'react';

import { cn } from '@/lib/utils';

import { tokenise, type CodeTokenKind } from '../tokenise';

const TOKEN_CLASSES: Record<CodeTokenKind, string | undefined> = {
  plain: undefined,
  comment: 'text-code-comment',
  string: 'text-code-string',
  keyword: 'text-code-keyword',
  number: 'text-code-string',
  function: 'text-code-function',
};

type CodeViewerProps = {
  /** Names the code for screen readers. */
  label: string;
  language: string;
  code: string;
  /** Lines to mark, starting at 1. */
  highlightedLines?: readonly number[];
  /** Right side of the bar above the code. */
  detail?: ReactNode;
};

/** Read-only code with line numbers. */
export function CodeViewer({ label, language, code, highlightedLines = [], detail }: CodeViewerProps) {
  return (
    <div className="min-w-0 overflow-hidden rounded-xl bg-code text-primary-foreground">
      <div className="flex min-h-13 flex-wrap items-center justify-between gap-x-4 gap-y-2 bg-code-header px-5 py-2">
        <span>{language}</span>
        {detail && <span className="tabular-nums">{detail}</span>}
      </div>
      <div
        role="region"
        aria-label={label}
        tabIndex={0}
        className="overflow-x-auto scheme-dark focus-visible:-outline-offset-2 focus-visible:outline-sun"
      >
        <pre className="w-max min-w-full py-4 font-mono text-[0.9375rem] leading-6">
          {code.split('\n').map((line, index) => {
            const isHighlighted = highlightedLines.includes(index + 1);
            return (
              // Lines have no identity of their own: the number is the key.
              <div key={index} className={cn('pr-6', isHighlighted && 'bg-primary-foreground/15')}>
                <span
                  aria-hidden
                  className="inline-block w-10 pr-3 text-right text-code-line select-none panel:w-14 panel:pr-5"
                >
                  {index + 1}
                </span>
                {isHighlighted && <span className="sr-only">Marked line: </span>}
                {tokenise(line).map(({ kind, text }, position) => (
                  <span key={position} className={TOKEN_CLASSES[kind]}>
                    {text}
                  </span>
                ))}
              </div>
            );
          })}
        </pre>
      </div>
    </div>
  );
}

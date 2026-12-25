'use client';

import { useState, type ReactNode } from 'react';

import { Illustration } from '@/components/illustration';
import { LineList } from '@/components/lineList';
import { Panel } from '@/components/panel';
import { SplitLayout } from '@/components/splitLayout';
import { Button } from '@/components/ui/button';

import type { SolvedProblem } from '../types';
import { CheckResults } from './checkResults';
import { CodeViewer } from './codeViewer';

function getLinesLabel(lines: number[]): string {
  return lines.length > 1 ? `Show lines ${lines[0]} to ${lines.at(-1)}` : `Show line ${lines[0]}`;
}

type SolvedProblemViewProps = {
  problem: SolvedProblem;
  firstName: string;
  language: string;
  /** Omit to hide the button. */
  onAddQuestion?: () => void;
  isAddingQuestion: boolean;
  /** The last panel of the side column. */
  aside?: ReactNode;
};

/** One problem of a coding report. Give it the problem's ID as key, so another problem starts fresh. */
export function SolvedProblemView({
  problem,
  firstName,
  language,
  onAddQuestion,
  isAddingQuestion,
  aside,
}: SolvedProblemViewProps) {
  // The note whose lines are marked in the code.
  const [openNote, setOpenNote] = useState<number | null>(0);
  const highlightedLines = openNote === null ? [] : problem.notes.at(openNote)?.lines;

  return (
    <SplitLayout className="lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
      <div className="flex min-w-0 flex-col gap-6">
        <section aria-labelledby="problem-title" className="flex min-w-0 flex-col gap-4">
          <div className="space-y-1">
            <h2 id="problem-title">{problem.name}</h2>
            <p>{problem.statement}</p>
          </div>
          <CodeViewer
            label={`${firstName}’s code`}
            language={language}
            code={problem.code}
            highlightedLines={highlightedLines}
            detail={`${problem.minutes} min, ${problem.runs} runs`}
          />
        </section>
        <CheckResults problem={problem} firstName={firstName} />
      </div>
      <aside className="flex min-w-0 flex-col gap-4">
        <Panel aria-labelledby="notes-title">
          <div className="flex items-center gap-3">
            <Illustration name="avatar-kabir" size={56} />
            <div>
              <h2 id="notes-title">What Kabir noticed</h2>
              <p className="text-muted-foreground">AI notes. You decide.</p>
            </div>
          </div>
          <LineList>
            {problem.notes.map(({ title, text, lines }, index) => (
              <li key={title} className="flex flex-col items-start gap-2">
                <div>
                  <strong>{title}</strong>
                  <p>{text}</p>
                </div>
                <Button
                  type="button"
                  variant="outline"
                  aria-pressed={index === openNote}
                  className="aria-pressed:border-primary aria-pressed:bg-secondary"
                  onClick={() => setOpenNote(index === openNote ? null : index)}
                >
                  {getLinesLabel(lines)}
                </Button>
              </li>
            ))}
          </LineList>
        </Panel>
        <Panel tone="sun" aria-labelledby="ask-title">
          <h2 id="ask-title">Ask about it</h2>
          <p className="font-bold">{problem.suggestedQuestion}</p>
          {onAddQuestion && (
            <Button
              type="button"
              className="self-start"
              disabled={problem.isQuestionAdded || isAddingQuestion}
              aria-busy={isAddingQuestion}
              onClick={onAddQuestion}
            >
              {problem.isQuestionAdded ? 'Added to the interview' : 'Add to the interview'}
            </Button>
          )}
          <p role="status" className="sr-only">
            {problem.isQuestionAdded && 'Question added to the interview'}
          </p>
        </Panel>
        {aside}
      </aside>
    </SplitLayout>
  );
}

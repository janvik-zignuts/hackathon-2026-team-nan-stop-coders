'use client';

import { useEffect } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { FilterPills } from '@/components/filterPills';
import { Badge } from '@/components/ui/badge';

import { useAnswers } from '../api/hooks/useAnswers';
import { groupLabels, toAnswerItems, type AnswerGroup, type AnswerItem } from '../answerItems';
import { CodeTestResults } from './codeTestResults';

export type AnswerFilter = AnswerGroup | 'all';

type AnswerListProps = {
  applicationId: string;
  skillNames: ReadonlyMap<string, string>;
  filter: AnswerFilter;
  onFilterChange: (filter: AnswerFilter) => void;
  /** The answer to move to. A new object moves there again. */
  target: { id: string } | null;
};

/** Mount it only when someone asks for the answers: reading them is written in the candidate's history. */
export function AnswerList({ applicationId, ...rest }: AnswerListProps) {
  const { data, error, refetch } = useAnswers(applicationId);
  return (
    <AsyncContent data={data} error={error} onRetry={() => void refetch()} loadingLabel="Loading the answers…">
      {(answers) => <Answers items={toAnswerItems(answers)} marksHidden={answers.marks_hidden} {...rest} />}
    </AsyncContent>
  );
}

type AnswersProps = Omit<AnswerListProps, 'applicationId'> & { items: AnswerItem[]; marksHidden: boolean };

function Answers({ items, marksHidden, skillNames, filter, onFilterChange, target }: AnswersProps) {
  useEffect(() => {
    const element = target && document.getElementById(target.id);
    element?.focus({ preventScroll: true });
    element?.scrollIntoView({ block: 'start' });
  }, [target]);

  if (!items.length) return <p className="text-muted-foreground">There are no answers yet.</p>;

  const groups = [...new Set(items.map(({ group }) => group))];
  const visible = items.filter(({ group }) => filter === 'all' || group === filter);
  return (
    <>
      {groups.length > 1 && (
        <FilterPills<AnswerFilter>
          label="Show answers to"
          className="print:hidden"
          options={[
            { value: 'all', label: 'Everyone' },
            ...groups.map((group) => ({ value: group, label: groupLabels[group] ?? 'Interviewer' })),
          ]}
          value={filter}
          onValueChange={onFilterChange}
        />
      )}
      <p role="status" className="text-muted-foreground">
        Showing {visible.length} of {items.length}
      </p>
      <ol className="divide-y">
        {visible.map((item) => (
          <li key={item.id} id={item.id} tabIndex={-1} className="flex scroll-mt-24 flex-col gap-3 py-6">
            <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
              <div>
                <strong>{groupLabels[item.group] ?? 'Interviewer'}</strong>
                <p className="text-muted-foreground">
                  {[
                    skillNames.has(item.skillId) && `Skill: ${skillNames.get(item.skillId)}`,
                    item.tryNumber && `Try ${item.tryNumber}, not used for the score`,
                  ]
                    .filter(Boolean)
                    .join('. ')}
                </p>
              </div>
              {!marksHidden && (
                <Badge variant="secondary" className="tabular-nums">
                  {item.score === null ? 'No mark' : `${item.score} of 100`}
                </Badge>
              )}
            </div>
            <h3 className="max-w-3xl text-lg wrap-break-word whitespace-pre-wrap">{item.question}</h3>
            {item.answers.map(({ question, text, isCode, title, result }, index) => (
              <div key={index} className="flex max-w-3xl flex-col gap-3">
                {question && <p className="wrap-break-word text-muted-foreground">Follow-up: {question}</p>}
                {title && <p className="font-bold wrap-anywhere">{title}</p>}
                {isCode && !text ? (
                  <p className="text-muted-foreground">No code was handed in for this problem.</p>
                ) : isCode ? (
                  // Long lines scroll, so the keyboard has to reach it.
                  <pre
                    tabIndex={0}
                    aria-label={title ? `Code, ${title}` : 'Code'}
                    className="max-h-96 overflow-auto rounded-lg bg-muted p-4 font-mono text-sm"
                  >
                    {text}
                  </pre>
                ) : (
                  <blockquote className="rounded-lg bg-muted px-4.5 py-3.5 wrap-break-word whitespace-pre-wrap">
                    {text}
                  </blockquote>
                )}
                {result && <CodeTestResults result={result} hasCode={!!text} />}
              </div>
            ))}
            {!item.answers.length && <p className="text-muted-foreground">{item.emptyText}</p>}
            {item.reason && <p className="max-w-3xl wrap-break-word">{item.reason}</p>}
          </li>
        ))}
      </ol>
    </>
  );
}

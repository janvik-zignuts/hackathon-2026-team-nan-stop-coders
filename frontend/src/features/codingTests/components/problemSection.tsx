'use client';

import { AsyncContent } from '@/components/asyncContent';
import { PageHeader } from '@/components/pageHeader';

import { useProblem } from '../api/hooks/useProblem';
import { useRunChecks } from '../api/hooks/useRunChecks';
import { useSaveProblem } from '../api/hooks/useSaveProblem';
import type { CodingProblem } from '../types';
import { ProblemForm } from './problemForm';

function getDescription({ name, usedInTests }: CodingProblem): string {
  if (!usedInTests) return `${name}. Not used in a test yet.`;
  return `${name}. Used in ${usedInTests} ${usedInTests === 1 ? 'test' : 'tests'}.`;
}

export function ProblemSection({ problemId }: { problemId: string }) {
  const { data, error, refetch } = useProblem(problemId);
  const runChecks = useRunChecks();
  const saveProblem = useSaveProblem();

  return (
    <>
      <PageHeader
        backLink={{ href: '/templates/coding', label: 'Back to coding problems' }}
        title="Edit a problem"
        description={data && getDescription(data)}
      />
      <AsyncContent data={data} error={error} onRetry={() => void refetch()} loadingLabel="Loading the problem…">
        {({ name, statement, level, topic, minutes, modelAnswer, checks, inputName, inputHint }) => (
          <ProblemForm
            isNew={false}
            inputName={inputName}
            inputHint={inputHint}
            defaultValues={{ name, statement, level, topic, minutes: String(minutes), modelAnswer, checks }}
            isRunning={runChecks.isPending}
            onRunChecks={(values) =>
              runChecks.mutateAsync({
                problemId,
                inputName,
                modelAnswer: values.modelAnswer,
                checks: values.checks,
              })
            }
            onSubmit={(input) => saveProblem.mutateAsync({ id: problemId, input })}
          />
        )}
      </AsyncContent>
    </>
  );
}

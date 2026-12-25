'use client';

import { AsyncContent } from '@/components/asyncContent';
import { Panel } from '@/components/panel';
import { SplitLayout } from '@/components/splitLayout';

import { useProblemFilters } from '../useProblemFilters';
import { useTestProblems } from '../useTestProblems';
import { ChosenProblems, ChosenProblemsSkeleton } from './chosenProblems';
import { ProblemLibrary, ProblemLibrarySkeleton } from './problemLibrary';

const FRESH_PROBLEMS_NOTE = (
  <Panel>
    <h2>Fresh for every candidate</h2>
    <p>These problems never appear in coding practice, so nobody has seen them before the test.</p>
  </Panel>
);

export function ProblemLibrarySection() {
  const { data, error, refetch, setProblemIds } = useTestProblems();
  const { filters, setFilters, reset } = useProblemFilters();

  return (
    <AsyncContent
      data={data}
      error={error}
      onRetry={refetch}
      loadingLabel="Loading coding problems…"
      skeleton={
        <SplitLayout className="lg:grid-cols-[minmax(0,2.3fr)_minmax(0,1fr)]">
          <ProblemLibrarySkeleton />
          <aside className="flex min-w-0 flex-col gap-4">
            <ChosenProblemsSkeleton />
            {FRESH_PROBLEMS_NOTE}
          </aside>
        </SplitLayout>
      }
    >
      {({ library, chosen, test: { problemIds } }) => {
        const toggle = (id: string) =>
          setProblemIds(problemIds.includes(id) ? problemIds.filter((item) => item !== id) : [...problemIds, id]);
        return (
          <SplitLayout className="lg:grid-cols-[minmax(0,2.3fr)_minmax(0,1fr)]">
            <ProblemLibrary
              problems={library}
              filters={filters}
              onFiltersChange={(patch) => void setFilters(patch)}
              onReset={() => void reset()}
              chosenIds={problemIds}
              onToggle={toggle}
            />
            <aside className="flex min-w-0 flex-col gap-4">
              <ChosenProblems problems={chosen} onRemove={toggle} />
              {FRESH_PROBLEMS_NOTE}
            </aside>
          </SplitLayout>
        );
      }}
    </AsyncContent>
  );
}

'use client';

import { ScaleIcon } from 'lucide-react';
import Link from 'next/link';
import { toast } from 'sonner';

import { AsyncContent } from '@/components/asyncContent';
import { BarList } from '@/components/barList';
import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { ScoreRing } from '@/components/scoreRing';
import { Button } from '@/components/ui/button';
import { formatDay } from '@/lib/formatDate';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useAddQuestion } from '../api/hooks/useAddQuestion';
import { useCodingReport } from '../api/hooks/useCodingReport';
import { useSaveNote } from '../api/hooks/useSaveNote';
import type { CodingReport } from '../types';
import { useOpenProblem } from '../useOpenProblem';
import { ProblemTabs } from './problemTabs';
import { SolvedProblemView } from './solvedProblemView';
import { TeamNoteForm } from './teamNoteForm';

const backLink = { href: '/candidates', label: 'Back to candidates' };

export function CodingReportSection({ candidateId }: { candidateId: string }) {
  const { data, error, refetch } = useCodingReport(candidateId);
  if (data) return <CodingReportView report={data} />;

  return (
    <>
      <PageHeader backLink={backLink} title="Coding test" />
      <AsyncContent data={data} error={error} onRetry={() => void refetch()} loadingLabel="Loading the coding test…">
        {() => (
          <EmptyState
            title="No coding test yet"
            description="The code shows up here after this candidate finishes a coding test."
            actions={
              <Button variant="outline" nativeButton={false} render={<Link href={`/candidates/${candidateId}`} />}>
                Open profile
              </Button>
            }
          />
        )}
      </AsyncContent>
    </>
  );
}

function CodingReportView({ report }: { report: CodingReport }) {
  const { candidateId, name, problems, results } = report;
  const { problemId, openProblem } = useOpenProblem();
  const addQuestion = useAddQuestion();
  const saveNote = useSaveNote();
  const canReview = usePermissions().can('reports.decide');

  const firstName = name.split(' ')[0];
  const passed = problems.reduce((sum, { passedCount }) => sum + passedCount, 0);
  const total = problems.reduce((sum, { checkCount }) => sum + checkCount, 0);
  // Opens on the first problem with something to look at.
  const problem =
    problems.find(({ id }) => id === problemId) ??
    problems.find(({ failedChecks }) => failedChecks.length > 0) ??
    problems.at(0);

  return (
    <>
      <PageHeader
        backLink={backLink}
        title={`${name}, coding test`}
        description={`${report.testName}, ${formatDay(report.takenAt)}. ${report.minutesUsed} of ${report.limitMinutes} min, in ${report.language}.`}
        actions={
          <Button variant="outline" nativeButton={false} render={<Link href={`/reports/${candidateId}`} />}>
            Open full report
          </Button>
        }
      />
      <Panel tone="mint" className="flex-row flex-wrap items-center gap-6">
        <ScoreRing
          percent={total ? Math.round((passed / total) * 100) : 0}
          value={passed}
          caption={`of ${total} checks`}
          label={`${passed} of ${total} checks passed`}
          size={132}
        />
        <div className="flex min-w-0 flex-[1_1_15rem] flex-col gap-2">
          <h2 className="md:text-[1.75rem]">{report.headline}</h2>
          <p className="text-lg">{report.summary}</p>
        </div>
      </Panel>

      {problem && (
        <>
          <ProblemTabs problems={problems} currentId={problem.id} onOpen={(id) => void openProblem(id)} />
          <SolvedProblemView
            key={problem.id}
            problem={problem}
            firstName={firstName}
            language={report.language}
            isAddingQuestion={addQuestion.isPending}
            onAddQuestion={
              canReview
                ? () =>
                    addQuestion.mutate(
                      { candidateId, problemId: problem.id },
                      { onError: (error) => toast.error(error.message) },
                    )
                : undefined
            }
            aside={
              canReview && (
                <Panel aria-labelledby="note-title">
                  <h2 id="note-title">Your note</h2>
                  <TeamNoteForm
                    savedNote={report.teamNote}
                    isSaving={saveNote.isPending}
                    onSave={(note) => saveNote.mutateAsync({ candidateId, note })}
                    savedMessage={`Note saved to ${firstName}’s report.`}
                  />
                </Panel>
              )
            }
          />
        </>
      )}

      <section aria-labelledby="everyone-title" className="flex flex-col gap-4">
        <div>
          <h2 id="everyone-title">Everyone who took this test</h2>
          <p className="text-muted-foreground">Same problems, same time limit.</p>
        </div>
        <BarList
          className="max-w-190 [&>li]:grid-cols-[6.5rem_minmax(0,1fr)_4.5rem] panel:[&>li]:grid-cols-[8.75rem_minmax(0,1fr)_4.5rem]"
          items={results.map((result) => ({
            key: result.candidateId,
            label: result.name,
            percent: (result.passedCount / result.checkCount) * 100,
            value: `${result.passedCount} of ${result.checkCount}`,
            barLabel: `${result.name}, checks passed`,
          }))}
        />
        <Button variant="outline" className="self-start" nativeButton={false} render={<Link href="/compare" />}>
          <ScaleIcon aria-hidden />
          Compare candidates
        </Button>
      </section>
    </>
  );
}

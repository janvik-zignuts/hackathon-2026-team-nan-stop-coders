import { UsersIcon } from 'lucide-react';
import Link from 'next/link';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { Initials } from '@/components/initials';
import { PageHeader } from '@/components/pageHeader';
import { Panel, type PanelTone } from '@/components/panel';
import { ProgressBar } from '@/components/progressBar';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';

import type { Comparison } from '../types';

type Point = Comparison['points'][number];

const TONES: PanelTone[] = ['mint', 'sun', 'coral'];

/** True only when nobody shares the best score. */
function isOnlyHighest({ scores }: Point, candidateId: string): boolean {
  const best = Math.max(...Object.values(scores));
  return scores[candidateId] === best && Object.values(scores).filter((score) => score === best).length === 1;
}

export function ComparisonView({ comparison: { jobTitle, people, points } }: { comparison: Comparison }) {
  const ranked = [...people].sort((a, b) => b.score - a.score);

  const columns: DataTableColumn<Point>[] = [
    {
      key: 'point',
      header: 'Scoring point',
      width: '22%',
      cell: ({ name, weight }) => (weight ? `${name}, ${weight}% weight` : name),
    },
    ...ranked.map(({ candidateId, name }) => ({
      key: candidateId,
      header: name,
      width: `${57 / ranked.length}%`,
      cell: (point: Point) => {
        const score = point.scores[candidateId];
        if (score === undefined) return 'Not scored';
        return (
          <div className="flex w-full flex-col gap-2 max-panel:max-w-44">
            <span className="tabular-nums">
              <strong className="text-lg">{score}</strong> of {point.outOf}{' '}
              {isOnlyHighest(point, candidateId) && <Badge variant="success">Highest</Badge>}
            </span>
            <ProgressBar value={(score / point.outOf) * 100} label={`${name} score`} />
          </div>
        );
      },
    })),
    {
      key: 'reason',
      header: 'Why they differ',
      width: '21%',
      cell: ({ reason }) => <span className="max-panel:text-right">{reason}</span>,
    },
  ];

  return (
    <>
      <PageHeader
        title="Compare candidates"
        description={`${jobTitle}. The same questions and scoring points for everyone.`}
        actions={
          <Button variant="outline" nativeButton={false} render={<Link href="/candidates?status=completed" />}>
            <UsersIcon aria-hidden />
            Change people
          </Button>
        }
      />
      {ranked.length ? (
        <>
          <section aria-labelledby="ranked-title" className="flex flex-col gap-4">
            <h2 id="ranked-title">Ranked by overall score</h2>
            <ol className="grid grid-cols-[repeat(auto-fit,minmax(min(18.75rem,100%),1fr))] gap-4">
              {ranked.map(({ candidateId, name, score, summary }, index) => (
                <li key={candidateId}>
                  <Panel as="article" tone={TONES[index % TONES.length]} className="h-full">
                    <div className="flex items-center gap-3">
                      <Initials className="bg-background text-foreground">{index + 1}</Initials>
                      <h3 className="min-w-0 break-words">{name}</h3>
                    </div>
                    <p className="text-[2.5rem] leading-[1.05] font-extrabold tracking-[-0.02em] tabular-nums">
                      {score} <span className="text-lg">of 100</span>
                    </p>
                    <p>{summary}</p>
                    <Button
                      variant="outline"
                      className="mt-auto self-start"
                      nativeButton={false}
                      render={<Link href={`/reports/${encodeURIComponent(candidateId)}`} />}
                    >
                      Open report<span className="sr-only"> for {name}</span>
                    </Button>
                  </Panel>
                </li>
              ))}
            </ol>
          </section>
          <section aria-labelledby="side-title" className="flex flex-col gap-4">
            <h2 id="side-title">Side by side</h2>
            <DataTable
              label="Scores side by side"
              columns={columns}
              rows={points}
              getKey={({ name }) => name}
              minWidthClassName="panel:min-w-[60rem]"
            />
          </section>
          <Panel as="div" tone="muted">
            <p>
              <strong>The ranking is a starting point.</strong> A person at your organisation makes the final decision.
            </p>
          </Panel>
        </>
      ) : (
        <EmptyState
          title="Nobody to compare yet"
          description="Candidates show up here once their interview is scored."
        />
      )}
    </>
  );
}

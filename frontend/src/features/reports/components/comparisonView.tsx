import type { ReactNode } from 'react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { Note } from '@/components/note';
import { TextLink } from '@/components/textLink';
import { Badge } from '@/components/ui/badge';
import { labelOf } from '@/lib/labelOf';
import { stepLabels } from '@/lib/roundKind';

import { confidenceLabels, getComparedStage } from '../display';
import type { ComparedCandidate, Comparison } from '../types';

const countOf = (count: number, one: string, many = `${one}s`) => `${count} ${count === 1 ? one : many}`;

type Row = { id: string; title: string; note?: string; cell: (candidate: ComparedCandidate) => ReactNode };

/** People stay in the order they were chosen: the API ranks nobody, and neither does this page. */
export function ComparisonView({ comparison }: { comparison: Comparison }) {
  const { candidates } = comparison;
  const columns: DataTableColumn<Row>[] = [
    {
      id: 'point',
      header: 'What we compare',
      isRowHeader: true,
      cell: ({ title, note }) => (
        <span className="block min-w-36 wrap-anywhere">
          {title}
          {note && <span className="block font-normal text-muted-foreground">{note}</span>}
        </span>
      ),
    },
    ...candidates.map((candidate) => ({
      id: candidate.application.id,
      header: candidate.application.name || 'Deleted candidate',
      cell: (row: Row) => <div className="min-w-44 align-top whitespace-normal">{row.cell(candidate)}</div>,
    })),
  ];

  return (
    <>
      <DataTable
        caption="Scores and skills of each candidate"
        columns={columns}
        data={toRows(comparison)}
        getRowId={({ id }) => id}
        stackWhenNarrow
        emptyState={<EmptyState title="Nothing to compare yet" />}
      />
      <Note>The scores are a starting point. A person in your team makes the final decision.</Note>
    </>
  );
}

const Missing = ({ children }: { children: ReactNode }) => <span className="text-muted-foreground">{children}</span>;

function toRows({ steps, skills }: Comparison): Row[] {
  return [
    {
      id: 'status',
      title: 'Status',
      cell: ({ application }) => {
        const { label, variant } = getComparedStage(application);
        return <Badge variant={variant}>{label}</Badge>;
      },
    },
    {
      id: 'total',
      title: 'Overall score',
      cell: ({ application: { score } }) =>
        score && score.total !== null ? <strong>{score.total} of 100</strong> : <Missing>No score yet</Missing>,
    },
    {
      id: 'recommendation',
      title: 'What AI recommends',
      cell: ({ recommendation }) =>
        recommendation ? (
          <>
            <strong>{recommendation.label_text}</strong>
            <span className="block text-sm">
              {confidenceLabels[recommendation.confidence]}. {recommendation.note}
              {recommendation.is_outdated && ' A mark or a step changed after this.'}
            </span>
          </>
        ) : (
          <Missing>Nothing yet</Missing>
        ),
    },
    ...steps.map(({ step_id, kind, name, weight, pass_mark }) => ({
      id: step_id,
      title: name || labelOf(stepLabels, kind),
      note: `Counts for ${weight}%`,
      cell: ({ application }: ComparedCandidate) => {
        const step = application.score?.steps.find((item) => item.step_id === step_id);
        if (!step) return <Missing>{application.score ? 'Left out' : 'Hidden'}</Missing>;
        if (step.not_asked > 0) return `${countOf(step.not_asked, 'question')}: not asked, the time ran out`;
        if (step.score === null) return <Missing>No score yet</Missing>;
        return (
          <>
            <strong className="tabular-nums">{step.score} of 100</strong>
            {step.below_pass_mark && <span className="block text-sm">Pass mark {pass_mark}</span>}
          </>
        );
      },
    })),
    ...skills.map(({ skill_id, name, weight }) => ({
      id: skill_id,
      title: name,
      note: `Skill, counts for ${weight}%`,
      cell: (candidate: ComparedCandidate) => {
        const skill = candidate.skills.find((item) => item.skill_id === skill_id);
        const rating = candidate.ratings.find((item) => item.skill_id === skill_id);
        return (
          <div className="flex flex-col gap-1">
            {skill && skill.score !== null ? (
              <strong className="tabular-nums">{skill.score} of 100</strong>
            ) : (
              <Missing>No score yet</Missing>
            )}
            {rating && (
              <span className="text-sm">
                Your team: {rating.average.toFixed(1)} of 5, from {countOf(rating.people, 'person', 'people')}
              </span>
            )}
            {skill?.quote && <q className="text-sm wrap-anywhere">{skill.quote}</q>}
          </div>
        );
      },
    })),
    {
      id: 'resume',
      title: 'Resume match',
      note: 'Not part of the score',
      cell: ({ application: { resume_match_score } }) =>
        resume_match_score === null ? <Missing>No match yet</Missing> : `${resume_match_score}%`,
    },
    {
      id: 'experience',
      title: 'Experience',
      cell: ({ experience_years }) =>
        experience_years === null ? <Missing>Not given</Missing> : countOf(experience_years, 'year'),
    },
    { id: 'city', title: 'City', cell: ({ location }) => location || <Missing>Not given</Missing> },
    {
      id: 'report',
      title: 'Report',
      cell: ({ application: { id, name } }) => (
        <TextLink href={`/reports/${encodeURIComponent(id)}`}>
          Open report<span className="sr-only"> of {name}</span>
        </TextLink>
      ),
    },
  ];
}

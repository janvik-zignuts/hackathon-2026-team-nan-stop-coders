'use client';

import { UsersIcon } from 'lucide-react';

import { AsyncContent } from '@/components/asyncContent';
import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { LineList } from '@/components/lineList';
import { Panel } from '@/components/panel';
import { FormSkeleton } from '@/components/skeletons';
import { formatRecent } from '@/lib/formatDate';

import { useRatings } from '../api/hooks/useRatings';
import { formatLevel } from '../labels';
import type { Ratings, Report } from '../types';
import { NotesPanel } from './notesPanel';
import { RatingsForm } from './ratingsForm';

export function TeamTab({ report }: { report: Report }) {
  const { data, error, refetch } = useRatings(report.id);
  return (
    <div className="flex flex-col gap-6">
      <AsyncContent
        data={data}
        error={error}
        onRetry={() => void refetch()}
        loadingLabel="Loading the ratings…"
        skeleton={
          <Panel as="div">
            <FormSkeleton fields={4} />
          </Panel>
        }
      >
        {(ratings) => (
          <>
            {ratings.can_rate && (
              <Panel aria-labelledby="rate-title">
                <h2 id="rate-title">Your ratings</h2>
                <p>
                  How well did the answers show each skill?
                  {ratings.marks_hidden && ' Rate first, then you see the AI scores and what your team thinks.'}
                </p>
                <RatingsForm applicationId={report.id} skills={ratings.skills} />
              </Panel>
            )}
            {/* Somebody who has to rate first is not shown an empty comparison. */}
            {!ratings.marks_hidden && <RatingsComparison ratings={ratings} />}
            {ratings.marks_hidden && !ratings.can_rate && (
              <EmptyState
                icon={<UsersIcon />}
                title="You cannot rate yet"
                description="You can rate after the candidate finishes a step, while nobody has decided."
              />
            )}
          </>
        )}
      </AsyncContent>
      <NotesPanel report={report} />
    </div>
  );
}

type SkillRow = Ratings['skills'][number];

function RatingsComparison({ ratings: { skills, people } }: { ratings: Ratings }) {
  const columns: DataTableColumn<SkillRow>[] = [
    { id: 'skill', header: 'Skill', isRowHeader: true, cell: ({ name }) => name },
    {
      id: 'ai',
      header: 'AI score',
      cell: ({ ai_level, ai_score }) =>
        ai_level === null ? 'No score' : `${formatLevel(ai_level)} (${ai_score} of 100)`,
    },
    ...people.map(({ user_id, name, ratings }) => ({
      id: user_id,
      header: name ?? 'Former teammate',
      cell: ({ skill_id }: SkillRow) => {
        const rating = ratings.find((item) => item.skill_id === skill_id);
        return rating ? formatLevel(rating.value) : '—';
      },
    })),
  ];
  const withNotes = people
    .map((person) => ({ ...person, notes: person.ratings.filter(({ note }) => note) }))
    .filter(({ notes }) => notes.length);
  const getSkillName = (skillId: string) => skills.find(({ skill_id }) => skill_id === skillId)?.name;

  return (
    <section aria-labelledby="compare-title" className="flex flex-col gap-4">
      <div>
        <h2 id="compare-title">Your team and the AI</h2>
        <p className="text-muted-foreground">
          {people.length
            ? 'From 1, not shown, to 5, strong. Look closer where the two differ.'
            : 'Nobody in your team has rated yet. The people assigned to the campaign can.'}
        </p>
      </div>
      <DataTable
        caption="Ratings of the team beside the AI score"
        columns={columns}
        data={skills}
        getRowId={({ skill_id }) => skill_id}
        stackWhenNarrow
        emptyState={<EmptyState icon={<UsersIcon />} title="No skills to rate" />}
      />
      {withNotes.map(({ user_id, name, rated_at, notes }) => (
        <Panel key={user_id} as="article">
          <h3>
            Why {name ?? 'a former teammate'} rated so{' '}
            <span className="font-normal text-muted-foreground">{formatRecent(rated_at)}</span>
          </h3>
          <LineList>
            {notes.map(({ skill_id, value, note }) => (
              <li key={skill_id} className="wrap-anywhere">
                <strong>
                  {getSkillName(skill_id)}, {value} of 5:{' '}
                </strong>
                {note}
              </li>
            ))}
          </LineList>
        </Panel>
      ))}
    </section>
  );
}

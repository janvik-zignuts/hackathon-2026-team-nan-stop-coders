'use client';

import { FileQuestionIcon } from 'lucide-react';
import { useQueryStates } from 'nuqs';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { Modal } from '@/components/modal';
import { Note } from '@/components/note';
import { Panel } from '@/components/panel';
import { PanelSkeleton, PillsSkeleton } from '@/components/skeletons';
import { formatRecent } from '@/lib/formatDate';
import { notify } from '@/lib/notify';

import { useAnswers } from '../api/hooks/useAnswers';
import { ASKED_BY, ATTEMPT_STATES, NOT_ASKED, STEP_NAMES } from '../labels';
import { isDecided } from '../rules';
import { reportSearchParams } from '../searchParams';
import type { AttemptAnswers, Mark, Report } from '../types';
import { InterviewTurnCard, TestAnswerCard } from './answerCards';
import { MarkForm } from './markForm';

export function AnswersTab({ report }: { report: Report }) {
  const { data, error, refetch } = useAnswers(report.id);
  const [{ try: chosenId, answer: targetId }, setParams] = useQueryStates(reportSearchParams);
  const [mark, setMark] = useState<Mark | null>(null);

  const skillNames = new Map(report.skills.map(({ skill_id, name }) => [skill_id, name]));
  const onChangeMark = report.allowed.can_change_marks && !isDecided(report) ? setMark : undefined;

  return (
    <AsyncContent
      data={data}
      error={error}
      onRetry={() => void refetch()}
      loadingLabel="Loading the answers…"
      skeleton={
        <>
          <PillsSkeleton count={2} />
          <PanelSkeleton rows={4} />
          <PanelSkeleton rows={4} />
        </>
      }
    >
      {({ attempts, marks_hidden }) => {
        if (!attempts.length) {
          return (
            <EmptyState
              icon={<FileQuestionIcon />}
              title="No answers yet"
              description="They show here when the candidate starts a step."
            />
          );
        }
        const current = attempts.find(({ attempt }) => attempt.id === chosenId) ?? getFirstShown(attempts);
        const { attempt, test_answers, turns, skills_not_reached, not_asked } = current;
        return (
          <div className="flex flex-col gap-6">
            {attempts.length > 1 && (
              <FilterPills
                label="Choose a step"
                options={attempts.map(({ attempt: { id, step_kind, number } }) => ({
                  value: id,
                  label: `${STEP_NAMES[step_kind]}${number > 1 ? `, try ${number}` : ''}`,
                }))}
                value={attempt.id}
                onValueChange={(id) => void setParams({ try: id, answer: null }, { history: 'replace' })}
              />
            )}
            <div>
              <h2>{STEP_NAMES[attempt.step_kind]}</h2>
              <p className="text-muted-foreground">
                {ATTEMPT_STATES[attempt.state]}. Started {formatRecent(attempt.started_at)}.
                {attempt.state === 'submitted' && !attempt.counted && ' A later try counts instead of this one.'}
              </p>
            </div>
            {marks_hidden && <Note>Rate first on the Team tab, then you see the marks.</Note>}
            {skills_not_reached.length > 0 && (
              <Note>No answer about: {skills_not_reached.map(({ name }) => name).join(', ')}.</Note>
            )}
            {test_answers.length || turns.length ? (
              <ol className="flex flex-col gap-4">
                {test_answers.map((answer, index) => (
                  <TestAnswerCard
                    key={answer.question_id}
                    answer={answer}
                    isTarget={answer.question_id === targetId}
                    number={index + 1}
                    skill={skillNames.get(answer.skill_id)}
                    onChangeMark={onChangeMark}
                  />
                ))}
                {turns
                  .filter(({ kind, parent_id }) => kind !== 'follow_up' || !parent_id)
                  .map((turn, index) => {
                    const followUps = turns.filter(
                      ({ kind, parent_id }) => kind === 'follow_up' && parent_id === turn.id,
                    );
                    return (
                      <InterviewTurnCard
                        key={turn.id}
                        turn={turn}
                        followUps={followUps}
                        isTarget={!!targetId && [turn, ...followUps].some(({ id }) => id === targetId)}
                        number={index + 1}
                        skill={skillNames.get(turn.skill_id)}
                        onChangeMark={onChangeMark}
                      />
                    );
                  })}
              </ol>
            ) : (
              <EmptyState icon={<FileQuestionIcon />} title="No answers in this try" />
            )}
            {not_asked.length > 0 && (
              <Panel tone="muted" aria-labelledby="not-asked-title">
                <h3 id="not-asked-title">{NOT_ASKED}</h3>
                <p>These questions do not count as a zero.</p>
                <ul className="flex flex-col gap-3">
                  {not_asked.map(({ question_id, skill_id, asked_by, body }) => (
                    <li key={question_id}>
                      <p className="font-bold wrap-anywhere whitespace-pre-line">{body}</p>
                      <p className="text-muted-foreground">
                        {[skillNames.get(skill_id), ASKED_BY[asked_by]].filter(Boolean).join('. ')}
                      </p>
                    </li>
                  ))}
                </ul>
              </Panel>
            )}
            <Modal
              open={!!mark}
              onOpenChange={(open) => !open && setMark(null)}
              title={mark?.score === null ? 'Add a mark' : 'Change the mark'}
              description="The score of the candidate is worked out again."
            >
              {mark && (
                <MarkForm
                  applicationId={report.id}
                  mark={mark}
                  onDone={() => {
                    notify.success('Mark saved.');
                    setMark(null);
                  }}
                />
              )}
            </Modal>
          </div>
        );
      }}
    </AsyncContent>
  );
}

/** The first one that still needs a mark. Otherwise the first that counts. */
function getFirstShown(attempts: AttemptAnswers[]): AttemptAnswers {
  const needsMark = ({ attempt, test_answers, turns }: AttemptAnswers) =>
    attempt.counted && [...test_answers, ...turns].some(({ mark }) => mark && mark.score === null);
  return attempts.find(needsMark) ?? attempts.find(({ attempt }) => attempt.counted) ?? attempts[0];
}

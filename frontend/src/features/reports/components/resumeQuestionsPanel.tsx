'use client';

import { PencilIcon, Trash2Icon } from 'lucide-react';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { ConfirmDialog } from '@/components/confirmDialog';
import { LineList } from '@/components/lineList';
import { Modal } from '@/components/modal';
import { Panel } from '@/components/panel';
import { RowMenu, RowMenuItem } from '@/components/rowActions';
import { PanelSkeleton } from '@/components/skeletons';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';
import { notify } from '@/lib/notify';

import { usePrepareResumeQuestions } from '../api/hooks/usePrepareResumeQuestions';
import { useRemoveResumeQuestion } from '../api/hooks/useRemoveResumeQuestion';
import { useResumeQuestions } from '../api/hooks/useResumeQuestions';
import { ASKED_BY, countOf } from '../labels';
import { isWorking } from '../rules';
import type { ResumeQuestion, ResumeQuestions } from '../types';
import { ResumeQuestionForm } from './resumeQuestionForm';

function getStatusText({ status, items, job, must_ask, planned }: ResumeQuestions): string {
  switch (status) {
    case 'off':
      return 'This interview has no questions about the resume.';
    case 'no_resume':
      return 'There is no resume to ask about, so only the questions that everyone gets are asked.';
    case 'not_started':
      return 'AI prepares them when the interview time is set.';
    case 'preparing':
      return isWorking(job)
        ? 'AI is preparing the questions. They show here when they are ready.'
        : 'This takes longer than usual. Come back later to see the questions.';
    case 'failed':
      return 'AI could not prepare the questions.';
    case 'ready':
      return items.length
        ? `Asked on top of the ${countOf(must_ask, 'question')} that everyone gets. There is time for ${planned} about the resume.`
        : 'The resume says too little about the skills, so there is nothing extra to ask.';
  }
}

/** What the interview asks about this person's own resume. Mount it only for people with `candidates.update`. */
export function ResumeQuestionsPanel({ applicationId }: { applicationId: string }) {
  const { data, error, refetch } = useResumeQuestions(applicationId);
  const prepare = usePrepareResumeQuestions(applicationId);
  const remove = useRemoveResumeQuestion(applicationId);
  const [editing, setEditing] = useState<ResumeQuestion | null>(null);
  const [removing, setRemoving] = useState<ResumeQuestion | null>(null);
  const [asksToReplace, setAsksToReplace] = useState(false);

  const prepareAgain = (replaceEdits: boolean) =>
    prepare.mutate(replaceEdits, {
      onSuccess: () => setAsksToReplace(false),
      onError: (failure) => {
        if (!replaceEdits && failure instanceof ApiError && failure.data.needs_confirmation) {
          setAsksToReplace(true);
          return;
        }
        setAsksToReplace(false);
        notify.danger(failure.message);
      },
    });

  return (
    <AsyncContent
      data={data}
      error={error}
      onRetry={() => void refetch()}
      loadingLabel="Loading the questions about the resume…"
      skeleton={<PanelSkeleton rows={3} />}
    >
      {(questions) => (
        <Panel aria-labelledby="resume-questions-title">
          <h2 id="resume-questions-title">Questions about the resume</h2>
          <p role="status">{getStatusText(questions)}</p>
          {!questions.can_edit && questions.items.length > 0 && (
            <p>The interview has started, so they cannot change any more.</p>
          )}
          {questions.status === 'ready' && questions.items.length > 0 && (
            <LineList as="ol">
              {questions.items.map((question, index) => (
                <li key={question.id} className="flex items-start gap-3">
                  <div className="flex min-w-0 flex-1 flex-col gap-1">
                    <h3 className="wrap-anywhere whitespace-pre-line">{question.body}</h3>
                    <p className="text-muted-foreground">
                      {ASKED_BY[question.asked_by]}
                      {question.edited_at && '. Changed by your team'}
                    </p>
                    {question.resume_quote && (
                      <p className="wrap-anywhere">The resume says: “{question.resume_quote}”</p>
                    )}
                    <p className="wrap-anywhere">Follow-up: {question.follow_up}</p>
                    {question.expected_points.length > 0 && (
                      <details>
                        <summary className="cursor-pointer py-2 font-bold text-primary">What a good answer has</summary>
                        <ul className="list-disc space-y-1 pl-6">
                          {question.expected_points.map((point) => (
                            <li key={point} className="wrap-anywhere">
                              {point}
                            </li>
                          ))}
                        </ul>
                      </details>
                    )}
                  </div>
                  {questions.can_edit && (
                    <RowMenu label={`Actions for question ${index + 1}`}>
                      <RowMenuItem icon={<PencilIcon />} onClick={() => setEditing(question)}>
                        Edit
                      </RowMenuItem>
                      <RowMenuItem icon={<Trash2Icon />} isDanger onClick={() => setRemoving(question)}>
                        Remove
                      </RowMenuItem>
                    </RowMenu>
                  )}
                </li>
              ))}
            </LineList>
          )}
          {questions.can_edit && (questions.status === 'ready' || questions.status === 'failed') && (
            <Button
              type="button"
              variant="outline"
              className="self-start"
              disabled={prepare.isPending}
              aria-busy={prepare.isPending}
              onClick={() => prepareAgain(false)}
            >
              {prepare.isPending ? 'Asking AI…' : questions.status === 'failed' ? 'Try again' : 'Prepare again'}
            </Button>
          )}

          <Modal
            open={!!editing}
            onOpenChange={(open) => !open && setEditing(null)}
            title="Edit the question"
            description="Do not ask about anything personal, such as age, family, religion or health."
            size="lg"
          >
            {editing && (
              <ResumeQuestionForm
                applicationId={applicationId}
                question={editing}
                onDone={() => {
                  notify.success('Question saved.');
                  setEditing(null);
                }}
              />
            )}
          </Modal>
          <ConfirmDialog
            open={!!removing}
            onOpenChange={(open) => !open && setRemoving(null)}
            title="Remove this question?"
            description="The interview will not ask it. The questions that everyone gets stay."
            confirmLabel="Remove"
            isConfirming={remove.isPending}
            onConfirm={() =>
              removing &&
              remove.mutate(removing.id, {
                onSuccess: () => notify.success('Question removed.'),
                onError: ({ message }) => notify.danger(message),
                onSettled: () => setRemoving(null),
              })
            }
          />
          <ConfirmDialog
            open={asksToReplace}
            onOpenChange={setAsksToReplace}
            title="Replace the changes of your team?"
            description="Someone in your team changed a question. New questions replace all of them, and the changes are lost."
            confirmLabel="Replace them"
            isConfirming={prepare.isPending}
            onConfirm={() => prepareAgain(true)}
          />
        </Panel>
      )}
    </AsyncContent>
  );
}

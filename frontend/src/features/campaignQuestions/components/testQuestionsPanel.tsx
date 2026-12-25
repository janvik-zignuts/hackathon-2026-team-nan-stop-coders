'use client';

import { CheckCheckIcon, LibraryIcon, ListChecksIcon, PlusIcon } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { EmptyState } from '@/components/emptyState';
import { Modal } from '@/components/modal';
import { Note } from '@/components/note';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';
import { useFlip } from '@/lib/motion/useFlip';
import { notify } from '@/lib/notify';

import { useApproveTestQuestion } from '../api/hooks/useApproveTestQuestion';
import { useApproveTestQuestions } from '../api/hooks/useApproveTestQuestions';
import { useOrderTestQuestions } from '../api/hooks/useOrderTestQuestions';
import { useRemoveTestQuestion } from '../api/hooks/useRemoveTestQuestion';
import { useSaveQuestion } from '../api/hooks/useSaveQuestion';
import { countOf } from '../labels';
import { MAX_QUESTIONS } from '../limits';
import type { JobSkill, QuestionRound, TestQuestion } from '../types';
import { AddSavedQuestions } from './addSavedQuestions';
import { DraftCard, ReadyCard } from './testQuestionCard';
import { ReplaceQuestionDialog } from './replaceQuestionDialog';
import { TestQuestionForm } from './testQuestionForm';

type TestQuestionsPanelProps = {
  campaignId: string;
  jobId: string;
  questions: readonly TestQuestion[];
  skills: readonly JobSkill[];
  isPrepared: boolean;
  /** The test they belong to. Undefined for questions whose round was removed. */
  round: QuestionRound | undefined;
  title: string;
  /** Questions of the position in all its tests together, which is what the limit counts. */
  total: number;
  canChange: boolean;
  /** AI can replace a question until the position is live. */
  canAskAi: boolean;
};

/** 404 and 409: it changed elsewhere, so asking again cannot work. */
const isOutOfDate = (error: Error) => error instanceof ApiError && (error.status === 404 || error.status === 409);

export function TestQuestionsPanel({
  campaignId,
  jobId,
  questions,
  skills,
  isPrepared,
  round,
  title,
  total,
  canChange,
  canAskAi,
}: TestQuestionsPanelProps) {
  const approve = useApproveTestQuestion(campaignId);
  const approveAll = useApproveTestQuestions(campaignId, jobId);
  const order = useOrderTestQuestions(campaignId, jobId);
  const remove = useRemoveTestQuestion(campaignId);
  const save = useSaveQuestion();

  /** `'new'` while a question is being written. */
  const [editing, setEditing] = useState<TestQuestion | 'new' | null>(null);
  const [removing, setRemoving] = useState<TestQuestion | null>(null);
  const [replacing, setReplacing] = useState<TestQuestion | null>(null);
  const [isAddingSaved, setIsAddingSaved] = useState(false);
  /** The drafts that were on screen when the button was pressed. One that arrives later stays a draft. */
  const [approvingIds, setApprovingIds] = useState<string[] | null>(null);
  const [announcement, setAnnouncement] = useState('');

  const drafts = questions.filter((question) => !question.approved_at);
  const ready = questions.filter((question) => question.approved_at);
  const skillNames = new Map(skills.map(({ id, name }) => [id, name]));
  const skillOf = (question: TestQuestion) => skillNames.get(question.skill_id) ?? 'Skill removed';
  const isFull = total >= MAX_QUESTIONS;
  const canAdd = canChange && !!round && skills.length > 0;
  const headingId = `test-questions-${round?.id ?? 'none'}`;

  const headingRef = useRef<HTMLHeadingElement>(null);
  const listRef = useRef<HTMLOListElement>(null);
  const moved = useRef<{ id: string; direction: 'up' | 'down' } | null>(null);
  const orderKey = ready.map(({ id }) => id).join();
  const capture = useFlip(listRef, orderKey);

  // Moving an element in the page takes its focus away. This gives it back, so the button can be pressed again.
  useEffect(() => {
    if (!moved.current) return;
    const { id, direction } = moved.current;
    moved.current = null;
    const item = listRef.current?.querySelector(`[data-flip-id="${CSS.escape(id)}"]`);
    const button =
      item?.querySelector<HTMLElement>(`[data-move="${direction}"]:not(:disabled)`) ??
      item?.querySelector<HTMLElement>('[data-move]:not(:disabled)');
    button?.focus();
  }, [orderKey]);

  // Drafts keep their place in the full order, which the API wants complete.
  const move = (index: number, direction: 'up' | 'down') => {
    const from = ready[index];
    const to = ready[direction === 'up' ? index - 1 : index + 1];
    if (!to) return;
    capture();
    moved.current = { id: from.id, direction };
    const ids = questions.map(({ id }) => (id === from.id ? to.id : id === to.id ? from.id : id));
    setAnnouncement(`Moved to place ${direction === 'up' ? index : index + 2} of ${ready.length}.`);
    order.mutate(ids, {
      onError: (error) => {
        setAnnouncement('');
        notify.danger(error.message);
      },
    });
  };

  const approveOne = (id: string) =>
    approve.mutate(id, {
      onSuccess: () => {
        notify.success('Question approved.');
        // The button that had the focus is gone.
        headingRef.current?.focus();
      },
      onError: (error) => notify.danger(error.message),
    });

  const isDraft = removing?.approved_at === null;

  return (
    <Panel aria-labelledby={headingId}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0 space-y-1">
          <h2 ref={headingRef} id={headingId} tabIndex={-1} className="outline-none">
            {title}
          </h2>
          <p className="text-muted-foreground">
            {countOf(ready.length, 'question')} ready
            {drafts.length > 0 && `, ${countOf(drafts.length, 'draft')} to check`}.
            {round && ` People get ${countOf(round.minutes, 'minute')} for the whole test.`}
          </p>
        </div>
        {canAdd && questions.length > 0 && (
          <AddButtons isFull={isFull} onWrite={() => setEditing('new')} onAddSaved={() => setIsAddingSaved(true)} />
        )}
      </div>

      <p role="status" className="sr-only">
        {announcement}
      </p>

      {!round && <Note>The test of these questions was removed, so candidates do not get them.</Note>}
      {canChange && round?.approved_at && (
        <Note>You approved this round. If you change its questions, it may need your approval again.</Note>
      )}
      {canChange && isFull && (
        <Note>A position can have up to {MAX_QUESTIONS} test questions. Remove one before you add another.</Note>
      )}

      {drafts.length > 0 && (
        <section aria-labelledby={`${headingId}-drafts`} className="flex flex-col gap-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="min-w-0 space-y-1">
              <h3 id={`${headingId}-drafts`}>Drafts to check ({drafts.length})</h3>
              <p>Candidates never get a draft. Read each one, then approve, edit or discard it.</p>
            </div>
            {canChange && (
              <Button type="button" variant="outline" onClick={() => setApprovingIds(drafts.map(({ id }) => id))}>
                <CheckCheckIcon aria-hidden />
                Approve all I have read
              </Button>
            )}
          </div>
          <ul className="flex flex-col gap-3">
            {drafts.map((question) => (
              <li key={question.id}>
                <DraftCard
                  question={question}
                  skill={skillOf(question)}
                  isPrepared={isPrepared}
                  canChange={canChange}
                  isApproving={approve.isPending && approve.variables === question.id}
                  onApprove={() => approveOne(question.id)}
                  onEdit={() => setEditing(question)}
                  onReplace={canAskAi && round ? () => setReplacing(question) : undefined}
                  onDiscard={() => setRemoving(question)}
                />
              </li>
            ))}
          </ul>
        </section>
      )}

      {ready.length > 0 && (
        <section aria-labelledby={`${headingId}-ready`} className="flex flex-col gap-4">
          <h3 id={`${headingId}-ready`} className={drafts.length ? undefined : 'sr-only'}>
            Ready for the test ({ready.length})
          </h3>
          <ol ref={listRef} className="flex flex-col gap-3">
            {ready.map((question, index) => (
              <li key={question.id} data-flip-id={question.id}>
                <ReadyCard
                  question={question}
                  skill={skillOf(question)}
                  place={index + 1}
                  total={ready.length}
                  canChange={canChange}
                  onMove={(direction) => move(index, direction)}
                  onEdit={() => setEditing(question)}
                  onSave={() =>
                    save.mutate(question.id, {
                      onSuccess: () => notify.success('Question saved. You can use it in other campaigns.'),
                      onError: (error) => notify.danger(error.message),
                    })
                  }
                  onReplace={canAskAi && round ? () => setReplacing(question) : undefined}
                  onRemove={() => setRemoving(question)}
                />
              </li>
            ))}
          </ol>
        </section>
      )}

      {!questions.length && (
        <EmptyState
          icon={<ListChecksIcon />}
          title="No test questions yet"
          description={
            !canChange
              ? 'Nobody has added any for this position.'
              : skills.length
                ? 'Write the first one, or add questions you saved before.'
                : 'Choose the skills of this position first. Every question checks one of them.'
          }
          actions={
            canAdd && (
              <AddButtons isFull={false} onWrite={() => setEditing('new')} onAddSaved={() => setIsAddingSaved(true)} />
            )
          }
        />
      )}

      <Modal
        open={!!editing}
        onOpenChange={(open) => !open && setEditing(null)}
        title={editing === 'new' ? 'Write a test question' : 'Edit the question'}
        size="lg"
      >
        {editing && (
          <TestQuestionForm
            campaignId={campaignId}
            stepId={round?.id}
            question={editing === 'new' ? null : editing}
            skills={skills}
            onSaved={() => {
              notify.success(editing === 'new' ? 'Question added.' : 'Question saved.');
              setEditing(null);
            }}
          />
        )}
      </Modal>

      <Modal
        open={isAddingSaved}
        onOpenChange={setIsAddingSaved}
        title="Add saved questions"
        description="Pick the ones you want. They are copied to the end of the test, ready to use."
        size="lg"
      >
        {isAddingSaved && round && (
          <AddSavedQuestions
            campaignId={campaignId}
            jobId={jobId}
            stepId={round.id}
            skills={skills}
            maxPicked={MAX_QUESTIONS - total}
            onAdded={(count) => {
              notify.success(`${countOf(count, 'question')} added.`);
              setIsAddingSaved(false);
            }}
          />
        )}
      </Modal>

      <ReplaceQuestionDialog
        campaignId={campaignId}
        stepId={round?.id}
        question={replacing}
        onClose={() => setReplacing(null)}
      />

      <ConfirmDialog
        open={!!approvingIds}
        onOpenChange={(open) => !open && setApprovingIds(null)}
        title={`Approve ${countOf(approvingIds?.length ?? 0, 'draft')}?`}
        description="Candidates get these questions in the test. Go on only if you have read them all."
        confirmLabel="Approve all"
        cancelLabel="Keep reading"
        confirmVariant="default"
        isConfirming={approveAll.isPending}
        onConfirm={() =>
          approvingIds &&
          approveAll.mutate(approvingIds, {
            onSuccess: ({ approved_ids }) => {
              notify.success(`${countOf(approved_ids.length, 'question')} approved.`);
              setApprovingIds(null);
            },
            onError: (error) => {
              notify.danger(error.message);
              if (isOutOfDate(error)) setApprovingIds(null);
            },
          })
        }
      />

      <ConfirmDialog
        open={!!removing}
        onOpenChange={(open) => !open && setRemoving(null)}
        title={isDraft ? 'Discard this draft?' : 'Remove this question?'}
        description={`${isDraft ? 'The draft is deleted.' : 'It is taken out of this test. A copy you saved stays.'} You cannot undo this.`}
        confirmLabel={isDraft ? 'Discard' : 'Remove'}
        cancelLabel="Keep it"
        isConfirming={remove.isPending}
        onConfirm={() =>
          removing &&
          remove.mutate(removing.id, {
            onSuccess: () => {
              notify.success(isDraft ? 'Draft discarded.' : 'Question removed.');
              setRemoving(null);
            },
            onError: (error) => {
              notify.danger(error.message);
              if (isOutOfDate(error)) setRemoving(null);
            },
          })
        }
      />
    </Panel>
  );
}

type AddButtonsProps = { isFull: boolean; onWrite: () => void; onAddSaved: () => void };

function AddButtons({ isFull, onWrite, onAddSaved }: AddButtonsProps) {
  return (
    <div className="flex flex-wrap gap-2">
      <Button type="button" variant="secondary" disabled={isFull} onClick={onWrite}>
        <PlusIcon aria-hidden />
        Write a question
      </Button>
      <Button type="button" variant="outline" disabled={isFull} onClick={onAddSaved}>
        <LibraryIcon aria-hidden />
        Add saved questions
      </Button>
    </div>
  );
}

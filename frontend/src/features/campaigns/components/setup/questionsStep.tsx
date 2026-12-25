'use client';

import {
  ArrowDownIcon,
  ArrowUpIcon,
  BookmarkIcon,
  CircleCheckIcon,
  PencilIcon,
  PlusIcon,
  Trash2Icon,
} from 'lucide-react';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { ConfirmDialog } from '@/components/confirmDialog';
import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useApproveQuestion } from '../../api/hooks/useApproveQuestion';
import { useApproveQuestions } from '../../api/hooks/useApproveQuestions';
import { useDeleteQuestion } from '../../api/hooks/useDeleteQuestion';
import { useOrderQuestions } from '../../api/hooks/useOrderQuestions';
import { useQuestions } from '../../api/hooks/useQuestions';
import { useSaveQuestion } from '../../api/hooks/useSaveQuestion';
import { askedByLabels, errorText, questionTypeLabels } from '../../display';
import type { Campaign, CampaignJob, JobSetup, Questions, TestQuestion } from '../../types';
import { InterviewQuestionForm } from './interviewQuestionForm';
import { SavedQuestionsDialog } from './savedQuestionsDialog';
import { TestQuestionForm } from './testQuestionForm';

type QuestionsStepProps = { campaign: Campaign; job: CampaignJob; setup: JobSetup };

export function QuestionsStep({ campaign, job, setup }: QuestionsStepProps) {
  const questions = useQuestions(campaign.id, job.job_id);
  return (
    <AsyncContent
      data={questions.data}
      error={questions.error}
      onRetry={() => void questions.refetch()}
      loadingLabel="Loading questions…"
    >
      {(data) => <QuestionLists campaign={campaign} job={job} setup={setup} questions={data} />}
    </AsyncContent>
  );
}

const onError = (error: unknown) => notify.danger(errorText(error));

function QuestionLists({ campaign, job, setup, questions }: QuestionsStepProps & { questions: Questions }) {
  const approve = useApproveQuestion();
  const approveAll = useApproveQuestions(campaign.id, job.job_id);
  const remove = useDeleteQuestion();
  const order = useOrderQuestions(campaign.id, job.job_id);
  const save = useSaveQuestion();
  const [editing, setEditing] = useState<string | null>(null);
  const [isChoosing, setIsChoosing] = useState(false);
  const [adding, setAdding] = useState<'test' | 'interview' | null>(null);
  const [removing, setRemoving] = useState<{ id: string; isTest: boolean } | null>(null);

  const skillName = (id: string) => setup.skills.find((skill) => skill.id === id)?.name ?? 'No skill';
  const hasStep = (kind: 'test' | 'interview') => job.steps.some((step) => step.kind === kind);
  const isLocked = questions.locked || setup.is_locked;
  const waiting = questions.test_questions.filter((question) => !question.approved_at).map((question) => question.id);
  const hasSkills = setup.skills.length > 0;

  // Shown at once in the new order. The server's answer replaces it.
  const testQuestions = order.isPending
    ? order.variables.flatMap((id) => questions.test_questions.find((question) => question.id === id) ?? [])
    : questions.test_questions;
  const move = (index: number, by: 1 | -1) => {
    const ids = testQuestions.map((question) => question.id);
    [ids[index], ids[index + by]] = [ids[index + by], ids[index]];
    order.mutate(ids, { onError });
  };
  const editButton = (id: string) =>
    !isLocked && (
      <Button type="button" variant="ghost" onClick={() => setEditing(id)}>
        <PencilIcon aria-hidden />
        Edit
      </Button>
    );

  const removeButton = (id: string, isTest: boolean) =>
    !isLocked && (
      <Button type="button" variant="ghost" onClick={() => setRemoving({ id, isTest })}>
        <Trash2Icon aria-hidden />
        Delete
      </Button>
    );

  const addButton = (kind: 'test' | 'interview') =>
    !isLocked &&
    adding !== kind && (
      <Button
        type="button"
        variant="outline"
        className="self-start max-sm:w-full"
        disabled={!hasSkills}
        onClick={() => setAdding(kind)}
      >
        <PlusIcon aria-hidden />
        Add a question
      </Button>
    );

  return (
    <>
      {!hasSkills && <p>Save the skills of this job first: each question belongs to one.</p>}
      {isLocked && <p>Someone has started this job&apos;s steps, so its questions stay as they are.</p>}
      {hasStep('test') && (
        <Panel aria-labelledby="test-title">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 id="test-title">Test questions</h2>
            {!isLocked && waiting.length > 0 && (
              <Button
                type="button"
                className="max-sm:w-full"
                disabled={approveAll.isPending}
                onClick={() => approveAll.mutate(waiting, { onError })}
              >
                Approve all {waiting.length}
              </Button>
            )}
          </div>
          <p>Each question is read and approved by a person before people see it.</p>
          <ol className="flex flex-col gap-3">
            {testQuestions.map((question, index) =>
              editing === question.id ? (
                <li key={question.id}>
                  <TestQuestionForm
                    campaignId={campaign.id}
                    skills={setup.skills}
                    question={question}
                    onDone={() => setEditing(null)}
                  />
                </li>
              ) : (
                <li key={question.id} className="flex min-w-0 flex-col gap-2 rounded-lg border p-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <strong>Question {index + 1}</strong>
                    <Badge variant="secondary">{questionTypeLabels[question.type]}</Badge>
                    <Badge variant="secondary">{skillName(question.skill_id)}</Badge>
                    <span className="text-muted-foreground">Marks: {question.marks}</span>
                  </div>
                  <p className="wrap-break-word whitespace-pre-wrap">{question.body}</p>
                  <Answers question={question} />
                  <div className="flex flex-wrap items-center gap-2">
                    {question.approved_at ? (
                      <span className="flex items-center gap-1.5">
                        <CircleCheckIcon aria-hidden className="size-5 text-success-foreground" />
                        Approved
                      </span>
                    ) : (
                      !isLocked && (
                        <Button
                          type="button"
                          variant="outline"
                          disabled={approve.isPending}
                          onClick={() => approve.mutate(question.id, { onError })}
                        >
                          Approve
                        </Button>
                      )
                    )}
                    {question.type !== 'code' && editButton(question.id)}
                    <Button
                      type="button"
                      variant="ghost"
                      disabled={save.isPending}
                      onClick={() =>
                        save.mutate(question.id, {
                          onSuccess: () => notify.success('Saved. You can use it in other campaigns.'),
                          onError,
                        })
                      }
                    >
                      <BookmarkIcon aria-hidden />
                      Save for later
                    </Button>
                    {removeButton(question.id, true)}
                    {!isLocked && testQuestions.length > 1 && (
                      <span className="ml-auto flex gap-2">
                        <Button
                          type="button"
                          variant="outline"
                          size="icon"
                          aria-label={`Move question ${index + 1} up`}
                          disabled={index === 0 || order.isPending}
                          onClick={() => move(index, -1)}
                        >
                          <ArrowUpIcon aria-hidden />
                        </Button>
                        <Button
                          type="button"
                          variant="outline"
                          size="icon"
                          aria-label={`Move question ${index + 1} down`}
                          disabled={index === testQuestions.length - 1 || order.isPending}
                          onClick={() => move(index, 1)}
                        >
                          <ArrowDownIcon aria-hidden />
                        </Button>
                      </span>
                    )}
                  </div>
                </li>
              ),
            )}
          </ol>
          {!questions.test_questions.length && <p className="text-muted-foreground">No test questions yet.</p>}
          {adding === 'test' && (
            <TestQuestionForm campaignId={campaign.id} skills={setup.skills} onDone={() => setAdding(null)} />
          )}
          <div className="flex flex-wrap gap-3">
            {addButton('test')}
            {!isLocked && (
              <Button
                type="button"
                variant="outline"
                className="max-sm:w-full"
                disabled={!hasSkills}
                onClick={() => setIsChoosing(true)}
              >
                <BookmarkIcon aria-hidden />
                Use saved questions
              </Button>
            )}
          </div>
          <SavedQuestionsDialog
            campaignId={campaign.id}
            jobId={job.job_id}
            skills={setup.skills}
            open={isChoosing}
            onClose={() => setIsChoosing(false)}
          />
        </Panel>
      )}
      {hasStep('interview') && (
        <Panel aria-labelledby="interview-title">
          <h2 id="interview-title">Interview questions</h2>
          <ol className="flex flex-col gap-3">
            {questions.interview_questions.map((question) =>
              editing === question.id ? (
                <li key={question.id}>
                  <InterviewQuestionForm
                    campaignId={campaign.id}
                    skills={setup.skills}
                    question={question}
                    onDone={() => setEditing(null)}
                  />
                </li>
              ) : (
                <li key={question.id} className="flex min-w-0 flex-col gap-2 rounded-lg border p-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="secondary">{askedByLabels[question.asked_by]}</Badge>
                    <Badge variant="secondary">{skillName(question.skill_id)}</Badge>
                  </div>
                  <p className="wrap-break-word whitespace-pre-wrap">{question.body}</p>
                  {question.follow_up && (
                    <p className="wrap-break-word text-muted-foreground">Follow-up: {question.follow_up}</p>
                  )}
                  <div className="flex flex-wrap gap-2">
                    {editButton(question.id)}
                    {removeButton(question.id, false)}
                  </div>
                </li>
              ),
            )}
          </ol>
          {!questions.interview_questions.length && (
            <p className="text-muted-foreground">No interview questions yet.</p>
          )}
          {adding === 'interview' && (
            <InterviewQuestionForm campaignId={campaign.id} skills={setup.skills} onDone={() => setAdding(null)} />
          )}
          {addButton('interview')}
        </Panel>
      )}
      <ConfirmDialog
        open={!!removing}
        onOpenChange={(open) => !open && setRemoving(null)}
        title="Delete this question?"
        confirmLabel="Delete"
        isConfirming={remove.isPending}
        onConfirm={() => removing && remove.mutate(removing, { onError, onSettled: () => setRemoving(null) })}
      />
    </>
  );
}

function Answers({ question }: { question: TestQuestion }) {
  if (question.options.length) {
    return (
      <ul className="flex flex-col gap-1">
        {question.options.map((option, index) => (
          <li key={option} className="wrap-break-word">
            {option}
            {index === question.correct_option && <strong> (right answer)</strong>}
          </li>
        ))}
      </ul>
    );
  }
  if (!question.expected_points.length) return null;
  return (
    <ul className="list-disc pl-5 text-muted-foreground">
      {question.expected_points.map((point) => (
        <li key={point} className="wrap-break-word">
          {point}
        </li>
      ))}
    </ul>
  );
}

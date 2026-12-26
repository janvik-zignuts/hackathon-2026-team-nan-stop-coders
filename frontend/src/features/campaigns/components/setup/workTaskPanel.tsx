'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FileTextIcon } from 'lucide-react';
import { useState } from 'react';
import { FormProvider, useController, useFormContext, useWatch } from 'react-hook-form';

import { FileDrop } from '@/components/fileDrop';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { TextAreaField } from '@/components/form/textAreaField';
import { Button } from '@/components/ui/button';

import { useApproveRound, useSaveContent } from '../../api/hooks/useChangeRounds';
import { useUploadTaskFile } from '../../api/hooks/useUploadTaskFile';
import { getErrorText } from '../../display';
import {
  FULL_SHARE,
  hasHiddenTests,
  MAX_BRIEF,
  MAX_TASK_FILES,
  newCodeProblem,
  toWorkTaskContent,
  toWorkTaskInput,
  workTaskSchema,
  type WorkTaskInput,
} from '../../schema';
import type { AiJob, Round, Skill, SubmitWay, WorkTaskContent } from '../../types';
import { CodeProblems } from './codeProblems';
import { HandInFields } from './handInFields';
import type { PositionStepParts } from './positionParts';
import { ProjectEditor } from './projectEditor';
import { showSaveProblem } from './saveProblem';
import { ScoringGuide } from './scoringGuide';
import { OutdatedNotice, ProblemNotice, StepFooter } from './setupParts';
import { useSectionForm } from './useSectionForm';

const resolver = zodResolver(workTaskSchema);
// What `POST /files` accepts for a file of a task.
const FILE_ACCEPT = '.pdf,.docx,.xlsx,.csv,.png,.jpg,.jpeg,.webp';
const MAX_FILE_BYTES = 10 * 1024 * 1024;

type WorkTaskPanelProps = PositionStepParts & {
  round: Round;
  /** After the round was marked as ready. */
  onContinue: () => void;
};

/** What people do in a work task, how they hand it in and how it is scored. */
export function WorkTaskPanel({ campaign, setup, isReadOnly, round, onContinue }: WorkTaskPanelProps) {
  const { id: stepId, approved_at } = round;
  const saved = round.content?.kind === 'work_task' ? round.content : null;
  const saveTask = useSaveContent(campaign.id, stepId);
  const approve = useApproveRound(campaign.id);
  // Only the skills of this round, which are the ones it is scored on.
  const chosen = setup.skills.filter(({ id }) => round.skill_ids.includes(id));
  // Without a choice, the round is about every skill
  const skills = chosen.length ? chosen : setup.skills;
  const { form, isDirty, isSubmitting, isOutdated, loadLatest } = useSectionForm(
    resolver,
    toWorkTaskInput(saved, skills),
  );
  const isReady = isReadOnly || (!!approved_at && !isDirty);

  const save = (markReady: boolean) =>
    form.handleSubmit(async (values) => {
      const total = values.criteria.reduce((sum, { marks }) => sum + marks, 0);
      if (markReady && total !== FULL_SHARE) {
        const message = `The marks of the scoring guide add up to ${total}. Make them ${FULL_SHARE} first.`;
        form.setError('root.server', { type: 'server', message });
        return;
      }
      try {
        if (isDirty || !saved) {
          const { rounds } = await saveTask.mutateAsync(toWorkTaskContent(values));
          const content = rounds.find(({ id }) => id === stepId)?.content;
          form.reset(toWorkTaskInput(content?.kind === 'work_task' ? content : null, skills));
        }
        if (!markReady) return;
        await approve.mutateAsync(stepId);
        onContinue();
      } catch (error) {
        showSaveProblem(error, ['brief', 'submit_as', 'criteria'], form.setError, campaign.jobs);
      }
    })();

  return (
    <>
      {isOutdated && <OutdatedNotice onLoadLatest={loadLatest} />}
      <FormProvider {...form}>
        <form
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            void save(false);
          }}
        >
          <FormFields>
            <div className="flex flex-col gap-6">
              <fieldset disabled={isReadOnly} className="flex min-w-0 flex-col gap-6">
                <TaskHandIn saved={saved} isReadOnly={isReadOnly} />
                <TextAreaField<WorkTaskInput>
                  name="brief"
                  label="What people have to do"
                  description="People read this before they start."
                  rows={6}
                  maxLength={MAX_BRIEF}
                  required
                />
                <TaskFiles isReadOnly={isReadOnly} />
              </fieldset>
              {/* Not locked as a whole: people who cannot change the code can still open every file. */}
              <CodeParts
                campaignId={campaign.id}
                stepId={stepId}
                saved={saved}
                job={round.checking_job}
                isDirty={isDirty}
                isReadOnly={isReadOnly}
              />
              <fieldset disabled={isReadOnly} className="min-w-0">
                <TaskScoring skills={skills} isReadOnly={isReadOnly} />
              </fieldset>
              <FormError />
            </div>
          </FormFields>
        </form>
      </FormProvider>
      <StepFooter
        label={isReady ? 'Continue' : 'Mark as ready and continue'}
        onContinue={() => (isReady ? onContinue() : void save(true))}
        onSave={() => void save(false)}
        isBusy={isSubmitting}
        isDirty={isDirty}
      />
    </>
  );
}

function TaskFiles({ isReadOnly }: { isReadOnly: boolean }) {
  const { getValues } = useFormContext<WorkTaskInput>();
  const { field } = useController<WorkTaskInput, 'attachments'>({ name: 'attachments' });
  const upload = useUploadTaskFile();
  const [problem, setProblem] = useState<string | null>(null);

  const add = async (file: File) => {
    setProblem(null);
    if (file.size > MAX_FILE_BYTES) {
      setProblem('This file is larger than 10 MB. Choose a smaller one.');
      return;
    }
    try {
      const { id, filename, mime_type, size } = await upload.mutateAsync(file);
      // Read again, because the list can change while the file is on its way.
      field.onChange([...getValues('attachments'), { id, filename, mime_type, size }]);
    } catch (error) {
      setProblem(error instanceof Error ? getErrorText(error) : 'The file could not be uploaded. Please try again.');
    }
  };

  if (isReadOnly && !field.value.length) return null;
  return (
    <section aria-label="Files for the candidates" className="flex flex-col gap-3">
      <h4 className="font-bold">Files for the candidates (optional)</h4>
      <ul className="flex flex-col gap-2 empty:hidden">
        {field.value.map(({ id, filename, size }) => (
          <li key={id} className="flex items-center justify-between gap-3 rounded-lg border px-4 py-2">
            <span className="flex min-w-0 items-center gap-3">
              <FileTextIcon aria-hidden className="size-5 shrink-0" />
              <span className="min-w-0 wrap-anywhere">
                <strong>{filename}</strong>{' '}
                <span className="text-muted-foreground">{Math.max(1, Math.round(size / 1024))} KB</span>
              </span>
            </span>
            {!isReadOnly && (
              <Button
                type="button"
                variant="ghost"
                className="text-destructive hover:text-destructive"
                onClick={() => field.onChange(field.value.filter((file) => file.id !== id))}
              >
                Remove<span className="sr-only"> {filename}</span>
              </Button>
            )}
          </li>
        ))}
      </ul>
      {!isReadOnly && field.value.length < MAX_TASK_FILES && (
        <FileDrop
          title="Add a file"
          description={
            upload.isPending
              ? 'Uploading…'
              : `PDF, Word, Excel, CSV or a picture, up to 10 MB. ${MAX_TASK_FILES} files at most.`
          }
          accept={FILE_ACCEPT}
          buttonLabel="Choose a file"
          isBusy={upload.isPending}
          onFile={(file) => void add(file)}
        />
      )}
      {problem && <ProblemNotice>{problem}</ProblemNotice>}
    </section>
  );
}

function TaskHandIn({ saved, isReadOnly }: { saved: WorkTaskContent | null; isReadOnly: boolean }) {
  const { getValues, setValue } = useFormContext<WorkTaskInput>();
  const ways = useController<WorkTaskInput, 'submit_as'>({ name: 'submit_as' });
  const types = useController<WorkTaskInput, 'file_types'>({ name: 'file_types' });

  const changeWays = (next: SubmitWay[]) => {
    const isCodeNew = next.includes('code') && !ways.field.value.includes('code');
    ways.field.onChange(next);
    // Shows the editor at once. The problem can be removed again.
    if (isCodeNew && !getValues('code_tasks').length) {
      setValue('code_tasks', [newCodeProblem()], { shouldDirty: true });
    }
  };

  return (
    <HandInFields
      ways={ways.field.value}
      onWaysChange={changeWays}
      fileTypes={types.field.value}
      onFileTypesChange={types.field.onChange}
      saved={saved}
      error={ways.fieldState.error}
      isReadOnly={isReadOnly}
    />
  );
}

type CodePartsProps = {
  campaignId: string;
  stepId: string;
  saved: WorkTaskContent | null;
  /** The last check of the hidden tests of a project. */
  job: AiJob | null;
  isDirty: boolean;
  isReadOnly: boolean;
};

/** What only a task with code or a project has. */
function CodeParts({ saved, isReadOnly, ...parts }: CodePartsProps) {
  const chosen = useWatch<WorkTaskInput, 'submit_as'>({ name: 'submit_as' });
  return (
    <>
      {chosen.includes('code') && <CodeProblems isReadOnly={isReadOnly} />}
      {chosen.includes('project') && (
        <ProjectEditor saved={saved?.project ?? null} isReadOnly={isReadOnly} {...parts} />
      )}
    </>
  );
}

/** Hidden tests can give marks as soon as they are written. */
function TaskScoring({ skills, isReadOnly }: { skills: readonly Skill[]; isReadOnly: boolean }) {
  const [submit_as, code_tasks, project] = useWatch<WorkTaskInput, ['submit_as', 'code_tasks', 'project']>({
    name: ['submit_as', 'code_tasks', 'project'],
  });
  return (
    <ScoringGuide
      skills={skills}
      hasTests={hasHiddenTests({ submit_as, code_tasks, project })}
      problemCount={submit_as.includes('code') ? code_tasks.length : 0}
      isReadOnly={isReadOnly}
    />
  );
}

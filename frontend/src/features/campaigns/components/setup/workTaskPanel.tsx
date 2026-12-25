'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FileTextIcon, PlusIcon, Trash2Icon } from 'lucide-react';
import { useState } from 'react';
import { FormProvider, useController, useFieldArray, useFormContext, useFormState, useWatch } from 'react-hook-form';

import { FileDrop } from '@/components/fileDrop';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { Note } from '@/components/note';
import { OptionCard } from '@/components/optionCard';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { FieldError, FieldLegend, FieldSet } from '@/components/ui/field';

import { useAskAi } from '../../api/campaignCache';
import { campaignsService } from '../../api/campaignsService';
import { useApproveRound } from '../../api/hooks/useChangeRounds';
import { useSaveWorkTask, useUploadTaskFile } from '../../api/hooks/useWorkTask';
import { count, FILE_TYPE_LABELS, getErrorText, KIT_LABELS, SUBMIT_DISPLAY } from '../../display';
import {
  FULL_SHARE,
  MAX_BRIEF,
  MAX_CRITERIA,
  MAX_TASK_FILES,
  toWorkTaskContent,
  toWorkTaskInput,
  workTaskSchema,
  type WorkTaskInput,
} from '../../schema';
import {
  FILE_TYPES,
  SUBMIT_WAYS,
  type AiJob,
  type CodeProblem,
  type ProjectContent,
  type Round,
  type Skill,
} from '../../types';
import { isWorking } from './askAi';
import type { PositionStepParts } from './positionParts';
import { showSaveProblem } from './saveProblem';
import { OutdatedNotice, ProblemNotice, StepFooter } from './setupParts';
import { ShareTotal } from './shareTotal';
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
  const saveTask = useSaveWorkTask(campaign.id, stepId);
  const approve = useApproveRound(campaign.id);
  // Only the skills of this round, which are the ones it is scored on.
  const skills = setup.skills.filter(({ id }) => round.skill_ids.includes(id));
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
          const { rounds } = await saveTask.mutateAsync(toWorkTaskContent(values, saved));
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
          <fieldset disabled={isReadOnly} className="min-w-0">
            <FormFields>
              <div className="flex flex-col gap-6">
                <TextAreaField<WorkTaskInput>
                  name="brief"
                  label="What people have to do"
                  description="People read this before they start."
                  rows={6}
                  maxLength={MAX_BRIEF}
                  required
                />
                <TaskFiles isReadOnly={isReadOnly} />
                <HandInFields problems={saved?.code_tasks ?? []} hasProject={!!saved?.project} />
                <CodeProblems problems={saved?.code_tasks ?? []} />
                {saved?.project && (
                  <ProjectSummary
                    campaignId={campaign.id}
                    stepId={stepId}
                    project={saved.project}
                    job={round.checking_job}
                    canCheck={!isReadOnly && !isDirty}
                  />
                )}
                <ScoringGuide
                  skills={skills}
                  hasTests={!!saved?.code_tasks.length || !!saved?.project}
                  isReadOnly={isReadOnly}
                />
                <FormError />
              </div>
            </FormFields>
          </fieldset>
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

function HandInFields({ problems, hasProject }: { problems: readonly CodeProblem[]; hasProject: boolean }) {
  const { register } = useFormContext<WorkTaskInput>();
  const { errors } = useFormState<WorkTaskInput>({ name: 'submit_as' });
  const chosen = useWatch<WorkTaskInput, 'submit_as'>({ name: 'submit_as' });
  // A project needs files and tests, which only AI can write here.
  const ways = SUBMIT_WAYS.filter((way) => way !== 'project' || hasProject);
  const losesCode = problems.length > 0 && !chosen.includes('code');
  const losesProject = hasProject && !chosen.includes('project');

  return (
    <>
      <FieldSet>
        <FieldLegend>How people hand it in</FieldLegend>
        <p className="text-muted-foreground">Choose one or more. Any one of them is enough.</p>
        <div className="grid gap-3 sm:grid-cols-2">
          {ways.map((way) => (
            <OptionCard key={way} value={way} description={SUBMIT_DISPLAY[way].about} {...register('submit_as')}>
              {SUBMIT_DISPLAY[way].label}
            </OptionCard>
          ))}
        </div>
        <FieldError errors={[errors.submit_as?.root ?? (errors.submit_as as { message?: string } | undefined)]} />
      </FieldSet>
      {losesCode && <Note>When you save, the coding problems and their tests are removed.</Note>}
      {losesProject && <Note>When you save, the project files and their tests are removed.</Note>}
      {chosen.includes('file') && (
        <FieldSet>
          <FieldLegend>Files that people can hand in</FieldLegend>
          <div className="grid gap-3 sm:grid-cols-2">
            {FILE_TYPES.map((type) => (
              <OptionCard key={type} value={type} {...register('file_types')}>
                {FILE_TYPE_LABELS[type]}
              </OptionCard>
            ))}
          </div>
        </FieldSet>
      )}
    </>
  );
}

/** The words can change here. The starting code and the tests belong together, so only AI writes them. */
function CodeProblems({ problems }: { problems: readonly CodeProblem[] }) {
  const chosen = useWatch<WorkTaskInput, 'submit_as'>({ name: 'submit_as' });
  if (!problems.length || !chosen.includes('code')) return null;
  return (
    <section aria-label="Coding problems" className="flex flex-col gap-3">
      <h4 className="font-bold">Coding problems</h4>
      {problems.map(({ starter, sample_tests, hidden_tests }, index) => (
        <div key={index} className="flex flex-col gap-4 rounded-lg border p-4">
          <TextField<WorkTaskInput>
            name={`code_tasks.${index}.title`}
            label={`Problem ${index + 1}`}
            autoComplete="off"
            maxLength={200}
          />
          <TextAreaField<WorkTaskInput>
            name={`code_tasks.${index}.description`}
            label="What to write"
            rows={4}
            maxLength={5000}
          />
          <p className="text-muted-foreground">
            {count(Object.keys(starter).length, 'language')} · {count(sample_tests.length, 'example')} that people see ·{' '}
            {count(hidden_tests.length, 'hidden test')}
          </p>
        </div>
      ))}
      <p className="text-muted-foreground">To get other code or tests, let AI write the task again.</p>
    </section>
  );
}

type ProjectSummaryProps = {
  campaignId: string;
  stepId: string;
  project: ProjectContent;
  /** The last check of the hidden tests. */
  job: AiJob | null;
  canCheck: boolean;
};

function ProjectSummary({ campaignId, stepId, project, job, canCheck }: ProjectSummaryProps) {
  const check = useAskAi(campaignId, () => campaignsService.checkProject(stepId));
  const chosen = useWatch<WorkTaskInput, 'submit_as'>({ name: 'submit_as' });
  const { kit, starter_files, hidden_tests, test_count, check_problems } = project;
  const isChecking = check.isPending || isWorking(job);
  if (!chosen.includes('project')) return null;
  return (
    <Panel as="div">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1 basis-64 space-y-1">
          <h4 className="font-bold">Project: {KIT_LABELS[kit] ?? kit}</h4>
          <p className="text-muted-foreground">
            {count(starter_files.length, 'starting file')} · {count(hidden_tests.length, 'file')} with hidden tests. To
            get other files, let AI write the task again.
          </p>
          <p role="status">
            {isChecking
              ? 'Checking the hidden tests…'
              : test_count === null
                ? 'The hidden tests are not checked yet.'
                : `${count(test_count, 'hidden test')} checked. All pass with a right solution.`}
          </p>
        </div>
        {canCheck && (
          <Button type="button" variant="outline" disabled={isChecking} onClick={() => check.mutate(false)}>
            Check the tests
          </Button>
        )}
      </div>
      {!isChecking && check_problems.length > 0 && (
        <ul className="list-disc space-y-1 rounded-lg bg-warning py-3 pr-4 pl-9 text-warning-foreground">
          {check_problems.map((text) => (
            <li key={text} className="wrap-anywhere">
              {text}
            </li>
          ))}
        </ul>
      )}
      {check.error && <ProblemNotice>{getErrorText(check.error)}</ProblemNotice>}
    </Panel>
  );
}

function ScoringGuide({ skills, hasTests, isReadOnly }: { skills: Skill[]; hasTests: boolean; isReadOnly: boolean }) {
  const { control, register } = useFormContext<WorkTaskInput>();
  const { fields, append, remove } = useFieldArray({ control, name: 'criteria' });
  const lines = useWatch<WorkTaskInput, 'criteria'>({ name: 'criteria' });
  const options = skills.map(({ id, name }) => ({ value: id, label: name }));

  return (
    <section aria-label="Scoring guide" className="flex flex-col gap-3">
      <div>
        <h4 className="font-bold">Scoring guide</h4>
        <p className="text-muted-foreground">
          What to look for, and how many marks it gives. All marks together make {FULL_SHARE}.
        </p>
      </div>
      {fields.length > 0 && <ShareTotal noun="marks" shares={lines.map(({ marks }) => marks)} />}
      <ul className="flex flex-col gap-3 empty:hidden">
        {fields.map((field, index) => (
          <li key={field.id} className="flex flex-col gap-4 rounded-lg border p-4">
            <TextField<WorkTaskInput>
              name={`criteria.${index}.text`}
              label="What to look for"
              autoComplete="off"
              maxLength={500}
              required
            />
            <div className="grid items-start gap-4 sm:grid-cols-[minmax(0,1fr)_6.5rem]">
              <SelectField<WorkTaskInput>
                name={`criteria.${index}.skill_id`}
                label="Skill"
                options={options}
                disabled={isReadOnly}
                required
              />
              <TextField<WorkTaskInput>
                name={`criteria.${index}.marks`}
                label="Marks"
                inputMode="numeric"
                autoComplete="off"
                required
              />
            </div>
            <div className="flex flex-wrap items-center justify-between gap-3">
              {hasTests ? (
                <OptionCard
                  description={
                    lines[index]?.by_tests && lines[index].problem ? `Only problem ${lines[index].problem}` : undefined
                  }
                  {...register(`criteria.${index}.by_tests`)}
                >
                  Hidden tests give this mark
                </OptionCard>
              ) : (
                <span />
              )}
              {!isReadOnly && (
                <Button
                  type="button"
                  variant="ghost"
                  className="text-destructive hover:text-destructive"
                  onClick={() => remove(index)}
                >
                  <Trash2Icon aria-hidden />
                  Remove<span className="sr-only"> line {index + 1}</span>
                </Button>
              )}
            </div>
          </li>
        ))}
      </ul>
      {!isReadOnly && fields.length < MAX_CRITERIA && (
        <Button
          type="button"
          variant="outline"
          className="self-start"
          onClick={() =>
            append({
              skill_id: skills.length === 1 ? skills[0].id : '',
              text: '',
              marks: fields.length ? '' : String(FULL_SHARE),
              by_tests: false,
              problem: null,
            })
          }
        >
          <PlusIcon aria-hidden />
          Add a line
        </Button>
      )}
    </section>
  );
}

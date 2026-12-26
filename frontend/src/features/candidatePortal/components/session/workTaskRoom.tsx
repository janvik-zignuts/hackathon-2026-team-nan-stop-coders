'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { DownloadIcon } from 'lucide-react';
import { useEffect, useEffectEvent, useState } from 'react';
import { FormProvider, useForm } from 'react-hook-form';

import { AsyncContent } from '@/components/asyncContent';
import { ConfirmDialog } from '@/components/confirmDialog';
import { Panel } from '@/components/panel';
import { ScreenCover } from '@/components/screenCover';
import { Button } from '@/components/ui/button';
import { closeFullScreen } from '@/lib/hooks/useScreenLock';
import { notify } from '@/lib/notify';
import { cn } from '@/lib/utils';

import { useAttachmentLink } from '../../api/hooks/useAttachmentLink';
import { useSaveWork } from '../../api/hooks/useSaveWork';
import { useWorkTask } from '../../api/hooks/useWorkTask';
import { errorText } from '../../display';
import { fileSize } from '../../fileSize';
import { workSchema, type WorkInput } from '../../schema';
import type { Attempt, CodeAnswer, CodeTask, WorkFile, WorkSave, WorkTask } from '../../types';
import { useTimedStep } from '../../useTimedStep';
import { ChecksPanel } from './checksPanel';
import { ProjectRoom } from './projectRoom';
import { sessionProblem } from './sessionAccess';
import { StepBar, TimeUp } from './stepBar';
import { WorkFields } from './workFields';

type WorkTaskRoomProps = { attempt: Attempt; receivedAt: number };

export function WorkTaskRoom({ attempt, receivedAt }: WorkTaskRoomProps) {
  const task = useWorkTask(attempt.id);
  return (
    (!task.data && sessionProblem(task.error)) || (
      <AsyncContent
        data={task.data}
        error={task.error}
        onRetry={() => void task.refetch()}
        loadingLabel="Opening your task…"
      >
        {(data) => <Desk attempt={attempt} receivedAt={receivedAt} task={data} />}
      </AsyncContent>
    )
  );
}

/** Files, links and downloads need other programs. Everything else can be done on this page. */
const needsOtherPrograms = ({ submit_as, attachments }: WorkTask) =>
  attachments.length > 0 || submit_as.includes('file') || submit_as.includes('link');

/** What can be saved now, or null. A link that is still being typed is left out, or nothing would be saved. */
function toWork(values: WorkInput, { project, code_tasks }: WorkTask): WorkSave | null {
  const hasProject = !!project;
  const { link, project_files: filesField } = workSchema.shape;
  if (hasProject && !filesField.safeParse(values.project_files).success) return null;
  return {
    text: values.text,
    link: link.safeParse(values.link).data ?? '',
    // The code they started with is not an answer.
    code_answers: values.code_answers.filter(
      ({ code, language }, index) => !!code.trim() && code !== code_tasks[index]?.starter[language],
    ),
    project_files: hasProject ? values.project_files : [],
  };
}

/** What was saved for a problem, or the code to start from. */
function firstAnswer({ problem, languages, starter }: CodeTask, saved: readonly CodeAnswer[]): CodeAnswer {
  const answer = saved.find((item) => item.problem === problem);
  if (answer) return { problem, language: answer.language, code: answer.code };
  const language = languages[0] ?? 'python';
  return { problem, language, code: starter[language] ?? '' };
}

function Desk({ attempt, receivedAt, task }: WorkTaskRoomProps & { task: WorkTask }) {
  const { project, work, code_tasks } = task;
  const isStrict = !needsOtherPrograms(task);
  const [isFinishing, setIsFinishing] = useState(false);

  const form = useForm<WorkInput>({
    resolver: zodResolver(workSchema),
    mode: 'all',
    defaultValues: {
      text: work.text,
      link: work.link,
      code_answers: code_tasks.map((codeTask) => firstAnswer(codeTask, work.code_answers)),
      project_files: work.project_files.length ? work.project_files : (project?.starter_files ?? []),
    },
  });
  const { isDirty } = form.formState;
  const { saveState, save, saveNow } = useSaveWork(attempt.id);
  const step = useTimedStep({ attempt, receivedAt, place: 'Work task', isStrict, save: () => saveNow() });

  const saveValues = useEffectEvent((values: WorkInput) => {
    const next = toWork(values, task);
    if (next && !step.isLocked) save(next);
  });
  useEffect(
    () =>
      form.subscribe({
        formState: { values: true },
        // Without a name nothing was changed by the person.
        callback: ({ name, values }) => {
          if (name) saveValues(values);
        },
      }),
    [form],
  );

  // The start page opens full screen for every task, because only here it is known what the task needs.
  useEffect(() => {
    if (!isStrict) void closeFullScreen();
  }, [isStrict]);

  const saveProject = async () => {
    const next = toWork(form.getValues(), task);
    // The field says what is wrong with it.
    if (!next) throw new Error('The project is not saved.');
    await saveNow(next);
  };

  const isEmpty = !isDirty && !work.saved_at && !work.files.length;
  const otherWays = task.submit_as.filter((way) => way !== 'project');
  const brief = (
    <Panel tone="sun">
      <h1 className="text-2xl">Your work task</h1>
      <p className="wrap-break-word whitespace-pre-wrap">{task.brief}</p>
      {project && (
        <p className="wrap-break-word">
          <strong>{project.kit.name}:</strong> {project.kit.includes}. {project.kit.rules}
        </p>
      )}
      {task.attachments.length > 0 && <Attachments attemptId={attempt.id} files={task.attachments} />}
    </Panel>
  );
  const handIn = (
    <div className="flex flex-col gap-3">
      <Button
        type="button"
        size="lg"
        className="self-start max-sm:w-full"
        disabled={step.isLocked}
        onClick={() => void form.handleSubmit(() => setIsFinishing(true))()}
      >
        Submit my work
      </Button>
      <p className="text-muted-foreground">If the time ends, we submit what you have written.</p>
    </div>
  );

  return (
    <ScreenCover kind="work_task" {...step.cover}>
      <StepBar
        kind="work_task"
        seconds={step.seconds}
        saveState={saveState}
        savedText="Your work is saved"
        leaves={step.leaves}
      />
      {step.isTimeUp && <TimeUp isSubmitting={step.isSubmitting} onNext={() => void step.reload()} />}

      <FormProvider {...form}>
        <div
          className={cn(
            'grid min-w-0 gap-6 lg:gap-8',
            !project && 'mx-auto w-full max-w-300 items-start lg:grid-cols-[minmax(0,1fr)_minmax(0,1.35fr)]',
          )}
        >
          {brief}
          <div className="flex min-w-0 flex-col gap-6">
            {project && (
              <ProjectRoom
                attemptId={attempt.id}
                project={project}
                isLocked={step.isLocked}
                isClipboardOff={isStrict}
                offsetMs={step.offsetMs}
                saveFirst={saveProject}
              />
            )}
            {otherWays.length > 0 && (
              <WorkFields
                attemptId={attempt.id}
                task={task}
                ways={otherWays}
                isLocked={step.isLocked}
                isStrict={isStrict}
              />
            )}
            {handIn}
          </div>
        </div>
      </FormProvider>
      <ChecksPanel latest={step.latest} camera={step.camera.state} videoRef={step.camera.videoRef} />

      <ConfirmDialog
        open={isFinishing && !step.isCovered}
        onOpenChange={setIsFinishing}
        title="Submit your work?"
        description={
          isEmpty
            ? 'You have not added anything yet. You cannot come back after this.'
            : 'You cannot change your work after this.'
        }
        confirmLabel="Submit my work"
        cancelLabel="Keep going"
        confirmVariant="default"
        isConfirming={step.isSubmitting}
        onConfirm={() => step.finish(() => setIsFinishing(false))}
      />
    </ScreenCover>
  );
}

function Attachments({ attemptId, files }: { attemptId: string; files: WorkFile[] }) {
  const link = useAttachmentLink(attemptId);
  const open = (id: string) => {
    // Opened at once: a tab opened after waiting is blocked as a pop-up.
    const tab = window.open('', '_blank');
    if (!tab) return notify.warning('Your browser blocked the file. Allow pop-ups for this page and try again.');
    link.mutate(id, {
      onSuccess: ({ url }) => {
        tab.opener = null;
        tab.location.href = url;
      },
      onError: (error) => {
        tab.close();
        notify.danger(errorText(error));
      },
    });
  };

  return (
    <div className="flex flex-col gap-2">
      <h2 className="text-lg">Files for you</h2>
      <ul className="flex flex-col items-start gap-2">
        {files.map(({ id, filename, size }) => (
          <li key={id} className="max-w-full">
            <Button
              type="button"
              variant="outline"
              className="h-auto min-h-11 max-w-full whitespace-normal"
              disabled={link.isPending}
              onClick={() => open(id)}
            >
              <DownloadIcon aria-hidden />
              <span className="min-w-0 wrap-anywhere">{filename}</span>
              <span className="font-normal whitespace-nowrap">{fileSize(size)}</span>
            </Button>
          </li>
        ))}
      </ul>
    </div>
  );
}

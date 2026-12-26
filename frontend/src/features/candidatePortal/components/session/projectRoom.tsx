'use client';

import { CheckIcon, ExternalLinkIcon, PlayIcon, XIcon } from 'lucide-react';
import { useEffect, useEffectEvent, useId, useState } from 'react';
import { useController, useFormContext } from 'react-hook-form';

import { CodeEditor } from '@/components/codeEditor';
import { ProjectFileList } from '@/components/projectFileList';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { MAX_FILE_LENGTH, syntaxOf } from '@/lib/projectFiles';
import { cn } from '@/lib/utils';

import { useProjectRun } from '../../api/hooks/useProjectRun';
import { errorText } from '../../display';
import type { WorkInput } from '../../schema';
import type { ProjectRun, WorkTask } from '../../types';
import { StartOverButton } from './startOverButton';
import { hiddenOnPhones, WorkspaceTabs } from './workspaceTabs';

type Tab = 'code' | 'tests' | 'preview';
const TABS = [
  { value: 'code', label: 'Code' },
  { value: 'tests', label: 'Tests' },
  { value: 'preview', label: 'Preview' },
] as const;

/** The server closes a preview 10 minutes after the last call. Ask again this long before. */
const KEEP_OPEN_MS = 90_000;

type ProjectRoomProps = {
  attemptId: string;
  project: NonNullable<WorkTask['project']>;
  isLocked: boolean;
  isClipboardOff: boolean;
  /** Added to this computer's clock to get the server's. */
  offsetMs: number;
  /** Tests and preview use what is saved. */
  saveFirst: () => Promise<unknown>;
};

/** A project of several files with its tests and a live preview. Use inside the FormProvider of the work task. */
export function ProjectRoom({ attemptId, project, isLocked, isClipboardOff, offsetMs, saveFirst }: ProjectRoomProps) {
  const { control } = useFormContext<WorkInput>();
  const { field, fieldState } = useController({ control, name: 'project_files' });
  const files = field.value;
  const [path, setPath] = useState(files[0]?.path ?? '');
  const [tab, setTab] = useState<Tab>('code');
  // The last preview that opened. It stays in the frame while the next one starts.
  const [preview, setPreview] = useState<ProjectRun | null>(null);
  const tests = useProjectRun(attemptId, 'tests', saveFirst);
  const opening = useProjectRun(attemptId, 'preview', saveFirst);

  const file = files.find((item) => item.path === path) ?? files[0];
  const starter = project.starter_files.find((item) => item.path === file?.path);
  // The server runs one thing at a time.
  const canRun = !isLocked && !tests.isPending && !opening.isPending && !fieldState.error;

  const write = (content: string) =>
    field.onChange(files.map((item) => (item.path === file.path ? { ...item, content } : item)));
  const runTests = () => {
    if (!canRun || !project.can_run) return;
    setTab('tests');
    tests.mutate();
  };
  const openPreview = () => opening.mutate(undefined, { onSuccess: setPreview });

  const keepOpen = useEffectEvent(() => {
    if (canRun) openPreview();
  });
  const expiresAt = preview?.url ? preview.expires_at : null;
  useEffect(() => {
    if (!expiresAt) return;
    const ms = Date.parse(expiresAt) - (Date.now() + offsetMs) - KEEP_OPEN_MS;
    const timer = setTimeout(() => keepOpen(), Math.max(ms, 10_000));
    return () => clearTimeout(timer);
  }, [expiresAt, offsetMs]);

  return (
    <section aria-label="Your project" className="flex min-w-0 flex-col gap-4">
      {project.can_run && <WorkspaceTabs tabs={TABS} value={tab} onChange={setTab} />}
      {fieldState.error && (
        <p role="alert" className="rounded-lg bg-danger p-4 text-danger-foreground">
          {fieldState.error.message ?? 'One of the files is too large. It is not saved until it is smaller.'}
        </p>
      )}
      <div
        className={cn(
          'grid min-w-0 gap-5 panel:grid-cols-[13rem_minmax(0,1fr)]',
          project.can_run && 'xl:grid-cols-[13rem_minmax(0,1.3fr)_minmax(0,1fr)]',
        )}
      >
        <ProjectFileList
          files={files}
          currentPath={file?.path ?? ''}
          kit={project.kit.kit}
          isLocked={isLocked}
          onOpen={setPath}
          onAdd={(next) => {
            field.onChange([...files, { path: next, content: '' }]);
            setPath(next);
          }}
          onRemove={(removed) => {
            const rest = files.filter((item) => item.path !== removed);
            field.onChange(rest);
            setPath(rest[0]?.path ?? '');
          }}
          className={hiddenOnPhones(tab !== 'code')}
        />

        <div className={cn('flex min-w-0 flex-col gap-5', hiddenOnPhones(tab === 'preview'))}>
          {file ? (
            <CodeEditor
              key={file.path}
              label={`Code of ${file.path}`}
              syntax={syntaxOf(file.path)}
              value={file.content}
              maxLength={MAX_FILE_LENGTH}
              isReadOnly={isLocked}
              isClipboardOff={isClipboardOff}
              onChange={write}
              onRun={project.can_run ? runTests : undefined}
              className={hiddenOnPhones(tab !== 'code')}
              toolbar={
                <>
                  <span className="min-w-0 font-mono wrap-anywhere">{file.path}</span>
                  {starter && (
                    <StartOverButton
                      key={file.path}
                      value={file.content}
                      original={starter.content}
                      disabled={isLocked}
                      onChange={write}
                    />
                  )}
                </>
              }
            />
          ) : (
            <p className="rounded-xl bg-muted p-6">There are no files yet. Add one to start.</p>
          )}
          {project.can_run && (
            <ProjectTests
              run={tests.data}
              error={tests.error}
              isRunning={tests.isPending}
              canRun={canRun}
              onRun={runTests}
              className={hiddenOnPhones(tab !== 'tests')}
            />
          )}
        </div>

        {project.can_run && (
          <ProjectPreview
            preview={preview}
            error={opening.error}
            isOpening={opening.isPending}
            canOpen={canRun}
            onOpen={openPreview}
            className={cn('panel:col-span-2 xl:col-span-1', hiddenOnPhones(tab !== 'preview'))}
          />
        )}
      </div>
    </section>
  );
}

type ProjectTestsProps = {
  run: ProjectRun | undefined;
  error: Error | null;
  isRunning: boolean;
  canRun: boolean;
  onRun: () => void;
  className?: string;
};

function ProjectTests({ run, error, isRunning, canRun, onRun, className }: ProjectTestsProps) {
  const id = useId();
  const passed = run?.results.filter((result) => result.passed).length ?? 0;
  const isAllPassed = !!run?.results.length && passed === run.results.length;

  return (
    <section aria-labelledby={id} className={cn('flex min-w-0 flex-col gap-4', className)}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <h2 id={id}>Tests</h2>
          <Badge role="status" variant={!run ? 'secondary' : isAllPassed ? 'success' : 'warning'}>
            {isRunning
              ? 'Running…'
              : !run
                ? 'Not run yet'
                : run.results.length
                  ? `${passed} of ${run.results.length} passed`
                  : 'Did not run'}
          </Badge>
        </div>
        <Button type="button" variant="outline" disabled={!canRun} onClick={onRun}>
          <PlayIcon aria-hidden />
          {isRunning ? 'Running…' : 'Run tests'}
        </Button>
      </div>
      {error && <Problem text={errorText(error)} />}
      {run && !run.results.length && <p>{run.message}</p>}
      {run && run.results.length > 0 && (
        <ul className="flex flex-col gap-2">
          {run.results.map((result, index) => (
            <li
              // Two tests can have the same name.
              key={index}
              className={cn(
                'flex min-w-0 gap-3 rounded-lg px-4 py-3',
                result.passed ? 'bg-success text-success-foreground' : 'bg-danger text-danger-foreground',
              )}
            >
              {result.passed ? (
                <CheckIcon role="img" aria-label="Passed" className="size-5 shrink-0" />
              ) : (
                <XIcon role="img" aria-label="Failed" className="size-5 shrink-0" />
              )}
              <span className="min-w-0">
                <strong className="wrap-anywhere">{result.name}</strong>
                {result.error && (
                  <span className="block font-mono text-sm wrap-anywhere whitespace-pre-wrap">{result.error}</span>
                )}
              </span>
            </li>
          ))}
        </ul>
      )}
      {run?.output && <Output text={run.output} />}
      <p className="text-muted-foreground">More tests run after you submit.</p>
    </section>
  );
}

/** Only the sandbox of the backend goes into the frame, whatever the answer says. */
const isPreviewAddress = (url: string) => /^https:\/\/[\w-]+(\.[\w-]+)*\.e2b\.app(\/|$)/i.test(url);

type ProjectPreviewProps = {
  preview: ProjectRun | null;
  error: Error | null;
  isOpening: boolean;
  canOpen: boolean;
  onOpen: () => void;
  className?: string;
};

function ProjectPreview({ preview, error, isOpening, canOpen, onOpen, className }: ProjectPreviewProps) {
  const id = useId();
  const url = preview?.url && isPreviewAddress(preview.url) ? preview.url : null;

  return (
    <section aria-labelledby={id} className={cn('flex min-w-0 flex-col gap-4', className)}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id={id}>Preview</h2>
        <Button type="button" variant="outline" disabled={!canOpen} onClick={onOpen}>
          <ExternalLinkIcon aria-hidden />
          {isOpening ? 'Opening…' : url ? 'Update preview' : 'Open preview'}
        </Button>
      </div>
      {error && <Problem text={errorText(error)} />}
      {preview && !url && <p role="status">{preview.message}</p>}
      {preview?.output && !url && <Output text={preview.output} />}
      {url ? (
        <iframe
          title="Preview of your project"
          src={url}
          // Its own origin, so it cannot reach this page. It may not open windows or move this page either.
          sandbox="allow-scripts allow-same-origin allow-forms"
          referrerPolicy="no-referrer"
          className="h-120 w-full flex-1 rounded-xl border bg-background"
        />
      ) : (
        <div className="grid min-h-60 flex-1 place-items-center rounded-xl bg-muted p-6 text-center">
          <p className="max-w-prose">
            {isOpening
              ? 'Your project is starting. This can take a minute.'
              : 'Open the preview to see your project here.'}
          </p>
        </div>
      )}
    </section>
  );
}

const Problem = ({ text }: { text: string }) => (
  <p role="alert" className="rounded-lg bg-danger p-4 text-danger-foreground">
    {text}
  </p>
);

const Output = ({ text }: { text: string }) => (
  <pre
    tabIndex={0}
    aria-label="What the program printed"
    className="max-h-80 overflow-auto rounded-lg bg-code p-4 font-mono text-sm wrap-anywhere whitespace-pre-wrap text-primary-foreground"
  >
    {text}
  </pre>
);

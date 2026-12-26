'use client';

import { useId, useState } from 'react';
import { useController, useFormContext } from 'react-hook-form';

import { CodeEditor } from '@/components/codeEditor';
import { ConfirmDialog } from '@/components/confirmDialog';
import { FilterPills } from '@/components/filterPills';
import { Panel } from '@/components/panel';
import { ProjectFileList } from '@/components/projectFileList';
import { SelectBox } from '@/components/selectBox';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { FieldError } from '@/components/ui/field';
import { Label } from '@/components/ui/label';
import { MAX_FILE_LENGTH, MAX_HIDDEN_FILES, MAX_PROJECT_FILES, syntaxOf } from '@/lib/projectFiles';

import { useAskAi } from '../../api/campaignCache';
import { campaignsService } from '../../api/campaignsService';
import { useProjectKits } from '../../api/hooks/useProjectKits';
import { count, getErrorText, KIT_LABELS } from '../../display';
import { newProject, type ProjectInput, type WorkTaskInput } from '../../schema';
import type { AiJob, ProjectContent } from '../../types';
import { isWorking } from './askAi';
import { ProblemNotice } from './setupParts';

type FileGroup = 'starter_files' | 'hidden_tests' | 'solution';
const GROUPS: Record<FileGroup, { label: string; about: string; empty: string }> = {
  starter_files: {
    label: 'Starter files',
    about: 'People start with these files. Tests in here can be seen and run.',
    empty: 'People need at least one file to start with.',
  },
  hidden_tests: {
    label: 'Hidden tests',
    about: 'They run after submitting and can give marks. People never see them.',
    empty: 'There are no hidden tests yet.',
  },
  solution: {
    label: 'Solution',
    about: 'One right answer, to check the hidden tests with. People never see it.',
    empty: 'There is no solution yet.',
  },
};
const GROUP_OPTIONS = (Object.keys(GROUPS) as FileGroup[]).map((value) => ({ value, label: GROUPS[value].label }));

type ProjectEditorProps = {
  campaignId: string;
  stepId: string;
  /** What is saved now. The check of the hidden tests uses it. */
  saved: ProjectContent | null;
  /** The last check of the hidden tests. */
  job: AiJob | null;
  isDirty: boolean;
  isReadOnly: boolean;
};

/** The kit and the files of a project. Inside the form of the task. */
export function ProjectEditor({ campaignId, stepId, saved, job, isDirty, isReadOnly }: ProjectEditorProps) {
  const id = useId();
  const { control } = useFormContext<WorkTaskInput>();
  const { field, fieldState } = useController({ control, name: 'project' });
  const kits = useProjectKits(!isReadOnly);
  const [nextKit, setNextKit] = useState<string | null>(null);
  const project = field.value;
  const kit = kits.data?.items.find((item) => item.kit === project?.kit);
  const kitOptions = kits.data?.items.map((item) => ({ value: item.kit, label: `${item.name}: ${item.includes}` }));
  const kitName = project ? (KIT_LABELS[project.kit] ?? project.kit) : '';

  const chooseKit = (next: string) => {
    if (!next || next === project?.kit) return;
    const isUntouched = !project || JSON.stringify(project) === JSON.stringify(newProject(project.kit));
    if (isUntouched) field.onChange(newProject(next));
    else setNextKit(next);
  };

  return (
    <Panel as="div" role="group" aria-label="Project">
      <div>
        <h4 className="font-bold">Project files</h4>
        <p className="text-muted-foreground">A project has no internet, and nothing else can be installed.</p>
      </div>
      {isReadOnly ? (
        <p>
          <strong>Kit:</strong> {kitName || 'Not chosen'}
        </p>
      ) : (
        <div className="flex max-w-lg flex-col gap-2">
          <Label htmlFor={`${id}-kit`}>Kit</Label>
          <SelectBox
            id={`${id}-kit`}
            // Also while the kits load, or when they could not be loaded.
            options={kitOptions ?? (project ? [{ value: project.kit, label: kitName }] : [])}
            value={project?.kit ?? ''}
            placeholder={kits.isPending ? 'Loading the kits…' : 'Choose a kit'}
            disabled={!kitOptions}
            onValueChange={chooseKit}
            aria-describedby={`${id}-rules`}
          />
          <p id={`${id}-rules`} className="text-muted-foreground">
            {kit ? kit.rules.replaceAll('`', '') : 'The kit decides what is installed.'}
          </p>
          {kits.error && (
            <ProblemNotice>
              {getErrorText(kits.error)}{' '}
              <button type="button" className="font-bold underline" onClick={() => void kits.refetch()}>
                Try again
              </button>
            </ProblemNotice>
          )}
        </div>
      )}
      {project && (
        <ProjectFiles key={project.kit} project={project} isReadOnly={isReadOnly} onChange={field.onChange} />
      )}
      <FieldError
        errors={(Object.keys(GROUPS) as FileGroup[]).map(
          // The schema reports on a whole list, which the type of the error does not show.
          (group) => (fieldState.error as Partial<Record<FileGroup, { message?: string }>> | undefined)?.[group],
        )}
      />
      {saved && project && (
        <TestCheck
          campaignId={campaignId}
          stepId={stepId}
          project={saved}
          job={job}
          isDirty={isDirty}
          isReadOnly={isReadOnly}
        />
      )}
      <ConfirmDialog
        open={nextKit !== null}
        onOpenChange={(open) => !open && setNextKit(null)}
        title="Change the kit?"
        description="All files of this project are replaced, also the hidden tests and the solution."
        confirmLabel="Change the kit"
        cancelLabel="Keep my files"
        onConfirm={() => {
          if (nextKit) field.onChange(newProject(nextKit));
          setNextKit(null);
        }}
      />
    </Panel>
  );
}

type ProjectFilesProps = {
  project: ProjectInput;
  isReadOnly: boolean;
  onChange: (project: ProjectInput) => void;
};

function ProjectFiles({ project, isReadOnly, onChange }: ProjectFilesProps) {
  const [group, setGroup] = useState<FileGroup>('starter_files');
  const [path, setPath] = useState('');
  const files = project[group];
  const file = files.find((item) => item.path === path) ?? files[0];
  const { about, empty } = GROUPS[group];
  const setFiles = (next: ProjectInput[FileGroup]) => onChange({ ...project, [group]: next });

  return (
    <>
      <FilterPills label="Files" options={GROUP_OPTIONS} value={group} onValueChange={setGroup} />
      <div className="flex flex-wrap items-center gap-3">
        <p>{about}</p>
        {group !== 'starter_files' && <Badge variant="secondary">Hidden from candidates</Badge>}
      </div>
      <div className="grid min-w-0 gap-5 panel:grid-cols-[13rem_minmax(0,1fr)]">
        <ProjectFileList
          // Another group has its own open questions, such as "Delete this file?".
          key={group}
          files={files}
          currentPath={file?.path ?? ''}
          kit={project.kit}
          isLocked={isReadOnly}
          maxFiles={group === 'hidden_tests' ? MAX_HIDDEN_FILES : MAX_PROJECT_FILES}
          headingAs="h5"
          onOpen={setPath}
          onAdd={(next) => {
            setFiles([...files, { path: next, content: '' }]);
            setPath(next);
          }}
          onRemove={(removed) => {
            setFiles(files.filter((item) => item.path !== removed));
            setPath('');
          }}
        />
        {file ? (
          <CodeEditor
            // Another file is another text, with its own "undo".
            key={`${group}/${file.path}`}
            label={`${GROUPS[group].label}, ${file.path}`}
            syntax={syntaxOf(file.path)}
            value={file.content}
            maxLength={MAX_FILE_LENGTH}
            isReadOnly={isReadOnly}
            onChange={(content) =>
              setFiles(files.map((item) => (item.path === file.path ? { ...item, content } : item)))
            }
            toolbar={<span className="min-w-0 font-mono wrap-anywhere">{file.path}</span>}
          />
        ) : (
          <p className="rounded-xl bg-muted p-6">{empty}</p>
        )}
      </div>
    </>
  );
}

type TestCheckProps = Omit<ProjectEditorProps, 'saved'> & { project: ProjectContent };

/** Runs the saved hidden tests with the saved solution. */
function TestCheck({ campaignId, stepId, project, job, isDirty, isReadOnly }: TestCheckProps) {
  const check = useAskAi(campaignId, () => campaignsService.checkProject(stepId));
  const { hidden_tests, solution, test_count, check_problems } = project;
  const isChecking = check.isPending || isWorking(job);
  const canCheck = hidden_tests.length > 0 && solution.length > 0;

  const status = isChecking
    ? 'Checking the hidden tests…'
    : isDirty
      ? 'Save first. Then you can check the hidden tests.'
      : !canCheck
        ? 'Add hidden tests and a solution to check that the tests are right.'
        : test_count === null
          ? 'The hidden tests are not checked yet.'
          : `${count(test_count, 'hidden test')} checked. All pass with the solution.`;

  return (
    <div className="flex flex-col gap-3 border-t pt-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p role="status" className="min-w-0 flex-1 basis-64">
          {status}
        </p>
        {!isReadOnly && canCheck && (
          <Button type="button" variant="outline" disabled={isChecking || isDirty} onClick={() => check.mutate(false)}>
            {test_count === null ? 'Check the tests' : 'Check again'}
          </Button>
        )}
      </div>
      {!isChecking && !isDirty && check_problems.length > 0 && (
        <ul className="list-disc space-y-1 rounded-lg bg-warning py-3 pr-4 pl-9 text-warning-foreground">
          {check_problems.map((text) => (
            <li key={text} className="wrap-anywhere">
              {text}
            </li>
          ))}
        </ul>
      )}
      {check.error && <ProblemNotice>{getErrorText(check.error)}</ProblemNotice>}
    </div>
  );
}

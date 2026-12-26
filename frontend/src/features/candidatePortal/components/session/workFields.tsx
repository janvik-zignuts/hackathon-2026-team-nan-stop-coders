'use client';

import { CodeXmlIcon, FileTextIcon, LinkIcon, PaperclipIcon, type LucideIcon } from 'lucide-react';
import { useState } from 'react';
import { useController, useFormContext, useWatch } from 'react-hook-form';

import { CodeEditor } from '@/components/codeEditor';
import { EDITOR_CONTROL } from '@/components/editorButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { PillButton } from '@/components/pillButton';
import { SelectBox } from '@/components/selectBox';
import { plural } from '@/lib/plural';
import { cn } from '@/lib/utils';

import { languageNames } from '../../display';
import { MAX_ANSWER_TEXT, MAX_CODE, type WorkInput } from '../../schema';
import { CODE_LANGUAGES, type CodeTask, type SubmitAs, type WorkTask } from '../../types';
import { useCodeRuns } from '../../useCodeRuns';
import { CodeTests } from './codeTests';
import { StartOverButton } from './startOverButton';
import { WorkFiles } from './workFiles';

type Way = Exclude<SubmitAs, 'project'>;
const WAYS: Record<Way, { label: string; Icon: LucideIcon }> = {
  text: { label: 'Write', Icon: FileTextIcon },
  code: { label: 'Code', Icon: CodeXmlIcon },
  link: { label: 'Link', Icon: LinkIcon },
  file: { label: 'Files', Icon: PaperclipIcon },
};

type WorkFieldsProps = {
  attemptId: string;
  task: WorkTask;
  /** What this task accepts. Any one of them is enough, and all of them are kept. */
  ways: readonly Way[];
  isLocked: boolean;
  isStrict: boolean;
};

/** Everything a task can ask for, except a project. Use inside the FormProvider of the work task. */
export function WorkFields({ attemptId, task, ways, isLocked, isStrict }: WorkFieldsProps) {
  const [chosen, setChosen] = useState<Way>(ways[0]);

  return (
    <section aria-label="Your work" className="flex min-w-0 flex-col gap-4">
      {ways.length > 1 && (
        <div className="flex flex-col gap-2">
          <div role="group" aria-label="Kind of answer" className="flex flex-wrap gap-2">
            {ways.map((way) => {
              const { label, Icon } = WAYS[way];
              return (
                <PillButton key={way} pressed={way === chosen} onClick={() => setChosen(way)}>
                  <Icon aria-hidden />
                  {label}
                </PillButton>
              );
            })}
          </div>
          <p className="text-muted-foreground">One of them is enough. Everything you add is handed in.</p>
        </div>
      )}
      <fieldset disabled={isLocked} className="min-w-0">
        <legend className="sr-only">{WAYS[chosen].label}</legend>
        {chosen === 'text' && <TextAnswer />}
        {chosen === 'code' && (
          <CodeField attemptId={attemptId} codeTask={task.code_task} isLocked={isLocked} isStrict={isStrict} />
        )}
        {chosen === 'link' && (
          <TextField<WorkInput>
            name="link"
            type="url"
            inputMode="url"
            label="Link to your work"
            placeholder="https://"
            description="Check that people with the link can open it."
          />
        )}
        {chosen === 'file' && (
          <WorkFiles
            attemptId={attemptId}
            files={task.work.files}
            extensions={task.accepted_extensions}
            maxFiles={task.max_files}
            isLocked={isLocked}
          />
        )}
      </fieldset>
    </section>
  );
}

function TextAnswer() {
  const { control } = useFormContext<WorkInput>();
  const text = useWatch({ control, name: 'text' });
  const words = text.trim().split(/\s+/).filter(Boolean).length;
  return (
    <TextAreaField<WorkInput>
      name="text"
      label="Your answer"
      rows={13}
      maxLength={MAX_ANSWER_TEXT}
      description={<span className="tabular-nums">{plural(words, 'word')} written</span>}
    />
  );
}

type CodeFieldProps = { attemptId: string; codeTask: CodeTask | null; isLocked: boolean; isStrict: boolean };

function CodeField({ attemptId, codeTask, isLocked, isStrict }: CodeFieldProps) {
  const { control } = useFormContext<WorkInput>();
  const { field: code } = useController({ control, name: 'code' });
  const { field: language } = useController({ control, name: 'language' });
  const runs = useCodeRuns({ attemptId, language: language.value, code: code.value });

  const languages = codeTask?.languages.length ? codeTask.languages : CODE_LANGUAGES;
  const samples = codeTask?.sample_tests ?? [];
  const canRunHere = !!codeTask?.can_run.includes(language.value);
  const starter = codeTask?.starter[language.value] ?? '';

  const changeLanguage = (next: string) => {
    const chosen = languages.find((item) => item === next);
    if (!chosen) return;
    // Own work stays. Only code that nobody changed makes room for the first code of the other language.
    if (!code.value.trim() || code.value === starter) code.onChange(codeTask?.starter[chosen] ?? '');
    language.onChange(chosen);
  };
  const runExamples = () => {
    if (!isLocked && canRunHere && runs.canRun && samples.length) runs.runExamples();
  };

  return (
    <div className="flex min-w-0 flex-col gap-5">
      <CodeEditor
        // Another language is another text, with its own "undo".
        key={language.value}
        label={`Your code, ${languageNames[language.value]}`}
        syntax={language.value}
        value={code.value}
        maxLength={MAX_CODE}
        isReadOnly={isLocked}
        isClipboardOff={isStrict}
        onChange={code.onChange}
        onRun={runExamples}
        toolbar={
          <>
            <SelectBox
              aria-label="Language"
              options={languages.map((item) => ({ value: item, label: languageNames[item] }))}
              value={language.value}
              disabled={isLocked}
              onValueChange={changeLanguage}
              className={cn(EDITOR_CONTROL, 'w-40 data-[size=default]:h-10 [&_svg]:text-primary-foreground')}
            />
            {starter && (
              <StartOverButton
                key={language.value}
                value={code.value}
                original={starter}
                disabled={isLocked}
                onChange={code.onChange}
              />
            )}
          </>
        }
      />
      {canRunHere ? (
        <>
          <p className="text-muted-foreground">
            Your program reads from standard input and prints to standard output.
            {language.value === 'java' && ' The class is called Main.'} More tests can run after you submit.
          </p>
          <CodeTests samples={samples} runs={runs} isLocked={isLocked} onRunExamples={runExamples} />
        </>
      ) : (
        <p className="text-muted-foreground">
          Code in {languageNames[language.value]} cannot run here right now. You can still submit it.
        </p>
      )}
    </div>
  );
}

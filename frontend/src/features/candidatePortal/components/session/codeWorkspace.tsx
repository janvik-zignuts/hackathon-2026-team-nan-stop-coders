'use client';

import { useState, type ReactNode, type Ref } from 'react';

import { CodeEditor } from '@/components/codeEditor';
import { EDITOR_CONTROL } from '@/components/editorButton';
import { Panel } from '@/components/panel';
import { SelectBox } from '@/components/selectBox';
import { Badge } from '@/components/ui/badge';
import { CODE_LANGUAGES, languageNames, type CodeLanguage } from '@/lib/codeLanguages';
import { plural } from '@/lib/plural';
import { cn } from '@/lib/utils';

import { MAX_CODE } from '../../schema';
import type { AnswerValue, TestQuestion } from '../../types';
import { StartOverButton } from './startOverButton';
import { hiddenOnPhones, WorkspaceTabs } from './workspaceTabs';

type Tab = 'problem' | 'code';
const TABS = [
  { value: 'problem', label: 'Problem' },
  { value: 'code', label: 'Code' },
] as const;

type CodeWorkspaceProps = {
  question: TestQuestion;
  /** Such as "Question 2 of 3". */
  title: string;
  headingRef: Ref<HTMLHeadingElement>;
  value: { language: CodeLanguage; code: string } | undefined;
  isLocked: boolean;
  onChange: (value: AnswerValue, isTyping: boolean) => void;
  /** Buttons to move between the questions. */
  actions: ReactNode;
};

/**
 * One code question of a test: the problem beside the editor. The code is not run: AI reads it after the test. Give it
 * a `key` for each question.
 */
export function CodeWorkspace({ question, title, headingRef, value, isLocked, onChange, actions }: CodeWorkspaceProps) {
  const offered = CODE_LANGUAGES.filter((language) => question.starter[language] !== undefined);
  const languages = offered.length ? offered : CODE_LANGUAGES;
  const [language, setLanguage] = useState<CodeLanguage>(value?.language ?? languages[0]);
  // The server keeps one answer. Here each language keeps its own text, so switching back loses nothing.
  const [drafts, setDrafts] = useState<Partial<Record<CodeLanguage, string>>>(() => ({
    ...question.starter,
    ...(value?.code && { [value.language]: value.code }),
  }));
  const [tab, setTab] = useState<Tab>('problem');
  const starter = question.starter[language] ?? '';
  const code = drafts[language] ?? '';

  const write = (next: string, isTyping: boolean) => {
    setDrafts((current) => ({ ...current, [language]: next }));
    // The code they started with is not an answer.
    onChange({ language, code: next === starter ? '' : next }, isTyping);
  };
  const changeLanguage = (next: string) => {
    const chosen = languages.find((item) => item === next);
    if (!chosen) return;
    setLanguage(chosen);
    // Only a language with own work replaces the saved answer.
    const draft = drafts[chosen] ?? '';
    if (draft.trim() && draft !== question.starter[chosen]) onChange({ language: chosen, code: draft }, false);
  };

  return (
    <div className="flex min-w-0 flex-col gap-4">
      <WorkspaceTabs tabs={TABS} value={tab} onChange={setTab} />
      <div className="grid min-w-0 gap-8 panel:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)] xl:grid-cols-[minmax(0,30rem)_minmax(0,1fr)]">
        <article className={cn('flex min-w-0 flex-col gap-5', hiddenOnPhones(tab !== 'problem'))}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h1 ref={headingRef} tabIndex={-1} className="text-2xl outline-none">
              {title}
            </h1>
            <Badge variant="secondary">{plural(question.marks, 'mark')}</Badge>
          </div>
          <p className="text-lg wrap-break-word whitespace-pre-wrap">{question.body}</p>
          {question.sample_tests.map((example, index) => (
            <Panel key={index} tone="mint" as="div" className="gap-3">
              <strong>Example {question.sample_tests.length > 1 && index + 1}</strong>
              <dl className="flex flex-col gap-3">
                <Sample label="Input" text={example.input} />
                <Sample label="Expected output" text={example.output} />
              </dl>
            </Panel>
          ))}
          <p className="text-muted-foreground">Your code does not run here. It is read after you submit the test.</p>
        </article>

        <div className="flex min-w-0 flex-col gap-5">
          <CodeEditor
            // Another language is another text, with its own "undo".
            key={language}
            label={`Your code, ${languageNames[language]}`}
            syntax={language}
            value={code}
            maxLength={MAX_CODE}
            isReadOnly={isLocked}
            isClipboardOff
            onChange={(next) => write(next, true)}
            className={hiddenOnPhones(tab !== 'code')}
            toolbar={
              <>
                <div className="flex items-center gap-2.5">
                  <span aria-hidden className="max-panel:hidden">
                    Language
                  </span>
                  <SelectBox
                    aria-label="Language"
                    options={languages.map((item) => ({ value: item, label: languageNames[item] }))}
                    value={language}
                    disabled={isLocked}
                    onValueChange={changeLanguage}
                    className={cn(EDITOR_CONTROL, 'w-40 data-[size=default]:h-10 [&_svg]:text-primary-foreground')}
                  />
                </div>
                <StartOverButton
                  key={language}
                  value={code}
                  original={starter}
                  disabled={isLocked}
                  onChange={(next) => write(next, false)}
                />
              </>
            }
          />
        </div>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4">{actions}</div>
    </div>
  );
}

function Sample({ label, text }: { label: string; text: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-sm font-bold text-muted-foreground">{label}</dt>
      <dd className="font-mono text-[0.9375rem] wrap-break-word whitespace-pre-wrap">{text || '(empty)'}</dd>
    </div>
  );
}

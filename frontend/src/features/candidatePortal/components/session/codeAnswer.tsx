'use client';

import { PlayIcon } from 'lucide-react';
import { useId, useState } from 'react';

import { SelectBox } from '@/components/selectBox';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';

import { useRunCode } from '../../api/hooks/useRunCode';
import { errorText, languageNames } from '../../display';
import { CODE_LANGUAGES, type AnswerValue, type CodeLanguage, type TestQuestion } from '../../types';

const MAX_CODE = 50_000;

type CodeAnswerProps = {
  attemptId: string;
  question: TestQuestion;
  value: { language: CodeLanguage; code: string } | undefined;
  onChange: (value: AnswerValue, isTyping: boolean) => void;
};

export function CodeAnswer({ attemptId, question, value, onChange }: CodeAnswerProps) {
  const id = useId();
  const run = useRunCode(attemptId);
  const offered = CODE_LANGUAGES.filter((language) => question.starter[language] !== undefined);
  const languages = offered.length ? offered : CODE_LANGUAGES;
  const [language, setLanguage] = useState<CodeLanguage>(value?.language ?? languages[0]);
  // The server keeps one answer. Here each language keeps its own text, so switching back loses nothing.
  const [drafts, setDrafts] = useState<Partial<Record<CodeLanguage, string>>>(() => ({
    ...question.starter,
    ...(value && { [value.language]: value.code }),
  }));
  const code = drafts[language] ?? '';

  return (
    <div className="flex flex-col gap-4">
      {question.sample_tests.length > 0 && (
        <div className="flex flex-col gap-2">
          <h2 className="text-lg">Examples</h2>
          {question.sample_tests.map((test, index) => (
            <dl key={index} className="grid gap-2 rounded-lg bg-muted p-3 sm:grid-cols-2">
              <Sample label="Input" text={test.input} />
              <Sample label="Expected output" text={test.output} />
            </dl>
          ))}
        </div>
      )}
      <div className="flex max-w-60 flex-col gap-1.5">
        <Label htmlFor={`${id}-language`}>Language</Label>
        <SelectBox
          id={`${id}-language`}
          options={languages.map((item) => ({ value: item, label: languageNames[item] }))}
          value={language}
          onValueChange={(next) => {
            const chosen = languages.find((item) => item === next);
            if (!chosen) return;
            setLanguage(chosen);
            // Only a language with own work replaces the saved answer: starter code is not an answer.
            const draft = drafts[chosen] ?? '';
            if (draft.trim() && draft !== question.starter[chosen]) onChange({ language: chosen, code: draft }, false);
          }}
        />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={`${id}-code`}>Your code</Label>
        <Textarea
          id={`${id}-code`}
          rows={14}
          maxLength={MAX_CODE}
          spellCheck={false}
          autoCapitalize="none"
          autoCorrect="off"
          className="font-mono text-sm leading-relaxed"
          value={code}
          onChange={(event) => {
            const next = event.target.value;
            setDrafts((current) => ({ ...current, [language]: next }));
            onChange({ language, code: next }, true);
          }}
        />
      </div>
      <Button
        type="button"
        variant="outline"
        className="self-start"
        disabled={run.isPending || !code.trim()}
        onClick={() => run.mutate({ question_id: question.id, language, code })}
      >
        <PlayIcon aria-hidden />
        {run.isPending ? 'Running…' : 'Run the examples'}
      </Button>
      <div role="status" className="flex flex-col gap-2">
        {run.error && <p>{errorText(run.error)}</p>}
        {run.data && <p>{run.data.message}</p>}
        {run.data?.compile_error && (
          <dl className="rounded-lg border p-3">
            <Sample label="Error" text={run.data.compile_error} />
          </dl>
        )}
        {run.data?.results.map((result, index) => (
          <dl key={index} className="grid gap-2 rounded-lg border p-3 sm:grid-cols-3">
            <Sample label={result.passed ? 'Passed' : 'Not passed'} text={result.input} />
            <Sample label="Expected output" text={result.expected ?? ''} />
            <Sample label="Your output" text={result.output} />
            {result.error && <Sample label="Error" text={result.error} />}
          </dl>
        ))}
      </div>
    </div>
  );
}

function Sample({ label, text }: { label: string; text: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="font-mono text-sm wrap-break-word whitespace-pre-wrap">{text || '(empty)'}</dd>
    </div>
  );
}

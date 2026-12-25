import { CircleCheckIcon, CircleIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { countOf, LANGUAGE_LABELS } from '../labels';
import { CODE_LANGUAGES, type CodeContent, type CodeTest, type QuestionContent } from '../types';

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-2">
      <p className="font-bold">{title}</p>
      {children}
    </div>
  );
}

function CodeText({ label, text }: { label: string; text: string }) {
  return (
    <div className="min-w-0 space-y-1">
      <p className="text-sm text-muted-foreground">{label}</p>
      {/* Focusable, so that long lines can be scrolled with the keyboard. */}
      <pre
        tabIndex={0}
        role="region"
        aria-label={label}
        className="max-h-60 overflow-auto rounded-lg bg-muted px-3.5 py-2.5 font-mono text-[0.9375rem] group-data-tinted/panel:bg-background"
      >
        {text || <span className="font-sans text-muted-foreground">Empty</span>}
      </pre>
    </div>
  );
}

function Checks({ title, checks }: { title: string; checks: readonly CodeTest[] }) {
  return (
    <Part title={title}>
      <ol className="flex flex-col gap-3">
        {checks.map((check, index) => (
          <li key={index} className="grid gap-3 sm:grid-cols-2">
            <CodeText label={`Check ${index + 1}, input`} text={check.input} />
            <CodeText label={`Check ${index + 1}, expected output`} text={check.output} />
          </li>
        ))}
      </ol>
    </Part>
  );
}

function CodeDetails({ code }: { code: CodeContent }) {
  return (
    <>
      <Part title="Starting code">
        {CODE_LANGUAGES.map((language) => {
          const text = code.starter[language];
          return text === undefined ? null : <CodeText key={language} label={LANGUAGE_LABELS[language]} text={text} />;
        })}
      </Part>
      <Checks title="Sample checks, shown to candidates" checks={code.sample_tests} />
      <Checks title="Hidden checks, used for marking" checks={code.hidden_tests} />
    </>
  );
}

export function PointList({ points }: { points: readonly string[] }) {
  return (
    <Part title="What a good answer covers">
      <ul className="list-disc space-y-1 pl-5">
        {points.map((point, index) => (
          <li key={index} className="wrap-anywhere">
            {point}
          </li>
        ))}
      </ul>
    </Part>
  );
}

export const hasDetails = ({ type, expected_points }: QuestionContent) =>
  type === 'choice' || type === 'code' || expected_points.length > 0;

/** Everything about a question except its text: options, expected points, code and checks. */
export function QuestionDetails({ question }: { question: QuestionContent }) {
  const { type, options, correct_option, expected_points, code } = question;
  return (
    <div className="flex min-w-0 flex-col gap-4">
      {type === 'choice' && (
        <ul aria-label={countOf(options.length, 'option')} className="flex flex-col gap-2">
          {options.map((option, index) => {
            const isCorrect = index === correct_option;
            return (
              <li key={index} className="flex items-start gap-2">
                {isCorrect ? (
                  <CircleCheckIcon aria-hidden className="mt-0.5 size-5 shrink-0 text-primary" />
                ) : (
                  <CircleIcon aria-hidden className="mt-0.5 size-5 shrink-0 text-muted-foreground" />
                )}
                <span className="min-w-0 wrap-anywhere">
                  {isCorrect ? <strong>{option}</strong> : option}
                  {isCorrect && <span className="text-muted-foreground"> (correct answer)</span>}
                </span>
              </li>
            );
          })}
        </ul>
      )}
      {expected_points.length > 0 && <PointList points={expected_points} />}
      {code && <CodeDetails code={code} />}
    </div>
  );
}

/** Opens and closes the details of a question that is already in use. */
export function Disclosure({ label, children }: { label: string; children: ReactNode }) {
  return (
    <details>
      <summary className="w-fit cursor-pointer py-2 font-bold text-primary underline underline-offset-4 hover:text-primary-hover">
        {label}
      </summary>
      <div className="pt-2">{children}</div>
    </details>
  );
}

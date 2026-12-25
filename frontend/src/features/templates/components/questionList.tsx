import Link from 'next/link';

import { EmptyState } from '@/components/emptyState';
import { Illustration } from '@/components/illustration';
import { Button } from '@/components/ui/button';

import { interviewerDisplay } from '../interviewers';
import type { Question } from '../types';

type QuestionListProps = {
  questions: Question[];
  /** Omit to hide the actions. */
  actions?: {
    /** The question that is being replaced right now. */
    regeneratingId: string | undefined;
    onRegenerate: (question: Question) => void;
    onRemove: (question: Question) => void;
  };
};

export function QuestionList({ questions, actions }: QuestionListProps) {
  if (!questions.length) {
    return <EmptyState title="No questions left" description="Start from a ready-made template to get a new set." />;
  }

  return (
    <ol className="flex flex-col gap-4">
      {questions.map((question) => {
        const { name, role, illustration } = interviewerDisplay[question.interviewer];
        const hidden = <span className="sr-only">: {question.text}</span>;
        return (
          <li
            key={question.id}
            className="flex flex-wrap items-center gap-4 rounded-xl border px-5 py-4.5 max-sm:items-start"
          >
            <Illustration name={illustration} size={56} />
            <div className="min-w-0 flex-[1_1_12rem]">
              <p className="text-lg font-bold break-words">{question.text}</p>
              <p className="text-muted-foreground">
                {name}, {role}. {question.skill}, {question.minutes} min
              </p>
            </div>
            {actions && (
              <div className="flex flex-wrap gap-1">
                <Button
                  variant="ghost"
                  className="px-3"
                  nativeButton={false}
                  render={<Link href={`/templates/questions/${encodeURIComponent(question.id)}`} />}
                >
                  Edit{hidden}
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  className="px-3"
                  disabled={!!actions.regeneratingId}
                  aria-busy={actions.regeneratingId === question.id}
                  onClick={() => actions.onRegenerate(question)}
                >
                  Regenerate{hidden}
                </Button>
                <Button
                  type="button"
                  variant="ghost-destructive"
                  className="px-3"
                  onClick={() => actions.onRemove(question)}
                >
                  Remove{hidden}
                </Button>
              </div>
            )}
          </li>
        );
      })}
    </ol>
  );
}

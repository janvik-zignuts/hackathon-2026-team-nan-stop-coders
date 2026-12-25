import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import { getAnswerId } from '../answerItems';
import type { AnswerRef, ReportSkill } from '../types';

const LEVELS = [1, 2, 3, 4, 5];

/** Each skill with the reason for its level and the words it is based on. */
export function SkillList({
  skills,
  onOpenAnswer,
}: {
  skills: ReportSkill[];
  onOpenAnswer: (answer: AnswerRef) => void;
}) {
  return (
    <ul className="divide-y">
      {skills.map((skill) => {
        const { skill_id: id, name, level, level_text: levelText, reason, quote } = skill;
        return (
          <li
            key={id}
            className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-5 gap-y-2 py-4 panel:grid-cols-[minmax(0,1fr)_9rem_8.5rem]"
          >
            <div className="flex min-w-0 flex-col items-start gap-1 max-panel:col-span-2">
              <h3 className="text-lg wrap-break-word">{name}</h3>
              {reason && <p className="wrap-break-word">{reason}</p>}
              {quote && (
                <blockquote className="rounded-lg bg-muted px-3.5 py-2.5 wrap-break-word">“{quote}”</blockquote>
              )}
              {quote && getAnswerId(skill) && (
                <Button type="button" variant="ghost" className="-ml-3 px-3" onClick={() => onOpenAnswer(skill)}>
                  Read the answer
                  <span className="sr-only">about {name}</span>
                </Button>
              )}
            </div>
            <span aria-hidden className="grid grid-cols-5 gap-1 max-panel:w-36">
              {level !== null &&
                LEVELS.map((step) => (
                  <span key={step} className={cn('h-3.5 rounded-full', step <= level ? 'bg-primary' : 'bg-border')} />
                ))}
            </span>
            <strong className="tabular-nums max-panel:text-right">
              {level === null ? levelText : `${level}, ${levelText.toLowerCase()}`}
            </strong>
          </li>
        );
      })}
    </ul>
  );
}

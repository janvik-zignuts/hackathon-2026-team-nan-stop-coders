import { Illustration } from '@/components/illustration';
import { cn } from '@/lib/utils';

import { ROLE_DISPLAY } from '../labels';
import type { Interviewer } from '../types';
import { InterviewerStatus } from './interviewerStatus';

type InterviewerPickerProps = {
  interviewers: readonly Interviewer[];
  selectedId: string;
  onSelect: (id: string) => void;
};

export function InterviewerPicker({ interviewers, selectedId, onSelect }: InterviewerPickerProps) {
  return (
    <ul
      aria-label="Choose an interviewer"
      className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,13rem),1fr))] gap-3"
    >
      {interviewers.map((interviewer) => {
        const { id, draft } = interviewer;
        const isCurrent = id === selectedId;
        return (
          <li key={id}>
            <button
              type="button"
              aria-pressed={isCurrent}
              onClick={() => onSelect(id)}
              className={cn(
                'flex size-full cursor-pointer flex-col items-center gap-2 rounded-xl border bg-card p-4 text-center transition-colors hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring',
                isCurrent && 'border-primary bg-secondary ring-1 ring-primary hover:bg-secondary',
              )}
            >
              <Illustration name={ROLE_DISPLAY[draft.role].picture} size={88} />
              <strong className="max-w-full wrap-anywhere">{draft.name}</strong>
              <span>{ROLE_DISPLAY[draft.role].label}</span>
              <InterviewerStatus {...interviewer} />
            </button>
          </li>
        );
      })}
    </ul>
  );
}

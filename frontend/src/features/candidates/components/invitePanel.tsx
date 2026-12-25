'use client';

import { format } from 'date-fns';
import { CopyIcon, MailIcon } from 'lucide-react';
import { useId, useState } from 'react';

import { Note } from '@/components/note';
import { OptionCard } from '@/components/optionCard';
import { Panel } from '@/components/panel';
import { SelectBox } from '@/components/selectBox';
import { TextLink } from '@/components/textLink';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { formatDay } from '@/lib/formatDate';

import type { InterviewMode, InviteSetup } from '../types';

const MODES: { value: InterviewMode; label: string }[] = [
  { value: 'one_screen', label: 'One screen with three avatars' },
  { value: 'three_computers', label: 'Three computers, one interviewer on each' },
];

type InvitePanelProps = {
  candidateId: string;
  setup: InviteSetup;
  /** What happened last, such as "Invite sent to Sana." */
  message: string;
  isSending: boolean;
  onCopy: (link: string) => void;
  onSend: (choice: { templateId: string; mode: InterviewMode }) => void;
};

export function InvitePanel({ candidateId, setup, message, isSending, onCopy, onSend }: InvitePanelProps) {
  const id = useId();
  const [templateId, setTemplateId] = useState(setup.suggestedTemplateId);
  const [mode, setMode] = useState<InterviewMode>('one_screen');

  return (
    <Panel as="aside" aria-label="Send the interview">
      <h2>Send the interview</h2>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={`${id}-template`}>Template</Label>
        <SelectBox
          id={`${id}-template`}
          options={setup.templates.map((template) => ({ value: template.id, label: template.label }))}
          value={templateId}
          onValueChange={setTemplateId}
        />
      </div>
      <fieldset className="flex min-w-0 flex-col gap-2">
        <legend className="mb-2 font-bold">How the interviewers appear</legend>
        {MODES.map(({ value, label }) => (
          <OptionCard
            key={value}
            type="radio"
            name={`${id}-mode`}
            checked={mode === value}
            onChange={() => setMode(value)}
          >
            {label}
          </OptionCard>
        ))}
        <TextLink href={`/candidates/${candidateId}/computers`} className="self-start">
          Set up the three computers
        </TextLink>
      </fieldset>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={`${id}-link`}>Invite link</Label>
        <Input
          id={`${id}-link`}
          readOnly
          value={setup.link}
          aria-describedby={`${id}-help`}
          onFocus={(event) => event.target.select()}
        />
        <p id={`${id}-help`} className="text-sm text-muted-foreground">
          Works until {formatDay(setup.worksUntil)}, {format(new Date(setup.worksUntil), 'HH:mm')}. The candidate needs
          no account.
        </p>
      </div>
      <div className="flex flex-wrap gap-3">
        <Button type="button" onClick={() => onCopy(setup.link)}>
          <CopyIcon aria-hidden />
          Copy link
        </Button>
        <Button
          type="button"
          variant="outline"
          disabled={isSending}
          aria-busy={isSending}
          onClick={() => onSend({ templateId, mode })}
        >
          <MailIcon aria-hidden />
          Send by email
        </Button>
      </div>
      <p role="status" className="empty:hidden">
        {message}
      </p>
      <Note>
        <strong>Uses 1 credit when the interview starts.</strong> You have {setup.creditsLeft} left.
      </Note>
    </Panel>
  );
}

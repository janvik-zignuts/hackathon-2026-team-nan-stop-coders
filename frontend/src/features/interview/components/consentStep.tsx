'use client';

import { CircleAlertIcon } from 'lucide-react';
import { useState } from 'react';

import { Initials } from '@/components/initials';
import { Panel } from '@/components/panel';
import { SplitLayout } from '@/components/splitLayout';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Checkbox } from '@/components/ui/checkbox';

import { useAcceptConsent } from '../api/hooks/useAcceptConsent';
import { ROLE_LABELS } from '../format';
import type { InterviewInfo, Notice } from '../types';

const RULES = [
  'Only one interviewer speaks at a time. Answer out loud, as you would in a normal call.',
  'The interviewers can ask a follow-up about your answer, so the number of questions is not fixed.',
  'Want to read along? Turn on captions at any time.',
  'For code or longer text, use the chat, or share your screen.',
  'You can mute yourself or pause for a moment. If you leave the page, the interview pauses and the hiring team sees a note.',
  'Please answer in English. Your accent and how you sound are not scored.',
];

export function ConsentStep({ info }: { info: InterviewInfo }) {
  const accept = useAcceptConsent();
  const [isAgreed, setIsAgreed] = useState(false);
  const { consent, recording_mode: recording } = info;
  const notices = [consent.notice, consent.data_notice, consent.monitoring_notice].filter((notice) => notice !== null);

  return (
    <SplitLayout>
      <div className="flex min-w-0 flex-col gap-6">
        <div className="space-y-2">
          <h1>Hello {info.first_name}, read how it works</h1>
          <p className="text-muted-foreground">
            It takes about {info.minutes} minutes. Sit somewhere quiet, on a computer.
          </p>
        </div>
        <ul className="list-disc space-y-2 pl-5">
          {RULES.map((rule) => (
            <li key={rule}>{rule}</li>
          ))}
        </ul>
        {notices.map((notice) => (
          <NoticePanel key={notice.title} notice={notice} />
        ))}
        <label className="flex min-h-11 cursor-pointer items-start gap-3 font-bold">
          <Checkbox checked={isAgreed} onCheckedChange={setIsAgreed} />
          {recording === 'off'
            ? 'I understand that AI runs this interview, and I agree to what is saved.'
            : 'I understand that AI runs this interview, and I agree to be recorded.'}
        </label>
        {accept.error && (
          <Alert variant="destructive">
            <CircleAlertIcon aria-hidden />
            <AlertDescription>{accept.error.message}</AlertDescription>
          </Alert>
        )}
        <Button
          type="button"
          size="lg"
          className="self-start"
          disabled={!isAgreed || accept.isPending}
          aria-busy={accept.isPending}
          onClick={() =>
            accept.mutate({
              version: consent.version,
              accepted: true,
              monitoring_version: consent.monitoring_notice?.version ?? null,
            })
          }
        >
          {accept.isPending ? 'Saving…' : 'Agree and continue'}
        </Button>
      </div>
      <Panel as="aside" tone="mint">
        <h2>Who you will meet</h2>
        <ul className="flex flex-col gap-4">
          {info.interviewers.map(({ name, role }) => (
            <li key={name} className="flex items-center gap-3">
              <Initials>{name[0]}</Initials>
              <span>
                <span className="block font-bold">{name}</span>
                {ROLE_LABELS[role]}
              </span>
            </li>
          ))}
        </ul>
        <p className="font-bold">They are AI, not people. A person at {info.company} makes the decision.</p>
      </Panel>
    </SplitLayout>
  );
}

function NoticePanel({ notice }: { notice: Notice }) {
  return (
    <Panel>
      <h2>{notice.title}</h2>
      {notice.sections.map(({ heading, items }) => (
        <div key={heading} className="space-y-1.5">
          <h3 className="text-base">{heading}</h3>
          <ul className="list-disc space-y-1 pl-5">
            {items.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      ))}
    </Panel>
  );
}

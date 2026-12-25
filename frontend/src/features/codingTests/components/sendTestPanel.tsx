'use client';

import { CopyIcon, MailIcon } from 'lucide-react';
import { useId, useState } from 'react';

import { Panel } from '@/components/panel';
import { SelectBox } from '@/components/selectBox';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';

import { useSendTest } from '../api/hooks/useSendTest';
import type { TestRecipient } from '../types';

export function SendTestPanel({ recipients }: { recipients: TestRecipient[] }) {
  const id = useId();
  const [chosenId, setChosenId] = useState('');
  const [message, setMessage] = useState('');
  const sendTest = useSendTest();
  const recipient = recipients.find((item) => item.id === chosenId) ?? recipients.at(0);
  if (!recipient) return null;
  const firstName = recipient.name.split(' ')[0];

  const copyLink = async () => {
    try {
      await navigator.clipboard.writeText(`https://${recipient.link}`);
      setMessage(`Link for ${firstName} copied.`);
    } catch {
      setMessage('Could not copy. Select the link and copy it.');
    }
  };

  return (
    <Panel aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>Send it</h2>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={`${id}-candidate`}>Candidate</Label>
        <SelectBox
          id={`${id}-candidate`}
          options={recipients.map((item) => ({ value: item.id, label: item.name }))}
          value={recipient.id}
          onValueChange={(value) => {
            setChosenId(value);
            setMessage('');
          }}
        />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={`${id}-link`}>Test link</Label>
        <Input id={`${id}-link`} readOnly value={recipient.link} onFocus={(event) => event.target.select()} />
      </div>
      <div className="flex flex-wrap gap-3">
        <Button type="button" variant="outline" onClick={() => void copyLink()}>
          <CopyIcon aria-hidden />
          Copy link
        </Button>
        <Button
          type="button"
          variant="outline"
          disabled={sendTest.isPending}
          aria-busy={sendTest.isPending}
          onClick={() =>
            sendTest.mutate(recipient.id, {
              onSuccess: () => setMessage(`Test sent to ${firstName}.`),
              onError: (error) => setMessage(error.message),
            })
          }
        >
          <MailIcon aria-hidden />
          Send by email
        </Button>
      </div>
      <p role="status" className="empty:hidden">
        {message}
      </p>
    </Panel>
  );
}

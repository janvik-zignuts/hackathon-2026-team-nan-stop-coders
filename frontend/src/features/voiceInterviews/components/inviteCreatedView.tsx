import { CopyIcon } from 'lucide-react';

import { ModalFooter } from '@/components/modal';
import { TextInput } from '@/components/textInput';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import type { CreatedInvitation } from '../types';

async function copy(text: string, name: string) {
  try {
    await navigator.clipboard.writeText(text);
    notify.success(`${name} copied.`);
  } catch {
    notify.danger('Could not copy. Select the text and copy it.');
  }
}

export function InviteCreatedView({ created, onDone }: { created: CreatedInvitation; onDone: () => void }) {
  const secrets = [
    { name: 'Link', label: 'Interview link', value: created.url },
    { name: 'Code', label: 'Code, for someone who cannot open the link', value: created.code },
  ];
  return (
    <div className="flex flex-col gap-4">
      {secrets.map(({ name, label, value }) => (
        <div key={name} className="flex flex-wrap items-end gap-3">
          <TextInput
            label={label}
            value={value}
            readOnly
            containerClassName="min-w-52 flex-1"
            onFocus={(event) => event.target.select()}
          />
          <Button type="button" variant="outline" onClick={() => void copy(value, name)}>
            <CopyIcon aria-hidden />
            Copy {name.toLowerCase()}
          </Button>
        </div>
      ))}
      <p>
        We do not send an email. Send the link to the candidate yourself, and only to them: whoever has it can take the
        interview.
      </p>
      <ModalFooter>
        <Button type="button" onClick={onDone}>
          I copied it
        </Button>
      </ModalFooter>
    </div>
  );
}

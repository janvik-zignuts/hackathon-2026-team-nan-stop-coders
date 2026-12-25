import { CopyIcon } from 'lucide-react';

import { ModalFooter } from '@/components/modal';
import { Note } from '@/components/note';
import { TextInput } from '@/components/textInput';
import { Button } from '@/components/ui/button';
import { copyLink } from '@/lib/copyLink';

import type { PaymentRecorded } from '../types';

const describe = ({ email_sent, set_password_link }: PaymentRecorded) => {
  if (set_password_link) {
    return email_sent
      ? 'The link to set a password was emailed to the owner. It is shown here only once.'
      : 'The email could not be sent. Copy this link and send it to the owner. It is shown only once.';
  }
  return email_sent ? 'A receipt was emailed to the customer.' : 'The receipt email could not be sent.';
};

/** What happened after a payment was recorded. */
export function PaymentRecordedView({ result, onDone }: { result: PaymentRecorded; onDone: () => void }) {
  const link = result.set_password_link;

  return (
    <div className="flex flex-col gap-4">
      <Note>The credits were added and the invoice was created. {describe(result)}</Note>
      {link && <TextInput label="Set password link" value={link} readOnly onFocus={(event) => event.target.select()} />}
      <ModalFooter>
        <Button type="button" variant="outline" onClick={onDone}>
          Done
        </Button>
        {link && (
          <Button type="button" onClick={() => void copyLink(link)}>
            <CopyIcon aria-hidden />
            Copy link
          </Button>
        )}
      </ModalFooter>
    </div>
  );
}

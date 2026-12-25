import { CopyIcon } from 'lucide-react';

import { ModalFooter } from '@/components/modal';
import { TextInput } from '@/components/textInput';
import { Button } from '@/components/ui/button';

type InviteLinkViewProps = { link: string; onCopy: () => void; onDone: () => void };

/** The content of a `Modal` that hands over an invite link. */
export function InviteLinkView({ link, onCopy, onDone }: InviteLinkViewProps) {
  return (
    <div className="flex flex-col gap-4">
      <TextInput label="Invite link" value={link} readOnly onFocus={(event) => event.target.select()} />
      <ModalFooter>
        <Button type="button" variant="outline" onClick={onDone}>
          Done
        </Button>
        <Button type="button" onClick={onCopy}>
          <CopyIcon aria-hidden />
          Copy link
        </Button>
      </ModalFooter>
    </div>
  );
}

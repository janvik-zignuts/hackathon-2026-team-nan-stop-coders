import { ModalFooter } from '@/components/modal';
import { Button } from '@/components/ui/button';

import type { CreatedInvitation } from '../types';
import { LinkFields } from './linkFields';

export function InviteCreatedView({ created, onDone }: { created: CreatedInvitation; onDone: () => void }) {
  return (
    <div className="flex flex-col gap-4">
      <LinkFields link={created} />
      <p>
        We do not send an email. Send the link to the candidate yourself, and only to them: whoever has it can take the
        interview.
      </p>
      <ModalFooter>
        <Button type="button" onClick={onDone}>
          Done
        </Button>
      </ModalFooter>
    </div>
  );
}

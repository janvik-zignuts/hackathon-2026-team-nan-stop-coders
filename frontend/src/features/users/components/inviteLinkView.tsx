import { useId } from 'react';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';

type InviteLinkViewProps = { link: string; onCopy: () => void; onDone: () => void };

export function InviteLinkView({ link, onCopy, onDone }: InviteLinkViewProps) {
  const id = useId();

  return (
    <div className="flex flex-col gap-4">
      <div className="space-y-2">
        <Label htmlFor={id}>Invite link</Label>
        <Input id={id} value={link} readOnly onFocus={(event) => event.target.select()} />
      </div>
      <div className="flex flex-wrap justify-end gap-2">
        <Button type="button" variant="outline" onClick={onDone}>
          Done
        </Button>
        <Button type="button" onClick={onCopy}>
          Copy link
        </Button>
      </div>
    </div>
  );
}

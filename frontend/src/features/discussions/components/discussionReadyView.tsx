import { CopyIcon } from 'lucide-react';
import { useId } from 'react';

import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';

type DiscussionReadyViewProps = { url: string; onCopy: () => void; onStartOver: () => void };

/** Shown once the discussion exists. */
export function DiscussionReadyView({ url, onCopy, onStartOver }: DiscussionReadyViewProps) {
  const id = useId();
  return (
    <Panel tone="mint" role="status">
      <h2>The group discussion is ready</h2>
      <p>Send this link to everyone you added. It opens on their own device.</p>
      <div className="flex max-w-xl flex-col gap-1.5">
        <Label htmlFor={id}>Discussion link</Label>
        <Input id={id} value={url} readOnly onFocus={(event) => event.target.select()} />
      </div>
      <div className="flex flex-wrap gap-3">
        <Button type="button" onClick={onCopy}>
          <CopyIcon aria-hidden />
          Copy link
        </Button>
        <Button type="button" variant="outline" onClick={onStartOver}>
          Set up another
        </Button>
      </div>
    </Panel>
  );
}

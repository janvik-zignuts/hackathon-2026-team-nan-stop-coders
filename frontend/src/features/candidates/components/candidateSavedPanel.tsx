import { CircleCheckIcon } from 'lucide-react';
import Link from 'next/link';

import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';

import { focusOnMount } from '../display';

type CandidateSavedPanelProps = {
  title: string;
  description: string;
  profileHref: string;
  againLabel: string;
  onAgain: () => void;
};

/** Replaces the form after a save. */
export function CandidateSavedPanel({
  title,
  description,
  profileHref,
  againLabel,
  onAgain,
}: CandidateSavedPanelProps) {
  return (
    <Panel tone="mint" role="status" ref={focusOnMount} tabIndex={-1} className="items-start">
      <div className="flex items-center gap-3">
        <CircleCheckIcon aria-hidden className="size-8 shrink-0 text-primary" />
        <h2 className="wrap-anywhere">{title}</h2>
      </div>
      <p>{description}</p>
      <div className="flex flex-wrap gap-3">
        <Button nativeButton={false} render={<Link href={profileHref} />}>
          Open the profile
        </Button>
        <Button type="button" variant="outline" onClick={onAgain}>
          {againLabel}
        </Button>
        <Button variant="ghost" className="px-3" nativeButton={false} render={<Link href="/candidates" />}>
          See all candidates
        </Button>
      </div>
    </Panel>
  );
}

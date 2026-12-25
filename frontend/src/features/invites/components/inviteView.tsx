import { Button } from '@/components/ui/button';

import type { Invite } from '../types';

type InviteViewProps =
  | { status: 'checking' | 'expired' | 'invalid' }
  | { status: 'failed'; onRetry: () => void }
  | { status: 'valid'; invite: Invite };

const formatExpiry = (value: string) =>
  new Intl.DateTimeFormat('en-GB', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    timeZoneName: 'short',
  }).format(new Date(value));

const PROBLEMS = {
  expired: {
    title: 'This link has expired',
    description: 'Ask the organisation that invited you to send a new link.',
  },
  invalid: {
    title: 'This link is not valid',
    description: 'Check that you opened the full link from your invitation, or ask the organisation for a new one.',
  },
  failed: {
    title: "We couldn't check your link",
    description: 'Your invitation is not affected. Check your connection and try again.',
  },
};

export function InviteView(props: InviteViewProps) {
  if (props.status === 'checking') {
    return (
      <p role="status" className="text-muted-foreground">
        Checking your invitation…
      </p>
    );
  }

  if (props.status !== 'valid') {
    const { title, description } = PROBLEMS[props.status];
    return (
      <div role="alert" className="flex flex-col items-start gap-4">
        <h1 className="font-heading text-4xl leading-tight font-medium">{title}</h1>
        <p className="text-muted-foreground">{description}</p>
        {props.status === 'failed' && (
          <Button type="button" size="lg" onClick={props.onRetry}>
            Try again
          </Button>
        )}
      </div>
    );
  }

  const { invite } = props;
  return (
    <>
      <div className="space-y-2">
        <h1 className="font-heading text-4xl leading-tight font-medium">Welcome, {invite.candidate_name}</h1>
        <p className="text-muted-foreground">
          {invite.organisation_name} has invited you to interview for {invite.job_title}.
        </p>
      </div>
      <div className="space-y-1 rounded-xl border bg-card p-6">
        <p>
          This link works until <time dateTime={invite.expires_at}>{formatExpiry(invite.expires_at)}</time>.
        </p>
        {/* Placeholder: the AI notice, consent and microphone check start here. */}
        <p className="text-muted-foreground">The interview room is not built yet.</p>
      </div>
    </>
  );
}

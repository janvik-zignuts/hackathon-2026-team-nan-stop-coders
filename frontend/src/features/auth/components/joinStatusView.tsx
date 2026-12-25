import Link from 'next/link';

import { Button } from '@/components/ui/button';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

import { AuthHeader } from './authHeader';

const PROGRESS = {
  checking: 'Checking your invite…',
  opening: 'Opening your workspace…',
};

const MESSAGES = {
  ready: {
    title: 'Your account is ready',
    description: 'Log in with your work email and the password you just used.',
  },
  expired: {
    title: 'This invite has expired',
    description: 'Ask the person who invited you to send a new link.',
  },
  invalid: {
    title: 'This invite link does not work',
    description:
      'It may be incomplete or already used. Open the full link from your email, or ask the person who invited you for a new one.',
  },
  inactive: {
    title: 'This organisation is not active',
    description: 'You cannot join it right now. Ask the person who invited you what to do.',
  },
  failed: {
    title: "We couldn't check your invite",
    description: 'Your invite is not affected. Check your connection and try again.',
  },
};

export type JoinStatus = keyof typeof PROGRESS | keyof typeof MESSAGES;

type JoinStatusViewProps = {
  status: JoinStatus;
  /** Used only when the check itself failed. */
  onRetry?: () => void;
};

/** Everything the invite page shows apart from the form. */
export function JoinStatusView({ status, onRetry }: JoinStatusViewProps) {
  if (status === 'checking' || status === 'opening') {
    return (
      <p role="status" className="text-muted-foreground">
        {PROGRESS[status]}
      </p>
    );
  }

  return (
    <>
      <AuthHeader hasFocus {...MESSAGES[status]} />
      <div className="flex flex-wrap gap-3">
        {status === 'failed' && onRetry && (
          <Button type="button" onClick={onRetry}>
            Try again
          </Button>
        )}
        <Button
          variant={status === 'ready' ? 'default' : 'outline'}
          nativeButton={false}
          render={<Link href={LOGIN_PATHS.organisation} />}
        >
          {status === 'ready' ? 'Log in' : 'Go to log in'}
        </Button>
      </div>
    </>
  );
}

'use client';

import { BanIcon, CircleCheckIcon, ClockIcon, MailOpenIcon, TriangleAlertIcon, UnlinkIcon } from 'lucide-react';
import Link from 'next/link';
import { useEffect, useState, type ReactNode } from 'react';

import { LinearProgress } from '@/components/linearProgress';
import { StatusArt } from '@/components/statusArt';
import { Button } from '@/components/ui/button';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

import { AuthHeader } from './authHeader';

const SLOW_AFTER_MS = 5000;

const PROGRESS = {
  checking: {
    title: 'Checking your invite',
    description: 'This takes a few seconds. Please keep this page open.',
    icon: <MailOpenIcon />,
  },
  opening: {
    title: 'Your account is ready',
    description: 'Opening your workspace…',
    icon: <CircleCheckIcon />,
  },
};

const MESSAGES = {
  ready: {
    title: 'Your account is ready',
    description: 'Log in with your work email and the password you just used.',
    icon: <CircleCheckIcon />,
  },
  expired: {
    title: 'This invite has expired',
    description: 'Ask the person who invited you to send a new link.',
    icon: <ClockIcon />,
  },
  invalid: {
    title: 'This invite link does not work',
    description:
      'It may be incomplete or already used. If you already set up your account, log in. Otherwise ask the person who invited you for a new link.',
    icon: <UnlinkIcon />,
  },
  inactive: {
    title: 'This organisation is not active',
    description: 'You cannot join it right now. Ask the person who invited you what to do.',
    icon: <BanIcon />,
  },
  failed: {
    title: "We couldn't check your invite",
    description: 'Your invite is not affected. Check your connection and try again.',
    icon: <TriangleAlertIcon />,
  },
};

export type JoinStatus = keyof typeof PROGRESS | keyof typeof MESSAGES;

type JoinStatusViewProps = {
  status: JoinStatus;
  /** Used only when the check itself failed. */
  onRetry?: () => void;
};

/** Everything the invite page shows apart from the form, in the middle of its column. */
export function JoinStatusView({ status, onRetry }: JoinStatusViewProps) {
  if (status === 'checking' || status === 'opening') return <Waiting key={status} {...PROGRESS[status]} />;

  const { icon, ...message } = MESSAGES[status];
  return (
    <Centred>
      <StatusArt icon={icon} />
      <AuthHeader hasFocus isCentred {...message} />
      <div className="flex flex-wrap justify-center gap-3">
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
    </Centred>
  );
}

function Centred({ children }: { children: ReactNode }) {
  return <div className="flex flex-col items-center gap-6 py-6 text-center">{children}</div>;
}

function Waiting({ title, description, icon }: (typeof PROGRESS)['checking']) {
  // A sleeping server can take a while: say so, so that the page does not look stuck.
  const [isSlow, setIsSlow] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setIsSlow(true), SLOW_AFTER_MS);
    return () => clearTimeout(timer);
  }, []);

  return (
    <Centred>
      <StatusArt icon={icon} isPulsing />
      <div role="status" className="flex flex-col gap-2">
        <h1>{title}</h1>
        <p className="text-balance text-muted-foreground">{description}</p>
        {isSlow && <p className="text-sm text-muted-foreground">It&apos;s taking longer than usual. Still trying…</p>}
      </div>
      {/* The words above already say that something is happening. */}
      <div aria-hidden className="relative h-1 w-48 overflow-hidden rounded-full">
        <LinearProgress label={title} />
      </div>
    </Centred>
  );
}

'use client';

import { LinkIcon, LoaderCircleIcon } from 'lucide-react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect } from 'react';

import { Button, buttonVariants } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';

import { useOpenedInvitation } from '../api/hooks/useOpenedInvitation';
import { InterviewShell } from './interviewShell';
import { MessageScreen } from './messageScreen';

const TITLES: Record<string, string> = {
  expired: 'This link has expired',
  revoked: 'This invitation was withdrawn',
  not_found: 'This link is not valid',
};

/** Exchanges the link for a cookie, then leaves the address that holds the secret. */
export function OpenLink({ token }: { token: string }) {
  const router = useRouter();
  const { isSuccess, error, refetch } = useOpenedInvitation(token);

  useEffect(() => {
    if (isSuccess) router.replace('/interview');
  }, [isSuccess, router]);

  const reason = error instanceof ApiError ? error.reason : undefined;
  return (
    <InterviewShell>
      {error ? (
        <MessageScreen
          role="alert"
          icon={<LinkIcon />}
          title={(reason && TITLES[reason]) || "We couldn't open your link"}
          text={error.message}
        >
          <div className="flex flex-wrap justify-center gap-3">
            {!reason && (
              <Button type="button" onClick={() => void refetch()}>
                Try again
              </Button>
            )}
            <Link href="/interview" className={buttonVariants({ variant: 'outline' })}>
              Use a code
            </Link>
          </div>
        </MessageScreen>
      ) : (
        <MessageScreen
          role="status"
          isWaiting
          icon={<LoaderCircleIcon className="animate-spin motion-reduce:animate-none" />}
          title="Opening your interview…"
          text="This takes a moment."
        />
      )}
    </InterviewShell>
  );
}

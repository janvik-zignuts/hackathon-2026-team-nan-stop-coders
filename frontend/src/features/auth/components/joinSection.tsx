'use client';

import { useRouter } from 'next/navigation';
import { useState } from 'react';

import { Note } from '@/components/note';
import { ApiError } from '@/lib/api/errors';
import { useAuth } from '@/lib/auth/useAuth';
import { useHashParam } from '@/lib/hooks/useHashParam';
import { notify } from '@/lib/notify';
import { getHomePath, getNotAuthorizedUrl } from '@/lib/rbac/routes';

import type { JoinResult } from '../api/hooks/useAcceptInvite';
import { useInvitePreview } from '../api/hooks/useInvitePreview';
import type { InvitePreview } from '../types';
import { AuthHeader } from './authHeader';
import { JoinForm } from './joinForm';
import { JoinStatusView, type JoinStatus } from './joinStatusView';

/** Checks the invite in the address (`/join#token=…`), then lets the person set up their account. */
export function JoinSection({ hasSessionCookie }: { hasSessionCookie: boolean }) {
  const router = useRouter();
  const token = useHashParam('token');
  const [joined, setJoined] = useState<Extract<JoinStatus, 'opening' | 'ready' | 'invalid' | 'expired'> | null>(null);
  // An accepted invite is used up, so checking it again would report a problem that is not there.
  const { data: invite, error, isFetching, refetch } = useInvitePreview(joined ? null : (token ?? null));
  // Accepting logs in as the invited person, which replaces whoever is signed in here.
  // Checked only next to a working invite and when a session cookie exists: otherwise the answer is not used.
  const { session } = useAuth({ enabled: hasSessionCookie && !!invite });

  const handleJoined = ({ session, isRenameFailed }: JoinResult) => {
    setJoined(session ? 'opening' : 'ready');
    if (!session) return;
    if (isRenameFailed) notify.warning("Your account is ready, but the organisation's new name wasn't saved.");
    router.replace(getHomePath(session) ?? getNotAuthorizedUrl('/'));
  };

  if (joined) return <JoinStatusView status={joined} />;
  if (token === null) return <JoinStatusView status="invalid" />;
  if (error && !isFetching) return <JoinStatusView status={toProblem(error)} onRetry={() => void refetch()} />;
  if (!token || !invite) return <JoinStatusView status="checking" />;

  return (
    <>
      <AuthHeader badge={`Invite for ${invite.email}`} {...getIntro(invite)} />
      {session && (
        <div role="status">
          <Note>
            You are signed in as {session.user.name} ({session.user.email}). If you continue, this browser switches to
            the account for {invite.email}.
          </Note>
        </div>
      )}
      <JoinForm key={token} token={token} invite={invite} onJoined={handleJoined} onUnusable={setJoined} />
      {invite.is_owner && (
        <p className="text-sm text-muted-foreground">
          You become the organisation admin. You can invite recruiters later.
        </p>
      )}
    </>
  );
}

function toProblem(error: Error): JoinStatus {
  if (!(error instanceof ApiError)) return 'failed';
  if (error.status === 410) return 'expired';
  if (error.status === 403) return 'inactive';
  // 422: the link is cut off, so its token is too short.
  if (error.status === 404 || error.status === 422) return 'invalid';
  return 'failed';
}

function getIntro({ is_owner, has_account, organisation_name, role_name }: InvitePreview) {
  const ownerTitle = has_account ? 'Set up your organisation' : 'Set your password';
  const title = is_owner ? ownerTitle : `Join ${organisation_name}`;
  if (has_account)
    return { title, description: 'You already have a Verviq AI account. Enter its password to continue.' };
  if (is_owner) return { title, description: 'It takes about a minute.' };
  return { title, description: `Your role is ${role_name}. Set your name and a password to start.` };
}

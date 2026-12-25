'use client';

import { ApiError } from '@/lib/api/errors';

import { useInvite } from '../api/hooks/useInvite';
import { InviteView } from './inviteView';

/** Checks the link and shows the invitation. The token is the candidate's only credential; there is no login. */
export function InviteSection({ token }: { token: string }) {
  const { data, error, refetch } = useInvite(token);

  // A refused link wins over earlier data, so a link that expires while the page is open stops working.
  if (error instanceof ApiError && error.status === 410) return <InviteView status="expired" />;
  if (error instanceof ApiError && error.status === 404) return <InviteView status="invalid" />;
  if (data) return <InviteView status="valid" invite={data} />;
  if (error) return <InviteView status="failed" onRetry={() => void refetch()} />;
  return <InviteView status="checking" />;
}

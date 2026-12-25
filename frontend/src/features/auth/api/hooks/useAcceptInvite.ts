import { useMutation } from '@tanstack/react-query';

import type { Session } from '@/lib/auth/types';

import type { JoinInput } from '../../schema';
import type { InvitePreview } from '../../types';
import { authService } from '../authService';
import { useStoreSession } from './useStoreSession';

type Variables = { token: string; invite: InvitePreview; values: JoinInput };

export type JoinResult = {
  /** null when the invite was accepted but the login after it failed. */
  session: Session | null;
  isRenameFailed: boolean;
};

/**
 * Accepts the invite, logs the person in, and saves the organisation name if an owner changed it.
 * The invite works only once. So a failure after it was accepted is part of the result, not an error:
 * sending the form again could never succeed.
 */
async function join({ token, invite, values }: Variables): Promise<JoinResult> {
  const { password } = values;
  await authService.acceptInvite({
    token,
    password,
    name: invite.has_account || invite.name ? undefined : values.name,
  });

  const session = await authService.login({ email: invite.email, password, portal: 'organisation' }).catch(() => null);
  const name = values.organisation_name;
  if (!session?.organisation || !invite.is_owner || name === invite.organisation_name) {
    return { session, isRenameFailed: false };
  }
  try {
    await authService.renameOrganisation(name);
    return { session: { ...session, organisation: { ...session.organisation, name } }, isRenameFailed: false };
  } catch {
    return { session, isRenameFailed: true };
  }
}

export function useAcceptInvite() {
  const storeSession = useStoreSession();
  return useMutation({
    mutationFn: join,
    onSuccess: ({ session }) => (session ? storeSession(session) : undefined),
  });
}

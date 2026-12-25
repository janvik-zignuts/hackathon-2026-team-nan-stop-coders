import { useMutation } from '@tanstack/react-query';

import { ApiError } from '@/lib/api/errors';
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
  const logIn = () => authService.login({ email: invite.email, password, portal: 'organisation' }).catch(() => null);

  let session: Session | null;
  try {
    await authService.acceptInvite({
      token,
      password,
      name: invite.has_account || invite.name ? undefined : values.name,
    });
    session = await logIn();
  } catch (error) {
    // The invite may have been used by an earlier try whose answer never arrived, or in another tab.
    // If this password opens that organisation, the account is there and the person is done.
    const mayBeUsed = error instanceof ApiError && (error.status === 0 || error.status === 404);
    session = mayBeUsed ? await logIn() : null;
    if (session?.organisation?.name !== invite.organisation_name) throw error;
  }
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

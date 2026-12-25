import { toast } from 'sonner';

import type { AccountType } from '@/lib/rbac/roles';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

import { useLogout } from './api/hooks/useLogout';

/** Logs out and opens the login page of this kind of account. */
export function useLogoutAction(accountType: AccountType) {
  const logout = useLogout();
  return {
    isLoggingOut: logout.isPending,
    logOut: () =>
      logout.mutate(undefined, {
        onSuccess: () => window.location.assign(LOGIN_PATHS[accountType]),
        onError: (error) => toast.error(error.message),
      }),
  };
}

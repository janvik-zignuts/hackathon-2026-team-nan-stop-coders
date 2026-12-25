import { notify } from '@/lib/notify';
import type { AccountType } from '@/lib/rbac/roles';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

import { useLogout } from './useLogout';

/** Logs out, then loads the account type's login page. */
export function useLogoutAndRedirect(accountType: AccountType) {
  const logout = useLogout();
  return {
    isPending: logout.isPending,
    run: () =>
      logout.mutate(undefined, {
        onSuccess: () => window.location.assign(LOGIN_PATHS[accountType]),
        onError: (error) => notify.danger(error.message),
      }),
  };
}

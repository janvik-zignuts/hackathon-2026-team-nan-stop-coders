'use client';

import type { ComponentProps } from 'react';

import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';
import type { AccountType } from '@/lib/rbac/roles';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

import { useLogout } from '../api/hooks/useLogout';

type LogoutButtonProps = Omit<ComponentProps<typeof Button>, 'type' | 'disabled' | 'onClick'> & {
  /** Decides which login page opens afterwards. */
  accountType: AccountType;
};

export function LogoutButton({ accountType, children = 'Log out', ...props }: LogoutButtonProps) {
  const logout = useLogout();
  return (
    <Button
      {...props}
      type="button"
      disabled={logout.isPending}
      aria-busy={logout.isPending}
      onClick={() =>
        logout.mutate(undefined, {
          onSuccess: () => window.location.assign(LOGIN_PATHS[accountType]),
          onError: (error) => notify.danger(error.message),
        })
      }
    >
      {children}
    </Button>
  );
}

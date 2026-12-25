'use client';

import type { ComponentProps } from 'react';

import { Button } from '@/components/ui/button';
import type { AccountType } from '@/lib/rbac/roles';

import { useLogoutAndRedirect } from '../api/hooks/useLogoutAndRedirect';

type LogoutButtonProps = Omit<ComponentProps<typeof Button>, 'type' | 'disabled' | 'onClick'> & {
  /** Decides which login page opens afterwards. */
  accountType: AccountType;
};

export function LogoutButton({ accountType, children = 'Log out', ...props }: LogoutButtonProps) {
  const logout = useLogoutAndRedirect(accountType);
  return (
    <Button {...props} type="button" disabled={logout.isPending} aria-busy={logout.isPending} onClick={logout.run}>
      {children}
    </Button>
  );
}

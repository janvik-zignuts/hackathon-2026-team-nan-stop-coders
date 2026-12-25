'use client';

import type { ComponentProps } from 'react';

import { Button } from '@/components/ui/button';
import type { AccountType } from '@/lib/rbac/roles';

import { useLogoutAction } from '../useLogoutAction';

type LogoutButtonProps = Omit<ComponentProps<typeof Button>, 'type' | 'disabled' | 'onClick'> & {
  /** Decides which login page opens afterwards. */
  accountType: AccountType;
};

export function LogoutButton({ accountType, children = 'Log out', ...props }: LogoutButtonProps) {
  const { logOut, isLoggingOut } = useLogoutAction(accountType);
  return (
    <Button {...props} type="button" disabled={isLoggingOut} aria-busy={isLoggingOut} onClick={logOut}>
      {children}
    </Button>
  );
}

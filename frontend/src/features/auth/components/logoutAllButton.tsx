'use client';

import { useState } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';
import type { AccountType } from '@/lib/rbac/roles';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

import { useLogoutAll } from '../api/hooks/useLogoutAll';

export function LogoutAllButton({ accountType }: { accountType: AccountType }) {
  const logoutAll = useLogoutAll();
  const [isOpen, setIsOpen] = useState(false);

  return (
    <>
      <Button type="button" variant="outline-destructive" className="self-start" onClick={() => setIsOpen(true)}>
        Log out of all devices
      </Button>
      <ConfirmDialog
        open={isOpen}
        onOpenChange={setIsOpen}
        title="Log out of all devices?"
        description="Every device, including this one, is logged out. You then log in again."
        confirmLabel="Log out everywhere"
        // Stays busy after success, until the login page has loaded.
        isConfirming={logoutAll.isPending || logoutAll.isSuccess}
        onConfirm={() =>
          logoutAll.mutate(undefined, {
            onSuccess: () => window.location.assign(LOGIN_PATHS[accountType]),
            onError: (error) => notify.danger(error.message),
          })
        }
      />
    </>
  );
}

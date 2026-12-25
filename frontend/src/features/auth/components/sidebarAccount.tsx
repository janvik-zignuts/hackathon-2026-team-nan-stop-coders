'use client';

import { LogOut } from 'lucide-react';

import { useSidebar } from '@/components/ui/sidebar';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import type { AccountType } from '@/lib/rbac/roles';

import { LogoutButton } from './logoutButton';

type SidebarAccountProps = {
  name: string;
  /** Left out when the sidebar already shows it. */
  role?: string;
  accountType: AccountType;
};

/** The signed-in user at the bottom of the sidebar. */
export function SidebarAccount({ name, role, accountType }: SidebarAccountProps) {
  const { state, isMobile } = useSidebar();

  return (
    <>
      <p className="px-1 text-sm wrap-break-word group-data-[collapsible=icon]:sr-only">
        <span className="font-bold">{name}</span>
        {role && <span className="block text-muted-foreground">{role}</span>}
      </p>
      <Tooltip>
        <TooltipTrigger
          render={
            <LogoutButton
              accountType={accountType}
              variant="outline"
              className="w-full group-data-[collapsible=icon]:size-11 group-data-[collapsible=icon]:p-0"
            />
          }
        >
          <LogOut aria-hidden="true" />
          <span className="group-data-[collapsible=icon]:sr-only">Log out</span>
        </TooltipTrigger>
        <TooltipContent side="right" hidden={isMobile || state !== 'collapsed'}>
          Log out
        </TooltipContent>
      </Tooltip>
    </>
  );
}

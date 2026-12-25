'use client';

import { ChevronRightIcon, LogOut } from 'lucide-react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';

import { Initials } from '@/components/initials';
import { useSidebar } from '@/components/ui/sidebar';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import type { AccountType } from '@/lib/rbac/roles';
import { ACCOUNT_PATHS } from '@/lib/rbac/routes';
import { cn } from '@/lib/utils';

import { LogoutButton } from './logoutButton';

type SidebarAccountProps = {
  name: string;
  /** Left out when the sidebar already shows it. */
  role?: string;
  accountType: AccountType;
};

/** The signed-in user at the bottom of the sidebar. */
export function SidebarAccount({ name, role, accountType }: SidebarAccountProps) {
  const { state, isMobile, setOpenMobile } = useSidebar();
  const accountPath = ACCOUNT_PATHS[accountType];
  const isCurrent = usePathname() === accountPath;

  const isCollapsed = !isMobile && state === 'collapsed';

  return (
    <div className="flex w-full flex-col gap-2 border-t pt-3 group-data-[collapsible=icon]:items-center">
      {/* The whole row opens the account page, so the name itself is the way there. */}
      <Tooltip>
        <TooltipTrigger
          render={
            <Link
              href={accountPath}
              aria-current={isCurrent ? 'page' : undefined}
              onClick={() => setOpenMobile(false)}
              className={cn(
                'flex min-w-0 items-center gap-3 rounded-full p-1.5 pr-3 transition-colors outline-none group-data-[collapsible=icon]:p-0 hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50',
                isCurrent && 'bg-secondary hover:bg-secondary',
              )}
            />
          }
        >
          <Initials>{getInitials(name)}</Initials>
          <span className="min-w-0 flex-1 group-data-[collapsible=icon]:sr-only">
            <span className="block truncate font-bold">{name}</span>
            {role && <span className="block truncate text-sm text-muted-foreground">{role}</span>}
            <span className="sr-only">, my account</span>
          </span>
          <ChevronRightIcon
            aria-hidden
            className="size-5 shrink-0 text-muted-foreground group-data-[collapsible=icon]:hidden"
          />
        </TooltipTrigger>
        <TooltipContent side="right" hidden={!isCollapsed}>
          My account
        </TooltipContent>
      </Tooltip>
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
        <TooltipContent side="right" hidden={!isCollapsed}>
          Log out
        </TooltipContent>
      </Tooltip>
    </div>
  );
}

/** "Jane Doe" gives "JD". */
const getInitials = (name: string) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0].toUpperCase())
    .join('');

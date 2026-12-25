'use client';

import { ChevronRightIcon, LogOut } from 'lucide-react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';

import { getInitials, Initials } from '@/components/initials';
import { useSidebar } from '@/components/ui/sidebar';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import type { AccountType } from '@/lib/rbac/roles';
import { ACCOUNT_PATHS } from '@/lib/rbac/routes';

import { LogoutButton } from './logoutButton';

type SidebarAccountProps = {
  name: string;
  email: string;
  /** Left out when the sidebar already shows it. */
  role?: string;
  accountType: AccountType;
};

/** Lines up with the card above; collapsed, it is an icon button. */
const ACTION_CLASS =
  'w-full justify-start gap-3 px-4 group-data-[collapsible=icon]:size-11 group-data-[collapsible=icon]:justify-center group-data-[collapsible=icon]:p-0';

/** The signed-in user at the bottom of the sidebar. */
export function SidebarAccount({ name, email, role, accountType }: SidebarAccountProps) {
  const { state, isMobile, setOpenMobile } = useSidebar();
  const accountPath = ACCOUNT_PATHS[accountType];
  const isCurrent = usePathname() === accountPath;

  return (
    <>
      {/* The person is the way to their account page. Collapsed, only the initials are left. */}
      <Tooltip>
        <TooltipTrigger
          render={
            <Link
              href={accountPath}
              aria-current={isCurrent ? 'page' : undefined}
              onClick={() => setOpenMobile(false)}
              className="group/account flex items-center gap-2 rounded-xl border bg-card p-2 transition-colors group-data-[collapsible=icon]:justify-center group-data-[collapsible=icon]:border-0 group-data-[collapsible=icon]:bg-transparent group-data-[collapsible=icon]:p-0 hover:border-primary hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring aria-[current=page]:border-primary aria-[current=page]:bg-muted"
            />
          }
        >
          <Initials className="size-10 text-sm">{getInitials(name)}</Initials>
          <span className="min-w-0 flex-1 text-xs group-data-[collapsible=icon]:sr-only">
            <span className="sr-only">My account: </span>
            <span className="block truncate text-sm font-extrabold" title={name}>
              {name}
            </span>
            <span className="block truncate text-muted-foreground" title={email}>
              {email}
            </span>
            {role && <span className="block truncate text-muted-foreground">{role}</span>}
          </span>
          <ChevronRightIcon
            aria-hidden="true"
            className="size-4 shrink-0 text-muted-foreground transition-transform group-hover/account:translate-x-0.5 group-data-[collapsible=icon]:hidden motion-reduce:transition-none"
          />
        </TooltipTrigger>
        <TooltipContent side="right" hidden={isMobile || state !== 'collapsed'}>
          My account
        </TooltipContent>
      </Tooltip>
      <Tooltip>
        <TooltipTrigger render={<LogoutButton accountType={accountType} variant="ghost" className={ACTION_CLASS} />}>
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

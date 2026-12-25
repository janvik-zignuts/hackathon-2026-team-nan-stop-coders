'use client';

import { ChevronDownIcon, CircleUserIcon, LogOutIcon } from 'lucide-react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';

import { getInitials, Initials } from '@/components/initials';
import { Button } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import type { AccountType } from '@/lib/rbac/roles';
import { ACCOUNT_PATHS } from '@/lib/rbac/routes';

import { useLogoutAndRedirect } from '../api/hooks/useLogoutAndRedirect';

type HeaderAccountProps = {
  name: string;
  email: string;
  /** Shown under the name. A platform admin has none, so the role stands there. */
  organisationName?: string;
  role: string;
  accountType: AccountType;
};

const ITEM_CLASS = 'min-h-11 cursor-pointer gap-3 px-3 text-base font-bold';

/** The signed-in user's profile menu in the header. */
export function HeaderAccount({ name, email, organisationName, role, accountType }: HeaderAccountProps) {
  const logout = useLogoutAndRedirect(accountType);
  const accountPath = ACCOUNT_PATHS[accountType];
  const isCurrent = usePathname() === accountPath;

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        disabled={logout.isPending}
        aria-busy={logout.isPending}
        render={<Button variant="ghost" className="h-12 gap-3 px-1 sm:pr-3" />}
      >
        <Initials className="size-10">{getInitials(name).slice(0, 2).toUpperCase()}</Initials>
        {/* Phones show the initials alone, but keep the name for screen readers. */}
        <span className="max-w-48 text-left leading-tight max-sm:sr-only">
          <span className="block truncate text-sm font-bold">{name}</span>
          <span className="block truncate text-sm font-normal text-muted-foreground">{organisationName ?? role}</span>
        </span>
        <ChevronDownIcon aria-hidden="true" className="max-sm:hidden" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" sideOffset={8} className="w-64 p-2">
        <DropdownMenuGroup>
          <DropdownMenuLabel className="px-3 py-2 text-sm font-normal wrap-anywhere">
            <span className="block font-bold text-foreground">{name}</span>
            <span className="block">{email}</span>
            {/* Phones show neither in the header, so the menu has both. */}
            <span className="block">{organisationName ? `${organisationName} · ${role}` : role}</span>
          </DropdownMenuLabel>
        </DropdownMenuGroup>
        <DropdownMenuSeparator />
        <DropdownMenuItem
          render={<Link href={accountPath} />}
          aria-current={isCurrent ? 'page' : undefined}
          className={ITEM_CLASS}
        >
          <CircleUserIcon aria-hidden="true" />
          My account
        </DropdownMenuItem>
        <DropdownMenuItem onClick={logout.run} className={ITEM_CLASS}>
          <LogOutIcon aria-hidden="true" />
          Log out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

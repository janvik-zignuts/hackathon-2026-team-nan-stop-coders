'use client';

import { ChevronDownIcon, ListFilterIcon } from 'lucide-react';
import { useQueryStates } from 'nuqs';

import { Button } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { usePagination } from '@/lib/hooks/usePagination';

import { teamSearchParams } from '../searchParams';
import { INVITE_STATUSES, type InviteStatus } from '../types';
import { STATUS_LABELS } from './invitesTableView';

/** Which invites the list shows. The choice is kept in the URL. */
export function InviteStatusFilter() {
  const [{ status }, setParams] = useQueryStates(teamSearchParams);
  const { resetPage } = usePagination();

  return (
    <DropdownMenu>
      <DropdownMenuTrigger render={<Button type="button" variant="outline" />}>
        <ListFilterIcon aria-hidden />
        Status: {status ? STATUS_LABELS[status] : 'All'}
        <ChevronDownIcon aria-hidden />
      </DropdownMenuTrigger>
      <DropdownMenuContent className="w-auto min-w-48">
        <DropdownMenuRadioGroup
          value={status ?? 'all'}
          onValueChange={(next: InviteStatus | 'all') => {
            void setParams({ status: next === 'all' ? null : next });
            resetPage();
          }}
        >
          {(['all', ...INVITE_STATUSES] as const).map((value) => (
            <DropdownMenuRadioItem key={value} value={value} closeOnClick className="min-h-11 px-3">
              {value === 'all' ? 'All' : STATUS_LABELS[value]}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

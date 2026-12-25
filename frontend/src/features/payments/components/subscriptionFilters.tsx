'use client';

import { XIcon } from 'lucide-react';

import { SearchInput } from '@/components/searchInput';
import { SelectField, type SelectOption } from '@/components/selectField';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import { ORDER_STATUSES } from '../types';
import { usePaymentsParams } from '../usePaymentsParams';

const ALL = 'all';
/** Not a status of the API: it is the `payment_reported` filter, offered in the same list. */
const TO_CHECK = 'check';

const STATUS_OPTIONS: SelectOption[] = [
  { value: ALL, label: 'All statuses' },
  { value: 'paid', label: 'Completed' },
  { value: 'cancelled', label: 'Cancelled' },
];

/** Filters that a link can set, such as those on the dashboard. One is listed only while it is on, so the list never hides a filter. */
const DASHBOARD_OPTIONS: SelectOption[] = [
  { value: TO_CHECK, label: 'Payment to check' },
  { value: 'awaiting_payment', label: 'Awaiting payment' },
  { value: 'overdue', label: 'Overdue' },
  { value: 'refunded', label: 'Refunded' },
];

export function SubscriptionFilters() {
  const { params, setFilters, setSearch } = usePaymentsParams();
  const status = params.payment_reported ? TO_CHECK : (params.status ?? ALL);
  const options = [...STATUS_OPTIONS, ...DASHBOARD_OPTIONS.filter(({ value }) => value === status)];
  const isFiltered = !!params.search || status !== ALL;

  const pickStatus = (value: string | null) =>
    setFilters({
      payment_reported: value === TO_CHECK,
      status: ORDER_STATUSES.find((item) => item === value) ?? null,
    });

  return (
    <div role="search" className="flex flex-wrap items-end gap-3">
      <SearchInput
        label="Search by organisation or order reference"
        placeholder="Search subscriptions"
        value={params.search}
        onValueChange={setSearch}
        containerClassName="flex-1 basis-64"
      />
      <SelectField
        label="Status"
        options={options}
        value={status}
        onValueChange={pickStatus}
        containerClassName="min-w-40 flex-1 sm:w-56 sm:flex-none"
      />
      {/* Always takes its space, so the fields do not shift when it appears. */}
      <Button
        type="button"
        variant="ghost"
        className={cn('h-12', !isFiltered && 'invisible max-sm:hidden')}
        onClick={() => {
          setSearch('');
          pickStatus(null);
        }}
      >
        <XIcon aria-hidden />
        Clear
      </Button>
    </div>
  );
}

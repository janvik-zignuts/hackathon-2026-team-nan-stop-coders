'use client';

import { SearchIcon, XIcon } from 'lucide-react';

import { SelectField, type SelectOption } from '@/components/selectField';
import { TextInput } from '@/components/textInput';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import { ORDER_STATUS_DISPLAY, PAYMENT_STATUS_DISPLAY } from '../display';
import { SECTIONS, type Section } from '../searchParams';
import { ORDER_STATUSES, PAYMENT_STATUSES } from '../types';
import { usePaymentsParams } from '../usePaymentsParams';

const ALL = 'all';
/** Not a status of the API: it is the `payment_reported` filter, offered in the same list. */
const TO_CHECK = 'check';

const SECTION_OPTIONS: SelectOption<Section>[] = [
  { value: 'payments', label: 'Payments' },
  { value: 'orders', label: 'Orders' },
  { value: 'invoices', label: 'Invoices' },
];

const STATUS_OPTIONS: Record<Section, SelectOption[]> = {
  orders: [
    { value: ALL, label: 'All statuses' },
    { value: TO_CHECK, label: 'Payment to check' },
    ...ORDER_STATUSES.map((value) => ({ value, label: ORDER_STATUS_DISPLAY[value].label })),
  ],
  payments: [
    { value: ALL, label: 'All statuses' },
    ...PAYMENT_STATUSES.map((value) => ({ value, label: PAYMENT_STATUS_DISPLAY[value].label })),
  ],
  invoices: [{ value: ALL, label: 'All statuses' }],
};

const PLACEHOLDERS: Record<Section, string> = {
  orders: 'Organisation or order reference',
  payments: 'Organisation, order or reference',
  // The API cannot search or filter invoices. The fields stay, so that nothing moves between views.
  invoices: 'Invoices cannot be searched',
};

/** Every filter of the screen, in one row that stays the same in all three views. */
export function PaymentsToolbar() {
  const { params, openSection, setFilters, setSearch } = usePaymentsParams();
  const { tab } = params;
  const isInvoices = tab === 'invoices';

  const options = STATUS_OPTIONS[tab];
  const selected = tab === 'orders' && params.payment_reported ? TO_CHECK : params.status;
  // A status of another view can be left in the URL.
  const status = options.find(({ value }) => value === selected)?.value ?? ALL;
  const isFiltered = !isInvoices && (!!params.search || status !== ALL);

  const pickStatus = (value: string | null) =>
    setFilters({
      payment_reported: value === TO_CHECK,
      status: [...ORDER_STATUSES, ...PAYMENT_STATUSES].find((item) => item === value) ?? null,
    });

  return (
    <div role="search" className="flex flex-wrap items-end gap-3">
      <TextInput
        type="search"
        label="Search"
        placeholder={PLACEHOLDERS[tab]}
        startIcon={<SearchIcon />}
        maxLength={200}
        disabled={isInvoices}
        value={isInvoices ? '' : params.search}
        debounceMs={300}
        onValueChange={setSearch}
        containerClassName="min-w-0 flex-1 basis-72"
      />
      <SelectField
        label="Show"
        options={SECTION_OPTIONS}
        value={tab}
        onValueChange={(value) => {
          const next = SECTIONS.find((section) => section === value);
          if (next && next !== tab) openSection(next);
        }}
        containerClassName="min-w-40 flex-1 sm:w-48 sm:flex-none"
      />
      <SelectField
        label="Status"
        options={options}
        value={status}
        disabled={isInvoices}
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

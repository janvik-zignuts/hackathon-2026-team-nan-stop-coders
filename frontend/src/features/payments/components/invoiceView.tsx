import type { Ref } from 'react';

import { Logo } from '@/components/logo';
import { Table, TableBody, TableCaption, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { formatMoney } from '@/lib/platform/money';

import { formatDate, INVOICE_KINDS } from '../display';
import type { Invoice, InvoiceParty } from '../types';

/**
 * A4 with no page margin, which leaves the browser no room for its own date, title and address lines.
 * The sheet keeps its own margin instead. Only in the page while an invoice is shown.
 */
const PRINT_STYLES = `
@page { size: A4; margin: 0; }
@media print {
  html { scrollbar-gutter: auto; }
  #main-content { max-width: none; padding: 0; gap: 0; }
}
`;

const LABEL = 'text-xs font-bold tracking-wide text-muted-foreground uppercase';

function Party({ heading, party }: { heading: string; party: InvoiceParty }) {
  const state = party.state_name
    ? `${party.state_name}${party.state_code ? ` (${party.state_code})` : ''}`
    : party.state_code;

  return (
    <div className="min-w-0 space-y-1 wrap-break-word">
      <h2 className={LABEL}>{heading}</h2>
      <p className="text-base font-extrabold">{party.name}</p>
      {party.address && <p className="whitespace-pre-line text-muted-foreground">{party.address}</p>}
      {state && <p className="text-muted-foreground">State: {state}</p>}
      {party.gst_number && <p className="text-muted-foreground">GSTIN: {party.gst_number}</p>}
    </div>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <dt className={LABEL}>{label}</dt>
      <dd className="font-bold wrap-anywhere tabular-nums">{value}</dd>
    </div>
  );
}

/** One invoice or credit note as a sheet of paper, for the screen and for printing. */
export function InvoiceView({ invoice, headingRef }: { invoice: Invoice; headingRef?: Ref<HTMLHeadingElement> }) {
  const money = (minor: number) => formatMoney(minor, invoice.currency);
  const isCreditNote = invoice.kind === 'credit_note';
  const taxes = [
    { label: 'CGST', minor: invoice.cgst_minor },
    { label: 'SGST', minor: invoice.sgst_minor },
    { label: 'IGST', minor: invoice.igst_minor },
  ].filter(({ minor }) => minor !== 0);
  // CGST and SGST each take half of the rate; IGST takes all of it.
  const rateOf = (label: string) => (label === 'IGST' ? invoice.tax_percent : invoice.tax_percent / 2);

  return (
    <article className="mx-auto w-full max-w-3xl overflow-hidden rounded-xl border bg-card text-sm [print-color-adjust:exact] print:max-w-none print:rounded-none print:border-0">
      <style>{PRINT_STYLES}</style>
      <div aria-hidden className="h-2 bg-primary" />
      <div className="flex flex-col gap-8 p-5 sm:p-10 print:px-[14mm] print:py-[12mm]">
        <header className="flex flex-wrap items-start justify-between gap-6">
          <Logo className="[&_rect]:animate-none" />
          <div className="space-y-1 sm:text-right print:text-right">
            <h1 ref={headingRef} tabIndex={-1} className="wrap-break-word outline-none">
              {invoice.title || INVOICE_KINDS[invoice.kind]}
            </h1>
            <p className="text-base font-bold tabular-nums">{invoice.number}</p>
            <p className="text-muted-foreground">Issued on {formatDate(invoice.issued_on)}</p>
          </div>
        </header>

        <div className="grid gap-6 sm:grid-cols-2 print:grid-cols-2">
          <Party heading="From" party={invoice.seller} />
          <Party heading={isCreditNote ? 'Credited to' : 'Billed to'} party={invoice.buyer} />
        </div>

        <dl className="grid gap-4 rounded-lg bg-muted p-4 sm:grid-cols-3 print:grid-cols-3">
          <Detail label="Order" value={invoice.order_reference || 'None'} />
          <Detail label="Payment reference" value={invoice.payment_reference || 'None'} />
          <Detail label={isCreditNote ? 'Amount credited' : 'Invoice amount'} value={money(invoice.total_minor)} />
        </dl>

        <Table className="[&_td]:px-0 [&_td]:py-3 [&_th]:px-0">
          <TableCaption className="sr-only">What this document is for</TableCaption>
          <TableHeader>
            <TableRow className="border-b-2 border-foreground hover:bg-transparent">
              <TableHead className={LABEL}>Description</TableHead>
              <TableHead className={`${LABEL} pl-4! text-right`}>Credits</TableHead>
              <TableHead className={`${LABEL} pl-4! text-right`}>Amount</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            <TableRow className="border-b! hover:bg-transparent">
              <TableCell className="whitespace-normal">
                <span className="block font-extrabold wrap-anywhere">{invoice.plan_name} plan</span>
                <span className="block text-muted-foreground">
                  Interview credits
                  {invoice.service_code && ` · SAC ${invoice.service_code}`}
                </span>
              </TableCell>
              <TableCell className="pl-4! text-right tabular-nums">{invoice.credits.toLocaleString('en-IN')}</TableCell>
              <TableCell className="pl-4! text-right font-bold tabular-nums">{money(invoice.price_minor)}</TableCell>
            </TableRow>
          </TableBody>
        </Table>

        <dl className="ml-auto flex w-full max-w-xs break-inside-avoid flex-col gap-2 tabular-nums">
          <div className="flex justify-between gap-4">
            <dt className="text-muted-foreground">Price before GST</dt>
            <dd className="font-bold">{money(invoice.price_minor)}</dd>
          </div>
          {taxes.map(({ label, minor }) => (
            <div key={label} className="flex justify-between gap-4">
              <dt className="text-muted-foreground">
                {label} ({rateOf(label)}%)
              </dt>
              <dd className="font-bold">{money(minor)}</dd>
            </div>
          ))}
          <div className="mt-1 flex items-center justify-between gap-4 rounded-lg bg-secondary px-4 py-3 text-lg font-extrabold">
            <dt>Total</dt>
            <dd>{money(invoice.total_minor)}</dd>
          </div>
        </dl>

        <footer className="border-t pt-4 text-xs text-muted-foreground">
          1 credit is 1 candidate&apos;s interview. All amounts are in {invoice.currency}.
        </footer>
      </div>
    </article>
  );
}

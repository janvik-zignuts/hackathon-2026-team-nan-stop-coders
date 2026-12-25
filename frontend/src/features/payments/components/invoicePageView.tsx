'use client';

import { ArrowLeftIcon, DownloadIcon, PrinterIcon } from 'lucide-react';
import { useEffect, useRef } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';

import { getInvoiceFileName } from '../display';
import type { Invoice } from '../types';
import { InvoiceView } from './invoiceView';

/** The browser names a saved PDF after the page's title, so it is the document's number while printing. */
function print(invoice: Invoice) {
  const title = document.title;
  window.addEventListener('afterprint', () => (document.title = title), { once: true });
  document.title = getInvoiceFileName(invoice);
  window.print();
}

/** The sheet while it loads, in the same order: heading, parties, references, line and total. */
function InvoiceSkeleton() {
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-8 rounded-xl border bg-card p-5 sm:p-10">
      <div className="flex flex-wrap items-start justify-between gap-6">
        <Skeleton className="h-7 w-32" />
        <div className="flex flex-col items-end gap-2">
          <Skeleton className="h-9 w-48" />
          <Skeleton className="h-4 w-36" />
          <Skeleton className="h-4 w-32" />
        </div>
      </div>
      <div className="grid gap-6 sm:grid-cols-2">
        {[0, 1].map((index) => (
          <div key={index} className="flex flex-col gap-2">
            <Skeleton className="h-3 w-16" />
            <Skeleton className="h-5 w-40" />
          </div>
        ))}
      </div>
      <Skeleton className="h-20 rounded-lg" />
      <Skeleton className="h-24" />
      <Skeleton className="ml-auto h-24 w-full max-w-xs" />
    </div>
  );
}

type InvoicePageViewProps = {
  /** undefined while loading. */
  invoice: Invoice | undefined;
  error: { message: string } | null;
  onRetry: () => void;
  /** Where the back button leads, such as "Back to invoices". */
  backLabel: string;
  onBack: () => void;
  onDownload: (invoice: Invoice) => void;
  isDownloading: boolean;
};

/** One invoice with its buttons, in place of the page it was opened from, so that printing prints only the invoice. */
export function InvoicePageView({
  invoice,
  error,
  onRetry,
  backLabel,
  onBack,
  onDownload,
  isDownloading,
}: InvoicePageViewProps) {
  const headingRef = useRef<HTMLHeadingElement>(null);
  const isLoaded = !!invoice;

  // The button that opened it is gone, so focus moves to the document's heading once it is there.
  useEffect(() => headingRef.current?.focus({ preventScroll: true }), [isLoaded]);

  return (
    <>
      <div className="mx-auto flex w-full max-w-3xl flex-wrap items-center justify-between gap-3 print:hidden">
        <Button type="button" variant="outline" onClick={onBack}>
          <ArrowLeftIcon aria-hidden />
          {backLabel}
        </Button>
        <div className="flex flex-wrap gap-3">
          <Button type="button" variant="outline" disabled={!invoice} onClick={() => invoice && print(invoice)}>
            <PrinterIcon aria-hidden />
            Print
          </Button>
          <Button type="button" disabled={!invoice || isDownloading} onClick={() => invoice && onDownload(invoice)}>
            <DownloadIcon aria-hidden />
            Download PDF
          </Button>
        </div>
      </div>
      <AsyncContent
        data={invoice}
        error={error}
        onRetry={onRetry}
        loadingLabel="Loading the invoice…"
        skeleton={<InvoiceSkeleton />}
      >
        {(loaded) => <InvoiceView invoice={loaded} headingRef={headingRef} />}
      </AsyncContent>
    </>
  );
}

import { downloadFile } from '@/lib/downloadFile';
import { formatMoney } from '@/lib/platform/money';

import { formatDate, getInvoiceFileName, getPartyLines, getTaxLines, INVOICE_KINDS } from '../display';
import type { Invoice } from '../types';
import { createSheetPdf } from './drawSheet';

/** The same content as `InvoiceView`, as a file. */
export async function downloadInvoicePdf(invoice: Invoice) {
  const money = (minor: number) => formatMoney(minor, invoice.currency);
  const isCreditNote = invoice.kind === 'credit_note';
  const fileName = getInvoiceFileName(invoice);

  const pdf = await createSheetPdf(
    {
      title: invoice.title || INVOICE_KINDS[invoice.kind],
      subtitle: invoice.number,
      date: `Issued on ${formatDate(invoice.issued_on)}`,
      parties: [
        { heading: 'From', name: invoice.seller.name, lines: getPartyLines(invoice.seller) },
        {
          heading: isCreditNote ? 'Credited to' : 'Billed to',
          name: invoice.buyer.name,
          lines: getPartyLines(invoice.buyer),
        },
      ],
      details: [
        { label: 'Order', value: invoice.order_reference || 'None' },
        { label: 'Payment reference', value: invoice.payment_reference || 'None' },
        { label: isCreditNote ? 'Amount credited' : 'Invoice amount', value: money(invoice.total_minor) },
      ],
      item: {
        name: `${invoice.plan_name} plan`,
        note: `Interview credits${invoice.service_code ? ` · SAC ${invoice.service_code}` : ''}`,
        credits: invoice.credits.toLocaleString('en-IN'),
        amount: money(invoice.price_minor),
      },
      sums: [
        { label: 'Price before GST', value: money(invoice.price_minor) },
        ...getTaxLines(invoice).map(({ label, minor }) => ({ label, value: money(minor) })),
      ],
      total: { label: 'Total', value: money(invoice.total_minor) },
      footer: `1 credit is 1 candidate's interview. All amounts are in ${invoice.currency}.`,
    },
    fileName,
  );
  downloadFile(pdf, `${fileName}.pdf`);
}

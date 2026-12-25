import { downloadFile } from '@/lib/downloadFile';
import { PAYMENT_METHODS } from '@/lib/forms/paymentFields';
import { formatMoney } from '@/lib/platform/money';

import { formatDate } from '../display';
import type { Payment } from '../types';
import { createSheetPdf } from './drawSheet';

/** Proof that money was received. The invoice is the tax document. */
export async function downloadReceiptPdf(payment: Payment) {
  const money = (minor: number) => formatMoney(minor, payment.currency);
  const fileName = `Receipt ${payment.order_reference}`;
  const isPaidBack = payment.refund_minor > 0;

  const pdf = await createSheetPdf(
    {
      title: 'Payment receipt',
      subtitle: `Order ${payment.order_reference}`,
      date: `Paid on ${formatDate(payment.paid_on)}`,
      parties: [{ heading: 'Received from', name: payment.organisation_name, lines: [] }],
      details: [
        { label: 'Paid by', value: PAYMENT_METHODS[payment.method] },
        { label: 'Payment reference', value: payment.reference },
        { label: 'Recorded on', value: formatDate(payment.created_at) },
      ],
      item: { name: `${payment.plan_name} plan`, note: 'Interview credits', amount: money(payment.amount_minor) },
      // A receipt must not claim money that went back.
      sums: isPaidBack
        ? [
            { label: 'Amount received', value: money(payment.amount_minor) },
            { label: 'Paid back', value: `-${money(payment.refund_minor)}` },
          ]
        : [],
      total: isPaidBack
        ? { label: 'Amount kept', value: money(payment.amount_minor - payment.refund_minor) }
        : { label: 'Amount received', value: money(payment.amount_minor) },
      footer: `This is a payment receipt, not a tax invoice. All amounts are in ${payment.currency}.`,
    },
    fileName,
  );
  downloadFile(pdf, `${fileName}.pdf`);
}

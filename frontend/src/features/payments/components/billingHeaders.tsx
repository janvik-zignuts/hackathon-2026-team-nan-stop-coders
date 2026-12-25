import { PageHeader } from '@/components/pageHeader';

// Apart from the sections, so that a page can show its header while the rest loads.

export const SubscriptionsHeader = () => (
  <PageHeader title="Subscriptions" description="Plans that organisations bought or were given." />
);

export const InvoicesHeader = () => (
  <PageHeader title="Invoices" description="View an invoice or download it as a PDF." />
);

export const TransactionsHeader = () => (
  <PageHeader title="Transaction history" description="Every payment, with its receipt." />
);

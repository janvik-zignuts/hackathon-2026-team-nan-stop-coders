'use client';

import { usePaymentsParams } from '../usePaymentsParams';
import { InvoiceListSection } from './invoiceListSection';
import { InvoiceSection } from './invoiceSection';
import { OrdersSection } from './ordersSection';
import { OrganisationFilterNotice } from './organisationFilterNotice';
import { PaymentListSection } from './paymentListSection';
import { PaymentsHeader } from './paymentsHeader';
import { PaymentsToolbar } from './paymentsToolbar';

const VIEWS = { orders: OrdersSection, payments: PaymentListSection, invoices: InvoiceListSection };

export function PaymentsSection() {
  const { params, setFilters, closeInvoice } = usePaymentsParams();

  if (params.invoice) return <InvoiceSection invoiceId={params.invoice} onBack={closeInvoice} />;

  const View = VIEWS[params.tab];

  return (
    <>
      <PaymentsHeader />
      {params.organisation_id && (
        <OrganisationFilterNotice
          organisationId={params.organisation_id}
          onClear={() => setFilters({ organisation_id: null })}
        />
      )}
      <PaymentsToolbar />
      <View />
    </>
  );
}

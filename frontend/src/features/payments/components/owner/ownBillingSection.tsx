'use client';

import Link from 'next/link';

import { AsyncContent } from '@/components/asyncContent';
import { PageHeader } from '@/components/pageHeader';
import { PageTabsList } from '@/components/pageTabsList';
import { PanelSkeleton } from '@/components/skeletons';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { Tabs, TabsContent } from '@/components/ui/tabs';
import { useAuth } from '@/lib/auth/useAuth';
import { notify } from '@/lib/notify';

import { useDownloadOwnInvoice } from '../../api/hooks/useDownloadOwnInvoice';
import { useOwnBilling } from '../../api/hooks/useOwnBilling';
import { useOwnInvoice } from '../../api/hooks/useOwnInvoice';
import { OWN_BILLING_TABS, type OwnBillingTab } from '../../searchParams';
import { useOwnBillingParams } from '../../useOwnBillingParams';
import { InvoicePageView } from '../invoicePageView';
import { CreditFlowPanel } from './creditFlowPanel';
import { CreditHistorySection } from './creditHistorySection';
import { CreditsPanel } from './creditsPanel';
import { FreePlanOffer } from './freePlanOffer';
import { OpenOrderNotice } from './openOrderNotice';
import { OwnInvoicesSection } from './ownInvoicesSection';
import { OwnOrdersSection } from './ownOrdersSection';

/** The page below its header while the URL is read: the tabs and the first one's content. */
export function OwnBillingSkeleton() {
  return (
    <div aria-hidden className="flex flex-col gap-6">
      <div className="flex h-11 items-center gap-8 border-b px-4">
        {OWN_BILLING_TABS.map((tab) => (
          <Skeleton key={tab} className="h-4 w-20" />
        ))}
      </div>
      <PanelSkeleton rows={5} />
    </div>
  );
}

export function OwnBillingHeader({ organisationName }: { organisationName?: string }) {
  return (
    <PageHeader
      title="Payments"
      description={`Credits, orders and invoices of ${organisationName ?? 'your organisation'}.`}
      actions={
        <Button nativeButton={false} render={<Link href="/billing/buy" />}>
          Buy credits
        </Button>
      }
    />
  );
}

function OwnInvoice({ invoiceId, onBack }: { invoiceId: string; onBack: () => void }) {
  const { data, error, refetch } = useOwnInvoice(invoiceId);
  const downloadInvoice = useDownloadOwnInvoice();

  return (
    <InvoicePageView
      invoice={data}
      error={error}
      onRetry={() => void refetch()}
      backLabel="Back to payments"
      onBack={onBack}
      isDownloading={downloadInvoice.isPending}
      onDownload={(invoice) =>
        downloadInvoice.mutate(invoice, {
          onSuccess: () => notify.success('Invoice downloaded.'),
          onError: (failure) => notify.danger(failure.message),
        })
      }
    />
  );
}

const TAB_LABELS: Record<OwnBillingTab, string> = {
  overview: 'Overview',
  invoices: 'Invoices',
  orders: 'Orders',
  history: 'Credit history',
};

function BillingTabs() {
  const { session } = useAuth();
  const { params, setTab } = useOwnBillingParams();
  const { data, error, refetch } = useOwnBilling();

  return (
    <>
      <OwnBillingHeader organisationName={session?.organisation?.name} />
      {/* Above the tabs, because an unpaid order must not be missed on any of them. */}
      {data?.open_order && <OpenOrderNotice order={data.open_order} />}
      <Tabs
        value={params.tab}
        onValueChange={(value) => setTab(OWN_BILLING_TABS.find((tab) => tab === value) ?? 'overview')}
        className="gap-6"
      >
        <PageTabsList
          label="Payment sections"
          tabs={OWN_BILLING_TABS.map((value) => ({ value, label: TAB_LABELS[value] }))}
        />
        <TabsContent value="overview" className="flex flex-col gap-6 text-base">
          <AsyncContent
            data={data}
            error={error}
            onRetry={() => void refetch()}
            loadingLabel="Loading your payments…"
            skeleton={<PanelSkeleton rows={5} />}
          >
            {(billing) => (
              <>
                {/* A reported transfer must be checked first, and the API refuses the switch until then. */}
                {billing.can_use_free_plan && !billing.open_order?.payment_reported_at && (
                  <FreePlanOffer hasOpenOrder={!!billing.open_order} />
                )}
                <CreditFlowPanel billing={billing} />
                <CreditsPanel creditsLeft={billing.credits_left} packs={billing.packs} />
              </>
            )}
          </AsyncContent>
        </TabsContent>
        <TabsContent value="invoices" className="text-base">
          <OwnInvoicesSection />
        </TabsContent>
        <TabsContent value="orders" className="text-base">
          <OwnOrdersSection />
        </TabsContent>
        <TabsContent value="history" className="text-base">
          <CreditHistorySection />
        </TabsContent>
      </Tabs>
    </>
  );
}

/** The owner's Payments page, or the one invoice that is open in the URL. */
export function OwnBillingSection() {
  const { params, closeInvoice } = useOwnBillingParams();
  return params.invoice ? <OwnInvoice invoiceId={params.invoice} onBack={closeInvoice} /> : <BillingTabs />;
}

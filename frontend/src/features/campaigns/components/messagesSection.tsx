'use client';

import { useQueryStates } from 'nuqs';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { PageControls } from '@/components/pageControls';
import { PageHeader } from '@/components/pageHeader';
import { SelectField } from '@/components/selectField';
import { useClampPage } from '@/lib/hooks/useClampPage';

import { useCampaigns } from '../api/hooks/useCampaigns';
import { useMessages } from '../api/hooks/useMessages';
import { messageStatusDisplay } from '../display';
import { campaignChoiceSearchParams, messageListSearchParams } from '../searchParams';
import { MESSAGE_STATUSES } from '../types';
import { MessageItems } from './messageList';

const FILTERS = [
  { value: 'all', label: 'All emails' },
  ...MESSAGE_STATUSES.map((status) => ({ value: status, label: messageStatusDisplay[status].label })),
] as const;

export function MessagesSection() {
  const [{ status, page, page_size }, setParams] = useQueryStates(messageListSearchParams);
  const [{ campaign }, setChoice] = useQueryStates(campaignChoiceSearchParams);
  // 100 is the most the server gives at once.
  const campaigns = useCampaigns({ page: 1, page_size: 100 });
  const messages = useMessages({
    status: status === 'all' ? undefined : status,
    campaign_id: campaign ?? undefined,
    page,
    page_size,
  });
  useClampPage(messages.isPlaceholderData ? undefined : messages.data?.total);

  return (
    <>
      <PageHeader
        title="Messages"
        description="Every email to a candidate. When email is off, you can read here what would have been sent."
        backLink={{ href: '/campaigns', label: 'Back to campaigns' }}
      />
      <SelectField
        label="Campaign"
        containerClassName="max-w-md"
        value={campaign ?? 'all'}
        onValueChange={(next) => {
          void setChoice({ campaign: next === 'all' ? null : next });
          void setParams({ page: 1 }, { history: 'replace' });
        }}
        options={[
          { value: 'all', label: 'Every campaign' },
          ...(campaigns.data?.items ?? [])
            .filter((item) => item.status !== 'draft')
            .map((item) => ({ value: item.id, label: item.name })),
        ]}
      />
      <FilterPills
        label="Filter by status"
        options={FILTERS}
        value={status}
        onValueChange={(next) => void setParams({ status: next, page: 1 }, { history: 'replace' })}
      />
      <AsyncContent
        data={messages.data}
        error={messages.error}
        onRetry={() => void messages.refetch()}
        loadingLabel="Loading the emails…"
      >
        {({ items, total }) =>
          items.length ? (
            <>
              <div aria-busy={messages.isPlaceholderData} className="transition-opacity aria-busy:opacity-60">
                <MessageItems items={items} showPerson />
              </div>
              <PageControls
                page={page}
                pageSize={page_size}
                total={total}
                onPageChange={(next) => void setParams((current) => ({ page: next(current.page) }))}
                onPageSizeChange={(size) => void setParams({ page_size: size, page: 1 }, { history: 'replace' })}
              />
            </>
          ) : (
            <EmptyState title="No emails here" description="Emails appear when people apply or you decide." />
          )
        }
      </AsyncContent>
    </>
  );
}

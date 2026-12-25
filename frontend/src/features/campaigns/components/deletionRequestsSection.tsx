'use client';

import { useQueryStates } from 'nuqs';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { PageControls } from '@/components/pageControls';
import { PageHeader } from '@/components/pageHeader';
import { TextLink } from '@/components/textLink';
import { Button } from '@/components/ui/button';
import { useAuth } from '@/lib/auth/useAuth';
import { formatDay } from '@/lib/formatDate';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { notify } from '@/lib/notify';

import { useCompleteDeletion } from '../api/hooks/useCompleteDeletion';
import { useDeletionRequests } from '../api/hooks/useDeletionRequests';
import { errorText } from '../display';
import { deletionListSearchParams } from '../searchParams';
import type { DeletionRequest } from '../types';
import { CompleteDeletion } from './completeDeletion';

const FILTERS = [
  { value: 'asked', label: 'Waiting' },
  { value: 'done', label: 'Done' },
] as const;

export function DeletionRequestsSection() {
  const { session } = useAuth();
  return (
    <>
      <PageHeader
        title="Deletion requests"
        description="People who asked you to delete their data."
        backLink={{ href: '/campaigns', label: 'Back to campaigns' }}
      />
      {session?.is_owner ? (
        <Requests />
      ) : (
        <EmptyState
          title="Only the owner sees this"
          description="Deleting a person's data cannot be undone, so the owner of your organisation does it."
        />
      )}
    </>
  );
}

function Requests() {
  const [{ status, page, page_size }, setParams] = useQueryStates(deletionListSearchParams);
  const requests = useDeletionRequests({ status, page, page_size });
  useClampPage(requests.isPlaceholderData ? undefined : requests.data?.total);

  return (
    <>
      <FilterPills
        label="Filter by status"
        options={FILTERS}
        value={status}
        onValueChange={(next) => void setParams({ status: next, page: 1 }, { history: 'replace' })}
      />
      <AsyncContent
        data={requests.data}
        error={requests.error}
        onRetry={() => void requests.refetch()}
        loadingLabel="Loading the requests…"
      >
        {({ items, total }) =>
          items.length ? (
            <>
              <ul
                aria-busy={requests.isPlaceholderData}
                className="flex flex-col gap-3 transition-opacity aria-busy:opacity-60"
              >
                {items.map((request) => (
                  <RequestRow key={request.id} request={request} />
                ))}
              </ul>
              <PageControls
                page={page}
                pageSize={page_size}
                total={total}
                onPageChange={(next) => void setParams((current) => ({ page: next(current.page) }))}
                onPageSizeChange={(size) => void setParams({ page_size: size, page: 1 }, { history: 'replace' })}
              />
            </>
          ) : (
            <EmptyState title={status === 'asked' ? 'Nobody is waiting' : 'Nothing was deleted yet'} />
          )
        }
      </AsyncContent>
    </>
  );
}

function RequestRow({ request }: { request: DeletionRequest }) {
  return (
    <li className="flex min-w-0 flex-wrap items-center justify-between gap-3 rounded-xl border bg-card p-4">
      <div className="min-w-0">
        {request.name ? (
          <TextLink
            className="py-0 wrap-break-word"
            href={`/campaigns/${request.campaign_id}/candidates/${request.application_id}`}
          >
            {request.name}
          </TextLink>
        ) : (
          <strong>Data deleted</strong>
        )}
        <p className="wrap-break-word text-muted-foreground">
          {[request.email, request.job_title, request.campaign_name].filter(Boolean).join(', ')}
        </p>
        <p className="text-sm text-muted-foreground">
          Asked on {formatDay(request.created_at)}
          {request.done_at && `, done on ${formatDay(request.done_at)}`}
        </p>
      </div>
      {request.status === 'asked' ? (
        <CompleteDeletion requestId={request.id} name={request.name ?? 'this person'} canComplete />
      ) : (
        <RemoveFileAgain requestId={request.id} />
      )}
    </li>
  );
}

/** The file storage can fail while the rest is deleted. Asking again does no harm, and only removes the file. */
function RemoveFileAgain({ requestId }: { requestId: string }) {
  const complete = useCompleteDeletion();
  return (
    <Button
      type="button"
      variant="ghost"
      size="sm"
      disabled={complete.isPending}
      onClick={() =>
        complete.mutate(requestId, {
          onSuccess: ({ resume_deleted: isDeleted }) =>
            isDeleted === false
              ? notify.warning('The resume file could not be removed. Please try again later.')
              : notify.success('No resume file is left.'),
          onError: (error) => notify.danger(errorText(error)),
        })
      }
    >
      Check that the resume is gone
    </Button>
  );
}
